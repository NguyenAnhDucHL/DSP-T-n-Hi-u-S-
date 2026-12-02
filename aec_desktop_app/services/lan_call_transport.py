"""Tầng vận chuyển TCP 2 chiều (Accept / RX / TX Queue) cho LAN Call (`services/lan_call_transport.py`)."""

from __future__ import annotations

import json
import queue
import socket
import threading
from collections.abc import Callable

from services.lan_call_protocol import (
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_VIDEO_JPEG,
    encode_packet,
    read_packet_with_reason,
    run_udp_discovery_loop,
    send_all_packet,
)


class LanTcpPeerTransport:
    """Quản lý socket TCP lắng nghe, UDP Discovery và hàng đợi gửi bất đồng bộ tới Mobile Flutter."""

    def __init__(
        self,
        *,
        on_peer_connected: Callable[[str, int], None],
        on_peer_disconnected: Callable[[str], None],
        on_rx_audio_pcm: Callable[[bytes], None],
        on_rx_video_jpeg: Callable[[bytes], None],
        on_rx_control_json: Callable[[bytes], None],
        on_peer_rejected: Callable[[str], None] | None = None,
    ) -> None:
        self._on_peer_connected = on_peer_connected
        self._on_peer_disconnected = on_peer_disconnected
        self._on_rx_audio_pcm = on_rx_audio_pcm
        self._on_rx_video_jpeg = on_rx_video_jpeg
        self._on_rx_control_json = on_rx_control_json
        self._on_peer_rejected = on_peer_rejected

        self._server_sock: socket.socket | None = None
        self._discovery_sock: socket.socket | None = None
        self._client_sock: socket.socket | None = None
        self._client_ip: str = ""
        self._client_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._last_disconnect_reason: str = ""
        self._tx_queue: queue.Queue[bytes] = queue.Queue(maxsize=48)
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._bound_port: int = 0

    @property
    def last_disconnect_reason(self) -> str:
        return self._last_disconnect_reason

    @property
    def bound_port(self) -> int:
        return self._bound_port

    @property
    def has_peer(self) -> bool:
        return self._client_sock is not None

    @property
    def tx_queue_size(self) -> int:
        return self._tx_queue.qsize()

    def start(self, *, tcp_port: int, discovery_port: int) -> int:
        self.stop()
        self._stop_event.clear()

        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", tcp_port))
        srv.listen(2)
        srv.settimeout(0.5)
        self._server_sock = srv
        self._bound_port = int(srv.getsockname()[1])
        self.clear_queue()

        if discovery_port > 0:
            try:
                udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                udp.bind(("0.0.0.0", discovery_port))
                udp.settimeout(0.5)
                self._discovery_sock = udp
                t_disc = threading.Thread(
                    target=run_udp_discovery_loop,
                    args=(udp, self._stop_event, self._bound_port),
                    name="LAN-Discovery",
                    daemon=True,
                )
                t_disc.start()
                self._threads.append(t_disc)
            except OSError:
                self._discovery_sock = None

        for target, name in ((self._accept_loop, "LAN-Accept"), (self._tx_loop, "LAN-TX")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)

        return self._bound_port

    def stop(self) -> None:
        self._stop_event.set()
        self.close_peer()

        for sock_attr in ("_server_sock", "_discovery_sock"):
            sock = getattr(self, sock_attr)
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
                setattr(self, sock_attr, None)

        for t in self._threads:
            t.join(timeout=0.8)
        self._threads.clear()
        self.clear_queue()

    def clear_queue(self) -> None:
        while not self._tx_queue.empty():
            try:
                self._tx_queue.get_nowait()
            except queue.Empty:
                break

    def send_frame(self, msg_type: int, payload: bytes) -> None:
        if self._client_sock is None:
            return
        packet = encode_packet(msg_type, payload)
        try:
            self._tx_queue.put_nowait(packet)
        except queue.Full:
            try:
                self._tx_queue.get_nowait()
                self._tx_queue.put_nowait(packet)
            except (queue.Empty, queue.Full):
                pass

    def close_peer(self, *, notify: bool = False, reason: str = "") -> None:
        with self._client_lock:
            sock = self._client_sock
            peer_ip = self._client_ip
            self._client_sock = None
            self._client_ip = ""
            if reason:
                self._last_disconnect_reason = reason
        self.clear_queue()
        if sock is not None:
            for fn in (lambda s: s.shutdown(socket.SHUT_RDWR), lambda s: s.close()):
                try:
                    fn(sock)
                except OSError:
                    pass
            if notify and peer_ip and not self._stop_event.is_set():
                self._on_peer_disconnected(peer_ip)

    def _disconnect_if_current(self, conn: socket.socket, *, reason: str = "") -> None:
        with self._client_lock:
            if self._client_sock is not conn:
                return
            peer_ip = self._client_ip
            self._client_sock = None
            self._client_ip = ""
            self._last_disconnect_reason = reason
        self.clear_queue()
        for fn in (lambda s: s.shutdown(socket.SHUT_RDWR), lambda s: s.close()):
            try:
                fn(conn)
            except OSError:
                pass
        if peer_ip and not self._stop_event.is_set():
            self._on_peer_disconnected(peer_ip)

    def send_immediate(self, msg_type: int, payload: bytes) -> None:
        """Gửi trực tiếp 1 gói điều khiển ưu tiên (VD: `bye`) trước khi đóng kết nối."""
        with self._client_lock:
            sock = self._client_sock
        if sock is None:
            return
        with self._send_lock:
            send_all_packet(
                sock,
                encode_packet(msg_type, payload),
                timeout_s=0.35,
            )

    def _accept_loop(self) -> None:
        srv = self._server_sock
        if srv is None:
            return
        while not self._stop_event.is_set():
            try:
                conn, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                conn.setblocking(False)
            except OSError:
                pass

            peer_ip = str(addr[0])
            with self._client_lock:
                busy_with_other = self._client_sock is not None and self._client_ip != peer_ip
            if busy_with_other:
                # Phòng LAN là 1–1: báo bận cho thiết bị mới thay vì để nó treo trong hàng chờ
                self._reject_busy(conn, peer_ip)
                continue
            # Cùng thiết bị kết nối lại (vd. sau khi rớt mạng): thay kết nối cũ
            self.close_peer(notify=False)
            with self._client_lock:
                self._client_sock = conn
                self._client_ip = peer_ip
                self._last_disconnect_reason = ""
            self._on_peer_connected(peer_ip, int(addr[1]))
            # Nhận dữ liệu ở luồng riêng để vòng accept vẫn trả lời được thiết bị khác
            t_rx = threading.Thread(
                target=self._recv_loop, args=(conn,), name="LAN-RX", daemon=True
            )
            t_rx.start()
            self._threads.append(t_rx)

    def _reject_busy(self, conn: socket.socket, peer_ip: str) -> None:
        payload = json.dumps(
            {
                "type": "room_busy",
                "detail": "Phòng LAN đang có cuộc gọi với thiết bị khác (phòng LAN chỉ gọi 1–1). "
                "Hãy chờ cuộc gọi kết thúc hoặc dùng phòng Cloud Relay (tối đa 8 thiết bị).",
            }
        ).encode("utf-8")
        try:
            conn.setblocking(True)
            send_all_packet(conn, encode_packet(MSG_CONTROL_JSON, payload), timeout_s=0.5)
        except OSError:
            pass
        for fn in (lambda s: s.shutdown(socket.SHUT_RDWR), lambda s: s.close()):
            try:
                fn(conn)
            except OSError:
                pass
        if self._on_peer_rejected is not None:
            self._on_peer_rejected(peer_ip)

    def _recv_loop(self, conn: socket.socket) -> None:
        disconnect_reason = ""
        while not self._stop_event.is_set():
            pkt, reason = read_packet_with_reason(conn, stop_event=self._stop_event)
            if pkt is None:
                disconnect_reason = reason
                break
            msg_type, payload = pkt
            if msg_type == MSG_AUDIO_PCM and len(payload) >= 2:
                self._on_rx_audio_pcm(payload)
            elif msg_type == MSG_VIDEO_JPEG and payload:
                self._on_rx_video_jpeg(payload)
            elif msg_type == MSG_CONTROL_JSON and payload:
                self._on_rx_control_json(payload)

        self._disconnect_if_current(conn, reason=disconnect_reason)

    def _tx_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                packet = self._tx_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            with self._client_lock:
                sock = self._client_sock
            if sock is None:
                continue
            with self._send_lock:
                ok, err_reason = send_all_packet(
                    sock,
                    packet,
                    stop_event=self._stop_event,
                    timeout_s=8.0,
                )
            if not ok and not self._stop_event.is_set():
                self._disconnect_if_current(sock, reason=err_reason)

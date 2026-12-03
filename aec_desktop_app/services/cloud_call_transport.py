"""Tầng vận chuyển WebSocket Cloud Relay đa người dùng cho phòng họp khác mạng (`services/cloud_call_transport.py`).

Kết nối `WS /api/v1/ws/call/{room_id}?role=desktop&multi=1` trên `aec_dsp_backend` để cho phép
nhiều máy tính Desktop (Windows/Mac) và điện thoại Mobile (iOS/Android) cùng tham gia một mã phòng.
Không phụ thuộc PyQt5 để kiểm thử độc lập ở môi trường CLI.
"""

from __future__ import annotations

import json
import queue
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from services.http_api_client import HttpApiClient
from services.lan_call_protocol import (
    HEADER_STRUCT,
    MAX_PACKET_SIZE,
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_PEER_AUDIO_PCM,
    MSG_PEER_VIDEO_JPEG,
    MSG_VIDEO_JPEG,
    decode_peer_media_payload,
    encode_packet,
)

_ROOM_ID_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")
_PING_PACKET = encode_packet(MSG_CONTROL_JSON, b'{"type":"ping"}')
WS_KEEPALIVE_PING_INTERVAL_S = 4.0


class CloudRoomJoinError(RuntimeError):
    """Ngoại lệ khi máy chủ Cloud từ chối tạo/vào phòng (`room_full`, `room_not_found`, `room_already_exists`)."""

    def __init__(self, message: str, *, code: str = "room_error") -> None:
        super().__init__(message)
        self.code = code


class CloudRoomFullError(CloudRoomJoinError):
    """Ngoại lệ khi phòng gọi Cloud đã đạt tối đa số thiết bị cho phép."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="room_full")


def normalize_cloud_room_id(raw_room_id: str) -> str:
    """Chuẩn hóa và kiểm chứng mã phòng Cloud (2–32 ký tự chữ không dấu, số, `-` hoặc `_`)."""
    cleaned = raw_room_id.strip().upper()
    if not _ROOM_ID_RE.match(cleaned):
        raise ValueError(
            "Mã phòng Cloud không hợp lệ (dùng 2–32 ký tự chữ không dấu, số, '-' hoặc '_')."
        )
    return cleaned


def build_call_relay_ws_url(
    server_url: str,
    room_id: str,
    *,
    role: str = "desktop",
    multi_peer: bool = True,
    action: str = "",
) -> str:
    """Tạo URL WebSocket `/api/v1/ws/call/{room_id}?role=...&multi=1&action=...` bảo toàn subpath reverse-proxy."""
    clean_room = normalize_cloud_room_id(room_id)
    base_ws = HttpApiClient(base_url=server_url).build_ws_url(f"/api/v1/ws/call/{clean_room}")
    params = [f"role={role}"]
    if multi_peer:
        params.append("multi=1")
    clean_action = action.strip().lower()
    if clean_action in {"create", "join"}:
        params.append(f"action={clean_action}")
    return f"{base_ws}?{'&'.join(params)}"


class CloudRelayPeerTransport:
    """Quản lý kết nối WebSocket tới Cloud Call Relay hỗ trợ phòng nhiều người (Desktop + Mobile)."""

    def __init__(
        self,
        *,
        on_peer_connected: Callable[[str, int], None],
        on_peer_disconnected: Callable[[str], None],
        on_rx_audio_pcm: Callable[[bytes], None],
        on_rx_video_jpeg: Callable[[bytes], None],
        on_rx_control_json: Callable[[bytes], None],
        on_status: Callable[[str], None] | None = None,
        on_peer_roster_changed: Callable[[dict[str, str], str, str], None] | None = None,
        on_rx_peer_audio: Callable[[str, bytes], None] | None = None,
        on_rx_peer_video: Callable[[str, bytes], None] | None = None,
        on_connection_lost: Callable[[str], None] | None = None,
        heartbeat_interval_s: float = 3.0,
        liveness_timeout_s: float = 10.0,
    ) -> None:
        self._on_peer_connected = on_peer_connected
        self._on_peer_disconnected = on_peer_disconnected
        self._on_rx_audio_pcm = on_rx_audio_pcm
        self._on_rx_video_jpeg = on_rx_video_jpeg
        self._on_rx_control_json = on_rx_control_json
        self._on_status = on_status
        self._on_peer_roster_changed = on_peer_roster_changed
        self._on_rx_peer_audio = on_rx_peer_audio
        self._on_rx_peer_video = on_rx_peer_video
        self._on_connection_lost = on_connection_lost
        self._heartbeat_interval_s = max(0.05, float(heartbeat_interval_s))
        self._liveness_timeout_s = max(0.15, float(liveness_timeout_s))

        self._ws: Any = None
        self._ws_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._tx_queue: queue.Queue[bytes] = queue.Queue(maxsize=48)
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._peers: dict[str, str] = {}
        self._room_id: str = ""
        self._ws_url: str = ""
        self._last_disconnect_reason: str = ""
        # Lý do của ĐÚNG lần rời phòng vừa xảy ra ("peer_network_lost" khi máy chủ loại vì mất mạng)
        self.last_left_reason: str = ""
        self._last_rx_monotonic: float = 0.0
        self._last_ping_monotonic: float = 0.0
        self._connection_lost_fired: bool = False

    @property
    def bound_port(self) -> int:
        return 0

    @property
    def room_id(self) -> str:
        return self._room_id

    @property
    def ws_url(self) -> str:
        return self._ws_url

    @property
    def has_peer(self) -> bool:
        return self._ws is not None and len(self._peers) > 0

    @property
    def peer_count(self) -> int:
        with self._ws_lock:
            return len(self._peers)

    @property
    def tx_queue_size(self) -> int:
        return self._tx_queue.qsize()

    @property
    def last_disconnect_reason(self) -> str:
        return self._last_disconnect_reason

    def start(
        self,
        *,
        server_url: str,
        room_id: str,
        api_key: str = "",
        action: str = "auto",
        open_timeout_s: float = 6.0,
    ) -> str:
        from websockets.sync.client import connect as ws_connect

        self.stop()
        self._stop_event.clear()

        clean_room = normalize_cloud_room_id(room_id)
        ws_url = build_call_relay_ws_url(
            server_url,
            clean_room,
            role="desktop",
            multi_peer=True,
            action=action,
        )
        headers = {"Token": api_key.strip()} if api_key.strip() else {}

        ws = ws_connect(
            ws_url,
            additional_headers=headers,
            open_timeout=open_timeout_s,
            ping_interval=WS_KEEPALIVE_PING_INTERVAL_S,
            # Cho ping chờ phản hồi bằng ngưỡng mất mạng của chính app (10 s, máy chủ là 12 s):
            # 4 s cũ làm cuộc gọi rớt sau một lần lag 4–8 s trên 4G/Wi-Fi chập chờn.
            ping_timeout=self._liveness_timeout_s,
            max_size=1024 * 1024,
        )

        # Kiểm tra gói bắt tay đầu tiên để chặn & cảnh báo ngay khi phòng đầy / chưa tạo / đã tồn tại
        initial_packet: bytes | None = None
        try:
            raw_first = ws.recv(timeout=min(open_timeout_s, 4.0))
            if isinstance(raw_first, (bytes, bytearray)):
                initial_packet = bytes(raw_first)
        except TimeoutError:
            initial_packet = None
        except Exception as exc:
            try:
                ws.close()
            except Exception:
                pass
            raise RuntimeError(
                f"Máy chủ Cloud đóng kết nối ngay khi vào phòng #{clean_room}: {exc}"
            ) from exc

        if initial_packet is not None and len(initial_packet) >= HEADER_STRUCT.size:
            mtype, plen = HEADER_STRUCT.unpack(initial_packet[: HEADER_STRUCT.size])
            if (
                mtype == MSG_CONTROL_JSON
                and plen <= MAX_PACKET_SIZE
                and len(initial_packet) >= HEADER_STRUCT.size + plen
            ):
                try:
                    ctrl = json.loads(
                        initial_packet[HEADER_STRUCT.size : HEADER_STRUCT.size + plen].decode(
                            "utf-8"
                        )
                    )
                except (UnicodeDecodeError, json.JSONDecodeError):
                    ctrl = None
                if isinstance(ctrl, dict):
                    err_code = str(ctrl.get("type", ""))
                    if err_code in {"room_full", "room_not_found", "room_already_exists"}:
                        fallback_map = {
                            "room_full": f"Phòng gọi Cloud #{clean_room} đã đầy (tối đa 8 thiết bị).",
                            "room_not_found": (
                                f"Phòng gọi Cloud #{clean_room} chưa được tạo. "
                                "Hãy bấm 'Tạo Phòng Cloud' trước rồi thử lại."
                            ),
                            "room_already_exists": (
                                f"Phòng gọi Cloud #{clean_room} đã có người mở. "
                                "Hãy bấm 'Vào Phòng Cloud' để tham gia hoặc đổi mã phòng."
                            ),
                        }
                        detail = str(ctrl.get("detail") or fallback_map[err_code])
                        self._last_disconnect_reason = detail
                        try:
                            ws.close()
                        except Exception:
                            pass
                        self._emit_status(detail)
                        if err_code == "room_full":
                            raise CloudRoomFullError(detail)
                        raise CloudRoomJoinError(detail, code=err_code)

        now_mono = time.monotonic()
        with self._ws_lock:
            self._ws = ws
            self._room_id = clean_room
            self._ws_url = ws_url
            self._peers = {}
            self._last_disconnect_reason = ""
            self._last_rx_monotonic = now_mono
            self._last_ping_monotonic = now_mono
            self._connection_lost_fired = False
        self.clear_queue()

        t_rx = threading.Thread(
            target=self._recv_loop,
            args=(initial_packet,),
            name="CloudCall-RX",
            daemon=True,
        )
        t_tx = threading.Thread(target=self._tx_loop, name="CloudCall-TX", daemon=True)
        for t in (t_rx, t_tx):
            t.start()
            self._threads.append(t)

        return ws_url

    def stop(self) -> None:
        self._stop_event.set()
        with self._ws_lock:
            ws = self._ws
            self._ws = None
            self._peers = {}
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        for t in self._threads:
            if t is not threading.current_thread():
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
        if not self.has_peer:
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

    def send_immediate(self, msg_type: int, payload: bytes) -> None:
        """Gửi trực tiếp 1 gói điều khiển ưu tiên (VD: `bye`) qua WebSocket."""
        with self._ws_lock:
            ws = self._ws
        if ws is None:
            return
        packet = encode_packet(msg_type, payload)
        with self._send_lock:
            try:
                ws.send(packet)
            except Exception:
                pass

    def close_peer(self, *, notify: bool = False, reason: str = "") -> None:
        """Xóa toàn bộ danh sách đối phương khi mất kết nối nhưng giữ WebSocket nếu còn mở."""
        with self._ws_lock:
            was_present = len(self._peers) > 0
            self._peers = {}
            room_label = f"Cloud #{self._room_id}" if self._room_id else "Cloud"
            if reason:
                self._last_disconnect_reason = reason
        self.clear_queue()
        if notify and was_present and not self._stop_event.is_set():
            self._on_peer_disconnected(room_label)

    def _emit_status(self, message: str) -> None:
        if self._on_status is not None:
            self._on_status(message)

    @staticmethod
    def _parse_peer_list(msg: dict[str, object]) -> dict[str, str]:
        raw_list = msg.get("peer_list")
        if not isinstance(raw_list, list):
            return {}
        parsed: dict[str, str] = {}
        for item in raw_list:
            if isinstance(item, dict):
                pid = str(item.get("peer_id") or "").strip()
                if pid:
                    parsed[pid] = str(item.get("role") or "peer")
        return parsed

    def _handle_relay_control(self, payload: bytes) -> None:
        try:
            msg = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(msg, dict):
            return

        msg_type = str(msg.get("type", ""))
        room_label = f"Cloud #{self._room_id}"

        if msg_type == "relay_peer_joined":
            joined_id = str(msg.get("peer_id") or "peer")
            joined_role = str(msg.get("peer_role") or "peer")
            parsed_list = self._parse_peer_list(msg)
            with self._ws_lock:
                was_empty = len(self._peers) == 0
                if parsed_list:
                    self._peers = parsed_list
                else:
                    self._peers[joined_id] = joined_role
                roster_snapshot = dict(self._peers)
                self._last_disconnect_reason = ""
            if self._on_peer_roster_changed is not None:
                self._on_peer_roster_changed(roster_snapshot, "joined", joined_id)
            if was_empty:
                self._on_peer_connected(room_label, 0)
            return

        if msg_type == "relay_peer_left":
            left_id = str(msg.get("peer_id") or "")
            leave_reason = str(msg.get("reason") or "")
            parsed_list = self._parse_peer_list(msg)
            with self._ws_lock:
                was_present = len(self._peers) > 0
                if "peer_list" in msg:
                    self._peers = parsed_list
                elif left_id:
                    self._peers.pop(left_id, None)
                else:
                    self._peers = {}
                roster_snapshot = dict(self._peers)
                now_empty = len(self._peers) == 0
                if leave_reason == "peer_network_lost":
                    self._last_disconnect_reason = "Thiết bị đối phương bị mất kết nối mạng"
                elif now_empty:
                    self._last_disconnect_reason = "Tất cả thành viên đã rời phòng Cloud"
            if leave_reason == "peer_network_lost":
                self._emit_status(
                    "Một thiết bị trong phòng bị mất kết nối mạng — các thiết bị còn lại vẫn tiếp tục bình thường."
                    if not now_empty
                    else "Thiết bị đối phương bị mất kết nối mạng — phòng gọi vẫn mở để chờ kết nối lại."
                )
            self.last_left_reason = leave_reason
            if self._on_peer_roster_changed is not None:
                self._on_peer_roster_changed(roster_snapshot, "left", left_id)
            if now_empty and was_present:
                self.clear_queue()
                self._on_peer_disconnected(room_label)
            return

        if msg_type == "room_full":
            detail = str(msg.get("detail") or f"Phòng gọi {room_label} đã đầy.")
            self._last_disconnect_reason = detail
            self._emit_status(detail)
            return

        if msg_type in {"relay_status", "pong", "ping"}:
            return

        self._on_rx_control_json(payload)

    def _dispatch_raw_frame(self, raw: object) -> None:
        if not isinstance(raw, (bytes, bytearray)) or len(raw) < HEADER_STRUCT.size:
            return
        msg_type, payload_len = HEADER_STRUCT.unpack(raw[: HEADER_STRUCT.size])
        if payload_len > MAX_PACKET_SIZE or len(raw) < HEADER_STRUCT.size + payload_len:
            return
        payload = bytes(raw[HEADER_STRUCT.size : HEADER_STRUCT.size + payload_len])

        if msg_type == MSG_PEER_AUDIO_PCM and payload:
            pid, pcm = decode_peer_media_payload(payload)
            if len(pcm) >= 2:
                if self._on_rx_peer_audio is not None:
                    self._on_rx_peer_audio(pid or "cloud", pcm)
                else:
                    self._on_rx_audio_pcm(pcm)
        elif msg_type == MSG_PEER_VIDEO_JPEG and payload:
            pid, jpeg = decode_peer_media_payload(payload)
            if jpeg:
                if self._on_rx_peer_video is not None:
                    self._on_rx_peer_video(pid or "cloud", jpeg)
                else:
                    self._on_rx_video_jpeg(jpeg)
        elif msg_type == MSG_AUDIO_PCM and len(payload) >= 2:
            self._on_rx_audio_pcm(payload)
        elif msg_type == MSG_VIDEO_JPEG and payload:
            self._on_rx_video_jpeg(payload)
        elif msg_type == MSG_CONTROL_JSON and payload:
            self._handle_relay_control(payload)

    def _notify_connection_lost(self, reason: str) -> None:
        with self._ws_lock:
            if self._connection_lost_fired or self._stop_event.is_set():
                return
            self._connection_lost_fired = True
            ws = self._ws
            self._ws = None
            self._last_disconnect_reason = reason
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        self.close_peer(notify=True, reason=reason)
        self._emit_status(reason)
        if self._on_connection_lost is not None:
            self._on_connection_lost(reason)

    def _recv_loop(self, initial_packet: bytes | None = None) -> None:
        if initial_packet is not None and not self._stop_event.is_set():
            self._last_rx_monotonic = time.monotonic()
            self._dispatch_raw_frame(initial_packet)

        poll_timeout = min(0.3, self._heartbeat_interval_s / 2.0)
        while not self._stop_event.is_set():
            with self._ws_lock:
                ws = self._ws
            if ws is None:
                break
            try:
                raw = ws.recv(timeout=poll_timeout)
            except TimeoutError:
                now = time.monotonic()
                if now - self._last_rx_monotonic >= self._liveness_timeout_s:
                    self._notify_connection_lost(
                        "Mất kết nối mạng tới máy chủ Cloud (hết thời gian chờ phản hồi)."
                    )
                    break
                if now - self._last_ping_monotonic >= self._heartbeat_interval_s:
                    self._last_ping_monotonic = now
                    with self._send_lock:
                        try:
                            ws.send(_PING_PACKET)
                        except Exception as exc:
                            self._notify_connection_lost(
                                f"Mất kết nối mạng khi gửi nhịp tim Cloud Relay: {exc}"
                            )
                            break
                continue
            except Exception as exc:
                self._notify_connection_lost(f"Mất kết nối mạng tới máy chủ Cloud Relay: {exc}")
                break

            self._last_rx_monotonic = time.monotonic()
            self._dispatch_raw_frame(raw)

    def _tx_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                packet = self._tx_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            with self._ws_lock:
                ws = self._ws
                active = len(self._peers) > 0
            if ws is None or not active:
                continue
            with self._send_lock:
                try:
                    ws.send(packet)
                except Exception as exc:
                    self._notify_connection_lost(f"Mất kết nối mạng khi gửi dữ liệu Cloud: {exc}")
                    break

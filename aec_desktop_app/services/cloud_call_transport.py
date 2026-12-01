"""Tầng vận chuyển WebSocket Cloud Relay 2 chiều cho phòng gọi khác mạng (`services/cloud_call_transport.py`).

Kết nối `WS /api/v1/ws/call/{room_id}?role=desktop` trên `aec_dsp_backend` và tái sử dụng
100% định dạng khung nhị phân `[1B msg_type][4B uint32 BE len][payload]` của LAN Call.
Không phụ thuộc PyQt5 để kiểm thử độc lập ở môi trường CLI.
"""

from __future__ import annotations

import json
import queue
import re
import threading
from collections.abc import Callable
from typing import Any

from services.http_api_client import HttpApiClient
from services.lan_call_protocol import (
    HEADER_STRUCT,
    MAX_PACKET_SIZE,
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_VIDEO_JPEG,
    encode_packet,
)

_ROOM_ID_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")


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
) -> str:
    """Tạo URL WebSocket `/api/v1/ws/call/{room_id}?role=...` bảo toàn subpath reverse-proxy."""
    clean_room = normalize_cloud_room_id(room_id)
    base_ws = HttpApiClient(base_url=server_url).build_ws_url(f"/api/v1/ws/call/{clean_room}")
    return f"{base_ws}?role={role}"


class CloudRelayPeerTransport:
    """Quản lý kết nối WebSocket tới Cloud Call Relay (giao diện tương thích `LanTcpPeerTransport`)."""

    def __init__(
        self,
        *,
        on_peer_connected: Callable[[str, int], None],
        on_peer_disconnected: Callable[[str], None],
        on_rx_audio_pcm: Callable[[bytes], None],
        on_rx_video_jpeg: Callable[[bytes], None],
        on_rx_control_json: Callable[[bytes], None],
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        self._on_peer_connected = on_peer_connected
        self._on_peer_disconnected = on_peer_disconnected
        self._on_rx_audio_pcm = on_rx_audio_pcm
        self._on_rx_video_jpeg = on_rx_video_jpeg
        self._on_rx_control_json = on_rx_control_json
        self._on_status = on_status

        self._ws: Any = None
        self._ws_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._tx_queue: queue.Queue[bytes] = queue.Queue(maxsize=48)
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._peer_present: bool = False
        self._room_id: str = ""
        self._ws_url: str = ""
        self._last_disconnect_reason: str = ""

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
        return self._ws is not None and self._peer_present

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
        open_timeout_s: float = 6.0,
    ) -> str:
        from websockets.sync.client import connect as ws_connect

        self.stop()
        self._stop_event.clear()

        clean_room = normalize_cloud_room_id(room_id)
        ws_url = build_call_relay_ws_url(server_url, clean_room, role="desktop")
        headers = {"Token": api_key.strip()} if api_key.strip() else {}

        ws = ws_connect(
            ws_url,
            additional_headers=headers,
            open_timeout=open_timeout_s,
            max_size=1024 * 1024,
        )
        with self._ws_lock:
            self._ws = ws
            self._room_id = clean_room
            self._ws_url = ws_url
            self._peer_present = False
            self._last_disconnect_reason = ""
        self.clear_queue()

        for target, name in ((self._recv_loop, "CloudCall-RX"), (self._tx_loop, "CloudCall-TX")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)

        return ws_url

    def stop(self) -> None:
        self._stop_event.set()
        with self._ws_lock:
            ws = self._ws
            self._ws = None
            self._peer_present = False
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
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
        """Đánh dấu đầu kia đã rời phòng nhưng giữ nguyên WebSocket để đón cuộc gọi kế tiếp."""
        with self._ws_lock:
            was_present = self._peer_present
            self._peer_present = False
            room_label = f"Cloud #{self._room_id}" if self._room_id else "Cloud"
            if reason:
                self._last_disconnect_reason = reason
        self.clear_queue()
        if notify and was_present and not self._stop_event.is_set():
            self._on_peer_disconnected(room_label)

    def _emit_status(self, message: str) -> None:
        if self._on_status is not None:
            self._on_status(message)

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
            with self._ws_lock:
                already = self._peer_present
                self._peer_present = True
                self._last_disconnect_reason = ""
            if not already:
                self._on_peer_connected(room_label, 0)
            return
        if msg_type == "relay_peer_left":
            self.close_peer(notify=True, reason="Mobile đã rời phòng Cloud")
            return
        if msg_type == "room_full":
            detail = str(msg.get("detail") or f"Phòng gọi {room_label} đã đủ 2 thiết bị.")
            self._last_disconnect_reason = detail
            self._emit_status(detail)
            return
        if msg_type == "relay_status":
            return

        self._on_rx_control_json(payload)

    def _recv_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._ws_lock:
                ws = self._ws
            if ws is None:
                break
            try:
                raw = ws.recv(timeout=0.3)
            except TimeoutError:
                continue
            except Exception as exc:
                if not self._stop_event.is_set():
                    self.close_peer(notify=True, reason=f"Mất kết nối Cloud Relay: {exc}")
                    self._emit_status(f"Mất kết nối tới máy chủ Cloud Relay: {exc}")
                break

            if not isinstance(raw, (bytes, bytearray)) or len(raw) < HEADER_STRUCT.size:
                continue
            msg_type, payload_len = HEADER_STRUCT.unpack(raw[: HEADER_STRUCT.size])
            if payload_len > MAX_PACKET_SIZE or len(raw) < HEADER_STRUCT.size + payload_len:
                continue
            payload = bytes(raw[HEADER_STRUCT.size : HEADER_STRUCT.size + payload_len])

            if msg_type == MSG_AUDIO_PCM and len(payload) >= 2:
                self._on_rx_audio_pcm(payload)
            elif msg_type == MSG_VIDEO_JPEG and payload:
                self._on_rx_video_jpeg(payload)
            elif msg_type == MSG_CONTROL_JSON and payload:
                self._handle_relay_control(payload)

    def _tx_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                packet = self._tx_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            with self._ws_lock:
                ws = self._ws
                active = self._peer_present
            if ws is None or not active:
                continue
            with self._send_lock:
                try:
                    ws.send(packet)
                except Exception as exc:
                    if not self._stop_event.is_set():
                        self.close_peer(notify=True, reason=f"Lỗi gửi Cloud Relay: {exc}")
                    break

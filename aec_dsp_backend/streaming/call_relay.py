"""Trạm trung chuyển phòng gọi 2 chiều qua WebSocket (`streaming/call_relay.py`).

Cho phép Desktop và Mobile ở khác mạng (4G/5G ↔ Wi-Fi, sau NAT) ghép cặp theo mã phòng
(`room_id`) và chuyển tiếp trực tiếp các khung nhị phân chuẩn LAN Call:
    `[1B msg_type][4B uint32 BE length][payload]`
    (0x01 Audio PCM16, 0x02 Video JPEG, 0x03 Control JSON).
"""

from __future__ import annotations

import asyncio
import json
import re
import struct
import uuid
from collections.abc import Mapping
from dataclasses import dataclass

from fastapi import WebSocket

MSG_CONTROL_JSON = 0x03
PACKET_HEADER = struct.Struct(">BI")
MAX_RELAY_FRAME_BYTES = 512 * 1024
MAX_PEERS_PER_ROOM = 2
_ROOM_ID_RE = re.compile(r"^[A-Z0-9_-]{2,32}$")
_VALID_ROLES = {"desktop", "mobile", "peer"}


def normalize_room_id(raw_room_id: str) -> str:
    """Chuẩn hóa & kiểm chứng mã phòng gọi (`2..32` ký tự chữ/số/`_`/`-`)."""
    cleaned = raw_room_id.strip().upper()
    if not _ROOM_ID_RE.match(cleaned):
        raise ValueError(
            "Mã phòng không hợp lệ (cần 2–32 ký tự chữ không dấu, số, '-' hoặc '_')."
        )
    return cleaned


def normalize_role(raw_role: str) -> str:
    """Chuẩn hóa vai trò thiết bị trong phòng gọi (`desktop` / `mobile` / `peer`)."""
    cleaned = raw_role.strip().lower()
    return cleaned if cleaned in _VALID_ROLES else "peer"


def encode_relay_control_packet(payload: Mapping[str, object]) -> bytes:
    """Đóng gói bản tin điều khiển JSON vào đúng khung nhị phân `0x03` dùng chung với LAN Call."""
    raw = json.dumps(dict(payload), ensure_ascii=False).encode("utf-8")
    return PACKET_HEADER.pack(MSG_CONTROL_JSON, len(raw)) + raw


@dataclass(frozen=True)
class RelayPeer:
    """Một đầu cuối WebSocket đang tham gia phòng gọi Cloud Relay."""

    peer_id: str
    role: str
    websocket: WebSocket


class CallRelayHub:
    """Quản lý các phòng gọi 1-1 theo mã phòng (`room_id`), tách biệt theo từng `FastAPI` app."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._rooms: dict[str, list[RelayPeer]] = {}

    async def join(
        self,
        room_id: str,
        websocket: WebSocket,
        *,
        role: str = "peer",
        require_host: bool = False,
    ) -> tuple[RelayPeer | None, RelayPeer | None, str | None]:
        """Tham gia phòng gọi; trả về `(peer_moi, peer_con_lai, error_code)`.

        - Khi `require_host=True` (vai trò `mobile`), chỉ cho phép vào phòng đã được Desktop
          mở sẵn; nếu phòng chưa tồn tại hoặc chưa có máy chủ Desktop thì không tự tạo phòng
          và trả lỗi `"room_not_found"`.
        - Nếu phòng đã đủ `MAX_PEERS_PER_ROOM` (2 thiết bị), trả lỗi `"room_full"`.
        """
        clean_role = normalize_role(role)
        async with self._lock:
            existing = self._rooms.get(room_id)
            if require_host:
                if not existing or not any(p.role == "desktop" for p in existing):
                    return None, None, "room_not_found"
                peers = existing
            else:
                peers = self._rooms.setdefault(room_id, [])

            if len(peers) >= MAX_PEERS_PER_ROOM:
                return None, None, "room_full"
            other = peers[0] if peers else None
            new_peer = RelayPeer(
                peer_id=uuid.uuid4().hex[:12],
                role=clean_role,
                websocket=websocket,
            )
            peers.append(new_peer)
            return new_peer, other, None

    async def get_other_peer(self, room_id: str, peer_id: str) -> RelayPeer | None:
        """Lấy đầu cuối còn lại trong cùng phòng để chuyển tiếp khung nhị phân."""
        async with self._lock:
            peers = self._rooms.get(room_id)
            if not peers:
                return None
            for candidate in peers:
                if candidate.peer_id != peer_id:
                    return candidate
            return None

    async def leave(self, room_id: str, peer_id: str) -> RelayPeer | None:
        """Rời phòng gọi và dọn sạch phòng rỗng; trả về đầu cuối còn lại (nếu có) để báo ngắt."""
        async with self._lock:
            peers = self._rooms.get(room_id)
            if not peers:
                return None
            remaining = [p for p in peers if p.peer_id != peer_id]
            if remaining:
                self._rooms[room_id] = remaining
                return remaining[0]
            self._rooms.pop(room_id, None)
            return None

    async def room_count(self) -> int:
        async with self._lock:
            return len(self._rooms)

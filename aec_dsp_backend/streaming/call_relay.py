"""Trạm trung chuyển phòng họp Video/Thoại nhiều người qua WebSocket (`streaming/call_relay.py`).

Cho phép nhiều máy tính Desktop (Windows/Mac) và điện thoại Mobile (iOS/Android) ở khác mạng
(4G/5G ↔ Wi-Fi, sau NAT) vào chung một mã phòng (`room_id`, tối đa `MAX_PEERS_PER_ROOM` thiết bị).

Giao thức khung nhị phân:
- Client -> Server (giữ nguyên định dạng LAN Call):
    `[1B msg_type][4B uint32 BE len][payload]`
    (`0x01` Audio PCM16, `0x02` Video JPEG, `0x03` Control JSON)
- Server -> Client đa người (`?multi=1`):
    - `0x11` Audio kèm `peer_id`: `[1B id_len][peer_id UTF-8][PCM16 LE]`
    - `0x12` Video kèm `peer_id`: `[1B id_len][peer_id UTF-8][JPEG]`
    - `0x03` Control JSON có gắn thêm `peer_id`, `peer_role`, `peer_list`
- Server -> Client 1–1 cũ (không có `?multi=1`): giữ nguyên gói gốc `0x01`/`0x02`/`0x03`.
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

MSG_AUDIO_PCM = 0x01
MSG_VIDEO_JPEG = 0x02
MSG_CONTROL_JSON = 0x03
MSG_PEER_AUDIO_PCM = 0x11
MSG_PEER_VIDEO_JPEG = 0x12
PACKET_HEADER = struct.Struct(">BI")
MAX_RELAY_FRAME_BYTES = 512 * 1024
MAX_PEERS_PER_ROOM = 8
DEFAULT_PEER_IDLE_TIMEOUT_S = 12.0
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


def normalize_action(raw_action: str) -> str:
    """Chuẩn hóa hành động kết nối phòng Cloud (`create` / `join` / `auto`)."""
    cleaned = raw_action.strip().lower()
    return cleaned if cleaned in {"create", "join", "auto"} else "auto"


def encode_relay_control_packet(payload: Mapping[str, object]) -> bytes:
    """Đóng gói bản tin điều khiển JSON vào đúng khung nhị phân `0x03` dùng chung với LAN Call."""
    raw = json.dumps(dict(payload), ensure_ascii=False).encode("utf-8")
    return PACKET_HEADER.pack(MSG_CONTROL_JSON, len(raw)) + raw


def encode_peer_media_packet(msg_type: int, peer_id: str, payload: bytes) -> bytes:
    """Đóng gói Audio (`0x11`) hoặc Video (`0x12`) có gắn `peer_id` người gửi."""
    pid_bytes = peer_id.encode("utf-8")[:255]
    body = bytes([len(pid_bytes)]) + pid_bytes + payload
    return PACKET_HEADER.pack(msg_type & 0xFF, len(body)) + body


def decode_peer_media_payload(body: bytes) -> tuple[str, bytes]:
    """Giải mã thân gói `0x11`/`0x12` thành `(peer_id, raw_media_bytes)`."""
    if not body:
        return "", b""
    id_len = body[0]
    if len(body) < 1 + id_len:
        return "", b""
    peer_id = body[1 : 1 + id_len].decode("utf-8", errors="ignore")
    return peer_id, body[1 + id_len :]


@dataclass(frozen=True)
class RelayPeer:
    """Một đầu cuối WebSocket đang tham gia phòng họp Cloud Relay."""

    peer_id: str
    role: str
    websocket: WebSocket
    multi_peer: bool = False

    def to_public_dict(self) -> dict[str, str]:
        return {"peer_id": self.peer_id, "role": self.role}


class CallRelayHub:
    """Quản lý các phòng họp nhiều người theo mã phòng (`room_id`), tách biệt theo từng `FastAPI` app."""

    def __init__(
        self,
        *,
        max_peers_per_room: int = MAX_PEERS_PER_ROOM,
        peer_idle_timeout_s: float = DEFAULT_PEER_IDLE_TIMEOUT_S,
    ) -> None:
        self._lock = asyncio.Lock()
        self._max_peers = max(2, int(max_peers_per_room))
        self._peer_idle_timeout_s = max(0.1, float(peer_idle_timeout_s))
        self._rooms: dict[str, list[RelayPeer]] = {}

    @property
    def max_peers_per_room(self) -> int:
        return self._max_peers

    @property
    def peer_idle_timeout_s(self) -> float:
        return self._peer_idle_timeout_s

    async def join(
        self,
        room_id: str,
        websocket: WebSocket,
        *,
        role: str = "peer",
        action: str = "auto",
        require_host: bool = False,
        multi_peer: bool = False,
    ) -> tuple[RelayPeer | None, list[RelayPeer], str | None]:
        """Tham gia hoặc tạo phòng họp; trả về `(peer_moi, danh_sach_peer_khac, error_code)`.

        - `action="create"`: cho phép mọi thiết bị (Desktop hoặc Mobile) tạo phòng mới;
          nếu phòng đã tồn tại sẽ trả `"room_already_exists"` (hoặc `"room_full"` nếu đủ chỗ).
        - `action="join"`: vào phòng đã có người tạo trước (bất kể Desktop hay Mobile tạo);
          nếu phòng chưa tồn tại trả `"room_not_found"`, nếu đầy trả `"room_full"`.
        - `action="auto"` (tương thích ngược client cũ): khi `require_host=True` yêu cầu
          có sẵn thiết bị `desktop`, ngược lại tự tạo hoặc vào phòng.
        """
        clean_role = normalize_role(role)
        clean_action = normalize_action(action)
        async with self._lock:
            existing = self._rooms.get(room_id)
            if clean_action == "create":
                if existing:
                    if len(existing) >= self._max_peers:
                        return None, [], "room_full"
                    return None, [], "room_already_exists"
                peers = self._rooms.setdefault(room_id, [])
            elif clean_action == "join":
                if not existing:
                    return None, [], "room_not_found"
                peers = existing
            elif require_host:
                if not existing or not any(p.role == "desktop" for p in existing):
                    return None, [], "room_not_found"
                peers = existing
            else:
                peers = self._rooms.setdefault(room_id, [])

            if len(peers) >= self._max_peers:
                return None, [], "room_full"

            others = list(peers)
            new_peer = RelayPeer(
                peer_id=uuid.uuid4().hex[:12],
                role=clean_role,
                websocket=websocket,
                multi_peer=bool(multi_peer),
            )
            peers.append(new_peer)
            return new_peer, others, None

    async def get_other_peers(self, room_id: str, peer_id: str) -> list[RelayPeer]:
        """Lấy toàn bộ các đầu cuối còn lại trong cùng phòng để phát quảng bá khung nhị phân."""
        async with self._lock:
            peers = self._rooms.get(room_id)
            if not peers:
                return []
            return [p for p in peers if p.peer_id != peer_id]

    async def get_other_peer(self, room_id: str, peer_id: str) -> RelayPeer | None:
        """Tiện ích tương thích 1–1: lấy đầu cuối khác đầu tiên trong phòng."""
        others = await self.get_other_peers(room_id, peer_id)
        return others[0] if others else None

    async def leave(self, room_id: str, peer_id: str) -> list[RelayPeer]:
        """Rời phòng họp và dọn sạch phòng rỗng; trả về danh sách thiết bị còn lại."""
        async with self._lock:
            peers = self._rooms.get(room_id)
            if not peers:
                return []
            remaining = [p for p in peers if p.peer_id != peer_id]
            if remaining:
                self._rooms[room_id] = remaining
                return list(remaining)
            self._rooms.pop(room_id, None)
            return []

    async def room_count(self) -> int:
        async with self._lock:
            return len(self._rooms)

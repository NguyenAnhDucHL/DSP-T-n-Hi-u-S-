"""Tầng Service — Desktop VÀO phòng gọi LAN của máy khác (TCP client) + tìm phòng LAN (UDP).

Dùng đúng giao thức mà điện thoại dùng để vào phòng của Desktop: khung `[1B type][4B len BE][payload]`
qua TCP và gói thăm dò `DGT501_AEC_DISCOVER` qua UDP — không thay đổi định dạng khung nào, nên
không cần sửa phía Mobile. Không import PyQt5.
"""

from __future__ import annotations

import ipaddress
import json
import socket
import threading
import time

from models.lan_call_models import LanRoomInfo

from services.lan_call_protocol import DISCOVERY_PROBE, get_local_lan_ips
from services.lan_call_transport import LanTcpPeerTransport

DESKTOP_DISCOVERY_APP = "DGT501_AEC_DESKTOP"


class LanTcpJoinTransport(LanTcpPeerTransport):
    """Kết nối TCP tới máy chủ phòng LAN; dùng lại toàn bộ luồng nhận/gửi của bản máy chủ."""

    def start_client(self, *, host: str, port: int, timeout_s: float = 4.0) -> None:
        """Mở kết nối tới `host:port`; ném `OSError` nếu máy kia chưa mở phòng hoặc khác mạng."""
        self.stop()
        self._stop_event.clear()
        sock = socket.create_connection((host, int(port)), timeout=timeout_s)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            sock.setblocking(False)
        except OSError:
            pass
        with self._client_lock:
            self._client_sock = sock
            self._client_ip = host
            self._last_disconnect_reason = ""
        self._bound_port = int(port)
        self.clear_queue()
        for target, name in (
            (lambda: self._recv_loop(sock), "LAN-Join-RX"),
            (self._tx_loop, "LAN-Join-TX"),
        ):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)
        self._on_peer_connected(host, int(port))


def _broadcast_targets(local_ips: list[str]) -> list[str]:
    targets = ["255.255.255.255", "127.0.0.1"]
    for ip in local_ips:
        try:
            net = ipaddress.ip_network(f"{ip}/24", strict=False)
        except ValueError:
            continue
        targets.append(str(net.broadcast_address))
    return list(dict.fromkeys(targets))


def parse_room_reply(payload: bytes, sender_ip: str) -> LanRoomInfo | None:
    """Đọc phản hồi của máy đang mở phòng LAN (`run_udp_discovery_loop`)."""
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or data.get("app") != DESKTOP_DISCOVERY_APP:
        return None
    try:
        port = int(data.get("port") or 0)
    except (TypeError, ValueError):
        return None
    if port <= 0:
        return None
    host = str(data.get("host") or sender_ip)
    return LanRoomInfo(host=host, port=port, name=str(data.get("name") or host))


def discover_lan_rooms(
    *,
    discovery_port: int = 8766,
    timeout_s: float = 1.2,
    local_ips: list[str] | None = None,
) -> list[LanRoomInfo]:
    """Gửi gói thăm dò rồi gom các phòng LAN đang mở trong mạng (bỏ trùng theo host:port)."""
    found: dict[tuple[str, int], LanRoomInfo] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("0.0.0.0", 0))
        sock.settimeout(0.2)
        for target in _broadcast_targets(local_ips if local_ips is not None else get_local_lan_ips()):
            try:
                sock.sendto(DISCOVERY_PROBE, (target, int(discovery_port)))
            except OSError:
                continue
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
            except TimeoutError:
                continue
            except OSError:
                break
            room = parse_room_reply(data, str(addr[0]))
            if room is not None:
                found.setdefault((room.host, room.port), room)
    return sorted(found.values(), key=lambda r: (r.name.lower(), r.host))

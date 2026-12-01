"""Giao thức nhị phân TCP framing & tự dò tìm UDP LAN (`services/lan_call_protocol.py`).

Định dạng khung nhị phân dùng chung giữa Desktop (Python) và Mobile (Flutter):
    [1 byte: msg_type][4 bytes uint32 big-endian: payload_length][payload]
"""

from __future__ import annotations

import json
import socket
import struct
import threading

MSG_AUDIO_PCM = 0x01
MSG_VIDEO_JPEG = 0x02
MSG_CONTROL_JSON = 0x03
HEADER_STRUCT = struct.Struct(">BI")
MAX_PACKET_SIZE = 2 * 1024 * 1024
DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"


def encode_packet(msg_type: int, payload: bytes) -> bytes:
    """Đóng gói bản tin nhị phân `[msg_type:u8][length:u32be][payload]`."""
    return HEADER_STRUCT.pack(msg_type & 0xFF, len(payload)) + payload


def recv_exact(
    sock: socket.socket,
    n_bytes: int,
    *,
    stop_event: threading.Event | None = None,
) -> bytes | None:
    """Đọc đúng `n_bytes` từ TCP socket; trả về `None` nếu kết nối đã đóng hoặc dừng."""
    chunks: list[bytes] = []
    remaining = n_bytes
    while remaining > 0:
        if stop_event is not None and stop_event.is_set():
            return None
        try:
            chunk = sock.recv(remaining)
        except socket.timeout:
            continue
        except OSError:
            return None
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_packet(
    sock: socket.socket,
    *,
    stop_event: threading.Event | None = None,
) -> tuple[int, bytes] | None:
    """Đọc trọn vẹn 1 bản tin nhị phân từ TCP socket."""
    header = recv_exact(sock, HEADER_STRUCT.size, stop_event=stop_event)
    if header is None:
        return None
    msg_type, payload_len = HEADER_STRUCT.unpack(header)
    if payload_len > MAX_PACKET_SIZE:
        return None
    if payload_len == 0:
        return msg_type, b""
    payload = recv_exact(sock, payload_len, stop_event=stop_event)
    if payload is None:
        return None
    return msg_type, payload


def get_local_lan_ips() -> list[str]:
    """Liệt kê địa chỉ IPv4 LAN của máy tính để hiển thị cho điện thoại kết nối."""
    ips: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            primary_ip = probe.getsockname()[0]
            if primary_ip and not primary_ip.startswith("127."):
                ips.append(primary_ip)
    except OSError:
        pass

    try:
        hostname_ips = socket.gethostbyname_ex(socket.gethostname())[2]
        for ip in hostname_ips:
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    return ips if ips else ["127.0.0.1"]


def run_udp_discovery_loop(
    udp_sock: socket.socket,
    stop_event: threading.Event,
    bound_tcp_port: int,
) -> None:
    """Luồng lắng nghe gói thăm dò `DGT501_AEC_DISCOVER` trên cổng UDP LAN."""
    hostname = socket.gethostname()
    while not stop_event.is_set():
        try:
            data, addr = udp_sock.recvfrom(512)
        except socket.timeout:
            continue
        except OSError:
            break
        if DISCOVERY_PROBE in data:
            ips = get_local_lan_ips()
            reply = json.dumps(
                {
                    "app": "DGT501_AEC_DESKTOP",
                    "host": ips[0],
                    "port": bound_tcp_port,
                    "name": hostname,
                }
            ).encode("utf-8")
            try:
                udp_sock.sendto(reply, addr)
            except OSError:
                pass

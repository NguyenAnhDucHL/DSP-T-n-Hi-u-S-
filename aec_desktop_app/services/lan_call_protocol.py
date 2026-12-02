"""Giao thức nhị phân TCP framing & tự dò tìm UDP LAN (`services/lan_call_protocol.py`).

Định dạng khung nhị phân dùng chung giữa Desktop (Python) và Mobile (Flutter):
    [1 byte: msg_type][4 bytes uint32 big-endian: payload_length][payload]
"""

from __future__ import annotations

import json
import select
import socket
import struct
import threading
import time

MSG_AUDIO_PCM = 0x01
MSG_VIDEO_JPEG = 0x02
MSG_CONTROL_JSON = 0x03
MSG_PEER_AUDIO_PCM = 0x11
MSG_PEER_VIDEO_JPEG = 0x12
HEADER_STRUCT = struct.Struct(">BI")
MAX_PACKET_SIZE = 2 * 1024 * 1024
DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"


def encode_packet(msg_type: int, payload: bytes) -> bytes:
    """Đóng gói bản tin nhị phân `[msg_type:u8][length:u32be][payload]`."""
    return HEADER_STRUCT.pack(msg_type & 0xFF, len(payload)) + payload


def decode_peer_media_payload(body: bytes) -> tuple[str, bytes]:
    """Giải mã thân gói đa người `0x11`/`0x12`: `[1B id_len][peer_id UTF-8][media_bytes]`."""
    if not body:
        return "", b""
    id_len = body[0]
    if len(body) < 1 + id_len:
        return "", b""
    peer_id = body[1 : 1 + id_len].decode("utf-8", errors="ignore")
    return peer_id, body[1 + id_len :]


def send_all_packet(
    sock: socket.socket,
    data: bytes,
    *,
    stop_event: threading.Event | None = None,
    timeout_s: float = 8.0,
) -> tuple[bool, str]:
    """Gửi trọn vẹn 1 gói nhị phân qua TCP non-blocking/blocking bằng `select` (không ngắt oan khi Wi-Fi giật 0.5s)."""
    view = memoryview(data)
    total = len(data)
    sent = 0
    last_progress = time.monotonic()

    while sent < total:
        if stop_event is not None and stop_event.is_set():
            return False, "stopped"
        try:
            _, writable, _ = select.select([], [sock], [], 0.25)
        except (OSError, ValueError) as exc:
            return False, f"Lỗi select gửi TCP: {exc}"
        if not writable:
            if time.monotonic() - last_progress >= timeout_s:
                return False, f"Gửi TCP quá hạn ({timeout_s:.0f}s)"
            continue
        try:
            n = sock.send(view[sent:])
        except (BlockingIOError, InterruptedError, socket.timeout):
            if time.monotonic() - last_progress >= timeout_s:
                return False, f"Gửi TCP quá hạn ({timeout_s:.0f}s)"
            continue
        except OSError as exc:
            return False, f"Lỗi gửi TCP: {exc}"
        if n <= 0:
            return False, "Kết nối gửi đã đóng"
        sent += n
        last_progress = time.monotonic()

    return True, ""


def _recv_exact_with_reason(
    sock: socket.socket,
    n_bytes: int,
    *,
    stop_event: threading.Event | None = None,
) -> tuple[bytes | None, str]:
    """Đọc đúng `n_bytes` từ TCP socket bằng `select`; trả kèm lý do nếu dừng/lỗi."""
    chunks: list[bytes] = []
    remaining = n_bytes
    while remaining > 0:
        if stop_event is not None and stop_event.is_set():
            return None, "stopped"
        try:
            readable, _, _ = select.select([sock], [], [], 0.25)
        except (OSError, ValueError) as exc:
            return None, f"Lỗi select đọc TCP: {exc}"
        if not readable:
            continue
        try:
            chunk = sock.recv(remaining)
        except (BlockingIOError, InterruptedError, socket.timeout):
            continue
        except OSError as exc:
            return None, f"Lỗi đọc TCP: {exc}"
        if not chunk:
            return None, "Mobile đã đóng kết nối TCP"
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks), ""


def recv_exact(
    sock: socket.socket,
    n_bytes: int,
    *,
    stop_event: threading.Event | None = None,
) -> bytes | None:
    """Đọc đúng `n_bytes` từ TCP socket; trả về `None` nếu kết nối đã đóng hoặc dừng."""
    data, _ = _recv_exact_with_reason(sock, n_bytes, stop_event=stop_event)
    return data


def read_packet_with_reason(
    sock: socket.socket,
    *,
    stop_event: threading.Event | None = None,
) -> tuple[tuple[int, bytes] | None, str]:
    """Đọc trọn vẹn 1 bản tin nhị phân từ TCP socket kèm lý do nếu kết nối đóng."""
    header, reason = _recv_exact_with_reason(
        sock, HEADER_STRUCT.size, stop_event=stop_event
    )
    if header is None:
        return None, reason
    msg_type, payload_len = HEADER_STRUCT.unpack(header)
    if payload_len > MAX_PACKET_SIZE:
        return None, f"Gói tin sai kích thước ({payload_len} B)"
    if payload_len == 0:
        return (msg_type, b""), ""
    payload, reason = _recv_exact_with_reason(
        sock, payload_len, stop_event=stop_event
    )
    if payload is None:
        return None, reason
    return (msg_type, payload), ""


def read_packet(
    sock: socket.socket,
    *,
    stop_event: threading.Event | None = None,
) -> tuple[int, bytes] | None:
    """Đọc trọn vẹn 1 bản tin nhị phân từ TCP socket."""
    pkt, _ = read_packet_with_reason(sock, stop_event=stop_event)
    return pkt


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

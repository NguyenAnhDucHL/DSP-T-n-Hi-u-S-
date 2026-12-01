"""Bộ phản hồi tự động dò tìm máy chủ trên mạng Wi-Fi LAN qua UDP (`discovery/responder.py`)."""

from __future__ import annotations

import json
import socket
import threading
from typing import Any, Callable

from aec_dsp_backend.common.constants import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_HTTP_PORT,
    DISCOVERY_PROBE,
    SERVICE_NAME,
)


def get_local_lan_ips() -> list[str]:
    """Lấy danh sách địa chỉ IPv4 nội bộ trên LAN của máy chủ hiện tại."""
    ips: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            primary = sock.getsockname()[0]
            if primary and not primary.startswith("127."):
                ips.append(primary)
    except OSError:
        pass

    try:
        _, _, host_ips = socket.gethostbyname_ex(socket.gethostname())
        for ip in host_ips:
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    if not ips:
        ips.append("127.0.0.1")
    return ips


class DspBackendDiscoveryResponder:
    """Luồng nền UDP lắng nghe gói thăm dò `DGT501_DSP_API_DISCOVER` từ thiết bị Mobile trên LAN."""

    def __init__(
        self,
        *,
        http_port: int = DEFAULT_HTTP_PORT,
        discovery_port: int = DEFAULT_DISCOVERY_PORT,
        info_provider: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        self.http_port = int(http_port)
        self.discovery_port = int(discovery_port)
        self._info_provider = info_provider
        self._hostname = socket.gethostname()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> bool:
        """Mở socket UDP và chạy luồng phản hồi nền; trả về `True` nếu bind thành công."""
        if self._thread is not None and self._thread.is_alive():
            return True

        self._stop_event.clear()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            pass

        try:
            sock.bind(("0.0.0.0", self.discovery_port))
            sock.settimeout(0.25)
        except OSError:
            sock.close()
            return False

        self._sock = sock
        self._thread = threading.Thread(
            target=self._serve_loop,
            name="dsp-udp-discovery",
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """Đóng socket UDP và dừng luồng nền an toàn."""
        self._stop_event.set()
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)

    def _serve_loop(self) -> None:
        while not self._stop_event.is_set():
            sock = self._sock
            if sock is None:
                break
            try:
                data, addr = sock.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                break

            if data.strip() != DISCOVERY_PROBE:
                continue

            payload: dict[str, Any] = {
                "service": SERVICE_NAME,
                "hostname": self._hostname,
                "port": self.http_port,
                "lan_ips": get_local_lan_ips(),
            }
            if self._info_provider is not None:
                try:
                    payload.update(self._info_provider())
                except Exception:
                    pass

            try:
                raw = json.dumps(payload).encode("utf-8")
                sock.sendto(raw, addr)
            except OSError:
                continue

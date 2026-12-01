"""Kiểm thử tự dò máy chủ `aec_dsp_backend` qua UDP LAN (8781) — Service thật + Controller offscreen."""

from __future__ import annotations

import json
import os
import socket
import sys

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.aec_models import DiscoveredDspServer  # noqa: E402
from services.dsp_api_client import (  # noqa: E402
    DSP_DISCOVERY_PROBE,
    DSP_SERVICE_NAME,
    DspLanDiscoveryService,
)


def _free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_probe_and_service_name_match_backend_contract() -> None:
    """Hằng số giao thức phải khớp `aec_dsp_backend/common/constants.py`."""
    from aec_dsp_backend.common.constants import (
        DEFAULT_DISCOVERY_PORT,
        DISCOVERY_PROBE,
        SERVICE_NAME,
    )

    assert DSP_DISCOVERY_PROBE == DISCOVERY_PROBE
    assert DSP_SERVICE_NAME == SERVICE_NAME
    assert DspLanDiscoveryService().discovery_port == DEFAULT_DISCOVERY_PORT


def test_broadcast_targets_and_reply_parsing() -> None:
    svc = DspLanDiscoveryService(local_ips_provider=lambda: ["192.168.1.23", "127.0.0.1"])
    assert svc.broadcast_targets() == ["255.255.255.255", "127.0.0.1", "192.168.1.255"]

    ok = json.dumps(
        {
            "service": DSP_SERVICE_NAME,
            "hostname": "lab-pc",
            "port": 8780,
            "neural_ready": True,
            "neural_backend": "Neural TFLite · LiteRT",
            "neural_model_bytes": 312560,
        }
    ).encode("utf-8")
    server = svc.parse_reply(ok, "192.168.1.40")
    assert server == DiscoveredDspServer(
        host="192.168.1.40",
        port=8780,
        hostname="lab-pc",
        neural_ready=True,
        neural_backend="Neural TFLite · LiteRT",
        neural_model_bytes=312560,
    )
    assert server.base_url == "http://192.168.1.40:8780"

    assert svc.parse_reply(b"not json", "10.0.0.1") is None
    assert svc.parse_reply(json.dumps({"service": "other"}).encode(), "10.0.0.1") is None
    assert svc.parse_reply(json.dumps({"service": DSP_SERVICE_NAME, "port": "x"}).encode(), "1.2.3.4") is None


def test_discover_finds_real_backend_responder_over_udp() -> None:
    """Gửi gói thăm dò thật tới `DspBackendDiscoveryResponder` của Backend qua loopback."""
    from aec_dsp_backend.discovery import DspBackendDiscoveryResponder

    port = _free_udp_port()
    responder = DspBackendDiscoveryResponder(
        http_port=8790,
        discovery_port=port,
        info_provider=lambda: {"neural_ready": True, "neural_backend": "Neural TFLite · LiteRT"},
    )
    assert responder.start() is True
    try:
        svc = DspLanDiscoveryService(
            discovery_port=port,
            timeout_s=0.8,
            local_ips_provider=lambda: [],
        )
        servers = svc.discover()
    finally:
        responder.stop()

    assert len(servers) == 1
    found = servers[0]
    assert found.host == "127.0.0.1"
    assert found.port == 8790
    assert found.hostname == socket.gethostname()
    assert found.neural_ready is True


class _FakeDiscovery(DspLanDiscoveryService):
    def __init__(self, servers: list[DiscoveredDspServer]) -> None:
        super().__init__(timeout_s=0.0)
        self._servers = servers

    def discover(self) -> list[DiscoveredDspServer]:
        return list(self._servers)


def test_scan_button_lists_servers_and_auto_connects_first() -> None:
    """Bấm "Tìm LAN" -> danh sách máy chủ -> tự điền URL máy đầu tiên và kết nối qua Backend thật."""
    from app import create_application
    from fastapi.testclient import TestClient
    from PyQt5.QtWidgets import QApplication
    from services.dsp_api_client import DspApiClient
    from services.http_api_client import HttpApiClient

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    _qapp = QApplication.instance() or QApplication(sys.argv)
    servers = [
        DiscoveredDspServer(host="10.0.0.7", port=8780, hostname="lab-a", neural_ready=True),
        DiscoveredDspServer(host="10.0.0.9", port=8780, hostname="lab-b"),
    ]

    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    with TestClient(backend_app) as test_http:
        remote_svc = DspApiClient(
            api_client=HttpApiClient(base_url="http://127.0.0.1:8780", http_client=test_http)
        )
        view, controller = create_application(
            prefer_remote=True,
            async_remote=True,
            remote_service=remote_svc,
            discovery_service=_FakeDiscovery(servers),
        )
        controller.wait_for_pending_tasks()
        discovery = controller.discovery_controller
        assert discovery is not None

        view.server_panel.scan_requested.emit()
        discovery.wait_for_pending_scan()  # type: ignore[attr-defined]
        controller.wait_for_pending_tasks()

        assert view.server_panel.discovered_combo.count() == 2
        assert "lab-a" in view.server_panel.discovered_combo.itemText(0)
        assert view.get_server_url() == "http://10.0.0.7:8780"
        assert remote_svc.base_url == "http://10.0.0.7:8780"
        assert controller.remote_online is True

        # Người dùng chọn máy thứ 2 trong danh sách
        view.server_panel.discovered_server_chosen.emit(1)
        controller.wait_for_pending_tasks()
        assert view.get_server_url() == "http://10.0.0.9:8780"
        view.close()


def test_scan_with_no_servers_keeps_current_url() -> None:
    from app import create_application
    from PyQt5.QtWidgets import QApplication

    _qapp = QApplication.instance() or QApplication(sys.argv)
    view, controller = create_application(
        prefer_remote=False,
        discovery_service=_FakeDiscovery([]),
    )
    before = view.get_server_url()
    view.server_panel.scan_requested.emit()
    controller.discovery_controller.wait_for_pending_scan()  # type: ignore[union-attr]
    assert view.server_panel.discovered_combo.count() == 0
    assert "Không tìm thấy" in view.server_panel.discovered_combo.placeholderText()
    assert view.get_server_url() == before
    view.close()

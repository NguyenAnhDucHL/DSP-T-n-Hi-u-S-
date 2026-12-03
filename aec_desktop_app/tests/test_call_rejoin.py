"""Kiểm thử tự vào lại phòng Cloud sau khi chính máy này mất mạng (chính sách + backend thật)."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from services.call_rejoin import (  # noqa: E402
    ACTION_CREATE,
    ACTION_JOIN,
    CloudRejoinPolicy,
)

FAST = (0.05, 0.1, 0.15, 0.2)
# QApplication phải sống lâu hơn mọi widget; để trong biến cục bộ của hàm sẽ bị hủy khi hàm trả về
_QAPP_HOLDER: list[object] = []


def test_policy_joins_first_recreates_empty_room_and_stops_after_limit() -> None:
    policy = CloudRejoinPolicy(FAST)
    first = policy.first()
    assert (first.action, first.attempt, first.max_attempts) == (ACTION_JOIN, 1, 4)
    assert policy.after_failure("room_not_found").action == ACTION_CREATE
    assert policy.after_failure("room_full").action == ACTION_JOIN  # chỗ cũ chưa được dọn
    last = policy.after_failure("network")
    assert last.attempt == 4 and not last.should_stop
    assert policy.after_failure("network").should_stop
    assert CloudRejoinPolicy().total_wait_s > 12.0  # dài hơn thời gian máy chủ dọn kết nối treo


@pytest.fixture()
def backend() -> Iterator[tuple[str, object]]:
    import uvicorn

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app
    from aec_dsp_backend.streaming.call_relay import CallRelayHub

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    app.state.call_relay_hub = CallRelayHub(max_peers_per_room=8, peer_idle_timeout_s=0.6)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started
    yield f"http://127.0.0.1:{port}", server
    server.should_exit = True
    thread.join(timeout=3.0)


def _desktop(base_url: str, room: str):  # noqa: ANN202
    from controllers.lan_call_controller import LanCallController
    from PyQt5.QtWidgets import QApplication
    from services.lan_call_service import LanCallService
    from views.lan_call_view import LanCallView

    _QAPP_HOLDER.append(QApplication.instance() or QApplication([]))  # giữ sống suốt module
    view = LanCallView()
    service = LanCallService(enable_hardware_io=False)
    service._cloud_transport._heartbeat_interval_s = 0.1
    service._cloud_transport._liveness_timeout_s = 0.8
    ctrl = LanCallController(view=view, lan_service=service, enable_hardware_io=False)
    ctrl.rejoin._policy_factory = lambda: CloudRejoinPolicy(FAST)
    ctrl._resolve_cloud_url = lambda: base_url  # type: ignore[method-assign]
    events: list[tuple[str, str]] = []
    ctrl.call_event.connect(lambda level, title, _msg: events.append((level, title)))
    statuses: list[str] = []
    ctrl.rejoin.progress.connect(statuses.append)
    view.transport_mode_combo.setCurrentIndex(1)
    view.room_id_edit.setText(room)
    return view, service, ctrl, events, statuses


def _lose_network(service: object) -> None:
    """Giả lập Wi-Fi rớt: transport báo mất kết nối như khi heartbeat/recv thất bại."""
    service._cloud_transport._notify_connection_lost(  # type: ignore[attr-defined]
        "Mất kết nối mạng tới máy chủ Cloud Relay (giả lập rớt Wi-Fi)."
    )


def _drop_socket(service: object) -> None:
    """Rớt mạng thật: đóng thẳng socket TCP (không gửi gói đóng WebSocket) như khi Wi-Fi mất."""
    ws = service._cloud_transport._ws  # type: ignore[attr-defined]
    raw = ws.socket
    try:
        raw.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    raw.close()


def _pump_until(predicate: object, timeout_s: float) -> bool:
    from PyQt5.QtCore import QCoreApplication

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if predicate():  # type: ignore[operator]
            return True
        time.sleep(0.03)
    return bool(predicate())  # type: ignore[operator]


def test_desktop_rejoins_room_that_phone_kept_open(backend: tuple[str, object]) -> None:
    from PyQt5.QtCore import QCoreApplication
    from services.cloud_call_transport import build_call_relay_ws_url
    from services.lan_call_protocol import MSG_CONTROL_JSON, encode_packet
    from websockets.sync.client import connect as ws_connect

    base_url, _server = backend
    view, service, ctrl, events, _statuses = _desktop(base_url, "REJOIN1")
    ping = encode_packet(MSG_CONTROL_JSON, b'{"type":"ping"}')
    try:
        ctrl.handle_toggle_server()
        assert service.is_running
        join_url = build_call_relay_ws_url(
            base_url, "REJOIN1", role="mobile", multi_peer=True, action="join"
        )
        with ws_connect(join_url, open_timeout=4.0) as phone:
            _ = phone.recv(timeout=2.0)
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline and service.get_metrics().peer_count < 1:
                phone.send(ping)
                QCoreApplication.processEvents()
                time.sleep(0.05)
            assert service.get_metrics().peer_count == 1

            _lose_network(service)
            QCoreApplication.processEvents()
            assert ctrl.rejoin.active
            assert view.last_warning is not None and "Mất kết nối mạng" in view.last_warning[0]

            deadline = time.monotonic() + 6.0
            while time.monotonic() < deadline and (ctrl.rejoin.active or not service.is_running):
                phone.send(ping)
                QCoreApplication.processEvents()
                time.sleep(0.03)
            assert service.is_running and not ctrl.rejoin.active
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline and service.get_metrics().peer_count < 1:
                phone.send(ping)
                QCoreApplication.processEvents()
                time.sleep(0.05)
            assert service.get_metrics().peer_count == 1  # điện thoại vẫn trong phòng, gặp lại nhau
        titles = [t for _lvl, t in events]
        assert titles[0].startswith("Mất kết nối mạng")
        assert titles[-1] == "Đã vào lại phòng"
        assert "Đã vào lại phòng #REJOIN1" in view.lbl_conn_status.text()
    finally:
        ctrl.shutdown()
        view.close()


def test_desktop_reopens_room_when_it_became_empty(backend: tuple[str, object]) -> None:
    from PyQt5.QtCore import QCoreApplication

    base_url, _server = backend
    view, service, ctrl, events, statuses = _desktop(base_url, "REJOIN2")
    try:
        ctrl.handle_toggle_server()
        assert service.is_running
        # Rớt mạng thật: socket đứt -> máy chủ loại ngay, phòng trống -> phải mở lại cùng mã
        _drop_socket(service)
        assert _pump_until(lambda: ctrl.rejoin.active, 3.0)
        assert _pump_until(lambda: not ctrl.rejoin.active and service.is_running, 8.0)
        QCoreApplication.processEvents()
        assert any("mở lại" in s or "phòng đã trống" in s for s in statuses), statuses
        assert events[-1] == ("success", "Đã vào lại phòng")
    finally:
        ctrl.shutdown()
        view.close()


def test_desktop_gives_up_with_clear_error_when_server_stays_down(
    backend: tuple[str, object],
) -> None:
    from PyQt5.QtCore import QCoreApplication

    base_url, server = backend
    view, service, ctrl, events, _statuses = _desktop(base_url, "REJOIN3")
    try:
        ctrl.handle_toggle_server()
        assert service.is_running
        server.should_exit = True  # type: ignore[attr-defined]
        # Desktop tự phát hiện máy chủ sập (luồng nền) rồi mới bắt đầu chuỗi vào lại
        assert _pump_until(lambda: ctrl.rejoin.active, 5.0)
        assert _pump_until(lambda: not ctrl.rejoin.active, 30.0)
        QCoreApplication.processEvents()
        assert not ctrl.rejoin.active and not service.is_running
        assert events[-1] == ("error", "Không vào lại được phòng")
        assert view.last_warning is not None and view.last_warning[0] == "Không vào lại được phòng"
    finally:
        ctrl.shutdown()
        view.close()


def test_manual_action_cancels_pending_rejoin(backend: tuple[str, object]) -> None:
    from PyQt5.QtCore import QCoreApplication

    base_url, _server = backend
    view, service, ctrl, _events, _statuses = _desktop(base_url, "REJOIN4")
    ctrl.rejoin._policy_factory = lambda: CloudRejoinPolicy((5.0,))
    try:
        ctrl.handle_toggle_server()
        _lose_network(service)
        QCoreApplication.processEvents()
        assert ctrl.rejoin.active
        ctrl.handle_join_cloud_room()  # người dùng tự bấm: hủy chuỗi tự vào lại
        assert not ctrl.rejoin.active
    finally:
        ctrl.shutdown()
        view.close()


def test_desktop_learns_that_another_device_lost_network(backend: tuple[str, object]) -> None:
    from services.cloud_call_transport import build_call_relay_ws_url
    from services.lan_call_protocol import MSG_CONTROL_JSON, encode_packet
    from websockets.sync.client import connect as ws_connect

    base_url, _server = backend
    view, service, ctrl, _events, _statuses = _desktop(base_url, "PEERNET")
    ping = encode_packet(MSG_CONTROL_JSON, b'{"type":"ping"}')
    url = build_call_relay_ws_url(base_url, "PEERNET", role="mobile", multi_peer=True, action="join")
    try:
        ctrl.handle_toggle_server()
        with ws_connect(url, open_timeout=4.0) as healthy, ws_connect(url, open_timeout=4.0) as frozen:
            _ = healthy.recv(timeout=2.0)
            _ = frozen.recv(timeout=2.0)

            def two_then_ping() -> bool:
                healthy.send(ping)
                frozen.send(ping)
                return service.get_metrics().peer_count == 2

            assert _pump_until(two_then_ping, 3.0)

            def frozen_dropped() -> bool:
                healthy.send(ping)  # chỉ máy này còn gửi tín hiệu; máy kia "mất mạng"
                return service.get_metrics().peer_count == 1

            assert _pump_until(frozen_dropped, 5.0)
            metrics = service.get_metrics()
            assert metrics.connected and metrics.last_left_network_lost is True
            assert metrics.last_left_peer_id and metrics.last_left_peer_id not in {
                p.peer_id for p in metrics.remote_peers
            }
    finally:
        ctrl.shutdown()
        view.close()


def test_short_network_lag_does_not_drop_cloud_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lag 4–8 s không được làm rớt cuộc gọi: ping websockets phải chờ bằng ngưỡng mất mạng của app."""
    import websockets.sync.client as ws_client
    from services.cloud_call_transport import CloudRelayPeerTransport

    captured: dict[str, object] = {}

    def fake_connect(*_args: object, **kwargs: object) -> object:
        captured.update(kwargs)
        raise OSError("không có mạng")

    monkeypatch.setattr(ws_client, "connect", fake_connect)
    transport = CloudRelayPeerTransport(
        on_peer_connected=lambda *_: None,
        on_peer_disconnected=lambda *_: None,
        on_rx_audio_pcm=lambda *_: None,
        on_rx_video_jpeg=lambda *_: None,
        on_rx_control_json=lambda *_: None,
    )
    with pytest.raises(OSError):
        transport.start(server_url="http://127.0.0.1:9", room_id="LAGTEST")

    ping_timeout = captured["ping_timeout"]
    assert isinstance(ping_timeout, float)
    assert ping_timeout >= 10.0  # = liveness_timeout_s mặc định, vẫn dưới 12 s của máy chủ

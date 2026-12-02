"""Kiểm thử Desktop VÀO phòng LAN do một Desktop khác mở (TCP client + tìm phòng qua UDP)."""

from __future__ import annotations

import os
import socket
import sys
import time
from pathlib import Path

import numpy as np
import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.lan_call_models import LanCallConfig, LanRoomInfo  # noqa: E402
from services.call_rejoin import CloudRejoinPolicy  # noqa: E402
from services.lan_call_service import LanCallService  # noqa: E402
from services.lan_join_transport import discover_lan_rooms, parse_room_reply  # noqa: E402

_QAPP_HOLDER: list[object] = []


def _free_port(kind: int) -> int:
    with socket.socket(socket.AF_INET, kind) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait(predicate: object, timeout_s: float = 3.0) -> bool:
    from PyQt5.QtCore import QCoreApplication

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _QAPP_HOLDER:
            QCoreApplication.processEvents()
        if predicate():  # type: ignore[operator]
            return True
        time.sleep(0.03)
    return bool(predicate())  # type: ignore[operator]


@pytest.fixture()
def host() -> object:
    """Desktop A mở phòng LAN trên cổng TCP/UDP tự do."""
    service = LanCallService(enable_hardware_io=False)
    cfg = LanCallConfig(
        port=_free_port(socket.SOCK_STREAM),
        discovery_port=_free_port(socket.SOCK_DGRAM),
        enable_video=False,
    )
    service.start(cfg)
    yield service, cfg
    service.stop()


def test_parse_room_reply_accepts_only_desktop_rooms() -> None:
    good = b'{"app":"DGT501_AEC_DESKTOP","host":"192.168.1.10","port":8765,"name":"PC-LAB"}'
    room = parse_room_reply(good, "192.168.1.10")
    assert room == LanRoomInfo(host="192.168.1.10", port=8765, name="PC-LAB")
    assert room.label == "PC-LAB (192.168.1.10:8765)"
    assert parse_room_reply(b'{"app":"OTHER","port":1}', "1.2.3.4") is None
    assert parse_room_reply(b"not json", "1.2.3.4") is None


def test_discover_finds_the_open_lan_room(host: tuple[LanCallService, LanCallConfig]) -> None:
    _service, cfg = host
    rooms = discover_lan_rooms(discovery_port=cfg.discovery_port, timeout_s=0.8, local_ips=[])
    assert any(r.port == cfg.port for r in rooms), rooms


def test_desktop_joins_desktop_room_and_audio_flows(host: tuple[LanCallService, LanCallConfig]) -> None:
    host_service, cfg = host
    guest = LanCallService(enable_hardware_io=False)
    try:
        guest.start(
            LanCallConfig(
                transport_mode="lan_join",
                lan_join_host="127.0.0.1",
                lan_join_port=cfg.port,
                enable_video=False,
            )
        )
        assert _wait(lambda: guest.get_metrics().connected and host_service.get_metrics().connected)
        # Hai bên nhận ra nhau qua gói telemetry (cùng code Desktop)
        assert _wait(lambda: guest.get_metrics().peer_platform.startswith("Desktop Python"))
        assert _wait(lambda: host_service.get_metrics().peer_platform.startswith("Desktop Python"))
        # Âm thanh của chủ phòng tới được khách
        before = guest.get_metrics().rx_audio_frames
        tone = 0.2 * np.sin(2 * np.pi * 440 * np.arange(320) / 16000)
        for _ in range(10):
            host_service.send_audio_pcm_frame(tone)
        assert _wait(lambda: guest.get_metrics().rx_audio_frames > before)
    finally:
        guest.stop()


def test_host_ending_call_stops_guest_without_rejoin(host: tuple[LanCallService, LanCallConfig]) -> None:
    host_service, cfg = host
    lost: list[str] = []
    guest = LanCallService(enable_hardware_io=False, on_connection_lost=lost.append)
    guest.start(
        LanCallConfig(
            transport_mode="lan_join", lan_join_host="127.0.0.1", lan_join_port=cfg.port, enable_video=False
        )
    )
    assert _wait(lambda: host_service.get_metrics().connected)
    host_service.stop()  # gửi "bye" rồi đóng phòng
    assert _wait(lambda: bool(lost))
    assert guest.is_running is False
    assert guest.last_end_allows_rejoin is False
    assert "Chủ phòng đã kết thúc" in lost[0]


def test_guest_rejoins_when_host_drops_and_reopens() -> None:
    from controllers.lan_call_controller import LanCallController
    from PyQt5.QtWidgets import QApplication
    from views.lan_call_view import LanCallView

    _QAPP_HOLDER.append(QApplication.instance() or QApplication([]))
    port = _free_port(socket.SOCK_STREAM)
    host_cfg = LanCallConfig(port=port, discovery_port=0, enable_video=False)
    host_service = LanCallService(enable_hardware_io=False)
    host_service.start(host_cfg)

    view = LanCallView()
    guest = LanCallService(enable_hardware_io=False)
    ctrl = LanCallController(view=view, lan_service=guest, enable_hardware_io=False)
    ctrl.rejoin._policy_factory = lambda: CloudRejoinPolicy((0.2, 0.3, 0.4, 0.5, 0.6, 0.8))
    events: list[str] = []
    ctrl.call_event.connect(lambda _lvl, title, _msg: events.append(title))
    view.lan_join_panel.host_combo.setEditText("127.0.0.1")
    view.lan_join_panel.port_spin.setValue(port)
    try:
        ctrl.handle_join_lan_room()
        assert guest.is_running and view.lan_join_panel.btn_join.text() == "Rời Phòng LAN"
        assert not view.btn_server.isEnabled()  # đang là khách thì không tự mở phòng
        assert _wait(lambda: host_service.get_metrics().connected)

        # Chủ phòng rớt mạng đột ngột (không gửi "bye"): đóng thẳng socket của khách phía chủ phòng
        host_service._lan_transport.close_peer(notify=False)
        host_service._lan_transport.stop()
        assert _wait(lambda: ctrl.rejoin.active, 3.0)
        host_service.start(host_cfg)  # chủ phòng có mạng lại và mở lại phòng
        assert _wait(lambda: not ctrl.rejoin.active and guest.is_running, 8.0)
        assert _wait(lambda: host_service.get_metrics().connected)
        assert events[0] == "Đã vào phòng LAN"
        assert events[1].startswith("Mất kết nối") and events[-1] == "Đã vào lại phòng"
        assert view.lan_join_panel.btn_join.text() == "Rời Phòng LAN"

        ctrl.handle_join_lan_room()  # bấm Rời Phòng LAN
        assert not guest.is_running and view.btn_server.isEnabled()
    finally:
        ctrl.shutdown()
        view.close()
        host_service.stop()

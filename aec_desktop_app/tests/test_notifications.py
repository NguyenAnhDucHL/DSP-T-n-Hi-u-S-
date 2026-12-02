"""Kiểm thử trung tâm thông báo kết nối (toast, 🔔 lịch sử, lọc thay đổi trạng thái)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.aec_models import AudioDeviceInfo, DiscoveredDspServer  # noqa: E402
from models.lan_call_models import LanCallMetrics  # noqa: E402
from models.live_stream_models import LiveStreamMetrics  # noqa: E402
from models.notification_models import (  # noqa: E402
    NOTIFY_ERROR,
    NOTIFY_INFO,
    NOTIFY_SUCCESS,
    NOTIFY_WARN,
    AppNotification,
    NotificationLog,
)
from PyQt5.QtWidgets import QApplication, QMainWindow, QTabWidget  # noqa: E402


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture()
def notifier(qapp: QApplication):  # noqa: ANN201
    from controllers.notification_controller import NotificationController
    from views.notification_widgets import install_notification_ui

    win = QMainWindow()
    tabs = QTabWidget()
    win.setCentralWidget(tabs)
    win.resize(1200, 800)
    bell, toasts, _tray = install_notification_ui(win, tabs)
    ctrl = NotificationController(bell=bell, toasts=toasts, tray=None)
    yield ctrl
    win.close()


def _levels(ctrl) -> list[tuple[str, str]]:  # noqa: ANN001
    return [(n.level, n.title) for n in reversed(ctrl.log.items)]


def test_log_keeps_newest_first_and_counts_unread() -> None:
    log = NotificationLog(capacity=2)
    for i in range(3):
        log.add(AppNotification(NOTIFY_INFO, f"t{i}", "m"))
    assert [n.title for n in log.items] == ["t2", "t1"]
    assert log.unread_count == 2
    log.mark_all_read()
    assert log.unread_count == 0


def test_server_status_only_notifies_on_change(notifier) -> None:  # noqa: ANN001
    online_a = "Trực tuyến · hostA · Neural TFLite\nEngine: PBFDAF · RTT 30 ms"
    notifier.on_server_status(True, online_a)
    notifier.on_server_status(True, online_a.replace("30 ms", "35 ms"))  # cùng máy chủ
    notifier.on_server_status(True, "Trực tuyến · hostB · Neural TFLite\nEngine: NLMS")
    notifier.on_server_status(False, "Không kết nối được Server (timeout) — tự động dự phòng.")
    notifier.on_server_status(False, "Không kết nối được Server (refused) — tự động dự phòng.")
    notifier.on_server_status(False, "Chế độ Offline: đang dùng trực tiếp gói cục bộ aec_dsp_core.")
    assert _levels(notifier) == [
        (NOTIFY_SUCCESS, "Đã kết nối máy chủ DSP"),
        (NOTIFY_SUCCESS, "Đã kết nối máy chủ DSP"),
        (NOTIFY_ERROR, "Mất kết nối máy chủ DSP"),
        (NOTIFY_INFO, "Đang dùng chế độ Offline"),
    ]
    assert notifier.bell.text() == "🔔 Thông báo (4)"
    notifier.bell.opened.emit()
    assert notifier.log.unread_count == 0
    assert notifier.bell.text() == "🔔 Thông báo"
    assert notifier.toasts.visible_count == 3  # tối đa 3 toast cùng lúc


def test_mobile_connect_and_disconnect_in_call(notifier) -> None:  # noqa: ANN001
    notifier.on_lan_metrics(LanCallMetrics(server_running=True))
    joined = LanCallMetrics(
        server_running=True, connected=True, peer_platform="Android", peer_address="10.0.2.15"
    )
    notifier.on_lan_metrics(joined)
    notifier.on_lan_metrics(joined)  # telemetry lặp lại: không báo thêm
    notifier.on_lan_metrics(LanCallMetrics(server_running=True))
    notifier.on_lan_metrics(LanCallMetrics(server_running=False))
    assert _levels(notifier) == [
        (NOTIFY_INFO, "Đã mở phòng gọi"),
        (NOTIFY_SUCCESS, "Mobile đã kết nối cuộc gọi"),
        (NOTIFY_WARN, "Mobile đã rời cuộc gọi"),
        (NOTIFY_INFO, "Đã đóng phòng gọi"),
    ]
    assert "Android (10.0.2.15)" in notifier.log.items[2].message


def test_stream_cloud_then_fallback_to_local(notifier) -> None:  # noqa: ANN001
    notifier.on_stream_metrics(LiveStreamMetrics(running=True, execution_origin="Đang kết nối..."))
    notifier.on_stream_metrics(LiveStreamMetrics(running=True, execution_origin="Cloud DSP WebSocket (ws://x)"))
    notifier.on_stream_metrics(LiveStreamMetrics(running=True, execution_origin="Cloud DSP WebSocket (ws://x)"))
    notifier.on_stream_metrics(
        LiveStreamMetrics(running=True, execution_origin="Offline Python Local (StreamingPBFDAFAEC)")
    )
    notifier.on_stream_metrics(LiveStreamMetrics(running=False))
    assert _levels(notifier) == [
        (NOTIFY_INFO, "Đã bắt đầu stream 16 ms"),
        (NOTIFY_SUCCESS, "Stream đã kết nối máy chủ"),
        (NOTIFY_WARN, "Stream mất kết nối máy chủ"),
        (NOTIFY_INFO, "Đã dừng stream 16 ms"),
    ]


def test_audio_device_plug_and_unplug(notifier) -> None:  # noqa: ANN001
    default = AudioDeviceInfo(index=None, label="Mặc định hệ thống")
    spk = AudioDeviceInfo(index=3, label="[3] Speakers (Realtek)")
    notifier.set_audio_baseline([default], [default, spk])
    mic = AudioDeviceInfo(index=1, label="[1] Microphone (USB)")  # chỉ số đổi sau khi làm mới
    notifier.on_devices_refreshed([default, mic], [default, AudioDeviceInfo(5, "[5] Speakers (Realtek)")])
    notifier.on_devices_refreshed([default], [default, spk])
    notifier.on_devices_refreshed([default], [default, spk])
    assert _levels(notifier) == [
        (NOTIFY_SUCCESS, "Đã nhận thiết bị âm thanh mới"),
        (NOTIFY_WARN, "Thiết bị âm thanh đã bị rút"),
        (NOTIFY_INFO, "Không có thiết bị âm thanh mới"),
    ]
    assert notifier.log.items[2].message == "🎤 Microphone (USB)"


def test_lan_scan_results(notifier) -> None:  # noqa: ANN001
    server = DiscoveredDspServer(host="192.168.1.5", port=8780, hostname="pc-lab")
    notifier.on_scan_finished([server], "")
    notifier.on_scan_finished([], "")
    assert _levels(notifier) == [
        (NOTIFY_SUCCESS, "Tìm thấy 1 máy chủ DSP trong LAN"),
        (NOTIFY_WARN, "Không tìm thấy máy chủ DSP trong LAN"),
    ]


def test_app_wires_bell_and_reports_real_events(qapp: QApplication) -> None:
    from app import create_application
    from views.notification_widgets import NotificationBell

    view, controller = create_application(prefer_remote=False, async_remote=False)
    notifier = controller.notification_controller
    assert isinstance(view.tabs.cornerWidget(), NotificationBell)
    assert notifier is not None
    titles = [n.title for n in notifier.log.items]
    assert "Đang dùng chế độ Offline" in titles  # trạng thái máy chủ lúc khởi động

    controller.lan_call_controller._metrics_signal.emit(
        LanCallMetrics(server_running=True, connected=True, peer_platform="Android", peer_address="1.2.3.4")
    )
    qapp.processEvents()
    assert notifier.log.items[0].title == "Mobile đã kết nối cuộc gọi"
    view.close()


def test_room_notifies_each_device_joining_leaving_and_losing_network(notifier) -> None:  # noqa: ANN001
    from models.lan_call_models import RemotePeerInfo

    a = RemotePeerInfo(peer_id="a", platform="Android A")
    b = RemotePeerInfo(peer_id="b", platform="iPhone B")
    c = RemotePeerInfo(peer_id="c", role="desktop")

    def room(*peers: RemotePeerInfo, left: str = "", lost: bool = False) -> LanCallMetrics:
        return LanCallMetrics(
            server_running=True,
            connected=bool(peers),
            peer_count=len(peers),
            remote_peers=peers,
            peer_platform=peers[0].display_name if peers else "",
            last_left_peer_id=left,
            last_left_network_lost=lost,
        )

    notifier.on_lan_metrics(room())
    notifier.on_lan_metrics(room(a))  # người đầu tiên: thông báo "đã kết nối cuộc gọi" như cũ
    notifier.on_lan_metrics(room(a, b))
    notifier.on_lan_metrics(room(a, b, c))
    notifier.on_lan_metrics(room(a, c, left="b", lost=True))
    notifier.on_lan_metrics(room(a, left="c"))
    notifier.on_lan_metrics(room(left="a", lost=True))
    assert _levels(notifier) == [
        (NOTIFY_INFO, "Đã mở phòng gọi"),
        (NOTIFY_SUCCESS, "Mobile đã kết nối cuộc gọi"),
        (NOTIFY_SUCCESS, "iPhone B đã vào phòng"),
        (NOTIFY_SUCCESS, "Desktop (c) đã vào phòng"),
        (NOTIFY_WARN, "iPhone B bị mất kết nối mạng"),
        (NOTIFY_INFO, "Desktop (c) đã rời phòng"),
        (NOTIFY_WARN, "Thiết bị bị mất kết nối mạng"),
    ]
    assert "4/8 thiết bị" in notifier.log.items[3].message

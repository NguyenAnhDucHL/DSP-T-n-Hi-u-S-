"""Điểm khởi chạy (Entry Point) của ứng dụng Desktop AEC theo kiến trúc 4 tầng.

Kiến trúc phân tầng (từ ngoài vào trong: Views -> Controllers -> Services -> Models):
    - views/       : [Tầng 1] Giao diện người dùng PyQt5 & đồ thị Matplotlib (không chứa logic DSP).
    - controllers/ : [Tầng 2] Cầu nối bắt sự kiện từ View -> gọi Service -> cập nhật Model & View.
    - services/    : [Tầng 3] `RemoteDspBackendService` gọi `aec_dsp_backend` từ xa
                     (`DSP_API_URL` qua env/`.env` cục bộ) + dự phòng `aec_dsp_core` & Audio I/O.
    - models/      : [Tầng 4] Cấu trúc dữ liệu thuần túy (AECConfig, AECResult, AudioSessionState).
"""

from __future__ import annotations

import os
import sys

# Đảm bảo cả thư mục gốc ứng dụng và thư mục gốc monorepo . nằm trong sys.path
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# BẮT BUỘC trước mọi import PyQt5: tránh xung đột msvcp140.dll làm crash LiteRT trên Windows
from tflite_preload import preload_tflite_runtime  # noqa: E402

preload_tflite_runtime()

from controllers.aec_controller import AECController  # noqa: E402
from controllers.backend_discovery_controller import BackendDiscoveryController  # noqa: E402
from controllers.device_test_controller import DeviceTestController  # noqa: E402
from controllers.lan_call_controller import LanCallController  # noqa: E402
from controllers.live_stream_controller import LiveStreamController  # noqa: E402
from controllers.notification_controller import NotificationController  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402
from services.audio_device_test_service import AudioDeviceTestService  # noqa: E402
from services.audio_io_service import AudioIOService  # noqa: E402
from services.dsp_api_client import DspApiClient, DspLanDiscoveryService  # noqa: E402
from services.http_api_client import HttpApiClient  # noqa: E402
from services.live_stream_service import LiveStreamService  # noqa: E402
from views.main_window import MainWindowView  # noqa: E402
from views.notification_widgets import install_notification_ui  # noqa: E402
from views.responsive_helpers import enable_high_dpi_support  # noqa: E402
from views.theme import apply_app_theme  # noqa: E402

from aec_dsp_core import AECService, DemoGeneratorService  # noqa: E402


def create_application(
    *,
    prefer_remote: bool = True,
    async_remote: bool = True,
    remote_service: DspApiClient | None = None,
    discovery_service: DspLanDiscoveryService | None = None,
    live_stream_service: LiveStreamService | None = None,
    device_test_service: AudioDeviceTestService | None = None,
) -> tuple[MainWindowView, AECController]:
    """Khởi tạo và lắp ráp đủ 4 tầng View, Controller, Service (HttpApiClient -> DspApiClient) và Model."""
    resolved_remote = remote_service or DspApiClient(api_client=HttpApiClient())
    view = MainWindowView(default_server_url=resolved_remote.base_url)
    audio_service = AudioIOService()
    controller = AECController(
        view=view,
        aec_service=AECService(),
        audio_service=audio_service,
        demo_service=DemoGeneratorService(),
        remote_service=resolved_remote,
        prefer_remote=prefer_remote,
        async_remote=async_remote,
    )
    lan_controller = LanCallController(
        view=view.lan_call_view,
        audio_service=audio_service,
        server_panel=view.server_panel,
    )
    controller.lan_call_controller = lan_controller
    view.window_closing.connect(lan_controller.shutdown)

    discovery_controller = BackendDiscoveryController(
        view=view,
        discovery_service=discovery_service,
    )
    controller.discovery_controller = discovery_controller
    view.window_closing.connect(discovery_controller.shutdown)

    stream_controller = LiveStreamController(
        view=view.live_stream_view,
        server_panel=view.server_panel,
        audio_service=audio_service,
        stream_service=live_stream_service,
    )
    controller.live_stream_controller = stream_controller
    view.window_closing.connect(stream_controller.shutdown)

    device_controller = DeviceTestController(
        view=view.device_test_view,
        service=device_test_service,
        is_audio_busy=lambda: lan_controller.service.is_running
        or stream_controller.service.is_running,
    )
    controller.device_test_controller = device_controller
    view.window_closing.connect(device_controller.shutdown)
    # Sau khi cắm thiết bị mới: đồng bộ lại danh sách Micro/Loa ở Tab 1, 2, 3
    for target in (view, view.lan_call_view, view.live_stream_view):
        device_controller.devices_refreshed.connect(target.set_audio_devices)

    # Trung tâm thông báo kết nối: toast + nút 🔔 + thông báo Windows (nối TRƯỚC initialize)
    bell, toasts, tray = install_notification_ui(view, view.tabs)
    notifier = NotificationController(bell=bell, toasts=toasts, tray=tray)
    controller.notification_controller = notifier
    view.server_panel.server_status_changed.connect(notifier.on_server_status)
    discovery_controller.scan_finished.connect(notifier.on_scan_finished)
    lan_controller.add_metrics_listener(notifier.on_lan_metrics)
    stream_controller.add_metrics_listener(notifier.on_stream_metrics)
    lan_controller.call_event.connect(notifier.notify)
    device_controller.devices_refreshed.connect(notifier.on_devices_refreshed)
    view.window_closing.connect(tray.hide)

    controller.initialize()
    lan_controller.initialize()
    stream_controller.initialize()
    device_controller.initialize()
    notifier.set_audio_baseline(*device_controller.service.list_devices())
    return view, controller


def main() -> None:
    """Hàm main khởi chạy cửa sổ Desktop App."""
    enable_high_dpi_support()
    qapp = QApplication(sys.argv)
    apply_app_theme(qapp)
    view, _controller = create_application(prefer_remote=True)
    view.show()
    sys.exit(qapp.exec_())


if __name__ == "__main__":
    main()

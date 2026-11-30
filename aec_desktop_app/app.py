"""Điểm khởi chạy (Entry Point) của ứng dụng Desktop AEC theo kiến trúc 4 tầng.

Kiến trúc phân tầng (từ ngoài vào trong: Views -> Controllers -> Services -> Models):
    - views/       : [Tầng 1] Giao diện người dùng PyQt5 & đồ thị Matplotlib (không chứa logic DSP).
    - controllers/ : [Tầng 2] Cầu nối bắt sự kiện từ View -> gọi Service -> cập nhật Model & View.
    - services/    : [Tầng 3] Thuật toán DSP (NLMS, PBFDAF, Wiener) & Audio I/O (không dính PyQt5).
    - models/      : [Tầng 4] Cấu trúc dữ liệu thuần túy (AECConfig, AECResult, AudioSessionState).
"""

from __future__ import annotations

import os
import sys

# Đảm bảo thư mục gốc của ứng dụng luôn nằm trong sys.path dù chạy từ thư mục cha
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from PyQt5.QtWidgets import QApplication  # noqa: E402

from controllers.aec_controller import AECController  # noqa: E402
from controllers.lan_call_controller import LanCallController  # noqa: E402
from services.aec_service import AECService  # noqa: E402
from services.audio_io_service import AudioIOService  # noqa: E402
from services.demo_service import DemoGeneratorService  # noqa: E402
from views.main_window import MainWindowView  # noqa: E402


def create_application() -> tuple[MainWindowView, AECController]:
    """Khởi tạo và lắp ráp đủ 4 tầng View, Controller, Service và Model."""
    view = MainWindowView()
    audio_service = AudioIOService()
    controller = AECController(
        view=view,
        aec_service=AECService(),
        audio_service=audio_service,
        demo_service=DemoGeneratorService(),
    )
    lan_controller = LanCallController(
        view=view.lan_call_view,
        audio_service=audio_service,
    )
    controller.lan_call_controller = lan_controller
    view.window_closing.connect(lan_controller.shutdown)

    controller.initialize()
    lan_controller.initialize()
    return view, controller


def main() -> None:
    """Hàm main khởi chạy cửa sổ Desktop App."""
    qapp = QApplication(sys.argv)
    qapp.setStyle("Fusion")
    view, _controller = create_application()
    view.show()
    sys.exit(qapp.exec_())


if __name__ == "__main__":
    main()

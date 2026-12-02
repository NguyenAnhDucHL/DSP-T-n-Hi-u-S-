"""Tầng View — Nhóm "0. Máy chủ DSP Backend" (chọn Remote/Offline, nhập URL, dò LAN, trạng thái).

Thuần PyQt5: chỉ phát `pyqtSignal` cho Controller, không gọi mạng hay socket trực tiếp.
"""

from __future__ import annotations

from models.aec_models import DiscoveredDspServer
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from views.responsive_helpers import (
    configure_responsive_combo,
    configure_wrapping_label,
)


class BackendServerPanel(QGroupBox):
    """Panel kết nối máy chủ Python DSP Backend (Cloud / LAN) cho Tab 1."""

    server_check_requested = pyqtSignal()
    backend_mode_changed = pyqtSignal(int)
    scan_requested = pyqtSignal()
    discovered_server_chosen = pyqtSignal(int)
    server_status_changed = pyqtSignal(bool, str)  # (trực tuyến?, nội dung) cho trung tâm thông báo

    def __init__(self, default_server_url: str, parent: QWidget | None = None) -> None:
        super().__init__("0. Máy chủ DSP Backend (Cloud / LAN)", parent)
        self._discovered: list[DiscoveredDspServer] = []

        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        self.backend_mode_combo = QComboBox()
        configure_responsive_combo(self.backend_mode_combo, min_chars=12)
        self.backend_mode_combo.addItem("Server Cloud / Remote (Mặc định)", "remote")
        self.backend_mode_combo.addItem("Offline Dự phòng (Local aec_dsp_core)", "local")
        self.backend_mode_combo.currentIndexChanged.connect(self.backend_mode_changed.emit)
        layout.addWidget(self.backend_mode_combo)

        url_row = QHBoxLayout()
        self.server_url_edit = QLineEdit(default_server_url)
        self.server_url_edit.setMinimumWidth(0)
        self.server_url_edit.setPlaceholderText("https://dsp.example.com hoặc 127.0.0.1:8780")
        self.server_url_edit.returnPressed.connect(self.server_check_requested.emit)
        self.btn_check_server = QPushButton("Kết nối")
        self.btn_check_server.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.btn_check_server.setStyleSheet(
            "background: #0284C7; color: white; font-weight: 600; padding: 4px 10px;"
            "border-radius: 4px;"
        )
        self.btn_check_server.clicked.connect(self.server_check_requested.emit)
        url_row.addWidget(self.server_url_edit, stretch=1)
        url_row.addWidget(self.btn_check_server)
        layout.addLayout(url_row)

        scan_row = QHBoxLayout()
        self.discovered_combo = QComboBox()
        configure_responsive_combo(self.discovered_combo, min_chars=10)
        self.discovered_combo.setPlaceholderText("Chưa dò máy chủ trong mạng LAN")
        self.discovered_combo.setEnabled(False)
        self.discovered_combo.activated.connect(self.discovered_server_chosen.emit)
        self.btn_scan = QPushButton("Tìm LAN")
        self.btn_scan.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.btn_scan.setToolTip("Dò máy chủ aec_dsp_backend trong cùng mạng Wi-Fi (UDP 8781)")
        self.btn_scan.clicked.connect(self.scan_requested.emit)
        scan_row.addWidget(self.discovered_combo, stretch=1)
        scan_row.addWidget(self.btn_scan)
        layout.addLayout(scan_row)

        self.lbl_server_status = QLabel("Đang kiểm tra máy chủ Python DSP Backend...")
        configure_wrapping_label(self.lbl_server_status)
        self.lbl_server_status.setStyleSheet("color: #0369A1; font-size: 11px; font-weight: 600;")
        layout.addWidget(self.lbl_server_status)

    # -----------------------------------------------------------------
    # Hàm công khai cho Controller
    # -----------------------------------------------------------------

    def get_server_url(self) -> str:
        return self.server_url_edit.text().strip()

    def set_server_url(self, url: str) -> None:
        self.server_url_edit.setText(url)

    def is_remote_backend_selected(self) -> bool:
        return str(self.backend_mode_combo.currentData() or "remote") == "remote"

    def set_backend_mode(self, use_remote: bool) -> None:
        """Đồng bộ combobox chế độ thực thi mà không phát lặp sự kiện."""
        self.backend_mode_combo.blockSignals(True)
        self.backend_mode_combo.setCurrentIndex(0 if use_remote else 1)
        self.backend_mode_combo.blockSignals(False)
        self.server_url_edit.setEnabled(use_remote)
        self.btn_check_server.setEnabled(use_remote)

    def set_server_status(self, online: bool, message: str) -> None:
        self.lbl_server_status.setText(message)
        self.lbl_server_status.setToolTip(message)
        color = "#0F766E" if online else "#B45309"
        self.lbl_server_status.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 600;")
        self.server_status_changed.emit(online, message)

    def set_scanning(self, scanning: bool) -> None:
        """Khóa nút dò trong lúc đang quét để tránh gửi chồng nhiều lượt."""
        self.btn_scan.setEnabled(not scanning)
        self.btn_scan.setText("Đang dò..." if scanning else "Tìm LAN")

    def set_discovered_servers(self, servers: list[DiscoveredDspServer]) -> None:
        """Hiển thị danh sách máy chủ tìm được (giữ nguyên thứ tự Service trả về)."""
        self._discovered = list(servers)
        self.discovered_combo.clear()
        for server in self._discovered:
            self.discovered_combo.addItem(server.display_label)
        self.discovered_combo.setEnabled(bool(self._discovered))
        if self._discovered:
            self.discovered_combo.setCurrentIndex(0)

    def discovered_server_at(self, index: int) -> DiscoveredDspServer | None:
        if 0 <= index < len(self._discovered):
            return self._discovered[index]
        return None

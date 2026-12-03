"""Tầng View — Giao diện Tab Gọi Video & Thoại LAN 2 chiều (Desktop Python <-> Mobile Flutter).

Thuần hiển thị PyQt5: phát Signal sang `LanCallController`, không chứa logic mạng hay DSP.
"""

from __future__ import annotations

import os
import time
from datetime import datetime

from models.aec_models import AudioDeviceInfo
from models.call_diagnosis import (
    AEC_BUTTON_TOOLTIP,
    DIAG_FAIL,
    DIAG_INFO,
    DIAG_OK,
    DIAG_WARN,
    CallDiagnosisStabilizer,
    describe_peer_aec,
)
from models.lan_call_models import CLOUD_ROOM_CAPACITY, LanCallConfig, LanCallMetrics
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QFontMetrics, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from views.help_texts import cloud_demo_guide_html, lan_demo_guide_html
from views.lan_join_panel import LanJoinPanel
from views.remote_video_grid import RemoteVideoGridWidget
from views.responsive_helpers import (
    configure_responsive_combo,
    configure_responsive_form,
    configure_wrapping_label,
    make_horizontal_splitter,
    make_scrollable_panel,
)
from views.theme import make_page_header, set_role, set_variant


def _db_to_meter(db_val: float, floor_db: float = -60.0) -> int:
    """Quy đổi mức dBFS [-60, 0] sang phần trăm [0, 100] cho thanh đo âm lượng."""
    ratio = (db_val - floor_db) / max(1.0, -floor_db)
    return int(max(0.0, min(100.0, ratio * 100.0)))


class LanCallView(QWidget):
    """Tab giao diện gọi Video/Thoại LAN 2 chiều có công tắc Bật/Tắt AEC nóng."""

    toggle_server_requested = pyqtSignal()
    join_cloud_requested = pyqtSignal()
    aec_toggled = pyqtSignal(bool)
    dsp_params_changed = pyqtSignal()
    reset_filter_requested = pyqtSignal()
    video_toggled = pyqtSignal(bool)
    mute_toggled = pyqtSignal(bool)

    def __init__(self) -> None:
        super().__init__()
        self._server_running = False
        self._peer_connected = False
        self._peer_video_enabled = True
        self._call_started_at: float | None = None
        self._last_peer_label = "Điện thoại"
        self._aec_enabled = True
        self._video_enabled = True
        self._mic_muted = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(0)

        # Cột trái cuộn được và kéo giãn được qua QSplitter để luôn gọn trên mọi màn hình
        sidebar = QWidget()
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 8, 6)
        side_layout.setSpacing(10)

        header = make_page_header(
            "Gọi video & thoại",
            "Desktop ↔ điện thoại · demo khử tiếng vọng qua LAN hoặc Cloud Relay",
        )
        side_layout.addWidget(header)

        # 1. Kết nối phòng gọi (LAN nội bộ / Cloud Relay khác mạng)
        net_group = QGroupBox("1. Phòng gọi (LAN nội bộ / Cloud Relay)")
        net_layout = QVBoxLayout(net_group)
        net_layout.setSpacing(6)

        mode_form = QFormLayout()
        configure_responsive_form(mode_form)
        self.transport_mode_combo = QComboBox()
        configure_responsive_combo(self.transport_mode_combo, min_chars=12)
        self.transport_mode_combo.addItem("Mạng LAN nội bộ (Cùng Wi-Fi)", "lan")
        self.transport_mode_combo.addItem("Cloud Relay (Khác mạng · 4G/5G ↔ Wi-Fi)", "cloud_relay")
        self.transport_mode_combo.currentIndexChanged.connect(self._on_transport_mode_changed)
        mode_form.addRow("Chế độ gọi:", self.transport_mode_combo)
        net_layout.addLayout(mode_form)

        # Panel chế độ LAN (Địa chỉ LAN + Cổng TCP)
        self.lan_addr_panel = QWidget()
        lan_form = QFormLayout(self.lan_addr_panel)
        configure_responsive_form(lan_form)
        lan_form.setContentsMargins(0, 0, 0, 0)

        self.lbl_lan_addr = QLabel("Đang dò IP LAN...")
        configure_wrapping_label(self.lbl_lan_addr, selectable=True)
        self.lbl_lan_addr.setStyleSheet(
            "font-size: 15px; font-weight: 700; color: #1E3A8A; background: #EFF6FF;"
            "padding: 6px 8px; border-radius: 6px;"
        )
        lan_form.addRow("Địa chỉ LAN:", self.lbl_lan_addr)

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(8765)
        lan_form.addRow("Cổng TCP:", self.port_spin)
        # Vào phòng LAN do một Desktop khác mở (như điện thoại vẫn làm)
        self.lan_join_panel = LanJoinPanel()
        self._lan_joined = False
        net_layout.addWidget(self.lan_addr_panel)

        # Panel chế độ Cloud Relay (Mã phòng + Máy chủ Cloud đồng bộ từ Tab 1)
        self.cloud_relay_panel = QWidget()
        cloud_form = QFormLayout(self.cloud_relay_panel)
        configure_responsive_form(cloud_form)
        cloud_form.setContentsMargins(0, 0, 0, 0)

        self.room_id_edit = QLineEdit("DGT501")
        self.room_id_edit.setPlaceholderText("VD: DGT501")
        self.room_id_edit.setMaxLength(32)
        self.room_id_edit.setStyleSheet(
            "font-size: 15px; font-weight: 700; color: #5B21B6; padding: 4px 8px;"
        )
        self.room_id_edit.textChanged.connect(lambda _txt: self._refresh_mode_copy())
        cloud_form.addRow("Mã phòng Cloud:", self.room_id_edit)

        self.lbl_cloud_server = QLabel("Đồng bộ từ Tab 1")
        configure_wrapping_label(self.lbl_cloud_server, selectable=True)
        self.lbl_cloud_server.setStyleSheet("font-size: 13px; color: #475569;")
        cloud_form.addRow("Máy chủ Cloud:", self.lbl_cloud_server)
        self.cloud_relay_panel.setVisible(False)
        net_layout.addWidget(self.cloud_relay_panel)

        net_form = QFormLayout()
        configure_responsive_form(net_form)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        configure_responsive_combo(self.in_dev_combo, min_chars=12)
        configure_responsive_combo(self.out_dev_combo, min_chars=12)
        net_form.addRow("Micro vào:", self.in_dev_combo)
        net_form.addRow("Loa phát:", self.out_dev_combo)

        self.btn_server = QPushButton("Mở Phòng Gọi LAN")
        set_variant(self.btn_server, "primary", size="lg")
        self.btn_server.clicked.connect(self.toggle_server_requested.emit)
        net_form.addRow(self.btn_server)

        self.btn_cloud_join = QPushButton("Vào Phòng Cloud")
        set_variant(self.btn_cloud_join, "accent", size="lg")
        self.btn_cloud_join.clicked.connect(self.join_cloud_requested.emit)
        self.btn_cloud_join.setVisible(False)
        net_form.addRow(self.btn_cloud_join)

        self.lbl_conn_status = QLabel("Chưa mở phòng gọi. Bấm 'Mở Phòng Gọi LAN' để bắt đầu.")
        configure_wrapping_label(self.lbl_conn_status)
        set_role(self.lbl_conn_status, "hint")
        net_form.addRow(self.lbl_conn_status)
        # Đặt sau nút Mở phòng: phần "vào phòng của máy khác" tách hẳn phần tự mở phòng
        net_form.addRow(self.lan_join_panel)
        net_layout.addLayout(net_form)
        side_layout.addWidget(net_group)

        # 2. Điều khiển AEC nóng (Điểm nhấn khi trình diễn trước giảng viên)
        aec_group = QGroupBox("2. Công tắc AEC nóng (Nghe trực tiếp khác biệt)")
        aec_layout = QVBoxLayout(aec_group)

        self.btn_aec_toggle = QPushButton()
        self.btn_aec_toggle.setCheckable(True)
        self.btn_aec_toggle.setChecked(True)
        self.btn_aec_toggle.clicked.connect(self._on_aec_clicked)
        self._apply_aec_button_style(True)
        self.btn_aec_toggle.setToolTip(AEC_BUTTON_TOOLTIP)
        aec_layout.addWidget(self.btn_aec_toggle)
        self.lbl_aec_diag = QLabel()
        configure_wrapping_label(self.lbl_aec_diag)
        self.lbl_aec_diag.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        # Giữ chỗ sẵn 3 dòng: câu chẩn đoán dài/ngắn khác nhau không còn đẩy các nút bên dưới lên xuống
        diag_font = QFont(self.lbl_aec_diag.font())
        diag_font.setPixelSize(13)
        self.lbl_aec_diag.setMinimumHeight(QFontMetrics(diag_font).lineSpacing() * 3 + 16)
        self._diag_stabilizer = CallDiagnosisStabilizer()
        self._diag_shown: dict[int, tuple[str, str]] = {}
        self._show_aec_diag(DIAG_INFO, "Chưa vào phòng. AEC sẽ chạy khi cuộc gọi bắt đầu.")
        aec_layout.addWidget(self.lbl_aec_diag)
        # AEC của người bên kia ngay dưới AEC của mình: họ TẮT thì chính mình nghe vọng
        self.lbl_peer_aec = QLabel()
        configure_wrapping_label(self.lbl_peer_aec)
        self.lbl_peer_aec.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.lbl_peer_aec.setMinimumHeight(QFontMetrics(diag_font).lineSpacing() * 2 + 16)
        self._paint_status(self.lbl_peer_aec, *describe_peer_aec(LanCallMetrics()))
        aec_layout.addWidget(self.lbl_peer_aec)

        media_row = QHBoxLayout()
        self.btn_video_toggle = QPushButton("Camera: BẬT")
        self.btn_video_toggle.setCheckable(True)
        self.btn_video_toggle.setChecked(True)
        self.btn_video_toggle.clicked.connect(self._on_video_clicked)

        self.btn_mute_toggle = QPushButton("Micro: MỞ")
        self.btn_mute_toggle.setCheckable(True)
        self.btn_mute_toggle.setChecked(False)
        self.btn_mute_toggle.clicked.connect(self._on_mute_clicked)

        media_row.addWidget(self.btn_video_toggle)
        media_row.addWidget(self.btn_mute_toggle)
        aec_layout.addLayout(media_row)

        dsp_form = QFormLayout()
        configure_responsive_form(dsp_form)
        self.len_combo = QComboBox()
        configure_responsive_combo(self.len_combo, min_chars=6)
        self.len_combo.addItems(["1024", "2048", "3072"])
        self.len_combo.setCurrentText("2048")
        self.len_combo.currentIndexChanged.connect(lambda _: self.dsp_params_changed.emit())
        dsp_form.addRow("Chiều dài bộ lọc L:", self.len_combo)

        mu_wrap = QWidget()
        mu_row = QHBoxLayout(mu_wrap)
        mu_row.setContentsMargins(0, 0, 0, 0)
        self.mu_slider = QSlider(Qt.Orientation.Horizontal)
        self.mu_slider.setRange(5, 70)
        self.mu_slider.setValue(30)
        self.mu_val_lbl = QLabel("0.30")
        self.mu_val_lbl.setMinimumWidth(34)
        self.mu_val_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.mu_slider.valueChanged.connect(self._on_mu_changed)
        mu_row.addWidget(self.mu_slider, stretch=1)
        mu_row.addWidget(self.mu_val_lbl)
        dsp_form.addRow("Bước học (μ):", mu_wrap)
        aec_layout.addLayout(dsp_form)

        self.chk_hp = QCheckBox("Tiền lọc High-pass (< 85 Hz)")
        self.chk_hp.setChecked(True)
        self.chk_dtd = QCheckBox("Chống nói đè (Geigel DTD)")
        self.chk_dtd.setChecked(True)
        self.chk_wiener = QCheckBox("Hậu lọc vang dư (Wiener Overlap-Add)")
        self.chk_wiener.setChecked(True)
        for chk in (self.chk_hp, self.chk_dtd, self.chk_wiener):
            chk.stateChanged.connect(lambda _: self.dsp_params_changed.emit())
            aec_layout.addWidget(chk)

        self.btn_reset_filter = QPushButton("Reset trọng số bộ lọc PBFDAF")
        self.btn_reset_filter.clicked.connect(self.reset_filter_requested.emit)
        aec_layout.addWidget(self.btn_reset_filter)
        side_layout.addWidget(aec_group)

        # 3. Đo lường trực tiếp (Telemetry)
        tel_group = QGroupBox("3. Chỉ số đo trực tiếp 2 đầu")
        tel_form = QFormLayout(tel_group)
        configure_responsive_form(tel_form)

        self.lbl_live_erle = QLabel("0.00 dB")
        self.lbl_live_erle.setStyleSheet("font-size: 18px; font-weight: 800; color: #059669;")
        tel_form.addRow("ERLE Desktop:", self.lbl_live_erle)

        self.lbl_dtd_state = QLabel("Đang cập nhật trọng số")
        configure_wrapping_label(self.lbl_dtd_state)
        tel_form.addRow("Trạng thái DTD:", self.lbl_dtd_state)

        self.bar_far = self._make_level_bar("#2563EB")
        self.bar_mic = self._make_level_bar("#DC2626")
        self.bar_out = self._make_level_bar("#059669")
        tel_form.addRow("Loa (tiếng bên kia):", self.bar_far)
        tel_form.addRow("Micro trước AEC:", self.bar_mic)
        tel_form.addRow("Sau AEC gửi đi:", self.bar_out)

        self.lbl_peer_info = QLabel("Chưa có thiết bị nào kết nối")
        configure_wrapping_label(self.lbl_peer_info)
        self.lbl_peer_info.setStyleSheet("color: #475569; font-size: 13px;")
        tel_form.addRow("Bên kia:", self.lbl_peer_info)

        self.lbl_packets = QLabel("Audio TX/RX: 0/0 · Video TX/RX: 0/0")
        configure_wrapping_label(self.lbl_packets)
        self.lbl_packets.setStyleSheet("color: #64748B; font-size: 12px;")
        tel_form.addRow("Lưu lượng:", self.lbl_packets)

        side_layout.addWidget(tel_group)
        side_layout.addStretch()

        self.sidebar_scroll = make_scrollable_panel(sidebar, min_width=320, max_width=520)

        # Cột phải: Khu vực Video 2 chiều + Hướng dẫn trình diễn
        right_panel = QWidget()
        right_panel.setMinimumWidth(420)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        # Khung Video lớn (1 đối phương toàn khung hoặc lưới nhiều người khi phòng có 3+ máy)
        remote_box = QGroupBox("Video phòng gọi (Desktop && điện thoại)")
        remote_v = QVBoxLayout(remote_box)
        self.lbl_call_banner = QLabel("● Phòng gọi LAN đang đóng")
        configure_wrapping_label(self.lbl_call_banner)
        self.lbl_call_banner.setStyleSheet(
            "background: #334155; color: #F8FAFC; font-size: 13px; font-weight: 700;"
            "padding: 6px 10px; border-radius: 6px;"
        )
        remote_v.addWidget(self.lbl_call_banner)
        self.remote_video_grid = RemoteVideoGridWidget(
            "Chờ hình ảnh từ các thành viên khác...\n\n"
            "Mở tab 'Gọi LAN' trên ứng dụng AEC Mobile Studio (Android/iOS)\n"
            "hoặc máy tính Desktop khác để tham gia Video & Thoại."
        )
        self.remote_video_lbl = self.remote_video_grid.single_label
        remote_v.addWidget(self.remote_video_grid, stretch=1)
        right_layout.addWidget(remote_box, stretch=3)

        # Hàng dưới: Camera Desktop (PiP) + Hướng dẫn demo 3 bước (cuộn được khi cửa sổ thấp)
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(10)

        local_box = QGroupBox("Camera Desktop (Của bạn)")
        local_box.setMinimumHeight(170)
        local_v = QVBoxLayout(local_box)
        local_v.setSpacing(6)
        self.local_video_lbl = QLabel("Camera đang chờ mở phòng gọi")
        self.local_video_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.local_video_lbl.setWordWrap(True)
        self.local_video_lbl.setMinimumSize(200, 120)
        self.local_video_lbl.setMaximumSize(360, 220)
        self.local_video_lbl.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        self.local_video_lbl.setStyleSheet(
            "background: #1E293B; color: #94A3B8; font-size: 13px; border-radius: 6px; padding: 8px;"
        )
        local_v.addWidget(self.local_video_lbl, stretch=1)

        self.btn_local_cam_toggle = QPushButton()
        self.btn_local_cam_toggle.setCheckable(True)
        self.btn_local_cam_toggle.setChecked(True)
        self.btn_local_cam_toggle.clicked.connect(self._on_video_clicked)
        local_v.addWidget(self.btn_local_cam_toggle)
        self._apply_video_buttons_style(True)
        bottom_row.addWidget(local_box)

        self.guide_box = QGroupBox("Kịch bản demo khử tiếng vọng (Mạng LAN nội bộ)")
        self.guide_box.setMinimumHeight(160)
        guide_v = QVBoxLayout(self.guide_box)
        self.guide_lbl = QLabel()
        configure_wrapping_label(self.guide_lbl)
        self.guide_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.guide_lbl.setStyleSheet("color: #1E293B; padding-right: 4px;")
        guide_scroll = make_scrollable_panel(self.guide_lbl)
        guide_v.addWidget(guide_scroll)
        bottom_row.addWidget(self.guide_box, stretch=1)

        right_layout.addLayout(bottom_row, stretch=1)

        self.main_splitter = make_horizontal_splitter(
            self.sidebar_scroll,
            right_panel,
            initial_sizes=(400, 960),
        )
        root.addWidget(self.main_splitter)
        self._refresh_mode_copy()

    @staticmethod
    def _make_level_bar(color_hex: str) -> QProgressBar:
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(True)
        bar.setFormat("%v%")
        bar.setFixedHeight(16)
        bar.setStyleSheet(
            f"QProgressBar {{ border: 1px solid #CBD5E1; border-radius: 4px; background: #F1F5F9; "
            f"font-size: 12px; text-align: center; }}"
            f"QProgressBar::chunk {{ background: {color_hex}; border-radius: 3px; }}"
        )
        return bar

    def _refresh_mode_copy(self) -> None:
        is_cloud = self.is_cloud_relay_mode()
        room_code = self.room_id_edit.text().strip().upper() or "DGT501"
        if is_cloud:
            self.guide_box.setTitle("Kịch bản demo khử tiếng vọng (Cloud Relay khác mạng)")
            self.guide_lbl.setText(cloud_demo_guide_html(room_code))
        else:
            self.guide_box.setTitle("Kịch bản demo khử tiếng vọng (Mạng LAN nội bộ)")
            self.guide_lbl.setText(lan_demo_guide_html())

        if not self._server_running:
            self.btn_server.setText(
                "Tạo Phòng Cloud" if is_cloud else "Mở Phòng Gọi LAN"
            )
            self.btn_cloud_join.setVisible(is_cloud)
            self.lbl_conn_status.setText(
                f"Chưa vào phòng Cloud #{room_code}. Bấm 'Tạo Phòng Cloud' để mở phòng mới hoặc 'Vào Phòng Cloud' để tham gia phòng đã có."
                if is_cloud
                else "Chưa mở phòng gọi. Bấm 'Mở Phòng Gọi LAN' để bắt đầu."
            )
            self._set_call_banner(
                "● Phòng gọi Cloud Relay đang đóng"
                if is_cloud
                else "● Phòng gọi LAN đang đóng",
                "#334155",
            )
            self.remote_video_lbl.setPixmap(QPixmap())
            self.remote_video_lbl.setText(
                "Phòng họp Cloud Relay nhiều người (tối đa 8 máy)\n\n"
                f"Bấm 'Tạo Phòng Cloud' để mở phòng #{room_code}, hoặc 'Vào Phòng Cloud'\n"
                "để tham gia phòng đã được tạo từ Windows, Mac, iPhone hay Android."
                if is_cloud
                else "Chờ hình ảnh từ điện thoại...\n\n"
                "Mở tab 'Gọi LAN' trên ứng dụng AEC Mobile Studio (Android/iOS)\n"
                "cùng mạng Wi-Fi để kết nối Video & Thoại."
            )

    def _on_transport_mode_changed(self, _index: int) -> None:
        is_cloud = self.is_cloud_relay_mode()
        self.lan_addr_panel.setVisible(not is_cloud)
        self.lan_join_panel.setVisible(not is_cloud)
        self.cloud_relay_panel.setVisible(is_cloud)
        self._refresh_mode_copy()

    def is_cloud_relay_mode(self) -> bool:
        return str(self.transport_mode_combo.currentData() or "lan") == "cloud_relay"

    def set_cloud_server_url(self, url: str) -> None:
        cleaned = url.strip() or "Chưa cấu hình (kiểm tra Tab 1)"
        self.lbl_cloud_server.setText(cleaned)
        self.lbl_cloud_server.setToolTip(cleaned)

    def _on_aec_clicked(self, checked: bool) -> None:
        self._aec_enabled = checked
        self._apply_aec_button_style(checked)
        self.aec_toggled.emit(checked)

    def _apply_video_buttons_style(self, enabled: bool) -> None:
        self.btn_video_toggle.blockSignals(True)
        self.btn_video_toggle.setChecked(enabled)
        self.btn_video_toggle.setText("Camera: BẬT" if enabled else "Camera: TẮT")
        set_variant(self.btn_video_toggle, "accent" if enabled else "danger")
        self.btn_video_toggle.blockSignals(False)

        self.btn_local_cam_toggle.blockSignals(True)
        self.btn_local_cam_toggle.setChecked(enabled)
        self.btn_local_cam_toggle.setText(
            "Tắt Camera Desktop" if enabled else "Bật lại Camera Desktop"
        )
        set_variant(self.btn_local_cam_toggle, "neutral" if enabled else "success")
        self.btn_local_cam_toggle.blockSignals(False)

    def _on_video_clicked(self, checked: bool) -> None:
        self._video_enabled = checked
        self._apply_video_buttons_style(checked)
        if not checked:
            self.local_video_lbl.setPixmap(QPixmap())
            self.local_video_lbl.setText("Camera Desktop đang TẮT")
        elif self._server_running:
            self.local_video_lbl.setText("Đang mở lại Webcam Desktop...")
        self.video_toggled.emit(checked)

    def _on_mute_clicked(self, checked: bool) -> None:
        self._mic_muted = checked
        self.btn_mute_toggle.setText("Micro: ĐANG TẮT" if checked else "Micro: MỞ")
        self.mute_toggled.emit(checked)

    def _on_mu_changed(self, value: int) -> None:
        self.mu_val_lbl.setText(f"{value / 100.0:.2f}")
        self.dsp_params_changed.emit()

    def _apply_aec_button_style(self, enabled: bool) -> None:
        if enabled:
            self.btn_aec_toggle.setText("AEC ĐANG BẬT\nKhử tiếng vọng")
            set_variant(self.btn_aec_toggle, "success", size="lg")
        else:
            self.btn_aec_toggle.setText("AEC ĐANG TẮT\nNghe tiếng vọng gốc")
            set_variant(self.btn_aec_toggle, "danger", size="lg")

    # -----------------------------------------------------------------
    # API cho LanCallController đọc cấu hình và cập nhật UI
    # -----------------------------------------------------------------

    def set_audio_devices(
        self, inputs: list[AudioDeviceInfo], outputs: list[AudioDeviceInfo]
    ) -> None:
        self.in_dev_combo.clear()
        self.out_dev_combo.clear()
        for dev in inputs:
            self.in_dev_combo.addItem(dev.label, dev.index)
        for dev in outputs:
            self.out_dev_combo.addItem(dev.label, dev.index)

    def set_lan_addresses(self, ips: list[str], port: int) -> None:
        primary = ips[0] if ips else "127.0.0.1"
        extra = f"\nIP khác: {', '.join(ips[1:])}" if len(ips) > 1 else ""
        self.lbl_lan_addr.setText(f"{primary}:{port}{extra}")

    def get_lan_call_config(self, *, cloud_server_url: str = "") -> LanCallConfig:
        mode = str(self.transport_mode_combo.currentData() or "lan")
        return LanCallConfig(
            port=int(self.port_spin.value()),
            filter_length=int(self.len_combo.currentText()),
            step_size=self.mu_slider.value() / 100.0,
            enable_aec=self.btn_aec_toggle.isChecked(),
            enable_highpass=self.chk_hp.isChecked(),
            enable_dtd=self.chk_dtd.isChecked(),
            enable_postfilter=self.chk_wiener.isChecked(),
            enable_video=self.btn_video_toggle.isChecked(),
            mute_mic=self.btn_mute_toggle.isChecked(),
            in_device=self.in_dev_combo.currentData(),
            out_device=self.out_dev_combo.currentData(),
            transport_mode=mode,
            cloud_server_url=cloud_server_url.strip(),
            cloud_room_id=self.room_id_edit.text().strip().upper() or "DGT501",
            lan_join_host=self.lan_join_panel.target()[0],
            lan_join_port=self.lan_join_panel.target()[1],
        )

    def set_lan_joined(self, joined: bool) -> None:
        """Đang là KHÁCH trong phòng LAN của máy khác: khóa nút tự mở phòng và đổi chế độ."""
        self._lan_joined = joined
        self.lan_join_panel.set_joined(joined)
        self.btn_server.setEnabled(not joined)
        self.transport_mode_combo.setEnabled(not joined)
        self.port_spin.setEnabled(not joined)

    @staticmethod
    def _format_call_duration(seconds: float) -> str:
        total = max(0, int(seconds))
        mins, secs = divmod(total, 60)
        return f"{mins:02d}:{secs:02d}"

    def _set_call_banner(self, text: str, bg_hex: str) -> None:
        self.lbl_call_banner.setText(text)
        self.lbl_call_banner.setStyleSheet(
            f"background: {bg_hex}; color: #FFFFFF; font-size: 13px; font-weight: 700;"
            "padding: 6px 10px; border-radius: 6px;"
        )

    def _show_call_ended_screen(self, peer_label: str, duration_sec: float) -> None:
        ended_at = datetime.now().strftime("%H:%M:%S")
        dur_str = self._format_call_duration(duration_sec)
        is_cloud = self.is_cloud_relay_mode()
        call_kind = "Cloud Relay" if is_cloud else "LAN"
        close_btn_label = "Đóng Phòng Cloud Relay" if is_cloud else "Ngắt Phòng Gọi LAN"
        self._set_call_banner(
            f"● CUỘC GỌI ĐÃ KẾT THÚC · {ended_at} (Thời lượng {dur_str})",
            "#B45309",
        )
        self.remote_video_lbl.setPixmap(QPixmap())
        self.remote_video_lbl.setText(
            f"Cuộc gọi {call_kind} đã kết thúc\n\n"
            f"{peer_label} đã ngắt kết nối lúc {ended_at} · Thời lượng: {dur_str}\n"
            f"Phòng gọi vẫn mở — sẵn sàng nhận cuộc gọi mới hoặc bấm '{close_btn_label}'."
        )

    def set_server_running(self, running: bool) -> None:
        self._server_running = running
        self.transport_mode_combo.setEnabled(not running)
        self.room_id_edit.setEnabled(not running)
        self.port_spin.setEnabled(not running)
        self.in_dev_combo.setEnabled(not running)
        self.out_dev_combo.setEnabled(not running)
        is_cloud = self.is_cloud_relay_mode()
        room_code = self.room_id_edit.text().strip().upper() or "DGT501"
        if running:
            self._peer_connected = False
            self._peer_video_enabled = True
            self._call_started_at = None
            self.remote_video_grid.clear_all_peers()
            self.btn_cloud_join.setVisible(False)
            self.local_video_lbl.setPixmap(QPixmap())
            self.local_video_lbl.setText(
                "Đang mở Webcam Desktop..." if self._video_enabled else "Camera Desktop đang TẮT"
            )
            self.btn_server.setText(
                "Rời / Đóng Phòng Cloud" if is_cloud else "Ngắt Phòng Gọi LAN"
            )
            set_variant(self.btn_server, "danger", size="lg")
            if is_cloud:
                self._set_call_banner(
                    f"● Phòng Cloud #{room_code} đã mở — Chờ thành viên khác nhập mã phòng...",
                    "#6D28D9",
                )
                self.remote_video_lbl.setPixmap(QPixmap())
                self.remote_video_lbl.setText(
                    f"Phòng gọi Cloud Relay #{room_code} đã sẵn sàng (tối đa 8 máy)\n\n"
                    "Trên Windows, Mac, iPhone hoặc Android (4G/5G hoặc Wi-Fi khác):\n"
                    f"Chọn chế độ 'Cloud (Khác mạng)' → nhập mã '{room_code}' → bấm 'Vào Phòng Cloud'."
                )
            else:
                self._set_call_banner(
                    "● Phòng đã mở — Đang chờ điện thoại kết nối...",
                    "#1D4ED8",
                )
                self.remote_video_lbl.setPixmap(QPixmap())
                self.remote_video_lbl.setText(
                    "Phòng gọi LAN đã sẵn sàng\n\n"
                    "Mở tab 'Gọi LAN' trên ứng dụng AEC Mobile Studio cùng mạng Wi-Fi để kết nối."
                )
        else:
            self._peer_connected = False
            self._peer_video_enabled = True
            self._call_started_at = None
            self.remote_video_grid.clear_all_peers()
            self.btn_server.setText(
                "Tạo Phòng Cloud" if is_cloud else "Mở Phòng Gọi LAN"
            )
            self.btn_cloud_join.setVisible(is_cloud)
            set_variant(self.btn_server, "primary", size="lg")
            self._set_call_banner(
                "● Phòng gọi Cloud Relay đang đóng" if is_cloud else "● Phòng gọi LAN đang đóng",
                "#334155",
            )
            self.remote_video_lbl.setPixmap(QPixmap())
            self.remote_video_lbl.setText(
                "Phòng gọi đã đóng.\nBấm 'Tạo Phòng Cloud' hoặc 'Vào Phòng Cloud' để bắt đầu gọi nhiều người."
                if is_cloud
                else "Phòng gọi đã đóng.\nBấm mở phòng (LAN hoặc Cloud Relay) để nhận kết nối từ điện thoại."
            )
            self.local_video_lbl.setPixmap(QPixmap())
            self.local_video_lbl.setText("Camera đang tắt")

    def set_status(self, message: str) -> None:
        self.lbl_conn_status.setText(message)

    def _show_aec_diag(self, level: str, text: str) -> None:
        self._paint_status(self.lbl_aec_diag, level, text)

    def _paint_status(self, label: QLabel, level: str, text: str) -> None:
        if self._diag_shown.get(id(label)) == (level, text):
            return  # Không đổi gì: bỏ qua để Qt khỏi vẽ lại stylesheet mỗi 0,25 s
        self._diag_shown[id(label)] = (level, text)
        colors = {
            DIAG_OK: ("#047857", "#ECFDF5", "#A7F3D0"),
            DIAG_INFO: ("#1E40AF", "#EFF6FF", "#BFDBFE"),
            DIAG_WARN: ("#92400E", "#FFFBEB", "#FDE68A"),
            DIAG_FAIL: ("#B91C1C", "#FEF2F2", "#FECACA"),
        }
        fg, bg, border = colors.get(level, colors[DIAG_INFO])
        label.setText(text)
        label.setStyleSheet(
            f"color: {fg}; background: {bg}; border: 1px solid {border};"
            " border-radius: 6px; padding: 6px 8px; font-size: 13px;"
        )

    def update_metrics(self, metrics: LanCallMetrics) -> None:
        self._show_aec_diag(*self._diag_stabilizer.update(metrics, time.monotonic()))
        self._paint_status(self.lbl_peer_aec, *describe_peer_aec(metrics))
        if metrics.local_aec_enabled:
            self.lbl_live_erle.setText(f"{metrics.local_erle_db:+.2f} dB")
            self.lbl_live_erle.setStyleSheet("font-size: 18px; font-weight: 800; color: #059669;")
        else:
            self.lbl_live_erle.setText("0.00 dB (AEC TẮT)")
            self.lbl_live_erle.setStyleSheet("font-size: 18px; font-weight: 800; color: #DC2626;")

        if metrics.dtd_active:
            dtd_text = "ĐANG NÓI ĐÈ (Khóa trọng số)"
        elif metrics.estimated_delay_ms > 0.5:
            dtd_text = f"Đang học đáp ứng phòng (căn trễ {metrics.estimated_delay_ms:.0f} ms)"
        else:
            dtd_text = "Đang học đáp ứng phòng"
        self.lbl_dtd_state.setText(dtd_text)

        self.bar_far.setValue(_db_to_meter(metrics.far_rms_db))
        self.bar_far.setFormat(f"{metrics.far_rms_db:.0f} dB")
        self.bar_mic.setValue(_db_to_meter(metrics.mic_rms_db))
        self.bar_mic.setFormat(f"{metrics.mic_rms_db:.0f} dB")
        self.bar_out.setValue(_db_to_meter(metrics.out_rms_db))
        self.bar_out.setFormat(f"{metrics.out_rms_db:.0f} dB")

        was_connected = self._peer_connected
        was_peer_video_enabled = self._peer_video_enabled
        self._peer_connected = metrics.connected
        self._peer_video_enabled = metrics.peer_video_enabled

        self.remote_video_grid.set_self_info(
            aec_enabled=metrics.local_aec_enabled, video_enabled=self._video_enabled
        )
        if metrics.connected:
            self.remote_video_grid.sync_peers(metrics.remote_peers)
            peer_aec = (
                ("BẬT" if metrics.peer_aec_enabled else "TẮT")
                if metrics.peer_aec_known
                else "đang chờ"
            )
            platform = metrics.peer_platform or "Mobile"
            remote_count = max(1, metrics.peer_count or len(metrics.remote_peers))
            total_devices = remote_count + 1
            if remote_count >= 2:
                self._last_peer_label = f"{self._room_label()}{total_devices} thiết bị"
            else:
                self._last_peer_label = (
                    f"{platform} ({metrics.peer_address})" if metrics.peer_address else platform
                )
            if not was_connected:
                self._call_started_at = time.monotonic()
            if remote_count == 1:
                if not metrics.peer_video_enabled:
                    self.remote_video_lbl.setPixmap(QPixmap())
                    self.remote_video_lbl.setText(
                        "Camera đầu Mobile đang TẮT\n\n"
                        f"{self._last_peer_label} đã tắt camera.\n"
                        "Âm thanh 2 chiều và bộ lọc AEC vẫn đang hoạt động bình thường."
                    )
                elif not was_connected or not was_peer_video_enabled:
                    if (
                        self.remote_video_lbl.pixmap() is None
                        or self.remote_video_lbl.pixmap().isNull()
                    ):
                        self.remote_video_lbl.setText(
                            f"Đã kết nối với {self._last_peer_label}\nĐang chờ khung hình Video..."
                        )
            dur = self._format_call_duration(
                time.monotonic() - (self._call_started_at or time.monotonic())
            )
            if remote_count >= 2:
                self._set_call_banner(
                    f"● PHÒNG HỌP TRỰC TIẾP · {self._room_label()}"
                    f"{total_devices} thiết bị (tối đa {CLOUD_ROOM_CAPACITY}) · {dur}",
                    "#059669",
                )
                peer_lines = [
                    f"• {p.display_name} (AEC: "
                    f"{('BẬT' if p.aec_enabled else 'TẮT') if p.aec_known else 'đang chờ'})"
                    for p in metrics.remote_peers
                ]
                self.lbl_peer_info.setText(
                    f"{remote_count} thiết bị khác đang trong phòng:\n" + "\n".join(peer_lines)
                )
            else:
                cam_tag = "" if metrics.peer_video_enabled else " · Cam Mobile TẮT"
                self._set_call_banner(
                    f"● ĐANG GỌI TRỰC TIẾP · {self._last_peer_label}{cam_tag} · {dur}",
                    "#059669",
                )
                erle_note = (
                    f" · ERLE: {metrics.peer_erle_db:+.1f} dB"
                    if metrics.peer_erle_db != 0.0
                    else ""
                )
                self.lbl_peer_info.setText(
                    f"{platform} ({metrics.peer_address})\n"
                    f"AEC bên kia: {peer_aec} ({metrics.peer_aec_mode}){erle_note}"
                )
        else:
            self._peer_video_enabled = True
            self.remote_video_grid.clear_all_peers()
            self.lbl_peer_info.setText("Chưa có thiết bị nào kết nối")
            if was_connected and metrics.server_running:
                elapsed = (
                    time.monotonic() - self._call_started_at
                    if self._call_started_at is not None
                    else 0.0
                )
                self._call_started_at = None
                self._show_call_ended_screen(self._last_peer_label, elapsed)

        self.lbl_packets.setText(
            f"Audio TX/RX: {metrics.tx_audio_frames}/{metrics.rx_audio_frames} · "
            f"Video TX/RX: {metrics.tx_video_frames}/{metrics.rx_video_frames}"
        )

    def _room_label(self) -> str:
        """Tiền tố mã phòng cho dòng trạng thái (chỉ ở chế độ Cloud Relay)."""
        if not self.is_cloud_relay_mode():
            return ""
        code = self.room_id_edit.text().strip().upper()
        return f"Phòng #{code} · " if code else ""

    def update_local_video(self, jpeg_bytes: bytes) -> None:
        self.remote_video_grid.set_self_frame(jpeg_bytes if self._video_enabled else b"")
        if not jpeg_bytes:
            self.local_video_lbl.setPixmap(QPixmap())
            self.local_video_lbl.setText(
                "Camera Desktop đang TẮT" if not self._video_enabled else "Camera đang tắt"
            )
            return
        if not self._video_enabled:
            return
        pix = QPixmap()
        if pix.loadFromData(jpeg_bytes, "JPG"):
            scaled = pix.scaled(
                self.local_video_lbl.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            self.local_video_lbl.setPixmap(scaled)

    def update_remote_video(self, jpeg_bytes: bytes) -> None:
        if not jpeg_bytes:
            self.remote_video_lbl.setPixmap(QPixmap())
            if self._peer_connected and not self._peer_video_enabled:
                self.remote_video_lbl.setText(
                    "Camera đầu Mobile đang TẮT\n\n"
                    f"{self._last_peer_label} đã tắt camera.\n"
                    "Âm thanh 2 chiều và bộ lọc AEC vẫn đang hoạt động bình thường."
                )
            return
        if not self._peer_connected or not self._peer_video_enabled:
            return
        pix = QPixmap()
        if pix.loadFromData(jpeg_bytes, "JPG"):
            scaled = pix.scaled(
                self.remote_video_lbl.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            self.remote_video_lbl.setPixmap(scaled)

    def update_peer_video(self, peer_id: str, jpeg_bytes: bytes) -> None:
        if not self._peer_connected:
            return
        self.remote_video_grid.update_peer_frame(peer_id, jpeg_bytes)

    def show_warning(self, title: str, message: str) -> None:
        """Hiển thị hộp thoại cảnh báo (VD: phòng đã đầy 8 thiết bị), an toàn khi chạy test offscreen."""
        self.last_warning: tuple[str, str] | None = (title, message)
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return
        # Không chặn màn hình: cuộc gọi / tự vào lại phòng vẫn chạy khi hộp này đang mở
        self.close_warning()
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setModal(False)
        box.show()
        self._warning_box = box

    def close_warning(self) -> None:
        """Đóng hộp cảnh báo đang mở (ví dụ khi đã vào lại phòng sau lúc mất mạng)."""
        box = getattr(self, "_warning_box", None)
        if box is not None:
            box.close()
            self._warning_box = None

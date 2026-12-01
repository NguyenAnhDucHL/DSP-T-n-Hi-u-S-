"""Tầng View — Tab 3 "Live Streaming 16 ms" (tương đương Mobile Tab "Live Hardware" + WS Cloud Streaming).

Thuần PyQt5: phát Signal cho `LiveStreamController`, không chứa socket, sounddevice hay DSP.
"""

from __future__ import annotations

from typing import Any

from models.aec_models import AudioDeviceInfo
from models.live_stream_models import LiveStreamMetrics
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from views.responsive_helpers import (
    configure_responsive_combo,
    configure_responsive_form,
    configure_wrapping_label,
    make_horizontal_splitter,
    make_scrollable_panel,
)


def _db_to_percent(db_val: float, floor_db: float = -60.0) -> int:
    ratio = (db_val - floor_db) / max(1.0, -floor_db)
    return int(max(0.0, min(100.0, ratio * 100.0)))


def _level_bar(color_hex: str) -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(0)
    bar.setFormat("%v%")
    bar.setFixedHeight(16)
    bar.setStyleSheet(
        "QProgressBar { border: 1px solid #CBD5E1; border-radius: 4px; background: #F1F5F9;"
        " font-size: 10px; text-align: center; }"
        f"QProgressBar::chunk {{ background: {color_hex}; border-radius: 3px; }}"
    )
    return bar


class LiveStreamView(QWidget):
    """Giao diện stream AEC thời gian thực: Loa tham chiếu -> Phòng -> Micro -> AEC từng khối 16 ms."""

    start_stop_requested = pyqtSignal()
    aec_toggled = pyqtSignal(bool)
    params_changed = pyqtSignal()
    reset_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(0)

        left_panel = QWidget()
        left = QVBoxLayout(left_panel)
        left.setContentsMargins(0, 0, 8, 6)
        left.setSpacing(10)

        right_panel = QWidget()
        right = QVBoxLayout(right_panel)
        right.setContentsMargins(0, 0, 8, 6)
        right.setSpacing(10)

        # 1. Phiên stream: thiết bị + máy chủ (lấy từ Tab 1) + nút bắt đầu
        session = QGroupBox("1. Phiên stream thời gian thực (khối 256 mẫu = 16 ms)")
        form = QFormLayout(session)
        configure_responsive_form(form)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        configure_responsive_combo(self.in_dev_combo, min_chars=12)
        configure_responsive_combo(self.out_dev_combo, min_chars=12)
        form.addRow("Micro vào:", self.in_dev_combo)
        form.addRow("Loa phát:", self.out_dev_combo)
        self.lbl_endpoint = QLabel("—")
        configure_wrapping_label(self.lbl_endpoint, selectable=True)
        form.addRow("Xử lý tại:", self.lbl_endpoint)
        self.btn_start = QPushButton()
        self.btn_start.clicked.connect(self.start_stop_requested.emit)
        form.addRow(self.btn_start)
        guide = QLabel(
            "Loa phát giọng đầu xa mô phỏng; micro thu tiếng vang thật trong phòng. "
            "Nói vào micro để thử nói đè. Chế độ Cloud/Offline và địa chỉ máy chủ lấy từ Tab 1."
        )
        configure_wrapping_label(guide)
        guide.setStyleSheet("color: #475569; font-size: 11px;")
        form.addRow(guide)
        left.addWidget(session)

        # 2. Công tắc nóng (áp dụng ngay khi đang stream)
        hot = QGroupBox("2. Công tắc nóng")
        hot_form = QFormLayout(hot)
        configure_responsive_form(hot_form)
        self.btn_aec = QPushButton()
        self.btn_aec.setCheckable(True)
        self.btn_aec.setChecked(True)
        self.btn_aec.toggled.connect(self._on_aec_toggled)
        hot_form.addRow(self.btn_aec)
        self.chk_hp = QCheckBox("Tiền lọc High-pass (< 85 Hz)")
        self.chk_dtd = QCheckBox("Chống nói đè (Geigel DTD)")
        self.chk_post = QCheckBox("Hậu lọc vang dư (Wiener Overlap-Add)")
        for chk in (self.chk_hp, self.chk_dtd, self.chk_post):
            chk.setChecked(True)
            chk.stateChanged.connect(lambda _s: self.params_changed.emit())
            hot_form.addRow(chk)
        mu_wrap = QWidget()
        mu_row = QHBoxLayout(mu_wrap)
        mu_row.setContentsMargins(0, 0, 0, 0)
        self.mu_slider = QSlider(Qt.Orientation.Horizontal)
        self.mu_slider.setRange(5, 80)
        self.mu_slider.setValue(30)
        self.mu_val_lbl = QLabel("0.30")
        self.mu_val_lbl.setMinimumWidth(34)
        self.mu_val_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.mu_slider.valueChanged.connect(self._on_mu_changed)
        mu_row.addWidget(self.mu_slider, stretch=1)
        mu_row.addWidget(self.mu_val_lbl)
        hot_form.addRow("Bước học (μ):", mu_wrap)
        self.btn_reset = QPushButton("Reset trọng số bộ lọc")
        self.btn_reset.clicked.connect(self.reset_requested.emit)
        hot_form.addRow(self.btn_reset)
        left.addWidget(hot)
        left.addStretch()

        # 3. Chỉ số đo trực tiếp
        tel = QGroupBox("3. Chỉ số đo trực tiếp")
        tel_form = QFormLayout(tel)
        configure_responsive_form(tel_form)
        self.lbl_erle = QLabel("0.00 dB")
        self.lbl_erle.setStyleSheet("font-size: 22px; font-weight: 700; color: #0F766E;")
        tel_form.addRow("ERLE:", self.lbl_erle)
        self.lbl_dtd = QLabel("—")
        configure_wrapping_label(self.lbl_dtd)
        tel_form.addRow("Trạng thái DTD:", self.lbl_dtd)
        self.bar_far = _level_bar("#2563EB")
        self.bar_mic = _level_bar("#EF4444")
        self.bar_out = _level_bar("#0D9488")
        tel_form.addRow("Loa tham chiếu x(n):", self.bar_far)
        tel_form.addRow("Micro trước AEC d(n):", self.bar_mic)
        tel_form.addRow("Sau AEC e(n):", self.bar_out)
        self.lbl_frames = QLabel("0 khối · bỏ 0")
        configure_wrapping_label(self.lbl_frames)
        tel_form.addRow("Số khối đã xử lý:", self.lbl_frames)
        self.lbl_latency = QLabel("—")
        configure_wrapping_label(self.lbl_latency)
        tel_form.addRow("Thời gian xử lý / khối:", self.lbl_latency)
        self.lbl_origin = QLabel("—")
        configure_wrapping_label(self.lbl_origin, selectable=True)
        tel_form.addRow("Nơi thực thi DSP:", self.lbl_origin)
        right.addWidget(tel)

        self.lbl_status = QLabel("Bấm 'Bắt đầu stream' để mở loa và micro.")
        configure_wrapping_label(self.lbl_status)
        self.lbl_status.setStyleSheet("color: #334155; font-size: 11px;")
        right.addWidget(self.lbl_status)
        right.addStretch()

        self.left_scroll = make_scrollable_panel(left_panel, min_width=320)
        self.right_scroll = make_scrollable_panel(right_panel, min_width=320)
        self.main_splitter = make_horizontal_splitter(
            self.left_scroll,
            self.right_scroll,
            initial_sizes=(520, 520),
            left_stretch=1,
            right_stretch=1,
        )
        root.addWidget(self.main_splitter)

        self.set_running(False)
        self._apply_aec_style(True)

    # -----------------------------------------------------------------

    def _on_aec_toggled(self, checked: bool) -> None:
        self._apply_aec_style(checked)
        self.aec_toggled.emit(checked)

    def _on_mu_changed(self, value: int) -> None:
        self.mu_val_lbl.setText(f"{value / 100.0:.2f}")
        self.params_changed.emit()

    def _apply_aec_style(self, enabled: bool) -> None:
        self.btn_aec.setText("AEC: BẬT" if enabled else "AEC: TẮT (nghe được tiếng vang)")
        color = "#0F766E" if enabled else "#B91C1C"
        self.btn_aec.setStyleSheet(
            f"background: {color}; color: white; font-weight: 700; padding: 8px; border-radius: 6px;"
        )

    # -----------------------------------------------------------------
    # Hàm công khai cho Controller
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

    def get_selected_devices(self) -> tuple[int | None, int | None]:
        return self.in_dev_combo.currentData(), self.out_dev_combo.currentData()

    def get_params(self) -> dict[str, Any]:
        """Tham số nóng hiện tại (khớp khóa `LIVE_PARAM_KEYS` của Service)."""
        return {
            "enable_aec": self.btn_aec.isChecked(),
            "enable_highpass": self.chk_hp.isChecked(),
            "enable_dtd": self.chk_dtd.isChecked(),
            "enable_postfilter": self.chk_post.isChecked(),
            "step_size": self.mu_slider.value() / 100.0,
        }

    def set_endpoint_label(self, text: str) -> None:
        self.lbl_endpoint.setText(text)

    def set_running(self, running: bool) -> None:
        self.btn_start.setText("Dừng stream" if running else "Bắt đầu stream")
        color = "#B91C1C" if running else "#5B21B6"
        self.btn_start.setStyleSheet(
            f"background: {color}; color: white; font-weight: 700; padding: 8px; border-radius: 6px;"
        )
        self.in_dev_combo.setEnabled(not running)
        self.out_dev_combo.setEnabled(not running)

    def set_status(self, message: str) -> None:
        self.lbl_status.setText(message)

    def update_metrics(self, metrics: LiveStreamMetrics) -> None:
        self.lbl_erle.setText(f"{metrics.erle_db:+.2f} dB")
        self.lbl_dtd.setText("Đang nói đè — đóng băng trọng số" if metrics.dtd_active else "Đang học")
        self.bar_far.setValue(_db_to_percent(metrics.far_rms_db))
        self.bar_mic.setValue(_db_to_percent(metrics.mic_rms_db))
        self.bar_out.setValue(_db_to_percent(metrics.out_rms_db))
        self.lbl_frames.setText(
            f"{metrics.frames_processed} khối · bỏ {metrics.frames_dropped}"
        )
        self.lbl_latency.setText(f"{metrics.block_latency_ms:.1f} ms")
        self.lbl_origin.setText(metrics.execution_origin or "—")
        if not metrics.running:
            self.set_running(False)

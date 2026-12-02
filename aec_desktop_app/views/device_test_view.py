"""Tầng View — Tab 4 Kiểm tra Micro & Loa (thuần PyQt5, 0% DSP, 0% Audio I/O).

Phát Signal sang `DeviceTestController`; chỉ hiển thị `AudioDeviceStatus`, `MicTestResult`, `EchoPathResult`.
"""

from __future__ import annotations

from models.aec_models import AudioDeviceInfo
from models.device_test_models import (
    LEVEL_FAIL,
    LEVEL_OK,
    AudioDeviceStatus,
    EchoPathResult,
    MicTestResult,
)
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from views.responsive_helpers import (
    configure_responsive_combo,
    configure_responsive_form,
    configure_wrapping_label,
    make_scrollable_panel,
)
from views.theme import make_page_header, set_variant

_LEVEL_STYLE = {
    LEVEL_OK: "color: #047857; background: #ECFDF5; border: 1px solid #A7F3D0;",
    "warn": "color: #92400E; background: #FFFBEB; border: 1px solid #FDE68A;",
    LEVEL_FAIL: "color: #B91C1C; background: #FEF2F2; border: 1px solid #FECACA;",
    "idle": "color: #334155; background: #F8FAFC; border: 1px solid #E2E8F0;",
}
_LEVEL_ICON = {LEVEL_OK: "✔ ", "warn": "⚠ ", LEVEL_FAIL: "✖ ", "idle": ""}

GUIDE_TEXT = (
    "<b>Vì sao cần kiểm tra trước khi demo AEC?</b><br>"
    "AEC khử tiếng của người bên kia phát ra <b>loa</b> rồi lọt lại vào <b>micro</b>. "
    "Thiếu micro, thiếu loa, hoặc micro không nghe thấy loa thì Tab 2 / Tab 3 không thể hiện "
    "được hiệu quả khử vang.<br><br>"
    "<b>1. Thử Micro</b> — nói bình thường trong 3 giây.<br>"
    "• Đạt: đỉnh khoảng −30 đến −3 dBFS, giọng nói trên −40 dBFS.<br>"
    "• Nền (khi im lặng) càng thấp càng tốt, thường dưới −50 dBFS.<br>"
    "• Bấm <b>Nghe lại bản thu</b> để nghe chất lượng micro.<br><br>"
    "<b>2. Thử Loa</b> — phát âm 1 kHz trong 1 giây; phải nghe thấy tiếng bíp.<br><br>"
    "<b>3. Đo đường tiếng vọng</b> — phát quét tần 300–3400 Hz ra loa và thu micro cùng lúc. "
    "Bộ ước lượng trễ tương quan chéo FFT của <code>aec_dsp_core</code> (cùng thuật toán căn trễ "
    "trong chuỗi AEC) đo:<br>"
    "• <b>Trễ Loa→Micro</b>: độ trễ phần cứng + đường truyền âm trong phòng. Bộ lọc thích nghi "
    "phải dài hơn độ trễ còn lại sau khi căn trễ.<br>"
    "• <b>Độ suy hao</b>: micro thu được tiếng loa nhỏ hơn bao nhiêu dB.<br>"
    "• <b>Tương quan</b> &lt; 0,15 nghĩa là micro không nghe thấy loa (đang đeo tai nghe): "
    "không có tiếng vọng nên ERLE ≈ 0 dB là đúng.<br><br>"
    "<b>Vừa cắm micro/loa?</b> Bấm <b>Làm mới thiết bị</b> — không cần tắt app. "
    "Không bấm khi đang gọi ở Tab 2 hoặc đang stream ở Tab 3."
)


def _level_bar() -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(-60, 0)
    bar.setValue(-60)
    bar.setFormat("%v dBFS")
    bar.setFixedHeight(18)
    bar.setStyleSheet(
        "QProgressBar { border: 1px solid #CBD5E1; border-radius: 4px; background: #F1F5F9;"
        " font-size: 12px; text-align: center; }"
        "QProgressBar::chunk { background: #DC2626; border-radius: 3px; }"
    )
    return bar


def _result_label(text: str) -> QLabel:
    label = QLabel(text)
    configure_wrapping_label(label, selectable=True)
    label.setStyleSheet(f"padding: 6px 8px; border-radius: 6px; {_LEVEL_STYLE['idle']}")
    return label


class DeviceTestView(QWidget):
    """Tab kiểm tra Micro, Loa và đường tiếng vọng Loa -> Micro."""

    refresh_requested = pyqtSignal()
    mic_test_requested = pyqtSignal()
    playback_requested = pyqtSignal()
    speaker_test_requested = pyqtSignal()
    echo_test_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(12)

        sidebar = QWidget()
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 6, 0)
        side.setSpacing(10)
        side.addWidget(
            make_page_header(
                "Kiểm tra Micro & Loa",
                "Chẩn đoán thiết bị âm thanh và đường tiếng vọng trước khi demo AEC",
            )
        )
        side.addWidget(self._build_device_group())
        side.addWidget(self._build_mic_group())
        side.addWidget(self._build_speaker_group())
        side.addWidget(self._build_echo_group())
        side.addStretch()
        root.addWidget(make_scrollable_panel(sidebar, min_width=380, max_width=480), stretch=0)

        guide = QLabel(GUIDE_TEXT)
        configure_wrapping_label(guide)
        guide.setStyleSheet(
            "font-size: 13px; color: #1E293B; background: #F8FAFC; padding: 14px;"
            " border: 1px solid #E2E8F0; border-radius: 8px;"
        )
        guide_box = QGroupBox("Hướng dẫn đọc kết quả")
        guide_layout = QVBoxLayout(guide_box)
        guide_layout.addWidget(guide)
        guide_layout.addStretch()
        root.addWidget(guide_box, stretch=1)

    # ---------------- Dựng giao diện ----------------

    def _build_device_group(self) -> QGroupBox:
        box = QGroupBox("0. Thiết bị âm thanh")
        layout = QVBoxLayout(box)
        self.lbl_device_status = _result_label("Đang đọc thiết bị...")
        layout.addWidget(self.lbl_device_status)

        form = QFormLayout()
        configure_responsive_form(form)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        for combo in (self.in_dev_combo, self.out_dev_combo):
            configure_responsive_combo(combo, min_chars=14)
        form.addRow("Micro:", self.in_dev_combo)
        form.addRow("Loa:", self.out_dev_combo)
        layout.addLayout(form)

        self.btn_refresh = QPushButton("Làm mới thiết bị (vừa cắm micro/loa)")
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(self.btn_refresh)
        return box

    def _build_mic_group(self) -> QGroupBox:
        box = QGroupBox("1. Micro")
        layout = QVBoxLayout(box)
        self.btn_mic_test = QPushButton("Thử Micro (nói trong 3 giây)")
        set_variant(self.btn_mic_test, "primary", size="lg")
        self.btn_mic_test.clicked.connect(self.mic_test_requested.emit)
        layout.addWidget(self.btn_mic_test)
        self.bar_mic = _level_bar()
        layout.addWidget(self.bar_mic)
        self.lbl_mic_result = _result_label("Chưa thử.")
        layout.addWidget(self.lbl_mic_result)
        self.btn_playback = QPushButton("Nghe lại bản thu")
        self.btn_playback.setEnabled(False)
        self.btn_playback.clicked.connect(self.playback_requested.emit)
        layout.addWidget(self.btn_playback)
        return box

    def _build_speaker_group(self) -> QGroupBox:
        box = QGroupBox("2. Loa")
        layout = QVBoxLayout(box)
        self.btn_speaker_test = QPushButton("Phát âm thử 1 kHz (1 giây)")
        self.btn_speaker_test.clicked.connect(self.speaker_test_requested.emit)
        layout.addWidget(self.btn_speaker_test)
        self.lbl_speaker_result = _result_label("Chưa thử.")
        layout.addWidget(self.lbl_speaker_result)
        return box

    def _build_echo_group(self) -> QGroupBox:
        box = QGroupBox("3. Đường tiếng vọng Loa → Micro")
        layout = QVBoxLayout(box)
        self.btn_echo_test = QPushButton("Đo đường tiếng vọng (bật loa ngoài)")
        set_variant(self.btn_echo_test, "accent", size="lg")
        self.btn_echo_test.clicked.connect(self.echo_test_requested.emit)
        layout.addWidget(self.btn_echo_test)
        self.lbl_echo_result = _result_label("Chưa đo.")
        layout.addWidget(self.lbl_echo_result)
        return box

    # ---------------- API cho DeviceTestController ----------------

    @staticmethod
    def _show(label: QLabel, level: str, text: str) -> None:
        style = _LEVEL_STYLE.get(level, _LEVEL_STYLE["idle"])
        label.setStyleSheet(f"padding: 6px 8px; border-radius: 6px; {style}")
        label.setText(_LEVEL_ICON.get(level, "") + text)

    def set_audio_devices(
        self, inputs: list[AudioDeviceInfo], outputs: list[AudioDeviceInfo]
    ) -> None:
        for combo, devices in ((self.in_dev_combo, inputs), (self.out_dev_combo, outputs)):
            combo.clear()
            for dev in devices:
                combo.addItem(dev.label, dev.index)

    def selected_input_device(self) -> int | None:
        return self.in_dev_combo.currentData()

    def selected_output_device(self) -> int | None:
        return self.out_dev_combo.currentData()

    def set_device_status(self, status: AudioDeviceStatus) -> None:
        self._show(self.lbl_device_status, status.level, status.summary())

    def set_busy(self, busy: bool) -> None:
        for btn in (
            self.btn_refresh,
            self.btn_mic_test,
            self.btn_speaker_test,
            self.btn_echo_test,
        ):
            btn.setEnabled(not busy)
        if busy:
            self.btn_playback.setEnabled(False)

    def set_playback_enabled(self, enabled: bool) -> None:
        self.btn_playback.setEnabled(enabled)

    def show_running(self, target: str, text: str) -> None:
        """Hiện thông báo đang chạy ở ô kết quả của bài kiểm tra `mic` / `speaker` / `echo`."""
        label = {
            "mic": self.lbl_mic_result,
            "speaker": self.lbl_speaker_result,
            "echo": self.lbl_echo_result,
        }.get(target, self.lbl_device_status)
        self._show(label, "idle", text)

    def set_mic_level(self, db_value: float) -> None:
        self.bar_mic.setValue(int(max(-60.0, min(0.0, db_value))))

    def show_mic_result(self, result: MicTestResult) -> None:
        self._show(self.lbl_mic_result, result.level, result.detail())
        self.bar_mic.setValue(-60)
        self.btn_playback.setEnabled(result.samples.size > 0)

    def show_speaker_result(self, error: str) -> None:
        if error:
            self._show(self.lbl_speaker_result, LEVEL_FAIL, error)
        else:
            self._show(
                self.lbl_speaker_result,
                LEVEL_OK,
                "Đã phát xong. Nếu không nghe thấy tiếng bíp: kiểm tra loa/tai nghe và âm lượng.",
            )

    def show_echo_result(self, result: EchoPathResult) -> None:
        self._show(self.lbl_echo_result, result.level, result.detail())

    def show_playback_error(self, error: str) -> None:
        if error:
            self._show(self.lbl_mic_result, LEVEL_FAIL, error)

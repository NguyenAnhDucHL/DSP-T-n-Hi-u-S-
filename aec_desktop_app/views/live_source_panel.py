"""Tầng View — Chọn tiếng phát ra loa cho chế độ Thu & Khử vang Live (Tab 1).

Chỉ phát Signal; việc ghi âm / đọc WAV do `LiveProbeController` làm trên luồng nền.
"""

from __future__ import annotations

from models.live_probe import LIVE_DURATIONS_S, PROBE_SYNTHETIC, PROBE_VOICE, PROBE_WAV
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from views.responsive_helpers import (
    configure_responsive_combo,
    configure_responsive_form,
    configure_wrapping_label,
)
from views.theme import set_role


class LiveSourcePanel(QWidget):
    """Nguồn tiếng loa x(n): âm mẫu, giọng của bạn (ghi âm) hoặc file WAV; kèm thời lượng."""

    record_voice_requested = pyqtSignal(float)
    browse_probe_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        configure_responsive_form(form)
        form.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(form)

        self.source_combo = QComboBox()
        configure_responsive_combo(self.source_combo, min_chars=10)
        self.source_combo.addItem("Âm mẫu tổng hợp (có sẵn)", PROBE_SYNTHETIC)
        self.source_combo.addItem("Giọng của tôi (ghi âm)", PROBE_VOICE)
        self.source_combo.addItem("File WAV bất kỳ", PROBE_WAV)
        self.source_combo.currentIndexChanged.connect(self._refresh)
        form.addRow("Tiếng phát ra loa:", self.source_combo)

        self.duration_combo = QComboBox()
        configure_responsive_combo(self.duration_combo, min_chars=6)
        for sec in LIVE_DURATIONS_S:
            self.duration_combo.addItem(f"{sec:.0f} giây", sec)
        form.addRow("Thời lượng:", self.duration_combo)

        btn_row = QWidget()
        row = QHBoxLayout(btn_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.btn_record_voice = QPushButton("Ghi âm giọng tôi")
        self.btn_record_voice.clicked.connect(
            lambda: self.record_voice_requested.emit(self.duration_s())
        )
        self.btn_browse_probe = QPushButton("Chọn file WAV...")
        self.btn_browse_probe.clicked.connect(self.browse_probe_requested.emit)
        row.addWidget(self.btn_record_voice)
        row.addWidget(self.btn_browse_probe)
        outer.addWidget(btn_row)

        self.lbl_probe = QLabel()
        configure_wrapping_label(self.lbl_probe)
        set_role(self.lbl_probe, "hint")
        # Giữ sẵn 4 dòng: form bên ngoài không tự tính chiều cao của nhãn xuống dòng
        self.lbl_probe.setMinimumHeight(self.lbl_probe.fontMetrics().lineSpacing() * 4 + 6)
        outer.addWidget(self.lbl_probe)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self._refresh()

    def source_key(self) -> str:
        return str(self.source_combo.currentData() or PROBE_SYNTHETIC)

    def duration_s(self) -> float:
        return float(self.duration_combo.currentData() or LIVE_DURATIONS_S[0])

    def set_probe_info(self, text: str) -> None:
        self.lbl_probe.setText(text)

    def set_recording(self, recording: bool, seconds: float = 0.0) -> None:
        self.btn_record_voice.setEnabled(not recording)
        self.btn_record_voice.setText(
            f"Đang ghi {seconds:.0f} giây... hãy nói" if recording else "Ghi âm giọng tôi"
        )

    def _refresh(self) -> None:
        key = self.source_key()
        self.btn_record_voice.setVisible(key == PROBE_VOICE)
        self.btn_browse_probe.setVisible(key == PROBE_WAV)
        hints = {
            PROBE_SYNTHETIC: "Phát âm mẫu tổng hợp ra loa và thu lại qua micro.",
            PROBE_VOICE: (
                "Bấm 'Ghi âm giọng tôi' rồi nói. Sau đó bấm 'Phát & Thu Live' để phát "
                "giọng đó ra loa và thu lại qua micro (nói thêm lúc này để thử nói đè)."
            ),
            PROBE_WAV: "Chọn một file WAV làm tiếng người bên kia, rồi bấm 'Phát & Thu Live'.",
        }
        self.lbl_probe.setText(hints.get(key, ""))

"""Tầng View — Panel "Vào phòng LAN của máy khác" (thuần PyQt5, phát Signal cho Controller)."""

from __future__ import annotations

from models.lan_call_models import LanRoomInfo
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from views.responsive_helpers import (
    configure_responsive_combo,
    configure_wrapping_label,
)
from views.theme import set_role, set_variant


class LanJoinPanel(QWidget):
    """Chọn phòng LAN tìm được (hoặc nhập IP) rồi bấm Vào/Rời phòng."""

    scan_requested = pyqtSignal()
    join_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._rooms: list[LanRoomInfo] = []
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 6, 0, 0)
        box.setSpacing(6)

        title = QLabel("<b>Hoặc vào phòng LAN của máy khác</b>")
        box.addWidget(title)

        self.host_combo = QComboBox()
        self.host_combo.setEditable(True)
        configure_responsive_combo(self.host_combo, min_chars=10)
        line = self.host_combo.lineEdit()
        if line is not None:
            line.setPlaceholderText("IP máy đã mở phòng, VD: 192.168.1.10")
        box.addWidget(self.host_combo)

        row = QHBoxLayout()
        row.addWidget(QLabel("Cổng:"))
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(8765)
        row.addWidget(self.port_spin)
        row.addStretch()
        self.btn_scan = QPushButton("Tìm phòng LAN")
        self.btn_scan.clicked.connect(self.scan_requested.emit)
        row.addWidget(self.btn_scan)
        box.addLayout(row)

        self.btn_join = QPushButton("Vào Phòng LAN")
        set_variant(self.btn_join, "accent", size="lg")
        self.btn_join.clicked.connect(self.join_requested.emit)
        box.addWidget(self.btn_join)

        self.lbl_hint = QLabel(
            "Máy kia bấm 'Mở Phòng Gọi LAN' trước. Phòng LAN là cuộc gọi 1–1; "
            "phòng nhiều người (tối đa 8) dùng chế độ Cloud Relay."
        )
        configure_wrapping_label(self.lbl_hint)
        set_role(self.lbl_hint, "hint")
        box.addWidget(self.lbl_hint)

    def target(self) -> tuple[str, int]:
        """Địa chỉ phòng sẽ vào: phòng đã chọn trong danh sách, hoặc IP gõ tay."""
        idx = self.host_combo.currentIndex()
        text = self.host_combo.currentText().strip()
        if 0 <= idx < len(self._rooms) and self.host_combo.itemText(idx) == text:
            room = self._rooms[idx]
            return room.host, room.port
        if ":" in text:
            host, _, port = text.rpartition(":")
            if port.isdigit():
                return host.strip(), int(port)
        return text, int(self.port_spin.value())

    def set_rooms(self, rooms: list[LanRoomInfo]) -> None:
        self._rooms = list(rooms)
        typed = self.host_combo.currentText()
        self.host_combo.clear()
        for room in self._rooms:
            self.host_combo.addItem(room.label)
        if self._rooms:
            self.host_combo.setCurrentIndex(0)
            self.port_spin.setValue(self._rooms[0].port)
        else:
            self.host_combo.setEditText(typed)

    def set_scanning(self, scanning: bool) -> None:
        self.btn_scan.setEnabled(not scanning)
        self.btn_scan.setText("Đang tìm..." if scanning else "Tìm phòng LAN")

    def set_joined(self, joined: bool) -> None:
        self.btn_join.setText("Rời Phòng LAN" if joined else "Vào Phòng LAN")
        set_variant(self.btn_join, "danger" if joined else "accent", size="lg")
        for widget in (self.host_combo, self.port_spin, self.btn_scan):
            widget.setEnabled(not joined)

    def set_available(self, available: bool) -> None:
        """Đang tự mở phòng (làm máy chủ) thì không vào phòng của máy khác được."""
        self.btn_join.setEnabled(available)
        self.btn_scan.setEnabled(available)

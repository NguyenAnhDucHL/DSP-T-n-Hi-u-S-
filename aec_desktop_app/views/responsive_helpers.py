"""Tiện ích bố cục responsive chuẩn PyQt5 dùng chung cho các View (Tầng 1 — thuần giao diện).

Cung cấp các thành phần nền tảng giúp giao diện không bao giờ bị ép chữ hay cắt mất form
khi thay đổi kích thước cửa sổ hoặc chạy trên màn hình nhỏ / HiDPI:
- `enable_high_dpi_support`: Bật HiDPI scaling trước khi khởi tạo `QApplication`.
- `compute_initial_window_size`: Tự căn kích thước cửa sổ theo vùng khả dụng của màn hình.
- `make_scrollable_panel`: Bọc cột điều khiển trong `QScrollArea` tự cuộn dọc.
- `make_horizontal_splitter`: Thanh kéo phân chia panel có thể thay đổi độ rộng linh hoạt.
- `configure_responsive_form` / `configure_responsive_combo` / `configure_wrapping_label`.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QFrame,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QWidget,
)

SPLITTER_STYLESHEET = (
    "QSplitter::handle { background: transparent; }"
    "QSplitter::handle:hover { background: #CBD5E1; border-radius: 3px; }"
)


def enable_high_dpi_support() -> None:
    """Bật chế độ hiển thị sắc nét trên màn hình Retina / Windows Scaling 125%–200%."""
    if QApplication.instance() is not None:
        return
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
    if hasattr(Qt.ApplicationAttribute, "AA_DisableWindowContextHelpButton"):
        QApplication.setAttribute(
            Qt.ApplicationAttribute.AA_DisableWindowContextHelpButton, True
        )
    if hasattr(QApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )


def compute_initial_window_size(
    preferred_w: int = 1400,
    preferred_h: int = 880,
    *,
    min_w: int = 860,
    min_h: int = 580,
) -> tuple[int, int]:
    """Tính kích thước cửa sổ ban đầu vừa vặn với vùng hiển thị khả dụng của màn hình hiện tại."""
    app = QApplication.instance()
    screen = app.primaryScreen() if isinstance(app, QApplication) else None
    if screen is None:
        return preferred_w, preferred_h
    avail = screen.availableGeometry()
    if avail.width() <= 0 or avail.height() <= 0:
        return preferred_w, preferred_h
    target_w = min(preferred_w, max(min_w, int(avail.width() * 0.92)))
    target_h = min(preferred_h, max(min_h, int(avail.height() * 0.90)))
    return min(target_w, avail.width()), min(target_h, avail.height())


def make_scrollable_panel(
    content: QWidget,
    *,
    min_width: int = 0,
    max_width: int | None = None,
) -> QScrollArea:
    """Bọc một widget nội dung trong `QScrollArea` tự cuộn dọc, không tràn ngang."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    if min_width > 0:
        scroll.setMinimumWidth(min_width)
    if max_width is not None:
        scroll.setMaximumWidth(max_width)
    scroll.setWidget(content)
    return scroll


def make_horizontal_splitter(
    left: QWidget,
    right: QWidget,
    *,
    initial_sizes: tuple[int, int],
    left_stretch: int = 0,
    right_stretch: int = 1,
) -> QSplitter:
    """Tạo thanh chia ngang cho phép người dùng kéo giãn tỷ lệ giữa cột trái và khu vực chính."""
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.setChildrenCollapsible(False)
    splitter.setHandleWidth(6)
    splitter.setStyleSheet(SPLITTER_STYLESHEET)
    splitter.addWidget(left)
    splitter.addWidget(right)
    splitter.setStretchFactor(0, left_stretch)
    splitter.setStretchFactor(1, right_stretch)
    splitter.setSizes([initial_sizes[0], initial_sizes[1]])
    return splitter


def configure_responsive_form(form: QFormLayout) -> None:
    """Cấu hình `QFormLayout` co giãn trường nhập liệu và tự xuống hàng khi cột bị thu hẹp."""
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    form.setHorizontalSpacing(10)
    form.setVerticalSpacing(6)


def configure_responsive_combo(combo: QComboBox, *, min_chars: int = 10) -> None:
    """Giúp `QComboBox` tự rút gọn text dài thay vì kéo phình chiều rộng cột điều khiển."""
    combo.setSizeAdjustPolicy(
        QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
    )
    combo.setMinimumContentsLength(min_chars)
    combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


def configure_wrapping_label(label: QLabel, *, selectable: bool = False) -> None:
    """Cho phép `QLabel` tự xuống dòng và giãn đầy chiều rộng cột mà không đẩy phình layout."""
    label.setWordWrap(True)
    label.setMinimumWidth(0)
    label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    if selectable:
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

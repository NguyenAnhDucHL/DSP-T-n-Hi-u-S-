"""Tầng View — Thẻ chỉ số (KPI card) và dải kết quả hiển thị phía trên đồ thị.

Chỉ bọc các `QLabel` có sẵn vào thẻ; nội dung nhãn vẫn do `display_result` của View cập nhật.
"""

from __future__ import annotations

from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from views.help_texts import METRIC_TOOLTIPS
from views.responsive_helpers import configure_wrapping_label
from views.theme import set_role


class MetricCard(QFrame):
    """Một thẻ: tiêu đề nhỏ phía trên, giá trị bên dưới (thẻ `hero` cho chỉ số chính)."""

    def __init__(
        self,
        title: str,
        value_label: QLabel,
        *,
        hero: bool = False,
        small: bool = False,
        tooltip: str = "",
    ):
        super().__init__()
        if tooltip:
            self.setToolTip(tooltip)
        self.setObjectName("MetricCardHero" if hero else "MetricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(2)
        caption = QLabel(title.upper())
        set_role(caption, "metricTitle")
        configure_wrapping_label(caption)
        layout.addWidget(caption)
        set_role(value_label, "metricHero" if hero else ("metricSmall" if small else "metricValue"))
        configure_wrapping_label(value_label)
        layout.addWidget(value_label)
        layout.addStretch()
        self.value_label = value_label


def build_result_strip(
    *,
    erle: QLabel,
    delay: QLabel,
    dtd: QLabel,
    elapsed: QLabel,
    postfilter: QLabel,
    origin: QLabel,
) -> QWidget:
    """Dải kết quả Tab 1: ERLE lớn bên trái, 5 chỉ số phụ xếp 2 hàng bên phải."""
    strip = QWidget()
    grid = QGridLayout(strip)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(8)
    grid.setVerticalSpacing(8)
    tips = METRIC_TOOLTIPS
    grid.addWidget(MetricCard("ERLE · Mức giảm tiếng vang", erle, hero=True, tooltip=tips["erle"]), 0, 0, 2, 1)
    grid.addWidget(MetricCard("Độ trễ ước lượng", delay, tooltip=tips["delay"]), 0, 1)
    grid.addWidget(MetricCard("Khung nói đè (DTD)", dtd, tooltip=tips["dtd"]), 0, 2)
    grid.addWidget(MetricCard("Thời gian chạy", elapsed, tooltip=tips["elapsed"]), 0, 3)
    grid.addWidget(
        MetricCard("Hậu lọc", postfilter, small=True, tooltip=tips["postfilter"]), 1, 1
    )
    grid.addWidget(
        MetricCard("Nơi thực thi DSP", origin, small=True, tooltip=tips["origin"]), 1, 2, 1, 2
    )
    grid.setColumnStretch(0, 3)
    for col in (1, 2, 3):
        grid.setColumnStretch(col, 2)
    return strip

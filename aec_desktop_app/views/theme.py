"""Tầng View — Hệ thiết kế chung (Design System) cho toàn bộ Desktop App.

Một nguồn duy nhất cho màu sắc, font và kiểu widget (QSS). Các View gắn VAI TRÒ cho widget
(`set_variant`, `set_role`) thay vì tự viết mã màu, nên đổi giao diện chỉ cần sửa file này.
Chỉ ảnh hưởng hình thức: không đụng tới signal, tên widget hay logic nghiệp vụ.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QLabel, QWidget

# ---------------- Bảng màu (design tokens) ----------------
PRIMARY = "#4F46E5"
PRIMARY_HOVER = "#4338CA"
PRIMARY_PRESSED = "#3730A3"
PRIMARY_SOFT = "#EEF2FF"
SUCCESS = "#059669"
SUCCESS_HOVER = "#047857"
DANGER = "#DC2626"
DANGER_HOVER = "#B91C1C"
ACCENT = "#0F766E"
ACCENT_HOVER = "#115E59"
NEUTRAL = "#475569"
NEUTRAL_HOVER = "#334155"
BG = "#F1F5F9"
SURFACE = "#FFFFFF"
BORDER = "#E2E8F0"
INPUT_BORDER = "#CBD5E1"
TEXT = "#0F172A"
MUTED = "#64748B"

_VARIANTS = {
    "primary": (PRIMARY, PRIMARY_HOVER, PRIMARY_PRESSED),
    "success": (SUCCESS, SUCCESS_HOVER, "#065F46"),
    "danger": (DANGER, DANGER_HOVER, "#991B1B"),
    "accent": (ACCENT, ACCENT_HOVER, "#134E4A"),
    "neutral": (NEUTRAL, NEUTRAL_HOVER, "#1E293B"),
}


def _icon_dir() -> Path:
    path = Path(tempfile.gettempdir()) / "dgt501_desktop_theme"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_svg(name: str, body: str) -> str:
    """Ghi icon SVG nhỏ (mũi tên, dấu tích) để QSS tham chiếu; Qt không tự vẽ mũi tên khi đổi viền."""
    target = _icon_dir() / f"{name}.svg"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" '
        'fill="none" stroke-linecap="round" stroke-linejoin="round">' + body + "</svg>"
    )
    target.write_text(svg, encoding="utf-8")
    return target.as_posix()


def _chevron(color: str, up: bool) -> str:
    points = "4,10 8,6 12,10" if up else "4,6 8,10 12,6"
    return f'<polyline points="{points}" stroke="{color}" stroke-width="2"/>'


def _check(color: str) -> str:
    return f'<polyline points="3.5,8.5 6.8,11.5 12.5,4.8" stroke="{color}" stroke-width="2.2"/>'


def build_stylesheet() -> str:
    down = _write_svg("chevron_down", _chevron(NEUTRAL, up=False))
    down_off = _write_svg("chevron_down_off", _chevron("#94A3B8", up=False))
    up = _write_svg("chevron_up", _chevron(NEUTRAL, up=True))
    check = _write_svg("check_white", _check("#FFFFFF"))

    variant_rules = []
    for name, (base, hover, pressed) in _VARIANTS.items():
        variant_rules.append(
            f'QPushButton[variant="{name}"], QToolButton[variant="{name}"] {{'
            f" background: {base}; color: #FFFFFF; border: 1px solid {base}; font-weight: 700; }}"
            f'QPushButton[variant="{name}"]:hover {{ background: {hover}; border-color: {hover}; }}'
            f'QPushButton[variant="{name}"]:pressed {{ background: {pressed}; }}'
        )
    variants = "\n".join(variant_rules)

    return f"""
QMainWindow, QDialog {{ background: {BG}; }}
QWidget {{ color: {TEXT}; }}
QToolTip {{ background: {TEXT}; color: #F8FAFC; border: none; padding: 6px 8px; border-radius: 6px; }}

/* ---------- Thanh tab ---------- */
QTabBar {{ font-size: 10.5pt; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; background: {BG}; }}
QTabBar::tab {{
    background: transparent; color: {MUTED}; padding: 9px 18px; margin-right: 2px;
    border: none; border-bottom: 3px solid transparent;
}}
QTabBar::tab:hover {{ color: {TEXT}; background: #E2E8F0; border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QTabBar::tab:selected {{
    color: {PRIMARY}; background: {SURFACE}; border-bottom: 3px solid {PRIMARY};
    border-top-left-radius: 6px; border-top-right-radius: 6px;
}}

/* ---------- Thẻ nhóm chức năng ---------- */
QGroupBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px;
    margin-top: 26px; padding: 8px 10px 10px 10px; font-weight: 700; font-size: 10.5pt;
}}
QGroupBox QWidget {{ font-weight: normal; font-size: 10.5pt; }}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 4px; top: 4px;
    padding: 0 4px; color: {TEXT};
}}
QFrame#Card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}

/* ---------- Tiêu đề trang ---------- */
QLabel#PageHeader {{
    color: #FFFFFF; border-radius: 10px; padding: 12px 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #312E81, stop:1 {PRIMARY});
}}

/* ---------- Thẻ chỉ số (KPI) ---------- */
QFrame#MetricCard {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#MetricCardHero {{
    border: 1px solid #C7D2FE; border-radius: 10px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {PRIMARY_SOFT}, stop:1 #E0E7FF);
}}
QLabel[role="metricTitle"] {{ color: {MUTED}; font-size: 9pt; font-weight: 700; }}
QLabel[role="metricValue"] {{ color: {TEXT}; font-size: 12.5pt; font-weight: 700; }}
QLabel[role="metricSmall"] {{ color: {NEUTRAL}; font-size: 10.5pt; font-weight: 600; }}
QLabel[role="metricHero"] {{ color: {PRIMARY_HOVER}; font-size: 26pt; font-weight: 800; }}
QLabel[role="hint"] {{ color: {MUTED}; font-size: 9.5pt; }}

/* ---------- Nút bấm ---------- */
QPushButton {{
    background: {SURFACE}; color: {TEXT}; border: 1px solid {INPUT_BORDER};
    border-radius: 6px; padding: 6px 12px; min-height: 18px;
}}
QPushButton:hover {{ background: #F8FAFC; border-color: #94A3B8; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: #94A3B8; background: {BG}; border-color: {BORDER}; }}
{variants}
QPushButton[variant]:disabled {{ background: {INPUT_BORDER}; border-color: {INPUT_BORDER}; color: #F8FAFC; }}
QPushButton[size="lg"] {{ padding: 10px 14px; font-size: 11pt; }}

/* ---------- Ô nhập ---------- */
QComboBox, QLineEdit, QSpinBox {{
    background: {SURFACE}; border: 1px solid {INPUT_BORDER}; border-radius: 6px;
    padding: 4px 8px; min-height: 20px; selection-background-color: #C7D2FE; selection-color: {TEXT};
}}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover {{ border-color: #94A3B8; }}
QComboBox:focus, QLineEdit:focus, QSpinBox:focus {{ border: 1px solid {PRIMARY}; }}
QComboBox:disabled, QLineEdit:disabled, QSpinBox:disabled {{ background: {BG}; color: #94A3B8; border-color: {BORDER}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 24px; border: none; }}
QComboBox::down-arrow {{ image: url({down}); width: 12px; height: 12px; }}
QComboBox::down-arrow:disabled {{ image: url({down_off}); }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {INPUT_BORDER}; outline: 0; padding: 4px;
    selection-background-color: {PRIMARY_SOFT}; selection-color: #312E81;
}}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: border; width: 20px; border: none; background: transparent; }}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url({up}); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url({down}); width: 10px; height: 10px; }}

/* ---------- Hộp kiểm & thanh trượt ---------- */
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #94A3B8; border-radius: 4px; background: {SURFACE}; }}
QCheckBox::indicator:hover {{ border-color: {PRIMARY}; }}
QCheckBox::indicator:checked {{ background: {PRIMARY}; border-color: {PRIMARY}; image: url({check}); }}
QCheckBox::indicator:disabled {{ background: {BG}; border-color: {BORDER}; }}
QSlider::groove:horizontal {{ height: 6px; background: {BORDER}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {PRIMARY}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: {SURFACE}; border: 2px solid {PRIMARY}; width: 14px; height: 14px;
    margin: -6px 0; border-radius: 9px;
}}

/* ---------- Danh sách, thanh cuộn ---------- */
QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
QListWidget::item {{ padding: 6px 4px; border-bottom: 1px solid {BG}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {INPUT_BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #94A3B8; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {INPUT_BORDER}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def apply_app_theme(app: QApplication) -> None:
    """Áp dụng font + bảng màu + QSS cho toàn ứng dụng (gọi một lần khi khởi động)."""
    app.setStyle("Fusion")
    # Chuẩn Windows 11 (Fluent): Body = Segoe UI 14 px = 10,5 pt ở 96 DPI (scale 100%)
    font = QFont("Segoe UI")
    font.setPointSizeF(10.5)
    app.setFont(font)
    app.setStyleSheet(build_stylesheet())


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


def set_variant(widget: QWidget, variant: str, *, size: str = "") -> None:
    """Gắn vai trò màu cho nút (`primary`/`success`/`danger`/`accent`/`neutral`) thay mã màu cứng."""
    widget.setStyleSheet("")
    widget.setProperty("variant", variant)
    widget.setProperty("size", size)
    _repolish(widget)


def set_role(label: QLabel, role: str) -> None:
    """Gắn vai trò chữ (`hint`, `metricTitle`, `metricValue`, `metricHero`...) cho nhãn."""
    label.setStyleSheet("")
    label.setProperty("role", role)
    _repolish(label)


def make_page_header(title: str, subtitle: str) -> QLabel:
    """Tiêu đề trang thống nhất cho mọi tab (nền gradient màu chính)."""
    header = QLabel(
        f"<div style='font-size:15pt; font-weight:800;'>{title}</div>"
        f"<div style='font-size:10pt; color:#E0E7FF; margin-top:2px;'>{subtitle}</div>"
    )
    header.setObjectName("PageHeader")
    header.setWordWrap(True)
    return header

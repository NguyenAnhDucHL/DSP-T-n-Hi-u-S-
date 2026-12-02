"""Tầng View — Toast thông báo nổi + nút 🔔 lịch sử thông báo + thông báo khay hệ thống Windows.

Thuần PyQt5: chỉ hiển thị `AppNotification`, không chứa logic phát hiện kết nối.
"""

from __future__ import annotations

from models.notification_models import (
    NOTIFY_ERROR,
    NOTIFY_INFO,
    NOTIFY_SUCCESS,
    NOTIFY_WARN,
    AppNotification,
)
from PyQt5.QtCore import QEvent, QObject, QPoint, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

_COLORS = {
    NOTIFY_SUCCESS: ("#ECFDF5", "#047857", "#10B981", "✔"),
    NOTIFY_INFO: ("#EFF6FF", "#1D4ED8", "#3B82F6", "ℹ"),
    NOTIFY_WARN: ("#FFFBEB", "#92400E", "#F59E0B", "⚠"),
    NOTIFY_ERROR: ("#FEF2F2", "#B91C1C", "#EF4444", "✖"),
}
TOAST_WIDTH = 360
TOAST_MS = 4500
MAX_TOASTS = 3


class ToastCard(QFrame):
    """Một khung thông báo nổi; bấm vào để đóng sớm."""

    closed = pyqtSignal(object)

    def __init__(self, parent: QWidget, note: AppNotification) -> None:
        super().__init__(parent)
        bg, fg, border, icon = _COLORS.get(note.level, _COLORS[NOTIFY_INFO])
        self.setObjectName("toast")
        self.setStyleSheet(
            f"#toast {{ background: {bg}; border: 1px solid {border};"
            f" border-left: 5px solid {border}; border-radius: 8px; }}"
        )
        self.setFixedWidth(TOAST_WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(2)
        title = QLabel(f"{icon}  {note.title}")
        title.setStyleSheet(f"color: {fg}; font-weight: 800; font-size: 14px; border: none;")
        body = QLabel(note.message)
        body.setWordWrap(True)
        body.setStyleSheet("color: #1E293B; font-size: 13px; border: none;")
        stamp = QLabel(note.time_label())
        stamp.setStyleSheet("color: #64748B; font-size: 12px; border: none;")
        for w in (title, body, stamp):
            layout.addWidget(w)
        self.adjustSize()
        # Bộ hẹn giờ thuộc sở hữu của toast: toast bị hủy thì hẹn giờ hủy theo (tránh gọi vào
        # đối tượng C++ đã xóa khi đóng cửa sổ lúc toast còn hiện).
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._expire)
        self._timer.start(TOAST_MS)

    def _expire(self) -> None:
        self.closed.emit(self)

    def mousePressEvent(self, a0: object) -> None:  # noqa: N802
        self._timer.stop()
        self.closed.emit(self)


class ToastOverlay(QObject):
    """Xếp chồng tối đa 3 toast ở góc dưới bên phải cửa sổ, tự canh lại khi đổi kích thước."""

    def __init__(self, window: QMainWindow, top_offset: int = 34) -> None:
        super().__init__(window)
        self._top = top_offset
        self._cards: list[ToastCard] = []
        window.installEventFilter(self)

    def _host_window(self) -> QMainWindow | None:
        parent = self.parent()
        return parent if isinstance(parent, QMainWindow) else None

    @property
    def visible_count(self) -> int:
        return len(self._cards)

    def show(self, note: AppNotification) -> None:
        window = self._host_window()
        if window is None:
            return
        card = ToastCard(window, note)
        card.closed.connect(self._remove)
        self._cards.insert(0, card)
        while len(self._cards) > MAX_TOASTS:
            self._remove(self._cards[-1])
        card.show()
        card.raise_()
        self._layout()

    def _remove(self, card: object) -> None:
        if card in self._cards and isinstance(card, ToastCard):
            self._cards.remove(card)
            card.hide()
            card.deleteLater()
            self._layout()

    def _layout(self) -> None:
        window = self._host_window()
        if window is None:
            return
        # Xếp từ góc DƯỚI bên phải lên trên (mới nhất ở dưới cùng), không che dải chỉ số
        y = window.height() - 16
        x = max(8, window.width() - TOAST_WIDTH - 16)
        for card in self._cards:
            y -= card.height()
            card.move(x, max(self._top, y))
            y -= 8

    def clear_all(self) -> None:
        """Dừng toàn bộ hẹn giờ và xóa sạch các toast đang mở (khi đóng cửa sổ)."""
        for card in list(self._cards):
            card._timer.stop()
            card.hide()
            card.deleteLater()
        self._cards.clear()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:  # noqa: N802
        if a1 is None:
            return False
        etype = a1.type()
        if etype == QEvent.Type.Resize:
            window = self._host_window()
            if window is not None and a0 is window:
                self._layout()
        elif etype == QEvent.Type.Close:
            window = self._host_window()
            if window is not None and a0 is window:
                self.clear_all()
                window.removeEventFilter(self)
        return False


class NotificationBell(QToolButton):
    """Nút 🔔 ở góc thanh tab: hiện số chưa đọc, bấm để xem lịch sử thông báo."""

    opened = pyqtSignal()
    clear_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._menu = QMenu(self)
        panel = QWidget()
        panel.setMinimumWidth(420)
        box = QVBoxLayout(panel)
        box.setContentsMargins(8, 8, 8, 8)
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Thông báo kết nối</b>"))
        header.addStretch()
        self.btn_clear = QPushButton("Xóa tất cả")
        self.btn_clear.clicked.connect(self.clear_requested.emit)
        header.addWidget(self.btn_clear)
        box.addLayout(header)
        self.history = QListWidget()
        self.history.setMinimumHeight(260)
        self.history.setWordWrap(True)
        box.addWidget(self.history)
        action = QWidgetAction(self._menu)
        action.setDefaultWidget(panel)
        self._menu.addAction(action)
        self._menu.aboutToShow.connect(self.opened.emit)
        self.clicked.connect(self._open_menu)
        self.set_unread(0)

    def _open_menu(self) -> None:
        self._menu.popup(self.mapToGlobal(QPoint(0, self.height())))

    @property
    def menu_widget(self) -> QMenu:
        return self._menu

    def set_unread(self, count: int) -> None:
        if count > 0:
            self.setText(f"🔔 Thông báo ({count})")
            self.setStyleSheet(
                "QToolButton { color: white; background: #DC2626; font-weight: 700;"
                " border-radius: 4px; padding: 2px 10px; }"
            )
        else:
            self.setText("🔔 Thông báo")
            self.setStyleSheet("QToolButton { padding: 2px 10px; }")

    def set_history(self, notes: list[AppNotification]) -> None:
        self.history.clear()
        if not notes:
            self.history.addItem("Chưa có thông báo nào.")
            return
        for note in notes:
            _bg, fg, _border, icon = _COLORS.get(note.level, _COLORS[NOTIFY_INFO])
            item = QListWidgetItem(f"{note.time_label()}  {icon} {note.title}\n{note.message}")
            item.setForeground(QColor(fg))
            item.setToolTip(note.message)
            self.history.addItem(item)


class SystemTrayNotifier:
    """Thông báo góc màn hình Windows khi cửa sổ app đang thu nhỏ hoặc không được chọn."""

    def __init__(self, window: QMainWindow) -> None:
        self._window = window
        self._tray: QSystemTrayIcon | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            icon = window.windowIcon()
            if icon.isNull():
                pix = QPixmap(16, 16)
                pix.fill(QColor("#0F766E"))
                icon = QIcon(pix)
            self._tray = QSystemTrayIcon(icon, window)
            self._tray.setToolTip("DGT501 AEC Desktop")
            self._tray.show()

    @property
    def available(self) -> bool:
        return self._tray is not None

    def notify_if_inactive(self, note: AppNotification) -> bool:
        if self._tray is None:
            return False
        if self._window.isActiveWindow() and not self._window.isMinimized():
            return False
        _bg, _fg, _border, icon = _COLORS.get(note.level, _COLORS[NOTIFY_INFO])
        self._tray.showMessage(f"{icon} {note.title}", note.message, self._tray.icon(), 5000)
        return True

    def hide(self) -> None:
        if self._tray is not None:
            self._tray.hide()


def install_notification_ui(
    window: QMainWindow, tabs: QTabWidget
) -> tuple[NotificationBell, ToastOverlay, SystemTrayNotifier]:
    """Gắn nút 🔔 vào góc phải thanh tab, lớp toast và icon khay hệ thống vào cửa sổ chính."""
    bell = NotificationBell()
    tabs.setCornerWidget(bell)  # mặc định góc trên bên phải
    bell.show()
    return bell, ToastOverlay(window), SystemTrayNotifier(window)

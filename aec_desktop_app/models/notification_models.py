"""Tầng Model — Thông báo kết nối của ứng dụng (lịch sử + số chưa đọc), không phụ thuộc PyQt5."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

NOTIFY_SUCCESS = "success"
NOTIFY_INFO = "info"
NOTIFY_WARN = "warn"
NOTIFY_ERROR = "error"


@dataclass(frozen=True)
class AppNotification:
    """Một thông báo: mức độ, tiêu đề, nội dung và thời điểm phát sinh."""

    level: str
    title: str
    message: str
    timestamp: datetime = field(default_factory=datetime.now)

    def time_label(self) -> str:
        return self.timestamp.strftime("%H:%M:%S")


class NotificationLog:
    """Lưu tối đa `capacity` thông báo gần nhất (mới nhất đứng đầu) và đếm số chưa đọc."""

    def __init__(self, capacity: int = 50) -> None:
        self._items: deque[AppNotification] = deque(maxlen=capacity)
        self._unread = 0

    def add(self, notification: AppNotification) -> None:
        self._items.appendleft(notification)
        self._unread = min(self._unread + 1, len(self._items))

    @property
    def items(self) -> list[AppNotification]:
        return list(self._items)

    @property
    def unread_count(self) -> int:
        return self._unread

    def mark_all_read(self) -> None:
        self._unread = 0

    def clear(self) -> None:
        self._items.clear()
        self._unread = 0

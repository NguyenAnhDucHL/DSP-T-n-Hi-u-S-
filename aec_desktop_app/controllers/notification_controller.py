"""Tầng Controller — Trung tâm thông báo kết nối (toast + 🔔 lịch sử + thông báo Windows).

Lắng nghe các nguồn sự kiện có sẵn và chỉ báo khi trạng thái THỰC SỰ thay đổi:
- Máy chủ DSP (Tab 1): kết nối được / mất kết nối / chuyển máy chủ.
- Tìm LAN: tìm thấy bao nhiêu máy chủ.
- Gọi LAN / Cloud Relay (Tab 2): mở/đóng phòng, Mobile kết nối / rời cuộc gọi.
- Stream 16 ms (Tab 3): bắt đầu, dừng, chuyển Cloud -> xử lý cục bộ.
- Thiết bị âm thanh (Tab 4): micro/loa mới cắm hoặc vừa rút (so sánh khi Làm mới thiết bị).
"""

from __future__ import annotations

import re

from models.aec_models import AudioDeviceInfo, DiscoveredDspServer
from models.lan_call_models import CLOUD_ROOM_CAPACITY, LanCallMetrics
from models.live_stream_models import LiveStreamMetrics
from models.notification_models import (
    NOTIFY_ERROR,
    NOTIFY_INFO,
    NOTIFY_SUCCESS,
    NOTIFY_WARN,
    AppNotification,
    NotificationLog,
)
from PyQt5.QtCore import QObject, pyqtSignal
from views.notification_widgets import (
    NotificationBell,
    SystemTrayNotifier,
    ToastOverlay,
)

_INDEX_PREFIX = re.compile(r"^\[\d+\]\s*")


def _device_names(devices: list[AudioDeviceInfo]) -> set[str]:
    """Tên thiết bị bỏ tiền tố chỉ số `[n]` (chỉ số đổi sau khi khởi động lại PortAudio)."""
    return {_INDEX_PREFIX.sub("", d.label) for d in devices if d.index is not None}


class NotificationController(QObject):
    """Nhận sự kiện từ các tab, lọc thay đổi trạng thái rồi hiển thị thông báo."""

    notified = pyqtSignal(object)

    def __init__(
        self,
        bell: NotificationBell,
        toasts: ToastOverlay,
        tray: SystemTrayNotifier | None = None,
        log: NotificationLog | None = None,
    ) -> None:
        super().__init__()
        self.bell = bell
        self.toasts = toasts
        self.tray = tray
        self.log = log or NotificationLog()
        self._server_key: tuple[bool, str] | None = None
        self._lan_running = False
        self._lan_peer: tuple[bool, str, str] = (False, "", "")
        self._room_peers: dict[str, str] = {}  # peer_id -> tên hiển thị (phòng nhiều người)
        self._stream_running = False
        self._stream_origin = ""
        self._inputs: set[str] | None = None
        self._outputs: set[str] | None = None
        bell.opened.connect(self._on_bell_opened)
        bell.clear_requested.connect(self._on_clear)

    # ---------------- Hiển thị ----------------

    def notify(self, level: str, title: str, message: str) -> AppNotification:
        note = AppNotification(level=level, title=title, message=message)
        self.log.add(note)
        self.toasts.show(note)
        if self.tray is not None:
            self.tray.notify_if_inactive(note)
        self.bell.set_unread(self.log.unread_count)
        self.bell.set_history(self.log.items)
        self.notified.emit(note)
        return note

    def _on_bell_opened(self) -> None:
        self.bell.set_history(self.log.items)
        self.log.mark_all_read()
        self.bell.set_unread(0)

    def _on_clear(self) -> None:
        self.log.clear()
        self.bell.set_history([])
        self.bell.set_unread(0)

    # ---------------- Máy chủ DSP ----------------

    def on_server_status(self, online: bool, message: str) -> None:
        first_line = message.split("\n", 1)[0].strip()
        if online:
            parts = [p.strip() for p in first_line.split("·")]
            key = (True, parts[1] if len(parts) > 1 else first_line)
        elif first_line.startswith("Chế độ Offline"):
            key = (False, "offline-mode")
        else:
            key = (False, "unreachable")
        if key == self._server_key:
            return
        was_online = bool(self._server_key and self._server_key[0])
        self._server_key = key
        if online:
            self.notify(NOTIFY_SUCCESS, "Đã kết nối máy chủ DSP", message.replace("\n", " · "))
        elif key[1] == "offline-mode":
            self.notify(NOTIFY_INFO, "Đang dùng chế độ Offline", first_line)
        else:
            title = "Mất kết nối máy chủ DSP" if was_online else "Không kết nối được máy chủ DSP"
            self.notify(NOTIFY_ERROR, title, f"{first_line} Đã tự chuyển sang xử lý cục bộ.")

    def on_scan_finished(self, servers: object, err: str) -> None:
        if err:
            self.notify(NOTIFY_ERROR, "Tìm LAN bị lỗi", err)
            return
        found = [s for s in servers if isinstance(s, DiscoveredDspServer)] if isinstance(
            servers, list
        ) else []
        if not found:
            self.notify(
                NOTIFY_WARN,
                "Không tìm thấy máy chủ DSP trong LAN",
                "Kiểm tra backend đã chạy và cùng mạng Wi-Fi (UDP 8781).",
            )
            return
        names = "; ".join(s.display_label for s in found)
        self.notify(NOTIFY_SUCCESS, f"Tìm thấy {len(found)} máy chủ DSP trong LAN", names)

    # ---------------- Gọi LAN / Cloud Relay ----------------

    def on_lan_metrics(self, metrics: object) -> None:
        if not isinstance(metrics, LanCallMetrics):
            return
        if metrics.server_running != self._lan_running:
            self._lan_running = metrics.server_running
            if metrics.server_running:
                self.notify(NOTIFY_INFO, "Đã mở phòng gọi", "Đang chờ Mobile kết nối (Tab 2).")
            else:
                self.notify(NOTIFY_INFO, "Đã đóng phòng gọi", "Phòng gọi Tab 2 đã dừng.")
        was_connected, old_platform, old_addr = self._lan_peer
        if metrics.connected and not was_connected:
            device = metrics.peer_platform or "Thiết bị Mobile"
            self.notify(
                NOTIFY_SUCCESS,
                "Mobile đã kết nối cuộc gọi",
                f"{device} ({metrics.peer_address or 'không rõ địa chỉ'}) — cuộc gọi đang hoạt động.",
            )
        elif was_connected and not metrics.connected:
            if metrics.last_left_network_lost:
                self.notify(
                    NOTIFY_WARN,
                    "Thiết bị bị mất kết nối mạng",
                    f"{old_platform or 'Thiết bị'} không còn tín hiệu nên máy chủ đã loại khỏi phòng. "
                    "Phòng vẫn mở: họ có thể vào lại bằng cùng mã phòng.",
                )
            else:
                self.notify(
                    NOTIFY_WARN,
                    "Mobile đã rời cuộc gọi",
                    f"{old_platform or 'Thiết bị Mobile'} ({old_addr}) đã ngắt kết nối.",
                )
        elif was_connected and metrics.connected:
            self._notify_room_changes(metrics)
        self._lan_peer = (metrics.connected, metrics.peer_platform, metrics.peer_address)
        self._room_peers = (
            {p.peer_id: p.display_name for p in metrics.remote_peers} if metrics.connected else {}
        )

    def _notify_room_changes(self, metrics: LanCallMetrics) -> None:
        """Phòng nhiều người: báo từng thiết bị vào thêm / rời đi / mất mạng (không tính người đầu & cuối)."""
        current = {p.peer_id: p.display_name for p in metrics.remote_peers}
        total = len(current) + 1
        for pid in current.keys() - self._room_peers.keys():
            self.notify(
                NOTIFY_SUCCESS,
                f"{current[pid]} đã vào phòng",
                f"Phòng hiện có {total}/{CLOUD_ROOM_CAPACITY} thiết bị.",
            )
        for pid in self._room_peers.keys() - current.keys():
            name = self._room_peers[pid]
            if metrics.last_left_peer_id == pid and metrics.last_left_network_lost:
                self.notify(
                    NOTIFY_WARN,
                    f"{name} bị mất kết nối mạng",
                    "Máy chủ đã loại thiết bị này vì không còn nhận được tín hiệu. Họ có thể vào lại "
                    f"bằng cùng mã phòng; {total} thiết bị còn lại vẫn gọi bình thường.",
                )
            else:
                self.notify(
                    NOTIFY_INFO, f"{name} đã rời phòng", f"Còn {total} thiết bị trong phòng."
                )

    # ---------------- Stream 16 ms ----------------

    def on_stream_metrics(self, metrics: object) -> None:
        if not isinstance(metrics, LiveStreamMetrics):
            return
        origin = metrics.execution_origin
        if metrics.running and not self._stream_running:
            self.notify(NOTIFY_INFO, "Đã bắt đầu stream 16 ms", "Tab 3 đang kết nối xử lý...")
        elif not metrics.running and self._stream_running:
            self.notify(NOTIFY_INFO, "Đã dừng stream 16 ms", "Loa và micro của Tab 3 đã dừng.")
        elif metrics.running and origin and origin != self._stream_origin:
            if origin.startswith("Offline") and self._stream_origin.startswith("Cloud"):
                self.notify(
                    NOTIFY_WARN,
                    "Stream mất kết nối máy chủ",
                    f"Đã tự chuyển sang xử lý cục bộ: {origin}.",
                )
            elif origin.startswith("Cloud"):
                self.notify(NOTIFY_SUCCESS, "Stream đã kết nối máy chủ", origin)
            elif origin.startswith("Offline"):
                self.notify(NOTIFY_INFO, "Stream đang xử lý cục bộ", origin)
        self._stream_running = metrics.running
        if metrics.running and origin and not origin.startswith("Đang"):
            self._stream_origin = origin
        elif not metrics.running:
            self._stream_origin = ""

    # ---------------- Thiết bị âm thanh ----------------

    def set_audio_baseline(
        self, inputs: list[AudioDeviceInfo], outputs: list[AudioDeviceInfo]
    ) -> None:
        self._inputs = _device_names(inputs)
        self._outputs = _device_names(outputs)

    def on_devices_refreshed(self, inputs: object, outputs: object) -> None:
        if not isinstance(inputs, list) or not isinstance(outputs, list):
            return
        new_in, new_out = _device_names(inputs), _device_names(outputs)
        if self._inputs is None or self._outputs is None:
            self._inputs, self._outputs = new_in, new_out
            return
        added = [f"🎤 {n}" for n in sorted(new_in - self._inputs)]
        added += [f"🔊 {n}" for n in sorted(new_out - self._outputs)]
        removed = [f"🎤 {n}" for n in sorted(self._inputs - new_in)]
        removed += [f"🔊 {n}" for n in sorted(self._outputs - new_out)]
        self._inputs, self._outputs = new_in, new_out
        if added:
            self.notify(NOTIFY_SUCCESS, "Đã nhận thiết bị âm thanh mới", "; ".join(added))
        if removed:
            self.notify(NOTIFY_WARN, "Thiết bị âm thanh đã bị rút", "; ".join(removed))
        if not added and not removed:
            self.notify(NOTIFY_INFO, "Không có thiết bị âm thanh mới", "Danh sách Micro/Loa không đổi.")

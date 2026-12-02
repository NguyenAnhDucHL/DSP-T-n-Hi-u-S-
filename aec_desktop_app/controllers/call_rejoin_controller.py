"""Tầng Controller — Tự vào lại phòng Cloud sau khi mất mạng (hẹn giờ trên Qt, thử kết nối ở luồng nền).

Mỗi lần thử gọi `start_fn(config)` (chính là `LanCallService.start`) trong `RejoinAttemptWorker(QThread)`
nên giao diện không bị đứng khi chờ mở WebSocket. Kết quả và tiến trình được báo qua Signal để
`LanCallController` cập nhật giao diện và trung tâm thông báo.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from models.lan_call_models import LanCallConfig
from models.notification_models import NOTIFY_ERROR, NOTIFY_SUCCESS, NOTIFY_WARN
from PyQt5.QtCore import (
    QCoreApplication,
    QElapsedTimer,
    QObject,
    QThread,
    QTimer,
    pyqtSignal,
)
from services.call_rejoin import (
    ACTION_CREATE,
    NETWORK_ERROR,
    CloudRejoinPolicy,
    RejoinDecision,
)
from services.cloud_call_transport import CloudRoomJoinError


def room_label(cfg: LanCallConfig) -> str:
    """Tên phòng để hiển thị: `#MÃ` (Cloud) hoặc `LAN ip:cổng` (vào phòng LAN của máy khác)."""
    if cfg.transport_mode == "lan_join":
        return f"LAN {cfg.lan_join_host}:{cfg.lan_join_port}"
    return f"#{cfg.cloud_room_id}"


class RejoinAttemptWorker(QThread):
    """Một lần thử vào lại phòng ở luồng nền; trả về mã lỗi rỗng nếu thành công."""

    done = pyqtSignal(int, str, str)  # (mã lần thử, mã lỗi, thông điệp)

    def __init__(self, seq: int, start_fn: Callable[[LanCallConfig], object], cfg: LanCallConfig):
        super().__init__()
        self._seq = seq
        self._start_fn = start_fn
        self._cfg = cfg

    def run(self) -> None:
        try:
            self._start_fn(self._cfg)
            self.done.emit(self._seq, "", "")
        except CloudRoomJoinError as exc:
            self.done.emit(self._seq, exc.code, str(exc))
        except Exception as exc:
            self.done.emit(self._seq, NETWORK_ERROR, str(exc))


class CloudRejoinCoordinator(QObject):
    """Điều phối chuỗi lần thử vào lại phòng: hẹn giờ, chạy worker, quyết định bước kế tiếp."""

    # Không đặt tên `event`: trùng QObject.event() mà Qt gọi cho mọi sự kiện -> sập ứng dụng
    notice = pyqtSignal(str, str, str)  # (mức, tiêu đề, nội dung) — sự kiện quan trọng, hiện thành thông báo
    progress = pyqtSignal(str)  # Tiến trình từng lần thử — chỉ hiện ở dòng trạng thái Tab 2
    rejoined = pyqtSignal(str)  # mã phòng
    gave_up = pyqtSignal(str)  # lý do

    def __init__(
        self,
        start_fn: Callable[[LanCallConfig], object],
        policy_factory: Callable[[], CloudRejoinPolicy] = CloudRejoinPolicy,
    ) -> None:
        super().__init__()
        self._start_fn = start_fn
        self._policy_factory = policy_factory
        self._policy: CloudRejoinPolicy | None = None
        self._cfg: LanCallConfig | None = None
        self._seq = 0
        self._worker: RejoinAttemptWorker | None = None
        # Giữ tham chiếu tới khi luồng KẾT THÚC HẲN (finished): hủy QThread đang chạy làm Qt dừng cả app
        self._alive_workers: list[RejoinAttemptWorker] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._run_attempt)
        self._pending: RejoinDecision | None = None

    @property
    def active(self) -> bool:
        return self._policy is not None

    def begin(self, cfg: LanCallConfig, reason: str) -> None:
        self.cancel()
        self._cfg = replace(cfg)
        self._policy = self._policy_factory()
        first = self._policy.first()
        self.notice.emit(
            NOTIFY_WARN,
            "Mất kết nối mạng — đang tự vào lại phòng",
            f"{reason}\nSẽ thử vào lại phòng {room_label(cfg)} tối đa {first.max_attempts} lần "
            f"trong khoảng {self._policy.total_wait_s:.0f} giây.",
        )
        self._schedule(first)

    def cancel(self) -> None:
        self._seq += 1  # Bỏ qua kết quả của lần thử đang chạy dở
        self._timer.stop()
        self._policy = None
        self._pending = None

    def shutdown(self, timeout_ms: int = 8000) -> None:
        """Hủy chuỗi thử và chờ lần thử đang chạy kết thúc (gọi khi đóng cửa sổ)."""
        self.cancel()
        for worker in list(self._alive_workers):
            worker.wait(timeout_ms)

    def _schedule(self, decision: RejoinDecision) -> None:
        self._pending = decision
        self._timer.start(int(decision.delay_s * 1000))

    def _run_attempt(self) -> None:
        decision, cfg = self._pending, self._cfg
        if decision is None or cfg is None or self._policy is None:
            return
        attempt_cfg = replace(cfg, cloud_room_action=decision.action)
        verb = "mở lại" if decision.action == ACTION_CREATE else "vào lại"
        self.progress.emit(
            f"Đang {verb} phòng {room_label(cfg)} (lần {decision.attempt}/{decision.max_attempts})..."
        )
        worker = RejoinAttemptWorker(self._seq, self._start_fn, attempt_cfg)
        worker.done.connect(self._on_attempt_done)
        worker.finished.connect(lambda w=worker: self._release_worker(w))
        self._worker = worker
        self._alive_workers.append(worker)
        worker.start()

    def _release_worker(self, worker: RejoinAttemptWorker) -> None:
        if worker in self._alive_workers:
            self._alive_workers.remove(worker)
        worker.deleteLater()

    def _on_attempt_done(self, seq: int, code: str, message: str) -> None:
        self._worker = None
        if seq != self._seq or self._policy is None or self._cfg is None:
            return
        room = room_label(self._cfg)
        if not code:
            self._policy = None
            self.notice.emit(NOTIFY_SUCCESS, "Đã vào lại phòng", f"Đã kết nối lại phòng {room}.")
            self.rejoined.emit(room)
            return
        decision = self._policy.after_failure(code)
        if decision.should_stop:
            self._policy = None
            reason = (
                f"Không vào lại được phòng {room} sau {decision.max_attempts} lần thử: {message}"
            )
            self.notice.emit(NOTIFY_ERROR, "Không vào lại được phòng", reason)
            self.gave_up.emit(reason)
            return
        hint = {
            "room_full": "phòng đang đầy (có thể do kết nối cũ của máy này chưa được máy chủ dọn)",
            "room_not_found": "phòng đã trống, sẽ mở lại với cùng mã",
        }.get(code, "chưa có mạng")
        self.progress.emit(
            f"Chưa vào lại được phòng {room}: {hint}. Thử lại sau {decision.delay_s:.0f} s "
            f"(lần {decision.attempt}/{decision.max_attempts})."
        )
        self._schedule(decision)

    def wait_until_idle(self, timeout_ms: int = 10000) -> None:
        """Chờ tới khi không còn lần thử nào đang chờ/đang chạy (dùng cho kiểm thử tự động)."""
        timer = QElapsedTimer()
        timer.start()
        while (
            self._policy is not None or self._worker is not None or self._alive_workers
        ) and timer.elapsed() < timeout_ms:
            QCoreApplication.processEvents()
            QThread.msleep(10)

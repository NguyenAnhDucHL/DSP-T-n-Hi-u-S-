"""Tầng Service — Chính sách tự vào lại phòng Cloud sau khi chính máy này mất mạng (không import PyQt5).

Khi Wi-Fi/4G chập chờn, máy chủ chưa biết ngay là ta đã rớt: kết nối cũ có thể còn "treo" trên
máy chủ tới `DEFAULT_PEER_IDLE_TIMEOUT_S` = 12 s (aec_dsp_backend/streaming/call_relay.py).
Vì vậy:
- Luôn thử **vào lại** (`join`) trước: phòng thường vẫn còn người khác.
- Máy chủ báo `room_not_found` (phòng đã trống, ví dụ máy chủ khởi động lại) thì **mở lại** (`create`)
  đúng mã phòng cũ để người khác có thể vào lại.
- `room_full` thường do chính kết nối treo của ta còn giữ chỗ: chờ rồi thử lại.
- Tổng thời gian chờ (~58 s) dài hơn 12 s để máy chủ kịp dọn kết nối treo.
"""

from __future__ import annotations

from dataclasses import dataclass

REJOIN_DELAYS_S: tuple[float, ...] = (1.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 15.0)

ACTION_JOIN = "join"
ACTION_CREATE = "create"
ACTION_STOP = "stop"
NETWORK_ERROR = "network"


@dataclass(frozen=True)
class RejoinDecision:
    """Bước tiếp theo: hành động gửi lên máy chủ, chờ bao lâu, đang là lần thử thứ mấy."""

    action: str
    delay_s: float
    attempt: int
    max_attempts: int

    @property
    def should_stop(self) -> bool:
        return self.action == ACTION_STOP


class CloudRejoinPolicy:
    """Quyết định lần thử kế tiếp dựa trên mã lỗi máy chủ trả về ở lần trước."""

    def __init__(self, delays_s: tuple[float, ...] = REJOIN_DELAYS_S) -> None:
        if not delays_s:
            raise ValueError("Cần ít nhất một khoảng chờ để thử vào lại phòng.")
        self._delays = tuple(max(0.0, float(d)) for d in delays_s)
        self._attempt = 0

    @property
    def max_attempts(self) -> int:
        return len(self._delays)

    @property
    def total_wait_s(self) -> float:
        return sum(self._delays)

    def first(self) -> RejoinDecision:
        self._attempt = 1
        return RejoinDecision(ACTION_JOIN, self._delays[0], 1, self.max_attempts)

    def after_failure(self, error_code: str) -> RejoinDecision:
        if self._attempt >= self.max_attempts:
            return RejoinDecision(ACTION_STOP, 0.0, self._attempt, self.max_attempts)
        self._attempt += 1
        action = ACTION_CREATE if error_code == "room_not_found" else ACTION_JOIN
        return RejoinDecision(
            action, self._delays[self._attempt - 1], self._attempt, self.max_attempts
        )

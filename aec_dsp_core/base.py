"""Lớp cơ sở trừu tượng dùng chung cho các bộ lọc thích nghi (`aec_dsp_core/base.py`).

Theo chuẩn `common/base.py` của `django-crm`: mọi bộ lọc thích nghi mới bắt buộc kế thừa
từ `BaseAdaptiveFilter` theo một chiều phụ thuộc duy nhất (`filters/* -> base.py`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from aec_dsp_core.constants import DEFAULT_DTD_THRESHOLD, DEFAULT_FILTER_LENGTH


class BaseAdaptiveFilter(ABC):
    """Giao diện chuẩn cho mọi bộ lọc thích nghi tuyến tính trong hệ thống AEC."""

    def __init__(
        self,
        filter_length: int = DEFAULT_FILTER_LENGTH,
        step_size: float = 0.25,
    ) -> None:
        self.filter_length = int(filter_length)
        self.step_size = float(step_size)
        self._weights = np.zeros(self.filter_length, dtype=np.float64)

    @property
    def weights(self) -> np.ndarray:
        """Trả về bản sao bộ trọng số đáp ứng xung FIR hiện tại."""
        return self._weights.copy()

    @abstractmethod
    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = DEFAULT_DTD_THRESHOLD,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Chạy bộ lọc thích nghi và trả về `(e_out, y_hat, dtd_mask, weights)`."""

    @abstractmethod
    def reset(self) -> None:
        """Đưa bộ trọng số và bộ đệm bên trong về trạng thái ban đầu (`0.0`)."""
        self._weights.fill(0.0)

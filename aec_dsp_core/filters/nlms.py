"""Bộ lọc thích nghi miền thời gian NLMS (`filters/nlms.py`)."""

from __future__ import annotations

import numpy as np

from aec_dsp_core.base import BaseAdaptiveFilter
from aec_dsp_core.constants import DEFAULT_DTD_THRESHOLD, DEFAULT_FILTER_LENGTH
from aec_dsp_core.processors.preprocessing import GeigelDTD


class NLMSFilter(BaseAdaptiveFilter):
    """Bộ lọc thích nghi miền thời gian NLMS tích hợp Geigel DTD."""

    def __init__(
        self,
        filter_length: int = DEFAULT_FILTER_LENGTH,
        step_size: float = 0.25,
        eps: float = 1e-6,
    ) -> None:
        super().__init__(filter_length=filter_length, step_size=step_size)
        self.eps = float(eps)
        self.x_buf = np.zeros(self.filter_length, dtype=np.float64)

    def reset(self) -> None:
        """Xóa sạch trọng số và bộ đệm trễ tham chiếu."""
        super().reset()
        self.x_buf.fill(0.0)

    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = DEFAULT_DTD_THRESHOLD,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Cập nhật thích nghi từng mẫu theo công thức NLMS chuẩn hóa."""
        n_samples = len(d_mic)
        e_out = np.zeros(n_samples, dtype=np.float64)
        y_hat_arr = np.zeros(n_samples, dtype=np.float64)
        dtd_mask = np.zeros(n_samples, dtype=bool)

        dtd = GeigelDTD(threshold=dtd_threshold)
        w = self._weights
        x_buf = self.x_buf

        for n in range(n_samples):
            x_buf[1:] = x_buf[:-1]
            x_buf[0] = x_far[n]

            y_hat = float(np.dot(w, x_buf))
            y_hat_arr[n] = y_hat
            e = float(d_mic[n]) - y_hat
            e_out[n] = e

            far_peak = float(np.max(np.abs(x_buf)))
            if enable_dtd and dtd.is_double_talk(float(d_mic[n]), far_peak):
                dtd_mask[n] = True
                continue

            energy = float(np.dot(x_buf, x_buf)) + self.eps
            if far_peak > 1e-5:
                w += (self.step_size / energy) * e * x_buf

        return e_out, y_hat_arr, dtd_mask, self.weights

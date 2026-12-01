"""Các khối tiền xử lý tín hiệu âm thanh và phát hiện nói đè (`processors/preprocessing.py`)."""

from __future__ import annotations

import numpy as np
from scipy import signal

from aec_dsp_core.constants import (
    DEFAULT_DTD_THRESHOLD,
    DEFAULT_HIGHPASS_CUTOFF_HZ,
    DEFAULT_MAX_DELAY_MS,
    DEFAULT_SAMPLE_RATE,
)


def align_reference(x_far: np.ndarray, delay_samples: int) -> np.ndarray:
    """Dịch phải tín hiệu loa tham chiếu theo `delay_samples` để đồng bộ nhân quả với micro."""
    if delay_samples <= 0:
        return x_far.copy()
    aligned = np.zeros_like(x_far)
    if delay_samples < len(x_far):
        aligned[delay_samples:] = x_far[:-delay_samples]
    return aligned


class ButterworthHighPass:
    """Bộ lọc thông cao Butterworth bậc 2 loại bỏ thành phần DC và ù rung tần số thấp."""

    def __init__(
        self,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        cutoff_hz: float = DEFAULT_HIGHPASS_CUTOFF_HZ,
        order: int = 2,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.cutoff_hz = float(cutoff_hz)
        self.order = int(order)
        self._sos = self._design_filter()

    def _design_filter(self) -> np.ndarray | None:
        if self.cutoff_hz <= 0 or self.cutoff_hz >= self.sample_rate * 0.45:
            return None
        return signal.butter(
            self.order,
            self.cutoff_hz,
            btype="highpass",
            fs=self.sample_rate,
            output="sos",
        )

    def filter(self, x: np.ndarray) -> np.ndarray:
        """Áp dụng bộ lọc thông cao lên mảng tín hiệu 1 chiều."""
        x_arr = np.asarray(x, dtype=np.float64)
        if self._sos is None or len(x_arr) < 16:
            return x_arr.copy()
        return np.asarray(signal.sosfilt(self._sos, x_arr), dtype=np.float64)


class DelayEstimator:
    """Bộ ước lượng độ trễ truyền âm Loa–Micro bằng tương quan chéo FFT."""

    def __init__(
        self,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        max_delay_ms: float = DEFAULT_MAX_DELAY_MS,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.max_delay_ms = float(max_delay_ms)
        self.max_lag = int(self.sample_rate * self.max_delay_ms / 1000.0)

    def estimate(self, x_far: np.ndarray, d_mic: np.ndarray) -> int:
        """Ước lượng độ trễ nhân quả (số mẫu) của `d_mic` so với `x_far`."""
        n = min(len(x_far), len(d_mic), self.sample_rate * 4)
        if n < 64:
            return 0
        x_seg = x_far[:n] - np.mean(x_far[:n])
        d_seg = d_mic[:n] - np.mean(d_mic[:n])
        if np.max(np.abs(x_seg)) < 1e-9 or np.max(np.abs(d_seg)) < 1e-9:
            return 0

        corr = signal.correlate(d_seg, x_seg, mode="full", method="fft")
        lags = signal.correlation_lags(n, n, mode="full")
        mask = (lags >= 0) & (lags <= self.max_lag)
        if not np.any(mask):
            return 0

        valid_corr = np.abs(corr[mask])
        valid_lags = lags[mask]
        best_idx = int(np.argmax(valid_corr))
        return int(valid_lags[best_idx])


class GeigelDTD:
    """Bộ phát hiện nói đè Geigel (Double-Talk Detector)."""

    def __init__(self, threshold: float = DEFAULT_DTD_THRESHOLD) -> None:
        self.threshold = float(threshold)

    def is_double_talk(self, mic_val: float, far_peak: float) -> bool:
        """Trả về `True` nếu biên độ micro vượt ngưỡng so với biên độ đỉnh loa tham chiếu."""
        return (far_peak > 1e-4) and (abs(mic_val) > self.threshold * far_peak)

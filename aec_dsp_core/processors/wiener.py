"""Bộ hậu lọc phi tuyến Wiener trên miền STFT (`processors/wiener.py`)."""

from __future__ import annotations

import numpy as np
from scipy import signal

from aec_dsp_core.constants import DEFAULT_SAMPLE_RATE, STFT_FRAME_SIZE, STFT_HOP_SIZE


class WienerResidualSuppressor:
    """Bộ hậu lọc phi tuyến dập tiếng vang dư trên miền STFT theo độ lợi Wiener."""

    def __init__(
        self,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        alpha: float = 0.90,
        g_min: float = 0.08,
        nperseg: int = STFT_FRAME_SIZE,
        noverlap: int = STFT_HOP_SIZE,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.alpha = float(alpha)
        self.g_min = float(g_min)
        self.nperseg = int(nperseg)
        self.noverlap = int(noverlap)

    def suppress(self, e_out: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        """Giảm nhiễu và tiếng vang dư phi tuyến từ tín hiệu lỗi tuyến tính `e_out`."""
        if len(e_out) < self.nperseg:
            return e_out.copy()

        _, _, e_stft = signal.stft(
            e_out, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        _, _, y_stft = signal.stft(
            y_hat, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )

        p_e = np.abs(e_stft) ** 2 + 1e-12
        p_y = np.abs(y_stft) ** 2
        gain = np.maximum(self.g_min, 1.0 - self.alpha * (p_y / (p_e + p_y)))

        for t in range(1, gain.shape[1]):
            gain[:, t] = 0.4 * gain[:, t - 1] + 0.6 * gain[:, t]

        _, cleaned = signal.istft(
            e_stft * gain, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        cleaned_arr = np.asarray(cleaned, dtype=np.float64)
        if len(cleaned_arr) >= len(e_out):
            return cleaned_arr[: len(e_out)]
        out = e_out.copy()
        out[: len(cleaned_arr)] = cleaned_arr
        return out

"""Các khối xử lý tín hiệu số (DSP) bổ trợ cho tầng Service.

Bao gồm:
- ButterworthHighPass: Tiền lọc thông cao (< 85 Hz).
- DelayEstimator & align_reference: Căn trễ bằng tương quan chéo FFT.
- GeigelDTD: Phát hiện nói đè (Double-Talk Detector).
- WienerResidualSuppressor: Hậu lọc phi tuyến miền STFT.
- compute_erle_db: Đo chỉ số ERLE (dB) theo chuẩn ITU-T G.168.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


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

    def __init__(self, sample_rate: int = 16000, cutoff_hz: float = 85.0, order: int = 2) -> None:
        self.sample_rate = sample_rate
        self.cutoff_hz = float(cutoff_hz)
        self.order = order
        self._sos = self._design_filter()

    def _design_filter(self) -> np.ndarray | None:
        if self.cutoff_hz <= 0 or self.cutoff_hz >= self.sample_rate * 0.45:
            return None
        return signal.butter(
            self.order, self.cutoff_hz, btype="highpass", fs=self.sample_rate, output="sos"
        )

    def filter(self, x: np.ndarray) -> np.ndarray:
        """Áp dụng bộ lọc thông cao lên mảng tín hiệu 1 chiều."""
        x_arr = np.asarray(x, dtype=np.float64)
        if self._sos is None or len(x_arr) < 16:
            return x_arr.copy()
        return np.asarray(signal.sosfilt(self._sos, x_arr), dtype=np.float64)


class DelayEstimator:
    """Bộ ước lượng độ trễ truyền âm Loa–Micro bằng tương quan chéo FFT."""

    def __init__(self, sample_rate: int = 16000, max_delay_ms: float = 150.0) -> None:
        self.sample_rate = sample_rate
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

    def __init__(self, threshold: float = 0.85) -> None:
        self.threshold = float(threshold)

    def is_double_talk(self, mic_val: float, far_peak: float) -> bool:
        """Trả về True nếu biên độ micro vượt ngưỡng so với biên độ đỉnh loa tham chiếu."""
        return (far_peak > 1e-4) and (abs(mic_val) > self.threshold * far_peak)


class WienerResidualSuppressor:
    """Bộ hậu lọc phi tuyến dập tiếng vang dư trên miền STFT theo độ lợi Wiener."""

    def __init__(
        self,
        sample_rate: int = 16000,
        alpha: float = 0.90,
        g_min: float = 0.08,
        nperseg: int = 512,
        noverlap: int = 256,
    ) -> None:
        self.sample_rate = sample_rate
        self.alpha = float(alpha)
        self.g_min = float(g_min)
        self.nperseg = nperseg
        self.noverlap = noverlap

    def suppress(self, e_out: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        """Giảm nhiễu và tiếng vang dư phi tuyến từ tín hiệu lỗi tuyến tính `e_out`."""
        if len(e_out) < self.nperseg:
            return e_out.copy()

        _, _, E_stft = signal.stft(
            e_out, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        _, _, Y_stft = signal.stft(
            y_hat, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )

        p_e = np.abs(E_stft) ** 2 + 1e-12
        p_y = np.abs(Y_stft) ** 2
        gain = np.maximum(self.g_min, 1.0 - self.alpha * (p_y / (p_e + p_y)))

        for t in range(1, gain.shape[1]):
            gain[:, t] = 0.4 * gain[:, t - 1] + 0.6 * gain[:, t]

        _, cleaned = signal.istft(
            E_stft * gain, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        cleaned_arr = np.asarray(cleaned, dtype=np.float64)
        if len(cleaned_arr) >= len(e_out):
            return cleaned_arr[: len(e_out)]
        out = e_out.copy()
        out[: len(cleaned_arr)] = cleaned_arr
        return out


def compute_erle_db(
    d_mic: np.ndarray, e_out: np.ndarray, active_mask: np.ndarray | None = None
) -> float:
    """Tính chỉ số suy giảm tiếng vang ERLE (dB) = 10 * log10(E[d^2] / E[e^2])."""
    eps = 1e-12
    if active_mask is not None and np.any(active_mask):
        d_sel = d_mic[active_mask]
        e_sel = e_out[active_mask]
    else:
        d_sel = d_mic
        e_sel = e_out

    p_in = float(np.mean(d_sel ** 2)) + eps
    p_out = float(np.mean(e_sel ** 2)) + eps
    return float(10.0 * np.log10(p_in / p_out))

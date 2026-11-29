"""Time-delay estimation and buffer alignment module using FFT cross-correlation.

Adheres to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


def align_reference(x_far: np.ndarray, delay_samples: int) -> np.ndarray:
    """Shift the reference signal rightward by `delay_samples`.

    Aligns loudspeaker reference samples with the causal microphone arrival.

    Parameters
    ----------
    x_far : np.ndarray
        Far-end reference array.
    delay_samples : int
        Number of samples to advance the delay buffer.

    Returns
    -------
    aligned : np.ndarray
        Time-shifted reference signal.
    """
    if delay_samples <= 0:
        return x_far.copy()
    aligned = np.zeros_like(x_far)
    if delay_samples < len(x_far):
        aligned[delay_samples:] = x_far[:-delay_samples]
    return aligned


class DelayEstimator:
    """Acoustic path bulk delay estimator based on FFT cross-correlation.

    Estimates the bulk propagation delay between speaker playback and microphone
    capture, enabling adaptive FIR filter coefficients to focus on the active
    room impulse response (RIR) rather than wasting taps on pure propagation latency.

    Parameters
    ----------
    sample_rate : int, default=16000
        Sampling frequency in Hertz.
    max_delay_ms : float, default=150.0
        Maximum plausible acoustic delay in milliseconds.
    """

    def __init__(self, sample_rate: int = 16000, max_delay_ms: float = 150.0) -> None:
        self.sample_rate = int(sample_rate)
        self.max_delay_ms = float(max_delay_ms)
        self.max_lag = int(self.sample_rate * self.max_delay_ms / 1000.0)

    def estimate(self, x_far: np.ndarray, d_mic: np.ndarray) -> int:
        """Estimate causal lag in samples of `d_mic` relative to `x_far`.

        Parameters
        ----------
        x_far : np.ndarray
            Loudspeaker reference signal.
        d_mic : np.ndarray
            Microphone input signal.

        Returns
        -------
        delay_samples : int
            Best estimated positive delay in samples.
        """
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


def estimate_delay_samples(
    x_far: np.ndarray, d_mic: np.ndarray, sample_rate: int, max_delay_ms: float = 150.0
) -> int:
    """Functional convenience wrapper for delay estimation."""
    est = DelayEstimator(sample_rate=sample_rate, max_delay_ms=max_delay_ms)
    return est.estimate(x_far, d_mic)

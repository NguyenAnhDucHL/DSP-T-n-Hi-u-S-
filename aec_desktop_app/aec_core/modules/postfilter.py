"""Nonlinear residual echo suppression post-filter via STFT Wiener gain.

Adheres to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


class WienerResidualSuppressor:
    """Frequency-domain nonlinear post-filter for residual echo suppression.

    Applies a Wiener-like spectral gain attenuation in the STFT domain to extinguish
    residual acoustic echoes, nonlinear speaker harmonic distortion, and room mode
    reflections that linear adaptive filters cannot completely eliminate.

    Parameters
    ----------
    sample_rate : int, default=16000
        Audio sampling rate in Hertz.
    alpha : float, default=0.90
        Echo over-subtraction factor.
    g_min : float, default=0.08
        Minimum gain floor (approx. -22 dB) to preserve natural near-end speech timbre.
    nperseg : int, default=512
        Length of each STFT segment.
    noverlap : int, default=256
        Number of overlapping points between adjacent STFT segments.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        alpha: float = 0.90,
        g_min: float = 0.08,
        nperseg: int = 512,
        noverlap: int = 256,
    ) -> None:
        self.sample_rate = int(sample_rate)
        self.alpha = float(alpha)
        self.g_min = float(g_min)
        self.nperseg = int(nperseg)
        self.noverlap = int(noverlap)

    def suppress(self, e_out: np.ndarray, y_hat: np.ndarray) -> np.ndarray:
        """Apply spectral gain suppression on the linear error signal.

        Parameters
        ----------
        e_out : np.ndarray
            Linear filter error output array (before post-filtering).
        y_hat : np.ndarray
            Estimated echo signal from the adaptive filter.

        Returns
        -------
        cleaned : np.ndarray
            Post-filtered audio waveform.
        """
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

        # Temporal smoothing to minimize musical noise artifacts
        for t in range(1, gain.shape[1]):
            gain[:, t] = 0.4 * gain[:, t - 1] + 0.6 * gain[:, t]

        _, cleaned = signal.istft(
            E_stft * gain, fs=self.sample_rate, nperseg=self.nperseg, noverlap=self.noverlap
        )
        if len(cleaned) >= len(e_out):
            return cleaned[: len(e_out)]
        out = e_out.copy()
        out[: len(cleaned)] = cleaned
        return out


def apply_wiener_postfilter(
    e_out: np.ndarray, y_hat: np.ndarray, sample_rate: int, alpha: float = 0.90, g_min: float = 0.08
) -> np.ndarray:
    """Functional convenience wrapper for Wiener post-filtering."""
    suppressor = WienerResidualSuppressor(sample_rate=sample_rate, alpha=alpha, g_min=g_min)
    return suppressor.suppress(e_out, y_hat)

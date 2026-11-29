"""Normalized Least Mean Squares (NLMS) adaptive filter module with Geigel DTD.

Conforms to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from aec_core.base import BaseAdaptiveFilter
from aec_core.modules.dtd import GeigelDTD


class NLMSFilter(BaseAdaptiveFilter):
    """Normalized Least Mean Squares (NLMS) adaptive filter with integrated Geigel DTD.

    Implements sample-by-sample gradient descent with energy normalization:
        y_hat(n) = w(n)^T * x(n)
        e(n)     = d(n) - y_hat(n)
        w(n+1)   = w(n) + (mu / (||x(n)||^2 + eps)) * e(n) * x(n)

    Weight adaptation is automatically frozen when the Geigel Double-Talk Detector
    flags active near-end speech.

    Parameters
    ----------
    filter_length : int, default=1024
        Number of finite impulse response taps (L).
    step_size : float, default=0.25
        Normalized convergence rate (mu in (0, 1]).
    eps : float, default=1e-6
        Small regularization constant preventing division by zero during silence.
    """

    def __init__(
        self, filter_length: int = 1024, step_size: float = 0.25, eps: float = 1e-6
    ) -> None:
        super().__init__(filter_length=filter_length, step_size=step_size)
        self.eps = float(eps)
        self.x_buf = np.zeros(self.filter_length, dtype=np.float64)

    def reset(self) -> None:
        """Reset filter weights and reference delay buffer."""
        super().reset()
        self.x_buf.fill(0.0)

    def update(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        enable_dtd: bool = True,
        dtd_threshold: float = 0.85,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Process arrays of far-end reference and microphone samples.

        Parameters
        ----------
        x_far : np.ndarray
            Aligned far-end loudspeaker signal.
        d_mic : np.ndarray
            Near-end microphone input signal.
        enable_dtd : bool, default=True
            Whether to freeze adaptation during double-talk.
        dtd_threshold : float, default=0.85
            Geigel threshold ratio.

        Returns
        -------
        e_out : np.ndarray
            Output signal after linear echo cancellation.
        y_hat : np.ndarray
            Synthesized echo estimate.
        dtd_mask : np.ndarray
            Boolean array of double-talk flags.
        weights : np.ndarray
            Copy of final filter taps.
        """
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
            e = d_mic[n] - y_hat
            e_out[n] = e

            far_peak = float(np.max(np.abs(x_buf)))
            is_dt = enable_dtd and dtd.is_double_talk(float(d_mic[n]), far_peak)
            if is_dt:
                dtd_mask[n] = True
                continue

            energy = float(np.dot(x_buf, x_buf)) + self.eps
            if far_peak > 1e-5:
                w += (self.step_size / energy) * e * x_buf

        return e_out, y_hat_arr, dtd_mask, self.weights


def run_nlms(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.25,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Functional convenience wrapper for NLMS filtering."""
    flt = NLMSFilter(filter_length=filter_length, step_size=step_size)
    return flt.update(x_far, d_mic, enable_dtd=enable_dtd, dtd_threshold=dtd_threshold)

"""Pre-filtering module for DC offset and sub-audible low-frequency rumble removal.

Conforms to NumPy/SciPy audio conventions.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


class ButterworthHighPass:
    """Second-order Butterworth high-pass filter.

    Used as the front-end pre-filter to eliminate microphone DC offset and
    sub-audible low-frequency mechanical vibrations (e.g., room air conditioning hum,
    microphone handling noise < 85 Hz).

    Parameters
    ----------
    sample_rate : int, default=16000
        Audio sampling rate in Hertz.
    cutoff_hz : float, default=85.0
        High-pass 3 dB cutoff frequency in Hertz.
    order : int, default=2
        Filter order (2 corresponds to 12 dB/octave roll-off).
    """

    def __init__(self, sample_rate: int = 16000, cutoff_hz: float = 85.0, order: int = 2) -> None:
        self.sample_rate = int(sample_rate)
        self.cutoff_hz = float(cutoff_hz)
        self.order = int(order)
        self._sos = self._design_filter()

    def _design_filter(self) -> np.ndarray | None:
        if self.cutoff_hz <= 0 or self.cutoff_hz >= self.sample_rate * 0.45:
            return None
        return signal.butter(
            self.order, self.cutoff_hz, btype="highpass", fs=self.sample_rate, output="sos"
        )

    def filter(self, x: np.ndarray) -> np.ndarray:
        """Apply high-pass filtering along the signal array.

        Parameters
        ----------
        x : np.ndarray
            Input 1D audio waveform.

        Returns
        -------
        filtered_x : np.ndarray
            High-pass filtered audio array.
        """
        x_arr = np.asarray(x, dtype=np.float64)
        if self._sos is None or len(x_arr) < 16:
            return x_arr.copy()
        return signal.sosfilt(self._sos, x_arr)


def apply_highpass(sig: np.ndarray, sample_rate: int, cutoff_hz: float = 85.0) -> np.ndarray:
    """Functional convenience wrapper for Butterworth high-pass filtering."""
    flt = ButterworthHighPass(sample_rate=sample_rate, cutoff_hz=cutoff_hz)
    return flt.filter(sig)

"""Evaluation metrics for Acoustic Echo Cancellation.

Adheres to IEEE/ITU-T and librosa/pyroomacoustics conventions.
"""

from __future__ import annotations

import numpy as np


def compute_erle_db(
    d_mic: np.ndarray, e_out: np.ndarray, active_mask: np.ndarray | None = None
) -> float:
    """Compute Echo Return Loss Enhancement (ERLE) in decibels (dB).

    Defined by ITU-T Recommendation G.168 as:
        ERLE (dB) = 10 * log10( E[d(n)^2] / E[e(n)^2] )

    Measured during single-talk far-end periods where only echo (no near-end speech)
    is present at the microphone.

    Parameters
    ----------
    d_mic : np.ndarray
        Microphone signal with acoustic echo.
    e_out : np.ndarray
        AEC output signal after echo cancellation.
    active_mask : np.ndarray or None, default=None
        Optional boolean array selecting single-talk frames for evaluation.

    Returns
    -------
    erle_db : float
        Calculated ERLE metric in dB. Higher values indicate superior echo suppression.
    """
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

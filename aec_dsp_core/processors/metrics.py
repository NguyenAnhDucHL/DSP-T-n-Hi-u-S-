"""Các hàm đo lường chất lượng tín hiệu âm thanh & chỉ số ERLE (`processors/metrics.py`)."""

from __future__ import annotations

import numpy as np


def rms_db(samples: np.ndarray, floor_db: float = -60.0) -> float:
    """Tính mức năng lượng RMS quy đổi sang dBFS."""
    if len(samples) == 0:
        return floor_db
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    if rms <= 1e-6:
        return floor_db
    return float(max(floor_db, 20.0 * np.log10(rms)))


def compute_erle_db(
    d_mic: np.ndarray,
    e_out: np.ndarray,
    active_mask: np.ndarray | None = None,
) -> float:
    """Tính chỉ số suy giảm tiếng vang ERLE (dB) = 10 * log10(E[d^2] / E[e^2])."""
    eps = 1e-12
    if active_mask is not None and np.any(active_mask):
        d_sel = d_mic[active_mask]
        e_sel = e_out[active_mask]
    else:
        d_sel = d_mic
        e_sel = e_out

    p_in = float(np.mean(d_sel**2)) + eps
    p_out = float(np.mean(e_sel**2)) + eps
    return float(10.0 * np.log10(p_in / p_out))


def compute_erle_curve_db(
    d_mic: np.ndarray,
    e_out: np.ndarray,
    *,
    num_points: int = 48,
) -> list[float]:
    """Tính đường cong hội tụ ERLE(t) dạng thu gọn (~48 điểm) để vẽ biểu đồ nhẹ."""
    n = min(len(d_mic), len(e_out))
    if n < 32 or num_points <= 0:
        return []
    win = max(16, n // num_points)
    eps = 1e-12
    curve: list[float] = []
    for start in range(0, n, win):
        end = min(n, start + win)
        if end - start < 8:
            break
        p_in = float(np.mean(d_mic[start:end] ** 2)) + eps
        p_out = float(np.mean(e_out[start:end] ** 2)) + eps
        val = float(np.clip(10.0 * np.log10(p_in / p_out), -10.0, 50.0))
        curve.append(round(val, 2))
        if len(curve) >= num_points:
            break
    return curve

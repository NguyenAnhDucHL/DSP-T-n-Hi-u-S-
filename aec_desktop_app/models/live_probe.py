"""Tầng Model — Chuẩn bị tín hiệu phát ra loa cho chế độ Thu & Khử vang Live (không import PyQt5).

Tín hiệu loa x(n) có thể là âm mẫu tổng hợp, giọng người dùng vừa ghi âm, hoặc một file WAV.
"""

from __future__ import annotations

import numpy as np

PROBE_SYNTHETIC = "synthetic"
PROBE_VOICE = "voice"
PROBE_WAV = "wav"

LIVE_DURATIONS_S: tuple[float, ...] = (4.0, 8.0, 12.0, 20.0)
PROBE_PEAK = 0.6  # Đỉnh sau chuẩn hóa: đủ to để tạo tiếng vọng rõ, không làm méo loa
SILENCE_DB = -50.0  # Bản ghi có RMS dưới mức này coi như micro không thu được giọng


def rms_db(audio: np.ndarray) -> float:
    return float(20.0 * np.log10(np.sqrt(np.mean(np.square(audio))) + 1e-12))


def prepare_probe(audio: np.ndarray, duration_s: float, sample_rate: int) -> np.ndarray:
    """Bỏ DC, chuẩn hóa đỉnh về `PROBE_PEAK`, cắt/đệm 0 cho đúng `duration_s` giây."""
    sig = np.asarray(audio, dtype=np.float64).ravel()
    if sig.size:
        sig = sig - float(np.mean(sig))
    n = max(1, int(round(duration_s * sample_rate)))
    out = np.zeros(n, dtype=np.float64)
    take = min(n, sig.size)
    out[:take] = sig[:take]
    peak = float(np.max(np.abs(out))) if take else 0.0
    if peak > 1e-6:
        out *= PROBE_PEAK / peak
    return out


def is_silent(audio: np.ndarray) -> bool:
    return audio.size == 0 or rms_db(audio) < SILENCE_DB

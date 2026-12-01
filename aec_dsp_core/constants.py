"""Hằng số và từ vựng miền DSP dùng chung cho toàn bộ `aec_dsp_core` và `aec_dsp_backend`.

Thiết kế theo chuẩn `constants.py` của `django-crm`:
- Mọi tên engine, chế độ hậu lọc, ngưỡng an toàn và cấu hình STFT/ERB được định nghĩa
  một lần duy nhất tại đây để tránh lệch chuỗi giữa Model, Service và Serializer API.
"""

from __future__ import annotations

import numpy as np

# ---------------------------------------------------------------------------
# Từ vựng Bộ lọc thích nghi tuyến tính (Adaptive Filter Engines)
# ---------------------------------------------------------------------------
ENGINE_PBFDAF = "PBFDAF"
ENGINE_NLMS = "NLMS"

ENGINE_CHOICES: tuple[tuple[str, str], ...] = (
    (ENGINE_PBFDAF, "Partitioned Block Frequency-Domain Adaptive Filter (Overlap-Save FFT)"),
    (ENGINE_NLMS, "Normalized Least Mean Squares (Time-Domain + Geigel DTD)"),
)
VALID_ENGINES: frozenset[str] = frozenset({ENGINE_PBFDAF, ENGINE_NLMS})

# ---------------------------------------------------------------------------
# Từ vựng Tầng hậu lọc phi tuyến (Residual Echo Suppression Post-Filters)
# ---------------------------------------------------------------------------
POSTFILTER_NEURAL_TFLITE = "neural_tflite"
POSTFILTER_WIENER_STFT = "wiener_stft"
POSTFILTER_OFF = "off"

POSTFILTER_CHOICES: tuple[tuple[str, str], ...] = (
    (POSTFILTER_NEURAL_TFLITE, "Neural Residual Echo Suppressor (LiteRT / TFLite)"),
    (POSTFILTER_WIENER_STFT, "Classical Wiener STFT Gain Filter"),
    (POSTFILTER_OFF, "Disabled"),
)
VALID_POSTFILTER_MODES: frozenset[str] = frozenset(
    {POSTFILTER_NEURAL_TFLITE, POSTFILTER_WIENER_STFT, POSTFILTER_OFF}
)

# ---------------------------------------------------------------------------
# Tham số chuẩn DSP & Kiến trúc 4D NHWC Neural RES (`[1, 5, 32, 6] -> [1, 1, 32, 1]`)
# ---------------------------------------------------------------------------
DEFAULT_SAMPLE_RATE = 16000
MIN_SAMPLE_RATE = 8000
MAX_SAMPLE_RATE = 48000

DEFAULT_FILTER_LENGTH = 1024
DEFAULT_HIGHPASS_CUTOFF_HZ = 85.0
DEFAULT_DTD_THRESHOLD = 0.85
DEFAULT_MAX_DELAY_MS = 150.0

STFT_FRAME_SIZE = 512
STFT_HOP_SIZE = 256
STFT_N_BINS = STFT_FRAME_SIZE // 2 + 1  # 257
NEURAL_CONTEXT_FRAMES = 5
NEURAL_N_BANDS = 32
NEURAL_N_FEATURES = 6

ERB_BAND_EDGES = np.array(
    [
        0, 2, 4, 6, 8, 10, 12, 14, 16, 19, 22, 25, 29, 33, 38, 43,
        49, 55, 62, 70, 79, 89, 100, 112, 125, 139, 154, 170, 187, 206, 227, 248, 257,
    ],
    dtype=np.int32,
)

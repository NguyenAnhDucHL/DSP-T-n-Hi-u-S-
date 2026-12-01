"""Các lớp dữ liệu miền (Domain Models / DTO) dùng chung cho `aec_dsp_core`."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from aec_dsp_core.constants import (
    DEFAULT_DTD_THRESHOLD,
    DEFAULT_FILTER_LENGTH,
    DEFAULT_MAX_DELAY_MS,
    DEFAULT_SAMPLE_RATE,
    ENGINE_NLMS,
    POSTFILTER_NEURAL_TFLITE,
)


@dataclass
class AECConfig:
    """Tham số cấu hình cho chuỗi xử lý khử tiếng vang âm học (AEC)."""

    sample_rate: int = DEFAULT_SAMPLE_RATE
    engine: str = ENGINE_NLMS
    filter_length: int = DEFAULT_FILTER_LENGTH
    step_size: float = 0.25
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_delay_align: bool = True
    enable_dtd: bool = True
    enable_postfilter: bool = True
    postfilter_mode: str = POSTFILTER_NEURAL_TFLITE
    dtd_threshold: float = DEFAULT_DTD_THRESHOLD
    max_delay_ms: float = DEFAULT_MAX_DELAY_MS


@dataclass
class AECResult:
    """Kết quả đầu ra và các chỉ số đo lường chất lượng sau một lần chạy AEC."""

    x_far: np.ndarray
    d_mic: np.ndarray
    e_out: np.ndarray
    y_hat: np.ndarray
    dtd_mask: np.ndarray
    weights: np.ndarray
    delay_samples: int
    erle_db: float
    dtd_ratio_pct: float
    elapsed_ms: float
    postfilter_backend: str = "Tắt hậu lọc"
    postfilter_ms: float = 0.0

"""Thư viện lõi Xử lý Tín hiệu Số Khử tiếng vang (`aec_dsp_core` — Cấu trúc chuẩn `django-crm`).

Phân tách theo miền chức năng một chiều (One-Directional Domain Layering):
- `constants.py` & `base.py` & `models.py`  -> Tầng nền tảng chung (không phụ thuộc ngược).
- `processors/`                             -> Tiền xử lý, Hậu lọc (Wiener, Neural RES) & Đo lường.
- `filters/`                                -> Các bộ lọc thích nghi tuyến tính (`NLMS`, `PBFDAF`).
- `services/`                               -> Điều phối nghiệp vụ (`AECService`, `DemoGeneratorService`, `StreamingPBFDAFAEC`).
"""

from __future__ import annotations

from aec_dsp_core.base import BaseAdaptiveFilter
from aec_dsp_core.constants import (
    DEFAULT_SAMPLE_RATE,
    ENGINE_CHOICES,
    ENGINE_NLMS,
    ENGINE_PBFDAF,
    ERB_BAND_EDGES,
    POSTFILTER_CHOICES,
    POSTFILTER_NEURAL_TFLITE,
    POSTFILTER_OFF,
    POSTFILTER_WIENER_STFT,
    VALID_ENGINES,
    VALID_POSTFILTER_MODES,
)
from aec_dsp_core.filters import NLMSFilter, PBFDAFFilter
from aec_dsp_core.models import AECConfig, AECResult
from aec_dsp_core.processors import (
    ButterworthHighPass,
    DelayEstimator,
    GeigelDTD,
    NeuralResidualEchoSuppressor,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_curve_db,
    compute_erle_db,
    rms_db,
)
from aec_dsp_core.services import AECService, DemoGeneratorService, StreamingPBFDAFAEC

__version__ = "1.0.0"

__all__ = [
    "AECConfig",
    "AECResult",
    "AECService",
    "BaseAdaptiveFilter",
    "ButterworthHighPass",
    "DEFAULT_SAMPLE_RATE",
    "DelayEstimator",
    "DemoGeneratorService",
    "ENGINE_CHOICES",
    "ENGINE_NLMS",
    "ENGINE_PBFDAF",
    "ERB_BAND_EDGES",
    "GeigelDTD",
    "NLMSFilter",
    "NeuralResidualEchoSuppressor",
    "PBFDAFFilter",
    "POSTFILTER_CHOICES",
    "POSTFILTER_NEURAL_TFLITE",
    "POSTFILTER_OFF",
    "POSTFILTER_WIENER_STFT",
    "StreamingPBFDAFAEC",
    "VALID_ENGINES",
    "VALID_POSTFILTER_MODES",
    "WienerResidualSuppressor",
    "align_reference",
    "compute_erle_curve_db",
    "compute_erle_db",
    "rms_db",
]

"""Gói con `processors`: Tiền xử lý, Hậu lọc phi tuyến (Wiener & Neural RES) và Đo lường ERLE."""

from __future__ import annotations

from aec_dsp_core.processors.metrics import (
    compute_erle_curve_db,
    compute_erle_db,
    rms_db,
)
from aec_dsp_core.processors.neural_res import NeuralResidualEchoSuppressor
from aec_dsp_core.processors.preprocessing import (
    ButterworthHighPass,
    DelayEstimator,
    GeigelDTD,
    align_reference,
)
from aec_dsp_core.processors.wiener import WienerResidualSuppressor

__all__ = [
    "ButterworthHighPass",
    "DelayEstimator",
    "GeigelDTD",
    "NeuralResidualEchoSuppressor",
    "WienerResidualSuppressor",
    "align_reference",
    "compute_erle_curve_db",
    "compute_erle_db",
    "rms_db",
]

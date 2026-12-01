"""Facade tương thích ngược tới `aec_dsp_core.processors`."""

from __future__ import annotations

from aec_dsp_core.processors import (
    ButterworthHighPass,
    DelayEstimator,
    GeigelDTD,
    NeuralResidualEchoSuppressor,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_curve_db,
    compute_erle_db,
)

__all__ = [
    "ButterworthHighPass",
    "DelayEstimator",
    "GeigelDTD",
    "NeuralResidualEchoSuppressor",
    "WienerResidualSuppressor",
    "align_reference",
    "compute_erle_curve_db",
    "compute_erle_db",
]

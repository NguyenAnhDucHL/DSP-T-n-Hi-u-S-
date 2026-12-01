"""Facade tương thích ngược — tái xuất các khối DSP lõi từ gói độc lập `aec_dsp_core`."""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core.dsp_modules import (  # noqa: E402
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

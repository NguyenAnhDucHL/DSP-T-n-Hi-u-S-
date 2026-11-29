"""Acoustic Echo Cancellation (AEC) Module Facade.

Maintains 100% backward compatibility for existing code, scripts, and tests by
re-exporting all DSP algorithms, filters, modules, and data structures from the
modular `aec_core` package.
"""

from __future__ import annotations

from aec_core import (
    AECConfig,
    AECResult,
    BaseAdaptiveFilter,
    NLMSFilter,
    PBFDAFFilter,
    ButterworthHighPass,
    DelayEstimator,
    GeigelDTD,
    WienerResidualSuppressor,
    AECPipeline,
    apply_highpass,
    align_reference,
    estimate_delay_samples,
    compute_erle_db,
    run_nlms,
    run_pbfdaf,
    apply_wiener_postfilter,
    process_aec,
    generate_demo_signals,
)

__all__ = [
    "AECConfig",
    "AECResult",
    "BaseAdaptiveFilter",
    "NLMSFilter",
    "PBFDAFFilter",
    "ButterworthHighPass",
    "DelayEstimator",
    "GeigelDTD",
    "WienerResidualSuppressor",
    "AECPipeline",
    "apply_highpass",
    "align_reference",
    "estimate_delay_samples",
    "compute_erle_db",
    "run_nlms",
    "run_pbfdaf",
    "apply_wiener_postfilter",
    "process_aec",
    "generate_demo_signals",
]

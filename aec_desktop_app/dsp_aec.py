"""Facade tương thích ngược — tái xuất khẩu (re-export) các lớp từ tầng `models` và `services`.

Khuyến nghị cho code mới: import trực tiếp từ `models.*` và `services.*`.
"""

from __future__ import annotations

import os
import sys
import numpy as np

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

from models.aec_models import AECConfig, AECResult, AudioDeviceInfo, AudioSessionState  # noqa: E402
from services.adaptive_filters import BaseAdaptiveFilter, NLMSFilter, PBFDAFFilter  # noqa: E402
from services.aec_service import AECService  # noqa: E402
from services.audio_io_service import AudioIOService  # noqa: E402
from services.demo_service import DemoGeneratorService  # noqa: E402
from services.dsp_modules import (  # noqa: E402
    ButterworthHighPass,
    DelayEstimator,
    GeigelDTD,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_db,
)


def apply_highpass(sig: np.ndarray, sample_rate: int, cutoff_hz: float = 85.0) -> np.ndarray:
    """Hàm tiện ích gọi `ButterworthHighPass`."""
    return ButterworthHighPass(sample_rate=sample_rate, cutoff_hz=cutoff_hz).filter(sig)


def estimate_delay_samples(
    x_far: np.ndarray, d_mic: np.ndarray, sample_rate: int, max_delay_ms: float = 150.0
) -> int:
    """Hàm tiện ích gọi `DelayEstimator`."""
    return DelayEstimator(sample_rate=sample_rate, max_delay_ms=max_delay_ms).estimate(x_far, d_mic)


def run_nlms(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.25,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Hàm tiện ích gọi `NLMSFilter`."""
    return NLMSFilter(filter_length=filter_length, step_size=step_size).update(
        x_far, d_mic, enable_dtd=enable_dtd, dtd_threshold=dtd_threshold
    )


def run_pbfdaf(
    x_far: np.ndarray,
    d_mic: np.ndarray,
    filter_length: int = 1024,
    step_size: float = 0.30,
    enable_dtd: bool = True,
    dtd_threshold: float = 0.85,
    block_size: int = 256,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Hàm tiện ích gọi `PBFDAFFilter`."""
    return PBFDAFFilter(
        filter_length=filter_length, step_size=step_size, block_size=block_size
    ).update(x_far, d_mic, enable_dtd=enable_dtd, dtd_threshold=dtd_threshold)


def apply_wiener_postfilter(
    e_out: np.ndarray, y_hat: np.ndarray, sample_rate: int, alpha: float = 0.90, g_min: float = 0.08
) -> np.ndarray:
    """Hàm tiện ích gọi `WienerResidualSuppressor`."""
    return WienerResidualSuppressor(sample_rate=sample_rate, alpha=alpha, g_min=g_min).suppress(
        e_out, y_hat
    )


def process_aec(x_far: np.ndarray, d_mic: np.ndarray, cfg: AECConfig) -> AECResult:
    """Hàm tiện ích gọi `AECService.process`."""
    return AECService().process(x_far, d_mic, cfg)


def generate_demo_signals(
    sample_rate: int = 16000, duration_s: float = 4.0, delay_ms: float = 25.0, seed: int = 42
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Hàm tiện ích gọi `DemoGeneratorService.generate`."""
    return DemoGeneratorService().generate(
        sample_rate=sample_rate, duration_s=duration_s, delay_ms=delay_ms, seed=seed
    )


__all__ = [
    "AECConfig",
    "AECResult",
    "AudioDeviceInfo",
    "AudioSessionState",
    "BaseAdaptiveFilter",
    "NLMSFilter",
    "PBFDAFFilter",
    "AECService",
    "AudioIOService",
    "DemoGeneratorService",
    "ButterworthHighPass",
    "DelayEstimator",
    "GeigelDTD",
    "WienerResidualSuppressor",
    "align_reference",
    "compute_erle_db",
    "apply_highpass",
    "estimate_delay_samples",
    "run_nlms",
    "run_pbfdaf",
    "apply_wiener_postfilter",
    "process_aec",
    "generate_demo_signals",
]

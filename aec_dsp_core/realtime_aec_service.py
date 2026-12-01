"""Facade tương thích ngược tới `aec_dsp_core.services.streaming_service` và `processors.metrics`."""

from __future__ import annotations

from aec_dsp_core.processors.metrics import rms_db
from aec_dsp_core.services.streaming_service import StreamingPBFDAFAEC

__all__ = ["StreamingPBFDAFAEC", "rms_db"]

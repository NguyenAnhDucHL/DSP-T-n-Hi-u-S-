"""Facade tương thích ngược (`schemas.py` -> tái xuất từ `discovery.serializers` & `studio.serializers`)."""

from __future__ import annotations

from aec_dsp_backend.discovery.serializers import HealthResponse, LivenessResponse
from aec_dsp_backend.studio.serializers import (
    AecConfigDto,
    AecProcessRequest,
    AecProcessResponse,
    DemoAndProcessRequest,
    DemoAndProcessResponse,
    DemoGenerateRequest,
    DemoGenerateResponse,
)

__all__ = [
    "AecConfigDto",
    "AecProcessRequest",
    "AecProcessResponse",
    "DemoAndProcessRequest",
    "DemoAndProcessResponse",
    "DemoGenerateRequest",
    "DemoGenerateResponse",
    "HealthResponse",
    "LivenessResponse",
]

"""Tầng nghiệp vụ miền Real-Time Streaming (`streaming/services.py` — cô lập trạng thái PBFDAF cho từng kết nối)."""

from __future__ import annotations

from aec_dsp_core import StreamingPBFDAFAEC
from aec_dsp_backend.common.constants import (
    WS_DEFAULT_BLOCK_SIZE,
    WS_DEFAULT_FILTER_LENGTH,
    WS_DEFAULT_SAMPLE_RATE,
    WS_DEFAULT_STEP_SIZE,
)


def create_streaming_session(
    *,
    sample_rate: int = WS_DEFAULT_SAMPLE_RATE,
    block_size: int = WS_DEFAULT_BLOCK_SIZE,
    filter_length: int = WS_DEFAULT_FILTER_LENGTH,
    step_size: float = WS_DEFAULT_STEP_SIZE,
) -> StreamingPBFDAFAEC:
    """Tạo 1 phiên lọc thích nghi `StreamingPBFDAFAEC` độc lập cho 1 kết nối WebSocket."""
    return StreamingPBFDAFAEC(
        sample_rate=sample_rate,
        block_size=block_size,
        filter_length=filter_length,
        step_size=step_size,
    )

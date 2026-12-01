"""Views xử lý HTTP cho miền AEC Studio (`studio/views.py` — mỏng, ủy quyền nghiệp vụ cho `StudioExecutionService`)."""

from __future__ import annotations

import asyncio

from fastapi import HTTPException, Request

from aec_dsp_backend.common.codecs import decode_pcm16_b64
from aec_dsp_backend.common.constants import MAX_AUDIO_SAMPLES, MIN_AUDIO_SAMPLES
from aec_dsp_backend.common.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_413_REQUEST_ENTITY_TOO_LARGE,
)
from aec_dsp_backend.studio.serializers import (
    AecProcessRequest,
    AecProcessResponse,
    DemoAndProcessRequest,
    DemoAndProcessResponse,
    DemoGenerateRequest,
    DemoGenerateResponse,
)
from aec_dsp_backend.studio.services import StudioExecutionService


def _get_studio_service(request: Request) -> StudioExecutionService:
    service: StudioExecutionService = request.app.state.studio_service
    return service


async def generate_demo_view(
    req: DemoGenerateRequest,
    request: Request,
) -> DemoGenerateResponse:
    """Sinh bộ tín hiệu mô phỏng phòng vang & nói đè từ Python."""
    studio = _get_studio_service(request)
    return await asyncio.to_thread(studio.run_demo_generate, req)


async def process_aec_view(
    req: AecProcessRequest,
    request: Request,
) -> AecProcessResponse:
    """Chạy chuỗi xử lý Neural-Hybrid AEC trên cặp tín hiệu PCM16 Base64 gửi từ Client."""
    try:
        x_far = decode_pcm16_b64(req.x_far_pcm16_b64)
        d_mic = decode_pcm16_b64(req.d_mic_pcm16_b64)
    except Exception as exc:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"Dữ liệu âm thanh PCM16 Base64 không hợp lệ: {exc}",
        ) from exc

    n = min(len(x_far), len(d_mic))
    if n < MIN_AUDIO_SAMPLES:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=f"Tín hiệu đầu vào quá ngắn (cần tối thiểu {MIN_AUDIO_SAMPLES} mẫu).",
        )
    if n > MAX_AUDIO_SAMPLES:
        raise HTTPException(
            status_code=HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Tín hiệu vượt quá giới hạn tối đa {MAX_AUDIO_SAMPLES} mẫu.",
        )

    studio = _get_studio_service(request)
    return await asyncio.to_thread(
        studio.run_aec_process,
        x_far[:n],
        d_mic[:n],
        req.config,
    )


async def demo_and_process_view(
    req: DemoAndProcessRequest,
    request: Request,
) -> DemoAndProcessResponse:
    """Sinh tín hiệu mô phỏng và chạy ngay chuỗi Neural-Hybrid AEC trong 1 lượt gọi."""
    studio = _get_studio_service(request)
    return await asyncio.to_thread(studio.run_demo_and_process, req)

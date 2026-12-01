"""Định tuyến URL miền AEC Studio (`studio/urls.py` — gắn Dependency xác thực `require_api_key_if_configured`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from aec_dsp_backend.common.auth import require_api_key_if_configured
from aec_dsp_backend.studio.serializers import (
    AecProcessResponse,
    DemoAndProcessResponse,
    DemoGenerateResponse,
)
from aec_dsp_backend.studio.views import (
    demo_and_process_view,
    generate_demo_view,
    process_aec_view,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["studio"],
    dependencies=[Depends(require_api_key_if_configured)],
)

router.add_api_route(
    "/demo/generate",
    generate_demo_view,
    methods=["POST"],
    response_model=DemoGenerateResponse,
    summary="Generate Room Echo & Double-Talk Signals",
)
router.add_api_route(
    "/aec/process",
    process_aec_view,
    methods=["POST"],
    response_model=AecProcessResponse,
    summary="Run Neural-Hybrid / Wiener AEC Pipeline",
)
router.add_api_route(
    "/aec/demo-and-process",
    demo_and_process_view,
    methods=["POST"],
    response_model=DemoAndProcessResponse,
    summary="Generate Demo Signals and Run AEC in One Call",
)

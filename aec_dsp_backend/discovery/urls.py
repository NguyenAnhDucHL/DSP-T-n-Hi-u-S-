"""Định tuyến URL miền Discovery & Health (`discovery/urls.py` — theo chuẩn `urls.py` của `django-crm`)."""

from __future__ import annotations

from fastapi import APIRouter

from aec_dsp_backend.discovery.serializers import HealthResponse, LivenessResponse
from aec_dsp_backend.discovery.views import api_health_view, healthz_view

router = APIRouter(tags=["discovery"])

router.add_api_route(
    "/healthz",
    healthz_view,
    methods=["GET"],
    response_model=LivenessResponse,
    include_in_schema=False,
)
router.add_api_route(
    "/healthz/",
    healthz_view,
    methods=["GET"],
    response_model=LivenessResponse,
    summary="Container & Reverse-Proxy Liveness Probe",
)
router.add_api_route(
    "/api/v1/health",
    api_health_view,
    methods=["GET"],
    response_model=HealthResponse,
    summary="Python DSP Backend Capability & Neural TFLite Health",
)

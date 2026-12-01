"""Views xử lý HTTP cho miền Discovery & Health (`discovery/views.py`)."""

from __future__ import annotations

from typing import Protocol

from fastapi import Request

from aec_dsp_backend.discovery.serializers import HealthResponse, LivenessResponse


class HealthPayloadProvider(Protocol):
    def health_payload(self) -> HealthResponse: ...


async def healthz_view() -> LivenessResponse:
    """Endpoint liveness siêu nhẹ `/healthz/` (tương đương `healthz` trong `crm/urls.py` của `django-crm`)."""
    return LivenessResponse(status="ok")


async def api_health_view(request: Request) -> HealthResponse:
    """Endpoint thông tin năng lực DSP `/api/v1/health` cho Mobile & Desktop Thin Client."""
    studio_service: HealthPayloadProvider = request.app.state.studio_service
    return studio_service.health_payload()

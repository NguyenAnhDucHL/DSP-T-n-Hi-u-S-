"""Bảng định tuyến gốc (`config/urls.py` — tương đương `crm/urls.py` trong `django-crm`).

Hội tụ toàn bộ URL của các miền chức năng:
- `discovery.urls`: `/healthz/`, `/api/v1/health`
- `studio.urls`   : `/api/v1/demo/generate`, `/api/v1/aec/process`, `/api/v1/aec/demo-and-process`
- `streaming.urls`: `WS /api/v1/ws/stream-aec`, `WS /api/v1/ws/call/{room_id}`
- OpenAPI Schema & Docs chuẩn `django-crm`: `/schema/`, `/swagger-ui/`, `/api/schema/redoc/`
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from aec_dsp_backend.discovery.urls import router as discovery_router
from aec_dsp_backend.streaming.urls import router as streaming_router
from aec_dsp_backend.studio.urls import router as studio_router


def register_urlpatterns(app: FastAPI) -> None:
    """Đăng ký toàn bộ định tuyến miền và tài liệu OpenAPI lên ứng dụng FastAPI."""
    app.include_router(discovery_router)
    app.include_router(studio_router)
    app.include_router(streaming_router)

    @app.get("/schema/", include_in_schema=False)
    @app.get("/schema", include_in_schema=False)
    async def openapi_schema_view(request: Request) -> JSONResponse:
        schema: dict[str, Any] = request.app.openapi()
        return JSONResponse(schema)

    @app.get("/swagger-ui/", include_in_schema=False)
    @app.get("/swagger-ui", include_in_schema=False)
    async def swagger_ui_view(request: Request) -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url="../schema/",
            title=f"{request.app.title} - Swagger UI",
        )

    @app.get("/api/schema/redoc/", include_in_schema=False)
    async def redoc_schema_view(request: Request) -> HTMLResponse:
        return get_redoc_html(
            openapi_url="../../../schema/",
            title=f"{request.app.title} - ReDoc",
        )

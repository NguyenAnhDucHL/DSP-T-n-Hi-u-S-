"""Khởi tạo ứng dụng ASGI gốc (`config/asgi.py` — tương đương `crm/wsgi.py` + `crm/settings.py` của `django-crm`)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from aec_dsp_backend import __version__
from aec_dsp_backend.common.security_middleware import SecurityHeadersMiddleware
from aec_dsp_backend.config.settings import BackendSettings
from aec_dsp_backend.config.urls import register_urlpatterns
from aec_dsp_backend.discovery.responder import DspBackendDiscoveryResponder
from aec_dsp_backend.studio.services import StudioExecutionService


def create_application(settings: BackendSettings | None = None) -> FastAPI:
    """Factory chuẩn tạo ứng dụng FastAPI tách lớp (`config`, `common`, `discovery`, `studio`, `streaming`)."""
    cfg = settings if settings is not None else BackendSettings.from_env()

    studio_service = StudioExecutionService(
        http_port=cfg.http_port,
        discovery_port=cfg.discovery_port,
        service_name=cfg.service_name,
    )
    discovery_responder = DspBackendDiscoveryResponder(
        http_port=cfg.http_port,
        discovery_port=cfg.discovery_port,
        info_provider=studio_service.discovery_metadata,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if cfg.enable_udp_discovery:
            discovery_responder.start()
        try:
            yield
        finally:
            if cfg.enable_udp_discovery:
                discovery_responder.stop()

    application = FastAPI(
        title="DGT501 Python DSP Backend (Neural-Hybrid AEC)",
        version=__version__,
        description=(
            "Dịch vụ xử lý thuật toán Khử tiếng vang âm học (PBFDAF / NLMS + Neural RES TFLite / "
            "Wiener STFT) xây trên lõi độc lập `aec_dsp_core`, tổ chức theo kiến trúc miền `django-crm`."
        ),
        lifespan=lifespan,
    )

    # Lưu trạng thái cấu hình và service dùng chung vào `app.state` (tránh biến toàn cục rải rác)
    application.state.settings = cfg
    application.state.api_key = cfg.api_key
    application.state.studio_service = studio_service
    application.state.discovery_responder = discovery_responder

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(SecurityHeadersMiddleware)

    register_urlpatterns(application)
    return application


# ASGI application instance dùng bởi Uvicorn & Docker entrypoint (CI/CD auto-deploy verified)
app = create_application()

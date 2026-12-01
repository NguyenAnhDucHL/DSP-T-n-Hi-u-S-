"""Facade tương thích ngược (`app.py` -> ủy quyền cho `aec_dsp_backend.config.asgi`).

Giữ nguyên 100% chữ ký `create_app(...)` và biến `app` để mọi lệnh `uvicorn aec_dsp_backend.app:app`
hoặc kiểm thử cũ hoạt động liền mạch.
"""

from __future__ import annotations

from fastapi import FastAPI

from aec_dsp_backend.common.constants import DEFAULT_DISCOVERY_PORT
from aec_dsp_backend.config.asgi import app, create_application
from aec_dsp_backend.config.settings import BackendSettings
from aec_dsp_backend.studio.services import StudioExecutionService as DspBackendRuntime


def create_app(
    *,
    http_port: int | None = None,
    discovery_port: int = DEFAULT_DISCOVERY_PORT,
    enable_discovery: bool | None = None,
    api_key: str | None = None,
) -> FastAPI:
    """Khởi tạo ứng dụng FastAPI DSP Backend thông qua `BackendSettings` và `create_application`."""
    settings = BackendSettings.from_env(
        http_port=http_port,
        discovery_port=discovery_port,
        enable_discovery=enable_discovery,
        api_key=api_key,
    )
    return create_application(settings)


__all__ = ["DspBackendRuntime", "app", "create_app"]

"""Cấu hình gốc tầng Backend (`config/` — settings, root urls, ASGI factory)."""

from __future__ import annotations

from aec_dsp_backend.config.asgi import app, create_application
from aec_dsp_backend.config.settings import BackendSettings

__all__ = ["BackendSettings", "app", "create_application"]

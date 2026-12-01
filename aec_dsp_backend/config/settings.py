"""Cấu hình tập trung tầng Backend (`config/settings.py` — tương đương `crm/settings.py` của `django-crm`)."""

from __future__ import annotations

from dataclasses import dataclass
import os

from aec_dsp_backend.common.constants import DEFAULT_DISCOVERY_PORT, DEFAULT_HTTP_PORT


@dataclass(frozen=True)
class BackendSettings:
    """Thông số vận hành đọc từ biến môi trường (bất biến trong suốt vòng đời ứng dụng)."""

    service_name: str = "dgt501_python_dsp_backend"
    http_port: int = DEFAULT_HTTP_PORT
    discovery_port: int = DEFAULT_DISCOVERY_PORT
    enable_udp_discovery: bool = True
    cors_allowed_origins: tuple[str, ...] = ("*",)
    api_key: str = ""

    @classmethod
    def from_env(
        cls,
        *,
        http_port: int | None = None,
        discovery_port: int | None = None,
        enable_discovery: bool | None = None,
        api_key: str | None = None,
    ) -> BackendSettings:
        resolved_port = (
            int(http_port)
            if http_port is not None
            else int(os.environ.get("PORT", str(DEFAULT_HTTP_PORT)))
        )
        resolved_disc_port = (
            int(discovery_port)
            if discovery_port is not None
            else int(os.environ.get("DISCOVERY_PORT", str(DEFAULT_DISCOVERY_PORT)))
        )
        if enable_discovery is None:
            raw_flag = os.environ.get("ENABLE_UDP_DISCOVERY", "1").strip().lower()
            resolved_disc = raw_flag not in {"0", "false", "no", "off"}
        else:
            resolved_disc = bool(enable_discovery)

        raw_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "*").strip()
        origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip()) or ("*",)

        resolved_key = (
            api_key.strip()
            if api_key is not None
            else os.environ.get("DSP_API_KEY", "").strip()
        )

        return cls(
            http_port=resolved_port,
            discovery_port=resolved_disc_port,
            enable_udp_discovery=resolved_disc,
            cors_allowed_origins=origins,
            api_key=resolved_key,
        )

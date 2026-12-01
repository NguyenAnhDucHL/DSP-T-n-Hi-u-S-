"""Cấu hình tập trung tầng Backend (`config/settings.py` — tương đương `crm/settings.py` của `django-crm`)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from aec_dsp_backend.common.constants import DEFAULT_DISCOVERY_PORT, DEFAULT_HTTP_PORT


def _default_worker_pool_size() -> int:
    cpu = os.cpu_count() or 2
    return max(1, min(4, cpu))


@dataclass(frozen=True)
class BackendSettings:
    """Thông số vận hành đọc từ biến môi trường (bất biến trong suốt vòng đời ứng dụng)."""

    service_name: str = "dgt501_python_dsp_backend"
    http_port: int = DEFAULT_HTTP_PORT
    discovery_port: int = DEFAULT_DISCOVERY_PORT
    enable_udp_discovery: bool = True
    cors_allowed_origins: tuple[str, ...] = ("*",)
    api_key: str = ""
    rate_limit_max_requests: int = 120
    rate_limit_window_seconds: float = 60.0
    dsp_worker_pool_size: int = 2

    @classmethod
    def from_env(
        cls,
        *,
        http_port: int | None = None,
        discovery_port: int | None = None,
        enable_discovery: bool | None = None,
        api_key: str | None = None,
        rate_limit_max_requests: int | None = None,
        rate_limit_window_seconds: float | None = None,
        dsp_worker_pool_size: int | None = None,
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
        resolved_rl_max = (
            int(rate_limit_max_requests)
            if rate_limit_max_requests is not None
            else int(os.environ.get("RATE_LIMIT_MAX_REQUESTS", "120"))
        )
        resolved_rl_win = (
            float(rate_limit_window_seconds)
            if rate_limit_window_seconds is not None
            else float(os.environ.get("RATE_LIMIT_WINDOW_SECONDS", "60.0"))
        )
        resolved_pool = (
            max(1, int(dsp_worker_pool_size))
            if dsp_worker_pool_size is not None
            else max(
                1,
                int(
                    os.environ.get(
                        "DSP_WORKER_POOL_SIZE", str(_default_worker_pool_size())
                    )
                ),
            )
        )

        return cls(
            http_port=resolved_port,
            discovery_port=resolved_disc_port,
            enable_udp_discovery=resolved_disc,
            cors_allowed_origins=origins,
            api_key=resolved_key,
            rate_limit_max_requests=resolved_rl_max,
            rate_limit_window_seconds=resolved_rl_win,
            dsp_worker_pool_size=resolved_pool,
        )

"""Serializer (Pydantic DTO) cho miền Discovery & Health (`discovery/serializers.py`)."""

from __future__ import annotations

from pydantic import BaseModel


class LivenessResponse(BaseModel):
    """Phản hồi kiểm tra liveness tối giản cho Load Balancer / Nginx / Kubernetes (`/healthz/`)."""

    status: str = "ok"


class HealthResponse(BaseModel):
    """Thông tin trạng thái & năng lực phần cứng/thuật toán thực tế của Python DSP Backend."""

    status: str
    service: str
    version: str
    hostname: str
    lan_ips: list[str]
    http_port: int
    discovery_port: int
    engines: list[str]
    postfilter_modes: list[str]
    neural_ready: bool
    neural_backend: str
    neural_model_bytes: int

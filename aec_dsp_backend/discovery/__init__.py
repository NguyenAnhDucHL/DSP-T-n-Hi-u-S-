"""Miền Discovery & Health (`discovery/` — UDP LAN Auto-Discovery + `/healthz/` + `/api/v1/health`)."""

from __future__ import annotations

from aec_dsp_backend.common.constants import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_HTTP_PORT,
    DISCOVERY_PROBE,
)
from aec_dsp_backend.discovery.responder import (
    DspBackendDiscoveryResponder,
    get_local_lan_ips,
)
from aec_dsp_backend.discovery.serializers import HealthResponse, LivenessResponse

__all__ = [
    "DEFAULT_DISCOVERY_PORT",
    "DEFAULT_HTTP_PORT",
    "DISCOVERY_PROBE",
    "DspBackendDiscoveryResponder",
    "HealthResponse",
    "LivenessResponse",
    "get_local_lan_ips",
]

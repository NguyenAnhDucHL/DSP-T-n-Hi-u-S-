"""Tầng tiện ích dùng chung (`common/` — chỉ cho phép các domain app phụ thuộc vào `common`, cấm chiều ngược lại)."""

from __future__ import annotations

from aec_dsp_backend.common.auth import (
    extract_api_token_from_headers,
    require_api_key_if_configured,
    verify_api_key,
    verify_ws_api_key,
)
from aec_dsp_backend.common.codecs import (
    WS_IN_HEADER,
    WS_OUT_HEADER,
    decode_bool_mask_b64,
    decode_pcm16_b64,
    decode_pcm16_bytes,
    decode_ws_binary_in,
    decode_ws_binary_out,
    encode_bool_mask_b64,
    encode_pcm16_b64,
    encode_pcm16_bytes,
    encode_ws_binary_in,
    encode_ws_binary_out,
)
from aec_dsp_backend.common.constants import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_HTTP_PORT,
    DISCOVERY_PROBE,
    ERLE_CURVE_POINTS,
    MAX_AUDIO_SAMPLES,
    MIN_AUDIO_SAMPLES,
    SERVICE_NAME,
)
from aec_dsp_backend.common.logging_middleware import StructuredLoggingMiddleware
from aec_dsp_backend.common.rate_limit import SlidingWindowRateLimitMiddleware
from aec_dsp_backend.common.security_middleware import SecurityHeadersMiddleware

__all__ = [
    "DEFAULT_DISCOVERY_PORT",
    "DEFAULT_HTTP_PORT",
    "DISCOVERY_PROBE",
    "ERLE_CURVE_POINTS",
    "MAX_AUDIO_SAMPLES",
    "MIN_AUDIO_SAMPLES",
    "SERVICE_NAME",
    "SecurityHeadersMiddleware",
    "SlidingWindowRateLimitMiddleware",
    "StructuredLoggingMiddleware",
    "WS_IN_HEADER",
    "WS_OUT_HEADER",
    "decode_bool_mask_b64",
    "decode_pcm16_b64",
    "decode_pcm16_bytes",
    "decode_ws_binary_in",
    "decode_ws_binary_out",
    "encode_bool_mask_b64",
    "encode_pcm16_b64",
    "encode_pcm16_bytes",
    "encode_ws_binary_in",
    "encode_ws_binary_out",
    "extract_api_token_from_headers",
    "require_api_key_if_configured",
    "verify_api_key",
    "verify_ws_api_key",
]

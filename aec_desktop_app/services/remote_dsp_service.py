"""Facade tương thích ngược (`services/remote_dsp_service.py` -> tái xuất từ `http_api_client`, `pcm_audio_codec`, `dsp_api_client`)."""

from __future__ import annotations

from services.dsp_api_client import (
    DspApiClient,
    DspApiClient as RemoteDspBackendService,
    RemoteServerHealth,
    RemoteStreamingAecClient,
)
from services.http_api_client import (
    DEFAULT_CLOUD_API_KEY,
    DEFAULT_CLOUD_DSP_URL,
    HttpApiClient,
    normalize_base_url,
    read_dotenv_value,
)
from services.pcm_audio_codec import (
    WS_IN_HEADER,
    WS_OUT_HEADER,
    decode_bool_mask_b64,
    decode_f32_b64,
    decode_pcm16_b64,
    decode_pcm16_bytes,
    decode_ws_binary_out,
    encode_pcm16_b64,
    encode_pcm16_bytes,
    encode_ws_binary_in,
)

__all__ = [
    "DEFAULT_CLOUD_API_KEY",
    "DEFAULT_CLOUD_DSP_URL",
    "DspApiClient",
    "HttpApiClient",
    "RemoteDspBackendService",
    "RemoteServerHealth",
    "RemoteStreamingAecClient",
    "WS_IN_HEADER",
    "WS_OUT_HEADER",
    "decode_bool_mask_b64",
    "decode_f32_b64",
    "decode_pcm16_b64",
    "decode_pcm16_bytes",
    "decode_ws_binary_out",
    "encode_pcm16_b64",
    "encode_pcm16_bytes",
    "encode_ws_binary_in",
    "normalize_base_url",
    "read_dotenv_value",
]

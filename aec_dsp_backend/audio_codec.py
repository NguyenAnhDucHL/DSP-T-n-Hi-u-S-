"""Facade tương thích ngược (`audio_codec.py` -> tái xuất từ `aec_dsp_backend.common.codecs`)."""

from __future__ import annotations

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

__all__ = [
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
]

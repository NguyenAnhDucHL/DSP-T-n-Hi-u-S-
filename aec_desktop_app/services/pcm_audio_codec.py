"""Bộ mã hóa / giải mã âm thanh PCM16, Float32 weights, DTD bitmask & Binary WebSocket Frames."""

from __future__ import annotations

import base64
import struct

import numpy as np

WS_IN_HEADER = struct.Struct(">IH")
WS_OUT_HEADER = struct.Struct(">IBf")


def encode_pcm16_bytes(samples: np.ndarray) -> bytes:
    """Mã hóa mảng float `[-1.0, 1.0]` thành chuỗi byte PCM16 little-endian."""
    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0:
        return b""
    clipped = np.clip(arr, -1.0, 1.0)
    return np.rint(clipped * 32767.0).astype("<i2").tobytes()


def decode_pcm16_bytes(raw: bytes) -> np.ndarray:
    """Giải mã byte PCM16 little-endian sang mảng `float64` trong `[-1.0, 1.0]`."""
    if not raw:
        return np.zeros(0, dtype=np.float64)
    usable = len(raw) - (len(raw) % 2)
    if usable <= 0:
        return np.zeros(0, dtype=np.float64)
    return np.frombuffer(raw[:usable], dtype="<i2").astype(np.float64) / 32768.0


def encode_pcm16_b64(samples: np.ndarray) -> str:
    """Mã hóa mảng âm thanh float thành Base64 PCM16 little-endian."""
    return base64.b64encode(encode_pcm16_bytes(samples)).decode("ascii")


def decode_pcm16_b64(encoded: str) -> np.ndarray:
    """Giải mã Base64 PCM16 little-endian về mảng `float64`."""
    if not encoded:
        return np.zeros(0, dtype=np.float64)
    return decode_pcm16_bytes(base64.b64decode(encoded))


def decode_bool_mask_b64(encoded: str, length: int) -> np.ndarray:
    """Giải mã chuỗi Base64 mặt nạ DTD đóng gói bit (LSB-first) về mảng `bool`."""
    if length <= 0 or not encoded:
        return np.zeros(max(0, length), dtype=np.bool_)
    raw = np.frombuffer(base64.b64decode(encoded), dtype=np.uint8)
    bits = np.unpackbits(raw, bitorder="little")
    if bits.size < length:
        out = np.zeros(length, dtype=np.bool_)
        out[: bits.size] = bits.astype(np.bool_)
        return out
    return bits[:length].astype(np.bool_)


def decode_f32_b64(encoded: str, fallback_len: int) -> np.ndarray:
    """Giải mã trọng số bộ lọc `float32` LE Base64 về `float64`."""
    if not encoded:
        return np.zeros(max(0, fallback_len), dtype=np.float64)
    raw = base64.b64decode(encoded)
    usable = len(raw) - (len(raw) % 4)
    if usable <= 0:
        return np.zeros(max(0, fallback_len), dtype=np.float64)
    return np.frombuffer(raw[:usable], dtype="<f4").astype(np.float64)


def encode_ws_binary_in(seq_id: int, x_far: np.ndarray, d_mic: np.ndarray) -> bytes:
    """Đóng gói khung nhị phân WebSocket đầu vào `[seq:u32][n:u16][x_far PCM16][d_mic PCM16]`."""
    x_arr = np.asarray(x_far, dtype=np.float64).ravel()
    d_arr = np.asarray(d_mic, dtype=np.float64).ravel()
    n = min(len(x_arr), len(d_arr))
    return (
        WS_IN_HEADER.pack(int(seq_id) & 0xFFFFFFFF, n)
        + encode_pcm16_bytes(x_arr[:n])
        + encode_pcm16_bytes(d_arr[:n])
    )


def decode_ws_binary_out(frame: bytes) -> tuple[int, np.ndarray, float, bool]:
    """Giải mã khung nhị phân WebSocket phản hồi thành `(seq_id, e_out, erle_db, dtd_active)`."""
    if len(frame) < WS_OUT_HEADER.size:
        raise ValueError("Khung phản hồi nhị phân WebSocket quá ngắn.")
    seq_id, flags, erle_db = WS_OUT_HEADER.unpack_from(frame, 0)
    e_out = decode_pcm16_bytes(frame[WS_OUT_HEADER.size :])
    return int(seq_id), e_out, float(erle_db), bool(flags & 0x01)

"""Bộ mã hóa / giải mã âm thanh PCM 16-bit, mặt nạ bit DTD và Binary WebSocket Frames (`common/codecs.py`).

Định dạng thống nhất 100% giữa Python (`aec_dsp_backend`) và Dart (`aec_mobile_app`):
- REST Audio: PCM 16-bit little-endian (`<i2`) quy đổi `[-1.0, 1.0] <-> [-32767, 32767]` rồi Base64.
- REST DTD Mask: Đóng gói bit (`bitorder='little'`, 8 mẫu/byte) rồi Base64.
- WebSocket Binary Frame (Streaming 16 ms, không tốn Base64/JSON):
  * Client -> Server: `[4B uint32 seq][2B uint16 n_samples][x_far PCM16 LE][d_mic PCM16 LE]`
  * Server -> Client: `[4B uint32 seq][1B flags (bit0=dtd)][4B float32 erle_db][e_out PCM16 LE]`
"""

from __future__ import annotations

import base64
import struct

import numpy as np

WS_IN_HEADER = struct.Struct(">IH")
WS_OUT_HEADER = struct.Struct(">IBf")


def encode_pcm16_bytes(samples: np.ndarray) -> bytes:
    """Chuyển mảng float `[-1.0, 1.0]` sang chuỗi byte PCM 16-bit little-endian."""
    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0:
        return b""
    clipped = np.clip(arr, -1.0, 1.0)
    pcm = np.rint(clipped * 32767.0).astype("<i2")
    return pcm.tobytes()


def decode_pcm16_bytes(raw: bytes) -> np.ndarray:
    """Giải mã chuỗi byte PCM 16-bit little-endian về mảng `float64` trong `[-1.0, 1.0]`."""
    if not raw:
        return np.zeros(0, dtype=np.float64)
    usable = len(raw) - (len(raw) % 2)
    if usable <= 0:
        return np.zeros(0, dtype=np.float64)
    pcm = np.frombuffer(raw[:usable], dtype="<i2")
    return pcm.astype(np.float64) / 32768.0


def encode_pcm16_b64(samples: np.ndarray) -> str:
    """Mã hóa mảng âm thanh float thành chuỗi Base64 của PCM16 little-endian."""
    return base64.b64encode(encode_pcm16_bytes(samples)).decode("ascii")


def decode_pcm16_b64(encoded: str) -> np.ndarray:
    """Giải mã chuỗi Base64 của PCM16 little-endian về mảng `float64`."""
    if not encoded:
        return np.zeros(0, dtype=np.float64)
    return decode_pcm16_bytes(base64.b64decode(encoded))


def encode_f32_b64(values: np.ndarray) -> str:
    """Mã hóa mảng số thực bất kỳ (như trọng số bộ lọc `weights`) sang Base64 `float32` LE."""
    arr = np.asarray(values, dtype="<f4").ravel()
    if arr.size == 0:
        return ""
    return base64.b64encode(arr.tobytes()).decode("ascii")


def decode_f32_b64(encoded: str) -> np.ndarray:
    """Giải mã Base64 `float32` LE về mảng `float64`."""
    if not encoded:
        return np.zeros(0, dtype=np.float64)
    raw = base64.b64decode(encoded)
    usable = len(raw) - (len(raw) % 4)
    if usable <= 0:
        return np.zeros(0, dtype=np.float64)
    return np.frombuffer(raw[:usable], dtype="<f4").astype(np.float64)


def encode_bool_mask_b64(mask: np.ndarray) -> str:
    """Đóng gói mảng boolean (8 mẫu/byte, LSB-first) thành chuỗi Base64."""
    arr = np.asarray(mask, dtype=np.bool_).ravel()
    if arr.size == 0:
        return ""
    packed = np.packbits(arr, bitorder="little")
    return base64.b64encode(packed.tobytes()).decode("ascii")


def decode_bool_mask_b64(encoded: str, length: int) -> np.ndarray:
    """Giải mã chuỗi Base64 đóng gói bit về mảng `bool` độ dài `length`."""
    if length <= 0 or not encoded:
        return np.zeros(max(0, length), dtype=np.bool_)
    raw = np.frombuffer(base64.b64decode(encoded), dtype=np.uint8)
    bits = np.unpackbits(raw, bitorder="little")
    if bits.size < length:
        out = np.zeros(length, dtype=np.bool_)
        out[: bits.size] = bits.astype(np.bool_)
        return out
    return bits[:length].astype(np.bool_)


def encode_ws_binary_in(seq_id: int, x_far: np.ndarray, d_mic: np.ndarray) -> bytes:
    """Đóng gói khung nhị phân WebSocket đầu vào (Client -> Server)."""
    x_arr = np.asarray(x_far, dtype=np.float64).ravel()
    d_arr = np.asarray(d_mic, dtype=np.float64).ravel()
    n = min(len(x_arr), len(d_arr))
    return (
        WS_IN_HEADER.pack(int(seq_id) & 0xFFFFFFFF, n)
        + encode_pcm16_bytes(x_arr[:n])
        + encode_pcm16_bytes(d_arr[:n])
    )


def decode_ws_binary_in(frame: bytes) -> tuple[int, np.ndarray, np.ndarray]:
    """Giải mã khung nhị phân WebSocket đầu vào thành `(seq_id, x_far, d_mic)`."""
    if len(frame) < WS_IN_HEADER.size:
        raise ValueError("Khung nhị phân WebSocket quá ngắn.")
    seq_id, n_samples = WS_IN_HEADER.unpack_from(frame, 0)
    expected = WS_IN_HEADER.size + n_samples * 4
    if len(frame) < expected:
        raise ValueError(f"Thiếu dữ liệu PCM16: cần {expected} bytes, nhận {len(frame)} bytes.")
    offset_x = WS_IN_HEADER.size
    offset_d = offset_x + n_samples * 2
    x_far = decode_pcm16_bytes(frame[offset_x:offset_d])
    d_mic = decode_pcm16_bytes(frame[offset_d:expected])
    return int(seq_id), x_far, d_mic


def encode_ws_binary_out(
    seq_id: int, e_out: np.ndarray, erle_db: float, dtd_active: bool
) -> bytes:
    """Đóng gói khung nhị phân WebSocket đầu ra (Server -> Client)."""
    flags = 0x01 if dtd_active else 0x00
    return WS_OUT_HEADER.pack(
        int(seq_id) & 0xFFFFFFFF, flags, float(erle_db)
    ) + encode_pcm16_bytes(e_out)


def decode_ws_binary_out(frame: bytes) -> tuple[int, np.ndarray, float, bool]:
    """Giải mã khung nhị phân WebSocket đầu ra thành `(seq_id, e_out, erle_db, dtd_active)`."""
    if len(frame) < WS_OUT_HEADER.size:
        raise ValueError("Khung phản hồi nhị phân WebSocket quá ngắn.")
    seq_id, flags, erle_db = WS_OUT_HEADER.unpack_from(frame, 0)
    e_out = decode_pcm16_bytes(frame[WS_OUT_HEADER.size :])
    return int(seq_id), e_out, float(erle_db), bool(flags & 0x01)

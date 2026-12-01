"""Hằng số dùng chung toàn hệ thống Backend (`common/constants.py` — tương đương `constants.py` trong `django-crm`)."""

from __future__ import annotations

SERVICE_NAME: str = "dgt501_python_dsp_backend"

DEFAULT_HTTP_PORT: int = 8780
DEFAULT_DISCOVERY_PORT: int = 8781
DISCOVERY_PROBE: bytes = b"DGT501_DSP_API_DISCOVER"

# Ngưỡng bảo vệ tài nguyên RAM/CPU cho đầu vào REST PCM16 (tối thiểu 256 mẫu, tối đa 60 giây @ 48 kHz)
MIN_AUDIO_SAMPLES: int = 256
MAX_AUDIO_SAMPLES: int = 48000 * 60
ERLE_CURVE_POINTS: int = 48

# Thông số mặc định cho luồng Binary WebSocket Streaming AEC thời gian thực
WS_DEFAULT_SAMPLE_RATE: int = 16000
WS_DEFAULT_BLOCK_SIZE: int = 256
WS_DEFAULT_FILTER_LENGTH: int = 2048
WS_DEFAULT_STEP_SIZE: float = 0.30

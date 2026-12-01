"""Serializers (Pydantic DTO) cho miền AEC Studio (`studio/serializers.py` — tách biệt Request vs Server-Owned Response)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AecConfigDto(BaseModel):
    """Tham số cấu hình chuỗi xử lý Neural-Hybrid AEC (chỉ cho phép các trường điều khiển hợp lệ)."""

    model_config = ConfigDict(extra="ignore")

    sample_rate: int = Field(default=16000, ge=8000, le=48000)
    engine: Literal["PBFDAF", "NLMS"] = Field(default="PBFDAF")
    filter_length: int = Field(default=1024, ge=64, le=4096)
    step_size: float = Field(default=0.30, ge=0.01, le=1.5)
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_delay_align: bool = True
    enable_dtd: bool = True
    postfilter_mode: Literal["neural_tflite", "wiener_stft", "off"] = Field(
        default="neural_tflite"
    )
    dtd_threshold: float = Field(default=0.85, ge=0.1, le=2.5)
    max_delay_ms: float = Field(default=150.0, ge=10.0, le=500.0)


class DemoGenerateRequest(BaseModel):
    """Yêu cầu sinh bộ tín hiệu phòng vang & nói đè mô phỏng từ Python."""

    model_config = ConfigDict(extra="ignore")

    sample_rate: int = Field(default=16000, ge=8000, le=48000)
    duration_s: float = Field(default=3.5, ge=0.5, le=15.0)
    delay_ms: float = Field(default=25.0, ge=0.0, le=150.0)
    seed: int = Field(default=42)


class DemoGenerateResponse(BaseModel):
    """Bộ ba tín hiệu mô phỏng (PCM16 Base64) sinh bởi `DemoGeneratorService`."""

    sample_rate: int
    num_samples: int
    x_far_pcm16_b64: str
    d_mic_pcm16_b64: str
    s_near_pcm16_b64: str


class AecProcessRequest(BaseModel):
    """Yêu cầu chạy thuật toán khử tiếng vang trên tín hiệu gửi từ Client."""

    model_config = ConfigDict(extra="ignore")

    x_far_pcm16_b64: str
    d_mic_pcm16_b64: str
    config: AecConfigDto = Field(default_factory=AecConfigDto)


class AecProcessResponse(BaseModel):
    """Kết quả xử lý DSP đầy đủ (mọi chỉ số đo lường & `execution_host` là trường do Server sở hữu)."""

    sample_rate: int
    num_samples: int
    x_far_pcm16_b64: str
    d_mic_pcm16_b64: str
    e_out_pcm16_b64: str
    y_hat_pcm16_b64: str
    dtd_mask_bits_b64: str
    delay_samples: int
    erle_db: float
    dtd_ratio_pct: float
    elapsed_ms: float
    postfilter_backend: str
    postfilter_ms: float
    execution_host: str
    erle_curve_db: list[float] = Field(default_factory=list)
    weights_f32_b64: str = ""


class DemoAndProcessRequest(BaseModel):
    """Yêu cầu gộp 1 lần gọi: sinh tín hiệu mô phỏng và chạy ngay pipeline AEC trên Python."""

    model_config = ConfigDict(extra="ignore")

    duration_s: float = Field(default=3.5, ge=0.5, le=15.0)
    delay_ms: float = Field(default=25.0, ge=0.0, le=150.0)
    seed: int = Field(default=42)
    config: AecConfigDto = Field(default_factory=AecConfigDto)


class DemoAndProcessResponse(BaseModel):
    """Kết quả gộp cả tín hiệu gốc `s_near` và kết quả sau AEC."""

    s_near_pcm16_b64: str
    result: AecProcessResponse

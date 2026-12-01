"""Các lớp dữ liệu (Model / DTO) cho tab Live Streaming AEC 16 ms (tương đương Mobile `LiveHardwareState`).

Tầng Model thuần: không phụ thuộc PyQt5, `sounddevice` hay socket.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LiveStreamConfig:
    """Cấu hình 1 phiên stream thời gian thực (Loa tham chiếu -> Phòng -> Micro -> AEC từng khối)."""

    sample_rate: int = 16000
    block_size: int = 256  # 256 mẫu = 16 ms @ 16 kHz, khớp khung WebSocket của Backend
    use_remote: bool = True  # True: Cloud DSP qua WebSocket; False: Local `StreamingPBFDAFAEC`
    ws_url: str = ""
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_dtd: bool = True
    enable_postfilter: bool = True
    step_size: float = 0.30
    reference_gain: float = 0.6  # Âm lượng tín hiệu loa tham chiếu phát ra
    in_device: int | None = None
    out_device: int | None = None


@dataclass
class LiveStreamMetrics:
    """Chỉ số đo trực tiếp của phiên stream (mọi giá trị lấy từ khối âm thanh thật đã xử lý)."""

    running: bool = False
    execution_origin: str = ""
    frames_processed: int = 0
    frames_dropped: int = 0
    erle_db: float = 0.0
    dtd_active: bool = False
    far_rms_db: float = -60.0
    mic_rms_db: float = -60.0
    out_rms_db: float = -60.0
    block_latency_ms: float = 0.0  # Thời gian xử lý 1 khối (gồm khứ hồi mạng khi chạy Cloud)

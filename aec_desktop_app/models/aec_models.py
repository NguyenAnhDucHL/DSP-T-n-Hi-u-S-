"""Các lớp dữ liệu (Model / DTO) dùng chung giữa Controller, Service và View.

Tầng Model hoàn toàn độc lập, không phụ thuộc PyQt5 hay thư viện phần cứng âm thanh.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class AECConfig:
    """Tham số cấu hình cho chuỗi xử lý khử tiếng vang âm học (AEC).

    Parameters
    ----------
    sample_rate : int, default=16000
        Tần số lấy mẫu (Hz).
    engine : str, default='NLMS'
        Tên thuật toán lọc thích nghi ('NLMS' hoặc 'PBFDAF').
    filter_length : int, default=1024
        Độ dài bộ lọc FIR (số hệ số L).
    step_size : float, default=0.25
        Bước học chuẩn hóa (mu).
    enable_aec : bool, default=True
        Bật/tắt bộ lọc khử tiếng vang tuyến tính.
    enable_highpass : bool, default=True
        Bật/tắt tiền lọc thông cao Butterworth (< 85 Hz).
    enable_delay_align : bool, default=True
        Bật/tắt tự động ước lượng và căn trễ Loa–Micro bằng FFT Cross-Correlation.
    enable_dtd : bool, default=True
        Bật/tắt bộ phát hiện nói đè Geigel DTD.
    enable_postfilter : bool, default=False
        Bật/tắt hậu lọc phi tuyến Wiener trên miền STFT.
    dtd_threshold : float, default=0.85
        Ngưỡng tỷ số biên độ kích hoạt nói đè Geigel DTD.
    max_delay_ms : float, default=150.0
        Cửa sổ độ trễ âm học tối đa cần tìm kiếm (ms).
    """

    sample_rate: int = 16000
    engine: str = "NLMS"
    filter_length: int = 1024
    step_size: float = 0.25
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_delay_align: bool = True
    enable_dtd: bool = True
    enable_postfilter: bool = True
    postfilter_mode: str = "neural_tflite"
    dtd_threshold: float = 0.85
    max_delay_ms: float = 150.0


@dataclass
class AECResult:
    """Kết quả đầu ra và các chỉ số đo lường chất lượng sau một lần chạy AEC.

    Attributes
    ----------
    x_far : np.ndarray
        Tín hiệu loa tham chiếu đầu xa sau tiền lọc.
    d_mic : np.ndarray
        Tín hiệu thu từ micro (chứa tiếng vang + giọng gần + nhiễu).
    e_out : np.ndarray
        Tín hiệu sạch đầu ra sau khi triệt tiếng vang.
    y_hat : np.ndarray
        Tín hiệu tiếng vang ước lượng bởi bộ lọc thích nghi.
    dtd_mask : np.ndarray
        Mặt nạ boolean đánh dấu các mẫu đang có nói đè (DTD đóng băng trọng số).
    weights : np.ndarray
        Bộ trọng số đáp ứng xung phòng FIR hội tụ cuối cùng.
    delay_samples : int
        Độ trễ âm học ước lượng được giữa loa và micro (tính theo số mẫu).
    erle_db : float
        Chỉ số suy giảm tiếng vang ERLE (dB).
    dtd_ratio_pct : float
        Tỷ lệ phần trăm thời lượng bị gắn cờ nói đè (%).
    elapsed_ms : float
        Thời gian tính toán thực tế của thuật toán (ms).
    """

    x_far: np.ndarray
    d_mic: np.ndarray
    e_out: np.ndarray
    y_hat: np.ndarray
    dtd_mask: np.ndarray
    weights: np.ndarray
    delay_samples: int
    erle_db: float
    dtd_ratio_pct: float
    elapsed_ms: float
    postfilter_backend: str = "Tắt hậu lọc"


@dataclass(frozen=True)
class AudioDeviceInfo:
    """Thông tin một thiết bị âm thanh đầu vào (Micro) hoặc đầu ra (Loa)."""

    index: int | None
    label: str


@dataclass
class AudioSessionState:
    """Trạng thái dữ liệu âm thanh hiện tại của phiên làm việc trên ứng dụng."""

    sample_rate: int = 16000
    x_far: np.ndarray | None = None
    d_mic: np.ndarray | None = None
    last_result: AECResult | None = None

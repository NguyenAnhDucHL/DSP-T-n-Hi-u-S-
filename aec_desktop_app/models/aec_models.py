"""Các lớp dữ liệu (Model / DTO) dùng chung giữa Controller, Service và View.

Tái sử dụng `AECConfig`, `AECResult` trực tiếp từ gói lõi độc lập `aec_dsp_core`
và bổ sung DTO phiên âm thanh riêng của Desktop (`AudioDeviceInfo`, `AudioSessionState`).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core.models import AECConfig, AECResult  # noqa: E402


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


@dataclass(frozen=True)
class DiscoveredDspServer:
    """Một máy chủ `aec_dsp_backend` tìm thấy qua UDP LAN Discovery (tương đương Dart `DiscoveredDspServer`)."""

    host: str
    port: int
    hostname: str
    neural_ready: bool = False
    neural_backend: str = ""
    neural_model_bytes: int = 0

    @property
    def base_url(self) -> str:
        """Địa chỉ HTTP gốc để `DspApiClient` kết nối tới máy chủ này."""
        return f"http://{self.host}:{self.port}"

    @property
    def display_label(self) -> str:
        """Nhãn hiển thị trên giao diện: tên máy, địa chỉ và trạng thái mô hình Neural."""
        neural = "Neural sẵn sàng" if self.neural_ready else "chỉ Wiener"
        return f"{self.hostname} ({self.host}:{self.port}) · {neural}"


__all__ = [
    "AECConfig",
    "AECResult",
    "AudioDeviceInfo",
    "AudioSessionState",
    "DiscoveredDspServer",
]

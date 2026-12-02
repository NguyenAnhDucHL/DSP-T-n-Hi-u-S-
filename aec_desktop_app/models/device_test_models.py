"""Tầng Model — Kết quả kiểm tra thiết bị âm thanh Micro / Loa (Tab 4, không phụ thuộc PyQt5).

Mức đánh giá (`level`):
- `ok`   : đạt yêu cầu để demo AEC.
- `warn` : chạy được nhưng cần chỉnh (âm lượng nhỏ, bị rè, micro không nghe thấy loa...).
- `fail` : không dùng được (không có thiết bị, không mở được luồng âm thanh, micro im lặng).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

LEVEL_OK = "ok"
LEVEL_WARN = "warn"
LEVEL_FAIL = "fail"


@dataclass(frozen=True)
class AudioDeviceStatus:
    """Trạng thái thiết bị mặc định của hệ điều hành và số thiết bị Micro/Loa tìm thấy."""

    has_default_input: bool
    has_default_output: bool
    default_input_name: str
    default_output_name: str
    n_inputs: int
    n_outputs: int
    error: str = ""

    @property
    def level(self) -> str:
        if self.error or (self.n_inputs == 0 and self.n_outputs == 0):
            return LEVEL_FAIL
        if not self.has_default_input or not self.has_default_output:
            return LEVEL_WARN
        return LEVEL_OK

    def summary(self) -> str:
        if self.error:
            return f"Không đọc được thiết bị âm thanh: {self.error}"
        mic = self.default_input_name if self.has_default_input else "KHÔNG CÓ micro mặc định"
        spk = self.default_output_name if self.has_default_output else "KHÔNG CÓ loa mặc định"
        return (
            f"Micro mặc định: {mic}\nLoa mặc định: {spk}\n"
            f"Tìm thấy {self.n_inputs} thiết bị thu · {self.n_outputs} thiết bị phát"
        )


@dataclass(frozen=True)
class MicTestResult:
    """Kết quả thu thử Micro: mức đỉnh, mức nền, mức giọng nói và bản thu để nghe lại."""

    level: str
    verdict: str
    peak_dbfs: float = -120.0
    floor_dbfs: float = -120.0
    voice_dbfs: float = -120.0
    duration_s: float = 0.0
    sample_rate: int = 16000
    samples: np.ndarray = field(default_factory=lambda: np.zeros(0), compare=False, repr=False)

    @property
    def ok(self) -> bool:
        return self.level != LEVEL_FAIL

    def detail(self) -> str:
        if self.duration_s <= 0:
            return self.verdict
        return (
            f"{self.verdict}\nĐỉnh {self.peak_dbfs:.1f} dBFS · giọng nói {self.voice_dbfs:.1f} dBFS"
            f" · nền {self.floor_dbfs:.1f} dBFS · {self.duration_s:.1f} s"
        )


@dataclass(frozen=True)
class EchoPathResult:
    """Kết quả đo đường tiếng vọng Loa -> Phòng -> Micro (điều kiện cần để AEC có việc để khử)."""

    level: str
    verdict: str
    delay_samples: int = 0
    delay_ms: float = 0.0
    coupling_db: float = -120.0
    correlation: float = 0.0
    mic_peak_dbfs: float = -120.0

    @property
    def ok(self) -> bool:
        return self.level != LEVEL_FAIL

    def detail(self) -> str:
        if self.correlation <= 0 and self.mic_peak_dbfs <= -120:
            return self.verdict
        return (
            f"{self.verdict}\nTrễ Loa→Micro {self.delay_ms:.1f} ms ({self.delay_samples} mẫu)"
            f" · độ suy hao {self.coupling_db:+.1f} dB · tương quan {self.correlation:.2f}"
        )

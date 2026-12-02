"""Tầng Service — Kiểm tra Micro / Loa / đường tiếng vọng trước khi demo AEC (không import PyQt5).

Ba bài kiểm tra:
1. `test_microphone`: thu 3 s, báo mức đỉnh / giọng nói / nền và đánh giá micro.
2. `play_tone`: phát âm 1 kHz để kiểm tra loa.
3. `test_echo_path`: phát quét tần (chirp) ra loa đồng thời thu micro, dùng `DelayEstimator`
   của `aec_dsp_core` đo độ trễ Loa -> Micro và độ suy hao. Nếu micro không nghe thấy loa
   (đeo tai nghe, loa tắt) thì không có tiếng vọng nên ERLE của AEC sẽ gần 0 dB.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import numpy as np
from models.aec_models import AudioDeviceInfo
from models.device_test_models import (
    LEVEL_FAIL,
    LEVEL_OK,
    LEVEL_WARN,
    AudioDeviceStatus,
    EchoPathResult,
    MicTestResult,
)

from aec_dsp_core.processors import DelayEstimator
from aec_dsp_core.processors.metrics import rms_db

try:
    import sounddevice as _sd
except Exception:  # pragma: no cover - phụ thuộc môi trường
    _sd = None

TEST_SAMPLE_RATE = 16000
METER_BLOCK = 800  # 50 ms mỗi lần cập nhật thanh mức
SILENT_PEAK_DBFS = -55.0
QUIET_VOICE_DBFS = -40.0
CLIP_PEAK_DBFS = -1.0
ECHO_MIN_CORRELATION = 0.15
ECHO_MAX_DELAY_MS = 600.0


def _db(value: float) -> float:
    return float(20.0 * np.log10(max(float(value), 1e-6)))


def classify_mic_level(peak_dbfs: float, voice_dbfs: float) -> tuple[str, str]:
    """Đánh giá micro từ mức đỉnh và mức giọng nói (phân vị 90 của các khối 50 ms)."""
    if peak_dbfs < SILENT_PEAK_DBFS:
        return LEVEL_FAIL, (
            "Micro không thu được tiếng (gần như im lặng). Kiểm tra: micro đã cắm đúng lỗ "
            "Mic In, không bị tắt tiếng, và Windows cho phép ứng dụng dùng micro."
        )
    if peak_dbfs > CLIP_PEAK_DBFS:
        return LEVEL_WARN, "Tiếng quá to, có thể bị rè (clipping). Giảm Input volume của micro."
    if voice_dbfs < QUIET_VOICE_DBFS:
        return LEVEL_WARN, (
            "Thu được nhưng rất nhỏ. Tăng Input volume (Settings → Sound) hoặc nói gần micro hơn."
        )
    return LEVEL_OK, "Micro hoạt động tốt."


def friendly_audio_error(exc: Exception, kind: str) -> str:
    """Đổi lỗi PortAudio khó hiểu thành hướng dẫn tiếng Việt."""
    text = str(exc)
    if "device -1" in text or "Invalid device" in text or "No Default" in text:
        if kind == "input":
            return "Windows chưa có micro mặc định. Cắm micro rồi bấm 'Làm mới thiết bị'."
        if kind == "output":
            return "Windows chưa có loa mặc định. Cắm loa/tai nghe rồi bấm 'Làm mới thiết bị'."
        return "Thiếu micro hoặc loa mặc định. Cắm thiết bị rồi bấm 'Làm mới thiết bị'."
    return f"Không mở được thiết bị âm thanh: {text}"


def build_echo_probe(sample_rate: int = TEST_SAMPLE_RATE, duration_s: float = 1.2) -> np.ndarray:
    """Quét tần 300–3400 Hz (dải thoại) có đệm im lặng cuối để thu hết tiếng vọng trễ."""
    n = int(sample_rate * duration_s)
    t = np.arange(n) / sample_rate
    f0, f1 = 300.0, 3400.0
    phase = 2 * np.pi * (f0 * t + (f1 - f0) * t**2 / (2 * duration_s))
    chirp = 0.3 * np.sin(phase)
    fade = int(0.02 * sample_rate)
    ramp = np.linspace(0.0, 1.0, fade)
    chirp[:fade] *= ramp
    chirp[-fade:] *= ramp[::-1]
    pad = np.zeros(int(sample_rate * ECHO_MAX_DELAY_MS / 1000.0))
    return np.concatenate([chirp, pad]).astype(np.float64)


class AudioDeviceTestService:
    """Chạy các bài kiểm tra thiết bị âm thanh; `backend` mặc định là module `sounddevice`."""

    def __init__(self, backend: Any | None = None, sample_rate: int = TEST_SAMPLE_RATE) -> None:
        self._sd = backend if backend is not None else _sd
        self.sample_rate = sample_rate

    @property
    def is_available(self) -> bool:
        return self._sd is not None

    def refresh_devices(self) -> None:
        """Khởi động lại PortAudio để nhận micro/loa vừa cắm (không cần tắt app)."""
        terminate = getattr(self._sd, "_terminate", None)
        initialize = getattr(self._sd, "_initialize", None)
        if callable(terminate) and callable(initialize):
            terminate()
            initialize()

    def list_devices(self) -> tuple[list[AudioDeviceInfo], list[AudioDeviceInfo]]:
        inputs = [AudioDeviceInfo(index=None, label="Mặc định hệ thống")]
        outputs = [AudioDeviceInfo(index=None, label="Mặc định hệ thống")]
        if self._sd is None:
            return inputs, outputs
        for idx, dev in enumerate(self._sd.query_devices()):
            if dev["max_input_channels"] > 0:
                inputs.append(AudioDeviceInfo(index=idx, label=f"[{idx}] {dev['name']}"))
            if dev["max_output_channels"] > 0:
                outputs.append(AudioDeviceInfo(index=idx, label=f"[{idx}] {dev['name']}"))
        return inputs, outputs

    def device_status(self) -> AudioDeviceStatus:
        if self._sd is None:
            return AudioDeviceStatus(False, False, "", "", 0, 0, error="thiếu thư viện sounddevice")
        try:
            devices = list(self._sd.query_devices())
            in_idx, out_idx = (int(i) if i is not None else -1 for i in self._sd.default.device)
        except Exception as exc:
            return AudioDeviceStatus(False, False, "", "", 0, 0, error=str(exc))

        def name_of(idx: int, key: str) -> str:
            if 0 <= idx < len(devices) and devices[idx][key] > 0:
                return str(devices[idx]["name"])
            return ""

        in_name = name_of(in_idx, "max_input_channels")
        out_name = name_of(out_idx, "max_output_channels")
        return AudioDeviceStatus(
            has_default_input=bool(in_name),
            has_default_output=bool(out_name),
            default_input_name=in_name,
            default_output_name=out_name,
            n_inputs=sum(1 for d in devices if d["max_input_channels"] > 0),
            n_outputs=sum(1 for d in devices if d["max_output_channels"] > 0),
        )

    def test_microphone(
        self,
        in_device: int | None,
        duration_s: float = 3.0,
        on_level: Callable[[float], None] | None = None,
        stop_event: threading.Event | None = None,
    ) -> MicTestResult:
        if self._sd is None:
            return MicTestResult(LEVEL_FAIL, "Thiếu thư viện sounddevice.")
        n_blocks = max(1, int(duration_s * self.sample_rate / METER_BLOCK))
        blocks: list[np.ndarray] = []
        try:
            with self._sd.InputStream(
                samplerate=self.sample_rate,
                blocksize=METER_BLOCK,
                channels=1,
                dtype="float32",
                device=in_device,
            ) as stream:
                for _ in range(n_blocks):
                    if stop_event is not None and stop_event.is_set():
                        break
                    data, _overflow = stream.read(METER_BLOCK)
                    block = np.asarray(data, dtype=np.float64).reshape(-1)
                    blocks.append(block)
                    if on_level is not None:
                        on_level(rms_db(block, floor_db=-90.0))
        except Exception as exc:
            return MicTestResult(LEVEL_FAIL, friendly_audio_error(exc, "input"))

        if not blocks:
            return MicTestResult(LEVEL_FAIL, "Đã dừng trước khi thu được dữ liệu.")
        samples = np.concatenate(blocks)
        block_db = np.array([rms_db(b, floor_db=-120.0) for b in blocks])
        peak = _db(float(np.max(np.abs(samples))))
        voice = float(np.percentile(block_db, 90))
        level, verdict = classify_mic_level(peak, voice)
        return MicTestResult(
            level=level,
            verdict=verdict,
            peak_dbfs=peak,
            floor_dbfs=float(np.percentile(block_db, 10)),
            voice_dbfs=voice,
            duration_s=samples.size / self.sample_rate,
            sample_rate=self.sample_rate,
            samples=samples,
        )

    def _play(self, audio: np.ndarray, out_device: int | None) -> str:
        if self._sd is None:
            return "Thiếu thư viện sounddevice."
        try:
            self._sd.play(audio.astype(np.float32), self.sample_rate, device=out_device)
            self._sd.wait()
        except Exception as exc:
            return friendly_audio_error(exc, "output")
        return ""

    def play_tone(
        self, out_device: int | None, freq_hz: float = 1000.0, duration_s: float = 1.0
    ) -> str:
        """Phát âm thử; trả về chuỗi lỗi (rỗng nếu thành công)."""
        t = np.arange(int(self.sample_rate * duration_s)) / self.sample_rate
        tone = 0.25 * np.sin(2 * np.pi * freq_hz * t)
        return self._play(tone, out_device)

    def play_clip(self, samples: np.ndarray, out_device: int | None) -> str:
        if samples.size == 0:
            return "Chưa có bản thu. Hãy bấm 'Thử Micro' trước."
        peak = float(np.max(np.abs(samples))) or 1.0
        return self._play(samples * min(1.0, 0.8 / peak), out_device)

    def test_echo_path(self, in_device: int | None, out_device: int | None) -> EchoPathResult:
        if self._sd is None:
            return EchoPathResult(LEVEL_FAIL, "Thiếu thư viện sounddevice.")
        probe = build_echo_probe(self.sample_rate)
        try:
            rec = self._sd.playrec(
                probe.astype(np.float32).reshape(-1, 1),
                self.sample_rate,
                channels=1,
                device=(in_device, out_device),
            )
            self._sd.wait()
        except Exception as exc:
            return EchoPathResult(LEVEL_FAIL, friendly_audio_error(exc, "both"))
        mic = np.asarray(rec, dtype=np.float64).reshape(-1)[: probe.size]
        return analyze_echo_path(probe, mic, self.sample_rate)


def analyze_echo_path(probe: np.ndarray, mic: np.ndarray, sample_rate: int) -> EchoPathResult:
    """Đo trễ (DelayEstimator của core), tương quan chuẩn hóa và độ suy hao Loa -> Micro."""
    mic_peak = _db(float(np.max(np.abs(mic)))) if mic.size else -120.0
    if mic_peak < SILENT_PEAK_DBFS:
        return EchoPathResult(
            LEVEL_FAIL,
            "Micro không thu được gì trong lúc loa phát. Kiểm tra micro bằng 'Thử Micro'.",
            mic_peak_dbfs=mic_peak,
        )
    estimator = DelayEstimator(sample_rate=sample_rate, max_delay_ms=ECHO_MAX_DELAY_MS)
    delay = estimator.estimate(probe, mic)
    n = min(probe.size, mic.size - delay)
    x_seg = probe[:n]
    d_seg = mic[delay : delay + n]
    denom = float(np.sqrt(np.sum(x_seg**2) * np.sum(d_seg**2))) or 1.0
    corr = float(abs(np.sum(x_seg * d_seg)) / denom)
    coupling = rms_db(d_seg, floor_db=-120.0) - rms_db(x_seg, floor_db=-120.0)
    delay_ms = 1000.0 * delay / sample_rate
    if corr < ECHO_MIN_CORRELATION:
        level, verdict = LEVEL_WARN, (
            "Micro KHÔNG nghe thấy loa (đang đeo tai nghe, hoặc loa quá nhỏ). Không có tiếng vọng "
            "nên AEC không có gì để khử: ERLE sẽ gần 0 dB. Muốn demo AEC hãy dùng loa ngoài."
        )
    else:
        level, verdict = LEVEL_OK, (
            "Micro nghe thấy loa: có đường tiếng vọng thật, đủ điều kiện demo AEC."
        )
    return EchoPathResult(
        level=level,
        verdict=verdict,
        delay_samples=int(delay),
        delay_ms=delay_ms,
        coupling_db=float(coupling),
        correlation=corr,
        mic_peak_dbfs=mic_peak,
    )

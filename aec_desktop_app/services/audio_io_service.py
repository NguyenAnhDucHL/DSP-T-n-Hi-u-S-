"""Dịch vụ đọc/ghi tệp âm thanh WAV và tương tác thiết bị Loa/Micro (Audio I/O Service).

Tầng Service hoàn toàn độc lập với PyQt5 để có thể tái sử dụng cho CLI hoặc API.
"""

from __future__ import annotations

import os
from typing import Any

import numpy as np
from models.aec_models import AudioDeviceInfo
from scipy import signal
from scipy.io import wavfile

try:
    import sounddevice as sd
except Exception:
    sd = None


class AudioIOService:
    """Quản lý đọc/ghi file WAV, liệt kê thiết bị và phát/thu âm thanh phần cứng."""

    @property
    def is_audio_available(self) -> bool:
        """Kiểm tra thư viện `sounddevice` có sẵn sàng hay không."""
        return sd is not None

    def list_devices(self) -> tuple[list[AudioDeviceInfo], list[AudioDeviceInfo]]:
        """Trả về danh sách (thiết bị Micro đầu vào, thiết bị Loa đầu ra)."""
        inputs = [AudioDeviceInfo(index=None, label="Mặc định hệ thống")]
        outputs = [AudioDeviceInfo(index=None, label="Mặc định hệ thống")]
        if sd is None:
            return inputs, outputs

        try:
            devices: Any = sd.query_devices()
            for idx, dev in enumerate(devices):
                if dev["max_input_channels"] > 0:
                    inputs.append(AudioDeviceInfo(index=idx, label=f"[{idx}] {dev['name']}"))
                if dev["max_output_channels"] > 0:
                    outputs.append(AudioDeviceInfo(index=idx, label=f"[{idx}] {dev['name']}"))
        except Exception:
            pass
        return inputs, outputs

    def load_wav_mono(self, path: str, target_sr: int = 16000) -> tuple[np.ndarray, int]:
        """Đọc file WAV thành mảng float64 mono chuẩn hóa và tự động resample về `target_sr`."""
        sr, data = wavfile.read(path)
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        if np.issubdtype(data.dtype, np.integer):
            max_val = float(np.iinfo(data.dtype).max)
            audio = data.astype(np.float64) / max_val
        else:
            audio = data.astype(np.float64)

        if sr != target_sr and len(audio) > 8:
            num = int(round(len(audio) * target_sr / sr))
            audio = np.asarray(signal.resample(audio, num), dtype=np.float64)
            sr = target_sr
        return audio, sr

    def save_wav_int16(self, path: str, audio: np.ndarray, sample_rate: int) -> None:
        """Ghi mảng âm thanh float64 chuẩn hóa ra file WAV PCM 16-bit."""
        clipped = np.clip(audio, -1.0, 1.0)
        pcm = (clipped * 32767.0).astype(np.int16)
        wavfile.write(path, sample_rate, pcm)

    def export_before_after(
        self, folder: str, d_mic: np.ndarray, e_out: np.ndarray, sample_rate: int
    ) -> tuple[str, str]:
        """Xuất cặp file WAV trước và sau khi khử tiếng vang vào thư mục chỉ định."""
        p_before = os.path.join(folder, "before_aec_mic.wav")
        p_after = os.path.join(folder, "after_aec_clean.wav")
        self.save_wav_int16(p_before, d_mic, sample_rate)
        self.save_wav_int16(p_after, e_out, sample_rate)
        return p_before, p_after

    def play(self, audio: np.ndarray, sample_rate: int, out_device: int | None = None) -> None:
        """Phát tín hiệu âm thanh ra loa đã chọn."""
        if sd is None:
            return
        sd.stop()
        sd.play(audio.astype(np.float32), samplerate=sample_rate, device=out_device)

    def stop(self) -> None:
        """Dừng phát âm thanh ngay lập tức."""
        if sd is not None:
            sd.stop()

    def record(
        self, duration_s: float, sample_rate: int, in_device: int | None = None
    ) -> np.ndarray:
        """Ghi âm micro `duration_s` giây (chặn tới khi xong: gọi từ luồng nền)."""
        if sd is None:
            raise RuntimeError("Thư viện sounddevice chưa sẵn sàng.")
        frames = max(1, int(round(duration_s * sample_rate)))
        recorded = sd.rec(
            frames, samplerate=sample_rate, channels=1, dtype="float32", device=in_device
        )
        sd.wait()
        return np.asarray(recorded[:, 0], dtype=np.float64)

    def play_and_record_loopback(
        self,
        probe_signal: np.ndarray,
        sample_rate: int,
        in_device: int | None = None,
        out_device: int | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Phát đồng bộ `probe_signal` ra loa và thu lại qua micro (Full-duplex)."""
        if sd is None:
            raise RuntimeError("Thư viện sounddevice chưa sẵn sàng.")
        dev_arg = (
            (in_device, out_device) if (in_device is not None or out_device is not None) else None
        )
        probe_f32 = probe_signal.astype(np.float32)
        recorded = sd.playrec(
            probe_f32,
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            device=dev_arg,
        )
        sd.wait()
        d_mic = recorded[:, 0].astype(np.float64)
        return probe_f32.astype(np.float64), d_mic

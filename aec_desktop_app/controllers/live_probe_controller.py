"""Tầng Controller — Ghi âm giọng người dùng / nạp WAV làm tiếng loa cho chế độ Live (Tab 1).

Ghi âm chạy trên `QThread` để không chặn giao diện. `AECController` hỏi `probe_for_live()`
để biết phát gì ra loa trước khi phát & thu.
"""

from __future__ import annotations

import os
from collections.abc import Callable

import numpy as np
from models.live_probe import (
    PROBE_SYNTHETIC,
    PROBE_VOICE,
    PROBE_WAV,
    is_silent,
    prepare_probe,
)
from PyQt5.QtCore import QObject, QThread, pyqtSignal
from services.audio_io_service import AudioIOService
from views.live_source_panel import LiveSourcePanel


class VoiceRecordWorker(QThread):
    """Ghi âm micro trên luồng nền."""

    finished_signal = pyqtSignal(object, str)

    def __init__(
        self, audio_service: AudioIOService, duration_s: float, sample_rate: int,
        in_device: int | None,
    ) -> None:
        super().__init__()
        self.audio_service = audio_service
        self.duration_s = duration_s
        self.sample_rate = sample_rate
        self.in_device = in_device

    def run(self) -> None:
        try:
            audio = self.audio_service.record(self.duration_s, self.sample_rate, self.in_device)
            self.finished_signal.emit(audio, "")
        except Exception as exc:
            self.finished_signal.emit(None, str(exc))


class LiveProbeController(QObject):
    """Giữ tín hiệu loa người dùng chọn (giọng ghi âm hoặc WAV) cho lần Phát & Thu Live."""

    def __init__(
        self,
        panel: LiveSourcePanel,
        audio_service: AudioIOService,
        *,
        sample_rate: int,
        get_in_device: Callable[[], int | None],
        ask_wav_path: Callable[[], str],
        show_error: Callable[[str, str], None],
    ) -> None:
        super().__init__()
        self.panel = panel
        self.audio_service = audio_service
        self.sample_rate = sample_rate
        self._get_in_device = get_in_device
        self._ask_wav_path = ask_wav_path
        self._show_error = show_error
        self._probes: dict[str, tuple[np.ndarray, str]] = {}
        self._worker: VoiceRecordWorker | None = None
        panel.record_voice_requested.connect(self.handle_record_voice)
        panel.browse_probe_requested.connect(self.handle_browse_probe)

    @property
    def is_recording(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def handle_record_voice(self, duration_s: float) -> None:
        if not self.audio_service.is_audio_available:
            self._show_error("Thiếu sounddevice", "Không thể truy cập micro để ghi âm.")
            return
        if self.is_recording:
            return
        self.panel.set_recording(True, duration_s)
        self._worker = VoiceRecordWorker(
            self.audio_service, duration_s, self.sample_rate, self._get_in_device()
        )
        self._worker.finished_signal.connect(self._on_recorded)
        self._worker.start()

    def _on_recorded(self, audio: object, err: str) -> None:
        self.panel.set_recording(False)
        if err or not isinstance(audio, np.ndarray):
            self._show_error("Lỗi ghi âm", err or "Không nhận được dữ liệu từ micro.")
            return
        self.set_probe(PROBE_VOICE, audio, "giọng bạn vừa ghi")

    def handle_browse_probe(self) -> None:
        path = self._ask_wav_path()
        if not path:
            return
        try:
            audio, _ = self.audio_service.load_wav_mono(path, target_sr=self.sample_rate)
        except Exception as exc:
            self._show_error("Lỗi đọc file WAV", str(exc))
            return
        self.set_probe(PROBE_WAV, audio, os.path.basename(path))

    def set_probe(self, key: str, audio: np.ndarray, name: str) -> None:
        if is_silent(audio):
            self._probes.pop(key, None)
            self.panel.set_probe_info(
                f"Không nghe thấy tiếng trong {name}: kiểm tra micro / file rồi thử lại."
            )
            return
        self._probes[key] = (np.asarray(audio, dtype=np.float64), name)
        secs = len(audio) / self.sample_rate
        self.panel.set_probe_info(
            f"Đã có {name} ({secs:.1f} giây). Bấm 'Phát & Thu Live' để phát ra loa và khử vang."
        )

    def probe_for_live(self) -> tuple[np.ndarray | None, str, str]:
        """Trả về `(tín hiệu loa, mô tả, lỗi)`. Tín hiệu `None` + không lỗi = dùng âm mẫu."""
        key = self.panel.source_key()
        if key == PROBE_SYNTHETIC:
            return None, "âm mẫu tổng hợp", ""
        if self.is_recording:
            return None, "", "Đang ghi âm, chờ ghi xong rồi hãy phát."
        stored = self._probes.get(key)
        if stored is None:
            missing = (
                "Chưa có giọng ghi âm: bấm 'Ghi âm giọng tôi' trước."
                if key == PROBE_VOICE
                else "Chưa chọn file WAV: bấm 'Chọn file WAV...' trước."
            )
            return None, "", missing
        audio, name = stored
        return prepare_probe(audio, self.panel.duration_s(), self.sample_rate), name, ""

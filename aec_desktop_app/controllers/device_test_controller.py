"""Tầng Controller — Tab 4 Kiểm tra Micro & Loa (cầu nối `DeviceTestView` <-> `AudioDeviceTestService`).

Mọi bài kiểm tra (thu 3 s, phát âm, đo tiếng vọng) chạy trên `DeviceTestWorker(QThread)`
để không chặn Qt Main Thread. Mức micro được đẩy về giao diện qua `pyqtSignal`.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import numpy as np
from models.aec_models import AudioDeviceInfo
from models.device_test_models import MicTestResult
from PyQt5.QtCore import QObject, QThread, pyqtSignal
from services.audio_device_test_service import AudioDeviceTestService
from views.device_test_view import DeviceTestView

TaskFn = Callable[[Callable[[float], None]], object]


class DeviceTestWorker(QThread):
    """Chạy một bài kiểm tra thiết bị ở luồng nền và trả kết quả qua Signal."""

    level_signal = pyqtSignal(float)
    finished_signal = pyqtSignal(object, str)

    def __init__(self, task: TaskFn) -> None:
        super().__init__()
        self._task = task

    def run(self) -> None:
        try:
            result = self._task(self.level_signal.emit)
            self.finished_signal.emit(result, "")
        except Exception as exc:
            self.finished_signal.emit(None, str(exc))


class DeviceTestController(QObject):
    """Điều phối Tab 4; báo cho các tab khác khi danh sách thiết bị thay đổi."""

    devices_refreshed = pyqtSignal(object, object)

    def __init__(
        self,
        view: DeviceTestView,
        service: AudioDeviceTestService | None = None,
        is_audio_busy: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__()
        self.view = view
        self.service = service or AudioDeviceTestService()
        self._is_audio_busy = is_audio_busy or (lambda: False)
        self._worker: DeviceTestWorker | None = None
        self._stop_event = threading.Event()
        self._last_clip = np.zeros(0)

        view.refresh_requested.connect(self.handle_refresh)
        view.mic_test_requested.connect(self.handle_mic_test)
        view.playback_requested.connect(self.handle_playback)
        view.speaker_test_requested.connect(self.handle_speaker_test)
        view.echo_test_requested.connect(self.handle_echo_test)

    def initialize(self) -> None:
        self._load_devices()

    def _load_devices(self) -> tuple[list[AudioDeviceInfo], list[AudioDeviceInfo]]:
        inputs, outputs = self.service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        self.view.set_device_status(self.service.device_status())
        return inputs, outputs

    def handle_refresh(self) -> None:
        if self._worker is not None:
            return
        if self._is_audio_busy():
            self.view.show_running(
                "device",
                "Đang gọi (Tab 2) hoặc đang stream (Tab 3). Dừng lại rồi mới làm mới thiết bị.",
            )
            return
        try:
            self.service.refresh_devices()
        except Exception as exc:
            self.view.show_running("device", f"Không khởi động lại được âm thanh: {exc}")
            return
        inputs, outputs = self._load_devices()
        self.devices_refreshed.emit(inputs, outputs)

    def handle_mic_test(self) -> None:
        in_dev = self.view.selected_input_device()
        self._stop_event.clear()
        self._start(
            "mic",
            "Đang thu... hãy nói vào micro trong 3 giây.",
            lambda on_level: self.service.test_microphone(
                in_dev, on_level=on_level, stop_event=self._stop_event
            ),
            self._on_mic_done,
        )

    def handle_playback(self) -> None:
        out_dev = self.view.selected_output_device()
        clip = self._last_clip
        self._start(
            "mic",
            "Đang phát lại bản thu...",
            lambda _lvl: self.service.play_clip(clip, out_dev),
            self._on_playback_done,
        )

    def handle_speaker_test(self) -> None:
        out_dev = self.view.selected_output_device()
        self._start(
            "speaker",
            "Đang phát âm 1 kHz...",
            lambda _lvl: self.service.play_tone(out_dev),
            lambda res: self.view.show_speaker_result(str(res)),
        )

    def handle_echo_test(self) -> None:
        in_dev = self.view.selected_input_device()
        out_dev = self.view.selected_output_device()
        self._start(
            "echo",
            "Đang phát quét tần ra loa và thu micro (khoảng 2 giây)...",
            lambda _lvl: self.service.test_echo_path(in_dev, out_dev),
            self.view.show_echo_result,
        )

    def _start(
        self,
        target: str,
        running_text: str,
        task: TaskFn,
        on_done: Callable[[Any], None],
    ) -> None:
        if self._worker is not None:
            return
        self.view.set_busy(True)
        self.view.show_running(target, running_text)
        worker = DeviceTestWorker(task)
        worker.level_signal.connect(self.view.set_mic_level)

        def finished(result: object, err: str) -> None:
            self._worker = None
            self.view.set_busy(False)
            if err:
                self.view.show_running(target, f"Lỗi: {err}")
            else:
                on_done(result)
            self.view.set_playback_enabled(self._last_clip.size > 0)

        worker.finished_signal.connect(finished)
        self._worker = worker
        worker.start()

    def _on_mic_done(self, result: object) -> None:
        if isinstance(result, MicTestResult):
            self._last_clip = result.samples
            self.view.show_mic_result(result)

    def _on_playback_done(self, result: object) -> None:
        self.view.show_playback_error(str(result))

    def wait_for_pending(self, timeout_ms: int = 8000) -> None:
        """Chờ bài kiểm tra đang chạy kết thúc (dùng cho kiểm thử tự động)."""
        from PyQt5.QtCore import QCoreApplication, QElapsedTimer

        timer = QElapsedTimer()
        timer.start()
        while self._worker is not None and timer.elapsed() < timeout_ms:
            QCoreApplication.processEvents()
            QThread.msleep(10)

    def shutdown(self) -> None:
        self._stop_event.set()
        worker = self._worker
        if worker is not None:
            worker.wait(5000)

"""Kiểm thử Tab 4 Kiểm tra Micro & Loa với thiết bị âm thanh giả lập (chạy được trên CI không có micro)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.device_test_models import LEVEL_FAIL, LEVEL_OK, LEVEL_WARN  # noqa: E402
from services.audio_device_test_service import (  # noqa: E402
    METER_BLOCK,
    AudioDeviceTestService,
    analyze_echo_path,
    build_echo_probe,
    classify_mic_level,
)

SR = 16000
DEVICES = [
    {"name": "Speakers (Fake)", "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Microphone (Fake)", "max_input_channels": 1, "max_output_channels": 0},
]


class FakeInputStream:
    def __init__(self, signal: np.ndarray, **_kwargs: Any) -> None:
        self._signal = signal
        self._pos = 0

    def __enter__(self) -> FakeInputStream:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def read(self, frames: int) -> tuple[np.ndarray, bool]:
        chunk = self._signal[self._pos : self._pos + frames]
        self._pos += frames
        if chunk.size < frames:
            chunk = np.pad(chunk, (0, frames - chunk.size))
        return chunk.reshape(-1, 1).astype(np.float32), False


class FakeSd:
    """Thay thế module `sounddevice`: micro trả `mic_signal`, playrec trả tiếng vọng trễ."""

    def __init__(
        self,
        mic_signal: np.ndarray | None = None,
        default: tuple[int, int] = (1, 0),
        echo_delay: int = 0,
        echo_gain: float = 0.0,
    ) -> None:
        rng = np.random.default_rng(0)
        self.mic_signal = mic_signal if mic_signal is not None else np.zeros(SR * 4)
        self.default = SimpleNamespace(device=list(default))
        self.echo_delay = echo_delay
        self.echo_gain = echo_gain
        self.noise = rng.standard_normal(SR * 4) * 1e-3
        self.played: list[np.ndarray] = []
        self.refreshed = 0

    def query_devices(self) -> list[dict[str, Any]]:
        return DEVICES

    def InputStream(self, **kwargs: Any) -> FakeInputStream:  # noqa: N802
        if kwargs.get("device") is None and self.default.device[0] < 0:
            raise RuntimeError("Error querying device -1")
        return FakeInputStream(self.mic_signal)

    def play(self, audio: np.ndarray, _sr: int, device: int | None = None) -> None:
        if device is None and self.default.device[1] < 0:
            raise RuntimeError("Error querying device -1")
        self.played.append(np.asarray(audio))

    def wait(self) -> None:
        return None

    def playrec(self, data: np.ndarray, _sr: int, channels: int, device: Any) -> np.ndarray:
        x = np.asarray(data, dtype=np.float64).reshape(-1)
        y = np.zeros_like(x)
        if self.echo_gain > 0:
            y[self.echo_delay :] = self.echo_gain * x[: x.size - self.echo_delay]
        y += self.noise[: x.size]
        return y.reshape(-1, channels)

    def _terminate(self) -> None:
        self.refreshed += 1

    def _initialize(self) -> None:
        return None


def _speech_like(seconds: float = 3.0, amp: float = 0.2) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    envelope = (np.sin(2 * np.pi * 2.0 * t) > 0).astype(float)
    return amp * envelope * np.sin(2 * np.pi * 220 * t)


def test_classify_mic_level_thresholds() -> None:
    assert classify_mic_level(-70.0, -80.0)[0] == LEVEL_FAIL
    assert classify_mic_level(-20.0, -50.0)[0] == LEVEL_WARN
    assert classify_mic_level(-0.2, -10.0)[0] == LEVEL_WARN
    assert classify_mic_level(-12.0, -25.0)[0] == LEVEL_OK


def test_mic_test_reports_good_level_and_live_meter() -> None:
    svc = AudioDeviceTestService(backend=FakeSd(mic_signal=_speech_like()))
    levels: list[float] = []
    res = svc.test_microphone(None, duration_s=3.0, on_level=levels.append)
    assert res.level == LEVEL_OK, res.verdict
    assert len(levels) == int(3.0 * SR / METER_BLOCK)
    assert res.samples.size == len(levels) * METER_BLOCK
    assert -20.0 < res.peak_dbfs < -10.0


def test_mic_test_without_default_microphone_gives_clear_message() -> None:
    svc = AudioDeviceTestService(backend=FakeSd(default=(-1, 0)))
    res = svc.test_microphone(None, duration_s=1.0)
    assert res.level == LEVEL_FAIL
    assert "chưa có micro mặc định" in res.verdict
    status = svc.device_status()
    assert not status.has_default_input and status.has_default_output
    assert status.level == LEVEL_WARN


def test_silent_microphone_is_reported_as_fail() -> None:
    svc = AudioDeviceTestService(backend=FakeSd(mic_signal=np.zeros(SR * 3)))
    assert svc.test_microphone(None, duration_s=2.0).level == LEVEL_FAIL


@pytest.mark.parametrize("delay_ms", [40.0, 180.0])
def test_echo_path_measures_delay_with_core_estimator(delay_ms: float) -> None:
    delay = int(SR * delay_ms / 1000)
    svc = AudioDeviceTestService(backend=FakeSd(echo_delay=delay, echo_gain=0.1))
    res = svc.test_echo_path(None, None)
    assert res.level == LEVEL_OK, res.verdict
    assert abs(res.delay_samples - delay) <= 2
    assert -22.0 < res.coupling_db < -18.0  # gain 0.1 ≈ -20 dB


def test_echo_path_detects_microphone_not_hearing_speaker() -> None:
    probe = build_echo_probe(SR)
    rng = np.random.default_rng(1)
    unrelated = rng.standard_normal(probe.size) * 0.05  # micro thu tiếng khác, không có loa
    res = analyze_echo_path(probe, unrelated, SR)
    assert res.level == LEVEL_WARN
    assert "KHÔNG nghe thấy loa" in res.verdict


def test_tab4_runs_mic_test_and_refresh_updates_other_tabs() -> None:
    from PyQt5.QtWidgets import QApplication

    _qapp = QApplication.instance() or QApplication([])
    from app import create_application

    fake = FakeSd(mic_signal=_speech_like())
    view, controller = create_application(
        prefer_remote=False,
        device_test_service=AudioDeviceTestService(backend=fake),
    )
    assert view.tabs.count() == 4
    assert view.tabs.widget(3) is view.device_test_view
    dev_ctrl = controller.device_test_controller
    assert dev_ctrl is not None

    tab4 = view.device_test_view
    assert "Microphone (Fake)" in tab4.lbl_device_status.text()
    tab4.btn_mic_test.click()
    dev_ctrl.wait_for_pending()
    assert "Micro hoạt động tốt" in tab4.lbl_mic_result.text()
    assert tab4.btn_playback.isEnabled()

    tab4.btn_playback.click()
    dev_ctrl.wait_for_pending()
    assert len(fake.played) == 1

    tab4.btn_refresh.click()
    assert fake.refreshed == 1
    assert view.lan_call_view.in_dev_combo.findText("[1] Microphone (Fake)") >= 0
    view.close()

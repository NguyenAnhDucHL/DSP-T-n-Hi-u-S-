"""Tab 1 — Thu & Khử vang Live với giọng người dùng tự ghi âm hoặc file WAV làm tiếng loa."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

APP_DIR = Path(__file__).resolve().parent.parent
for _p in (APP_DIR, APP_DIR.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.live_probe import (  # noqa: E402
    PROBE_PEAK,
    PROBE_SYNTHETIC,
    PROBE_VOICE,
    PROBE_WAV,
    is_silent,
    prepare_probe,
)

SR = 16000
_QAPP_HOLDER: list[object] = []


def _voice_like(seconds: float, seed: int = 5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    env = (np.sin(2 * np.pi * 1.1 * t) > -0.2).astype(float)
    tones = sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6))
                for a, f in [(0.2, 160), (0.1, 390), (0.06, 900), (0.03, 2200)])
    return 0.3 * env * tones * (1 + 0.3 * np.sin(2 * np.pi * 5 * t))


def test_prepare_probe_normalizes_and_fits_duration() -> None:
    short = 0.3 * _voice_like(2.0)  # ghi âm nhỏ (khoảng -40 dBFS)
    probe = prepare_probe(short, 4.0, SR)
    assert len(probe) == 4 * SR
    assert np.isclose(np.max(np.abs(probe)), PROBE_PEAK)
    assert np.all(probe[2 * SR + 10:] == 0.0)  # phần thiếu được đệm im lặng
    assert len(prepare_probe(_voice_like(10.0), 4.0, SR)) == 4 * SR  # dài hơn thì cắt
    assert is_silent(np.zeros(SR)) and not is_silent(short)


def _app(monkeypatch: pytest.MonkeyPatch):  # noqa: ANN202
    from app import create_application
    from PyQt5.QtWidgets import QApplication

    _QAPP_HOLDER.append(QApplication.instance() or QApplication([]))
    view, ctrl = create_application(prefer_remote=False, async_remote=False)
    played: list[np.ndarray] = []

    def fake_record(duration_s: float, sample_rate: int, in_device: int | None = None) -> np.ndarray:
        return _voice_like(duration_s * 0.6)  # người dùng nói ít hơn thời lượng ghi

    def fake_playrec(probe: np.ndarray, sample_rate: int, in_device=None, out_device=None):  # noqa: ANN001, ANN202
        played.append(np.asarray(probe))
        echo = np.zeros_like(probe)
        echo[480:] = 0.4 * probe[:-480]  # loa -> phòng -> mic, trễ 30 ms
        mic = echo + 0.002 * np.random.default_rng(1).standard_normal(len(probe))
        return np.asarray(probe, dtype=np.float64), mic

    svc = ctrl.audio_service
    monkeypatch.setattr(type(svc), "is_audio_available", property(lambda _self: True))
    monkeypatch.setattr(svc, "record", fake_record)
    monkeypatch.setattr(svc, "play_and_record_loopback", fake_playrec)
    view.mode_combo.setCurrentIndex(2)
    return view, ctrl, played


def _wait(predicate, timeout_s: float = 10.0) -> bool:  # noqa: ANN001
    from PyQt5.QtCore import QCoreApplication

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.02)
    return bool(predicate())


def test_record_own_voice_then_play_capture_and_cancel(monkeypatch: pytest.MonkeyPatch) -> None:
    view, ctrl, played = _app(monkeypatch)
    panel = view.live_source_panel
    panel.source_combo.setCurrentIndex(panel.source_combo.findData(PROBE_VOICE))
    panel.duration_combo.setCurrentIndex(1)  # 8 giây
    warnings: list[str] = []
    monkeypatch.setattr(view, "show_warning", lambda _t, msg: warnings.append(msg))

    view.btn_live_rec.click()  # chưa ghi âm: phải báo, không phát gì
    assert warnings and "Ghi âm" in warnings[-1] and not played

    before = ctrl.state.last_result
    panel.btn_record_voice.click()
    assert _wait(lambda: not ctrl.live_probe.is_recording and "Đã có" in panel.lbl_probe.text())

    view.btn_live_rec.click()
    assert _wait(lambda: ctrl.state.last_result is not before)
    assert len(played) == 1 and len(played[0]) == 8 * SR
    assert np.isclose(np.max(np.abs(played[0])), PROBE_PEAK)
    result = ctrl.state.last_result
    assert result is not None and result.erle_db > 10.0
    # Tín hiệu loa x(n) đưa vào AEC chính là giọng vừa ghi đã phát ra loa
    assert ctrl.state.x_far is not None
    assert np.allclose(ctrl.state.x_far, played[0])
    view.close()


def test_wav_file_as_speaker_signal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    view, ctrl, played = _app(monkeypatch)
    wav = tmp_path / "giong.wav"
    ctrl.audio_service.save_wav_int16(str(wav), _voice_like(3.0), 48000 // 3)
    monkeypatch.setattr(view, "ask_open_wav_path", lambda: str(wav))
    ctrl.live_probe._ask_wav_path = view.ask_open_wav_path
    panel = view.live_source_panel
    panel.source_combo.setCurrentIndex(panel.source_combo.findData(PROBE_WAV))
    panel.btn_browse_probe.click()
    assert "giong.wav" in panel.lbl_probe.text()

    before = ctrl.state.last_result
    view.btn_live_rec.click()
    assert _wait(lambda: ctrl.state.last_result is not before)
    assert len(played[0]) == 4 * SR
    view.close()


def test_synthetic_probe_uses_selected_duration(monkeypatch: pytest.MonkeyPatch) -> None:
    view, ctrl, played = _app(monkeypatch)
    panel = view.live_source_panel
    assert panel.source_key() == PROBE_SYNTHETIC
    assert not panel.btn_record_voice.isVisibleTo(view)
    panel.duration_combo.setCurrentIndex(2)  # 12 giây
    before = ctrl.state.last_result
    view.btn_live_rec.click()
    assert _wait(lambda: ctrl.state.last_result is not before)
    assert len(played[0]) == 12 * SR
    view.close()

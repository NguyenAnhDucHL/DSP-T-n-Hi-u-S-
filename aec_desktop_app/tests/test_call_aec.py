"""Kiểm thử AEC trong cuộc gọi: bật/tắt có tác dụng thật, và dòng chẩn đoán giải thích đúng trạng thái."""

from __future__ import annotations

import os
import socket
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

from models.call_diagnosis import (  # noqa: E402
    DIAG_FAIL,
    DIAG_INFO,
    DIAG_OK,
    DIAG_WARN,
    CallDiagnosisStabilizer,
    diagnose_call_aec,
)
from models.lan_call_models import LanCallConfig, LanCallMetrics  # noqa: E402
from services.lan_call_media import FullDuplexAudioDriver  # noqa: E402

from aec_dsp_core import StreamingPBFDAFAEC  # noqa: E402

SR, BLOCK = 16000, 256


def _simulate_call(*, enable_aec: bool, far_active: bool = True, seconds: float = 5.0) -> dict[str, float]:
    """Điện thoại nói -> loa máy tính phát -> micro thu tiếng loa (trễ 30 ms, x0.5) -> AEC -> gửi đi."""
    cfg = LanCallConfig()
    aec = StreamingPBFDAFAEC(
        sample_rate=SR,
        block_size=BLOCK,
        filter_length=cfg.filter_length,
        step_size=cfg.step_size,
        enable_aec=enable_aec,
        enable_highpass=True,
        enable_dtd=True,
        enable_postfilter=True,
    )
    sent: list[tuple[float, float, float]] = []
    driver = FullDuplexAudioDriver(
        aec=aec,
        on_tx_audio=lambda _sig, far, mic, out, erle, _dtd: sent.append((mic, out, erle)),
        on_status=lambda _msg: None,
    )
    rng = np.random.default_rng(7)
    n_blocks = int(seconds * SR / BLOCK)
    t = np.arange(n_blocks * BLOCK) / SR
    far = np.zeros(t.size)
    if far_active:
        far = 0.3 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 1.5 * t) > 0)
        far += 0.02 * rng.standard_normal(t.size)
    played = np.zeros(t.size + BLOCK)
    delay = int(0.030 * SR)
    for k in range(n_blocks):
        block = far[k * BLOCK : (k + 1) * BLOCK]
        driver.push_remote_pcm_bytes(
            (np.clip(block, -1, 1) * 32767).astype("<i2").tobytes(), peer_id="phone"
        )
        start = k * BLOCK - delay
        echo = played[max(0, start) : start + BLOCK] if start >= 0 else np.zeros(BLOCK)
        mic = (0.5 * echo + 0.003 * rng.standard_normal(BLOCK)).astype(np.float32).reshape(-1, 1)
        out = np.zeros((BLOCK, 1), dtype=np.float32)
        driver._callback(mic, out, BLOCK, None, None)
        played[k * BLOCK : (k + 1) * BLOCK] = out[:, 0]
    tail = sent[len(sent) // 2 :]
    return {
        "mic_db": float(np.mean([s[0] for s in tail])),
        "sent_db": float(np.mean([s[1] for s in tail])),
        "erle_db": float(sent[-1][2]),
    }


def test_aec_on_removes_echo_and_off_sends_it_unchanged() -> None:
    on = _simulate_call(enable_aec=True)
    off = _simulate_call(enable_aec=False)
    # Cùng tiếng vọng lọt vào micro ở cả hai lần
    assert abs(on["mic_db"] - off["mic_db"]) < 1.0
    # AEC BẬT: tín hiệu gửi đi nhỏ hơn micro ít nhất 15 dB; AEC TẮT: gửi nguyên tiếng vọng
    assert on["sent_db"] < on["mic_db"] - 15.0
    assert abs(off["sent_db"] - off["mic_db"]) < 1.0
    assert on["erle_db"] > 10.0 and off["erle_db"] == 0.0


def test_no_far_end_speech_means_nothing_to_cancel() -> None:
    idle = _simulate_call(enable_aec=True, far_active=False, seconds=2.0)
    assert idle["erle_db"] == 0.0


@pytest.mark.parametrize(
    ("metrics", "level", "phrase"),
    [
        (LanCallMetrics(audio_error="Windows chưa có micro hoặc loa mặc định"), DIAG_FAIL, "Không mở được micro/loa"),
        (LanCallMetrics(), DIAG_INFO, "Chưa vào phòng"),
        (LanCallMetrics(server_running=True), DIAG_INFO, "Đang chờ người khác"),
        (LanCallMetrics(server_running=True, connected=True, local_aec_enabled=False), DIAG_WARN, "AEC đang TẮT"),
        (LanCallMetrics(server_running=True, connected=True, far_rms_db=-60.0), DIAG_INFO, "chờ tiếng"),
        (
            LanCallMetrics(server_running=True, connected=True, far_rms_db=-20.0, mic_rms_db=-70.0),
            DIAG_WARN,
            "tai nghe",
        ),
        (
            LanCallMetrics(server_running=True, connected=True, far_rms_db=-20.0, mic_rms_db=-30.0, dtd_active=True),
            DIAG_INFO,
            "cùng nói",
        ),
        (
            LanCallMetrics(server_running=True, connected=True, far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=15.0),
            DIAG_OK,
            "đang khử tiếng vọng",
        ),
        (
            LanCallMetrics(server_running=True, connected=True, far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=2.0),
            DIAG_INFO,
            "đang học",
        ),
    ],
)
def test_diagnosis_rules(metrics: LanCallMetrics, level: str, phrase: str) -> None:
    got_level, text = diagnose_call_aec(metrics)
    assert got_level == level
    assert phrase in text


def _in_call(**kwargs: Any) -> LanCallMetrics:
    return LanCallMetrics(server_running=True, connected=True, **kwargs)


def test_diagnosis_text_has_no_live_numbers() -> None:
    """Câu chẩn đoán không chứa số ERLE: số đổi mỗi 0,25 s làm chữ nhảy liên tục."""
    a = diagnose_call_aec(_in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=15.0))
    b = diagnose_call_aec(_in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=22.4))
    assert a == b
    c = diagnose_call_aec(_in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=1.0))
    d = diagnose_call_aec(_in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=-3.0))
    assert c == d


def test_stabilizer_ignores_flicker_between_syllables() -> None:
    """Mức loa vượt ngưỡng qua lại mỗi 0,25 s (khoảng nghỉ giữa âm tiết) -> câu hiển thị đứng yên."""
    stab = CallDiagnosisStabilizer(hold_s=1.5)
    speaking = _in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=15.0)
    gap = _in_call(far_rms_db=-60.0, mic_rms_db=-30.0, local_erle_db=15.0)
    shown = stab.update(speaking, now=0.0)
    for i in range(1, 20):
        assert stab.update(gap if i % 2 else speaking, now=i * 0.25) == shown


def test_stabilizer_switches_after_hold_and_hard_states_are_immediate() -> None:
    stab = CallDiagnosisStabilizer(hold_s=1.5)
    working = _in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=15.0)
    silent = _in_call(far_rms_db=-60.0, mic_rms_db=-30.0)
    assert stab.update(working, now=0.0)[0] == DIAG_OK
    # Phía bên kia im lặng thật sự: đổi câu sau khi giữ đủ 1,5 s
    assert stab.update(silent, now=0.25)[0] == DIAG_OK
    assert stab.update(silent, now=1.0)[0] == DIAG_OK
    assert "chờ tiếng" in stab.update(silent, now=1.8)[1]
    # Bấm tắt AEC: hiện ngay, không chờ
    level, text = stab.update(_in_call(local_aec_enabled=False), now=1.9)
    assert level == DIAG_WARN and "AEC đang TẮT" in text
    # Bật lại AEC: rời trạng thái cứng cũng hiện ngay (không giữ cảnh báo "AEC TẮT" đã sai)
    assert stab.update(working, now=2.0)[0] == DIAG_OK
    # Mất kết nối: hiện ngay
    assert "Đang chờ người khác" in stab.update(LanCallMetrics(server_running=True), now=2.1)[1]


def test_aec_diag_label_reserves_height_so_controls_do_not_jump() -> None:
    from PyQt5.QtWidgets import QApplication
    from views.lan_call_view import LanCallView

    _qapp = QApplication.instance() or QApplication([])
    view = LanCallView()
    try:
        assert view.lbl_aec_diag.minimumHeight() >= 3 * view.lbl_aec_diag.fontMetrics().lineSpacing()
        view.update_metrics(_in_call(far_rms_db=-20.0, mic_rms_db=-30.0, local_erle_db=15.0))
        first = view.lbl_aec_diag.text()
        view.update_metrics(_in_call(far_rms_db=-60.0, mic_rms_db=-30.0, local_erle_db=15.0))
        assert view.lbl_aec_diag.text() == first
    finally:
        view.close()


def _free_port(kind: int) -> int:
    with socket.socket(socket.AF_INET, kind) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_missing_microphone_is_reported_in_metrics_and_view(monkeypatch: pytest.MonkeyPatch) -> None:
    import services.lan_call_media as media
    from PyQt5.QtWidgets import QApplication
    from services.lan_call_service import LanCallService
    from views.lan_call_view import LanCallView

    def broken_stream(**_kwargs: object) -> object:
        raise RuntimeError("Error querying device -1")

    monkeypatch.setattr(media, "sd", SimpleNamespace(Stream=broken_stream))
    _qapp = QApplication.instance() or QApplication([])
    service = LanCallService(enable_hardware_io=True)
    cfg = LanCallConfig(
        port=_free_port(socket.SOCK_STREAM),
        discovery_port=_free_port(socket.SOCK_DGRAM),
        enable_video=False,
    )
    try:
        service.start(cfg)
        metrics = service.get_metrics()
        assert metrics.audio_error == "Windows chưa có micro hoặc loa mặc định"
        view = LanCallView()
        view.update_metrics(metrics)
        assert "Không mở được micro/loa" in view.lbl_aec_diag.text()
        assert view.btn_aec_toggle.toolTip().startswith("AEC BẬT")
        view.close()
    finally:
        service.stop()
    assert service.get_metrics().audio_error == ""

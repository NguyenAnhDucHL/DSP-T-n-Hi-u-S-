"""Kiểm thử toàn diện 4 tầng kiến trúc MVC của ứng dụng Desktop AEC.

Bao gồm:
1. Tầng Model: AECConfig, AECResult, AudioSessionState.
2. Tầng Service: ButterworthHighPass, DelayEstimator, NLMSFilter, PBFDAFFilter, AECService, AudioIOService.
3. Tầng Controller & View: Khởi tạo MainWindowView (offscreen), kết nối Signal với AECController,
   chuyển đổi thuật toán NLMS <-> PBFDAF và kiểm chứng chỉ số hiển thị.
"""

from __future__ import annotations

import os
import sys
import tempfile

import numpy as np

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import dsp_aec  # noqa: E402
from models.aec_models import (  # noqa: E402
    OFFLINE_LOCAL_ORIGIN,
    AECConfig,
    AECRunResult,
    AudioSessionState,
)
from services.audio_io_service import AudioIOService  # noqa: E402

from aec_dsp_core import (  # noqa: E402
    AECService,
    ButterworthHighPass,
    DelayEstimator,
    DemoGeneratorService,
    NLMSFilter,
    PBFDAFFilter,
)


def test_model_and_dsp_modules() -> None:
    """Kiểm thử tầng Model và các module DSP cơ bản (HighPass, Delay, Filters)."""
    sr = 16000
    demo_service = DemoGeneratorService()
    x_far, d_mic, _ = demo_service.generate(sample_rate=sr, duration_s=1.0, delay_ms=25.0)

    state = AudioSessionState(sample_rate=sr, x_far=x_far, d_mic=d_mic)
    assert state.x_far is not None and len(state.x_far) == sr

    hp = ButterworthHighPass(sample_rate=sr, cutoff_hz=85.0)
    assert len(hp.filter(x_far)) == len(x_far)

    delay = DelayEstimator(sample_rate=sr, max_delay_ms=100.0).estimate(x_far, d_mic)
    assert abs(delay - 400) <= 30

    nlms = NLMSFilter(filter_length=512, step_size=0.25)
    e_nlms, _, _, _ = nlms.update(x_far, d_mic)
    assert len(e_nlms) == len(d_mic) and np.any(nlms.weights != 0.0)
    nlms.reset()
    assert np.all(nlms.weights == 0.0)

    pbfdaf = PBFDAFFilter(filter_length=512, step_size=0.30, block_size=128)
    e_pb, _, _, _ = pbfdaf.update(x_far, d_mic)
    assert len(e_pb) == len(d_mic) and np.any(pbfdaf.weights != 0.0)
    pbfdaf.reset()
    assert np.all(pbfdaf.weights == 0.0)

    print("[PASS] Layer 1 & 2 (Models + DSP Modules + NLMS/PBFDAF Filters) verified.")


def test_aec_service_both_engines() -> None:
    """Kiểm thử tầng Service (`AECService`) với cả 2 bộ lọc NLMS và PBFDAF."""
    sr = 16000
    x_far, d_mic, s_near = DemoGeneratorService().generate(
        sample_rate=sr, duration_s=4.0, delay_ms=25.0
    )
    aec_service = AECService()

    for engine in ("NLMS", "PBFDAF"):
        cfg = AECConfig(
            sample_rate=sr,
            engine=engine,
            filter_length=1024,
            step_size=0.30,
            enable_aec=True,
            enable_highpass=True,
            enable_delay_align=True,
            enable_dtd=True,
            enable_postfilter=True,
        )
        res = aec_service.process(x_far, d_mic, cfg)

        assert res.erle_db > 10.0, f"{engine} ERLE quá thấp: {res.erle_db:.2f} dB"
        assert abs(res.delay_samples - 400) <= 25, f"Sai lệch căn trễ: {res.delay_samples}"

        # Đảm bảo giọng nói người gần khi nói đè (1.9s..2.8s) không bị xóa mất
        dt_slice = slice(int(1.9 * sr), int(2.8 * sr))
        near_energy = float(np.mean(s_near[dt_slice] ** 2))
        out_energy = float(np.mean(res.e_out[dt_slice] ** 2))
        assert out_energy > 0.25 * near_energy, f"{engine} làm mất giọng nói đè!"

        print(
            f"[PASS] AECService [{engine}]: delay={res.delay_samples} samp, "
            f"ERLE={res.erle_db:.2f} dB, DTD={res.dtd_ratio_pct:.1f}%, "
            f"backend={res.postfilter_backend}, time={res.elapsed_ms:.1f} ms"
        )

    # Kiểm thử cụ thể Neural-Hybrid AEC (PBFDAF + Neural RES TFLite)
    cfg_neural = AECConfig(
        sample_rate=sr,
        engine="PBFDAF",
        filter_length=1024,
        step_size=0.30,
        enable_postfilter=True,
        postfilter_mode="neural_tflite",
    )
    res_neural = aec_service.process(x_far, d_mic, cfg_neural)
    assert "Neural TFLite" in res_neural.postfilter_backend
    assert res_neural.erle_db > 15.0, f"Neural-Hybrid ERLE quá thấp: {res_neural.erle_db:.2f} dB"
    dt_slice = slice(int(1.9 * sr), int(2.8 * sr))
    assert float(np.mean(res_neural.e_out[dt_slice] ** 2)) > 0.25 * float(np.mean(s_near[dt_slice] ** 2))
    print(f"[PASS] Neural-Hybrid AEC (Desktop TFLite): ERLE={res_neural.erle_db:+.2f} dB ({res_neural.postfilter_backend})")


def test_audio_io_service_wav_roundtrip() -> None:
    """Kiểm thử đọc/ghi WAV PCM 16-bit trên `AudioIOService` (không cần GUI)."""
    sr = 16000
    x_far, d_mic, _ = DemoGeneratorService().generate(sample_rate=sr, duration_s=0.5)
    audio_service = AudioIOService()

    with tempfile.TemporaryDirectory() as tmpdir:
        p_before, p_after = audio_service.export_before_after(tmpdir, d_mic, x_far, sr)
        assert os.path.isfile(p_before) and os.path.isfile(p_after)
        loaded, loaded_sr = audio_service.load_wav_mono(p_before, target_sr=sr)
        assert loaded_sr == sr and len(loaded) == len(d_mic)

    print("[PASS] AudioIOService (WAV export & load roundtrip) verified.")


def test_mvc_controller_and_view() -> None:
    """Kiểm thử tầng View + Controller tích hợp đầy đủ qua PyQt5 offscreen (cả Offline lẫn Remote Backend)."""
    from app import create_application
    from fastapi.testclient import TestClient
    from PyQt5.QtWidgets import QApplication
    from services.dsp_api_client import DspApiClient
    from services.http_api_client import HttpApiClient

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    _qapp = QApplication.instance() or QApplication(sys.argv)

    # 1. Chế độ dự phòng Offline Local `aec_dsp_core`
    view, controller = create_application(prefer_remote=False)

    assert controller.state.last_result is not None
    assert controller.state.last_result.erle_db > 8.0
    assert "dB" in view.lbl_erle.text()
    assert isinstance(controller.state.last_result, AECRunResult)
    assert controller.state.last_result.execution_origin == OFFLINE_LOCAL_ORIGIN
    assert view.lbl_backend.text() == OFFLINE_LOCAL_ORIGIN
    assert view.lbl_postfilter.text().endswith(" ms")

    # Giả lập người dùng đổi thuật toán sang NLMS và bấm nút chạy
    view.engine_combo.setCurrentText("NLMS")
    view.run_aec_requested.emit()
    assert controller.state.last_result is not None
    assert controller.state.last_result.erle_db > 8.0
    view.close()

    # 2. Chế độ mặc định Remote Cloud (`aec_dsp_backend` + `aec_dsp_core` qua HTTP API + QThread)
    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    with TestClient(backend_app) as test_http:
        http_wrapper = HttpApiClient(
            base_url="http://dsp.example.com/aec-dsp",
            http_client=test_http,
        )
        remote_svc = DspApiClient(api_client=http_wrapper)
        r_view, r_controller = create_application(
            prefer_remote=True,
            async_remote=True,
            remote_service=remote_svc,
        )
        r_controller.wait_for_pending_tasks()
        assert r_controller.remote_online is True
        assert r_controller.state.last_result is not None
        assert r_controller.state.last_result.erle_db > 12.0
        remote_result = r_controller.state.last_result
        assert isinstance(remote_result, AECRunResult)
        # Nguồn thực thi tách riêng khỏi nhãn hậu lọc (giống Mobile `executionOrigin`)
        assert remote_result.execution_origin.startswith("Cloud DSP (")
        assert "http://dsp.example.com/aec-dsp" in remote_result.execution_origin
        assert "@" not in remote_result.postfilter_backend
        assert r_view.lbl_backend.text() == remote_result.execution_origin
        assert remote_result.postfilter_backend in r_view.lbl_postfilter.text()
        assert "Trực tuyến" in r_view.lbl_server_status.text()

        # Đổi sang Wiener STFT trên giao diện và chạy lại qua Backend API (bất đồng bộ QThread)
        r_view.postfilter_combo.setCurrentIndex(1)  # wiener_stft
        r_view.run_aec_requested.emit()
        r_controller.wait_for_pending_tasks()
        assert r_controller.state.last_result is not None
        assert "Wiener" in r_controller.state.last_result.postfilter_backend
        r_view.close()

    # Kiểm tra tương thích ngược qua dsp_aec facade
    assert dsp_aec.AECConfig is AECConfig
    assert dsp_aec.AECService is AECService

    print("[PASS] Layer 3 & 4 (MainWindowView + AECController + Remote Cloud Backend + PyQt5 Signals) verified.")


def run_all_tests() -> None:
    """Chạy tuần tự toàn bộ kịch bản kiểm thử."""
    test_model_and_dsp_modules()
    test_aec_service_both_engines()
    test_audio_io_service_wav_roundtrip()
    test_mvc_controller_and_view()


if __name__ == "__main__":
    run_all_tests()

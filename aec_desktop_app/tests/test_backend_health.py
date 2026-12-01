"""Kiểm thử thẻ trạng thái máy chủ DSP: RTT `GET /api/v1/health`, engine và trạng thái Neural."""

from __future__ import annotations

import os
import sys

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from services.dsp_api_client import RemoteServerHealth  # noqa: E402


def _health(**overrides: object) -> RemoteServerHealth:
    base: dict[str, object] = {
        "status": "ok",
        "service": "dgt501_python_dsp_backend",
        "version": "1.0.0",
        "hostname": "lab-pc",
        "neural_ready": True,
        "neural_backend": "Neural TFLite · LiteRT",
        "neural_model_bytes": 312560,
        "engines": ["PBFDAF", "NLMS"],
        "postfilter_modes": ["neural_tflite", "wiener_stft", "off"],
        "endpoint_url": "http://127.0.0.1:8780",
        "round_trip_ms": 12.4,
    }
    base.update(overrides)
    return RemoteServerHealth(**base)  # type: ignore[arg-type]


def test_summary_label_neural_ready() -> None:
    label = _health().summary_label()
    assert label.startswith("Trực tuyến · lab-pc · Neural TFLite · LiteRT (305 KB)")
    assert "Engine: PBFDAF, NLMS" in label
    assert "RTT 12 ms" in label


def test_summary_label_reports_missing_neural_truthfully() -> None:
    label = _health(neural_ready=False, neural_backend="Chưa cài TFLite runtime").summary_label()
    assert "Neural chưa sẵn sàng — Chưa cài TFLite runtime" in label
    assert "KB" not in label


def test_check_health_measures_round_trip_against_real_backend() -> None:
    from fastapi.testclient import TestClient
    from services.dsp_api_client import DspApiClient
    from services.http_api_client import HttpApiClient

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    with TestClient(backend_app) as test_http:
        client = DspApiClient(
            api_client=HttpApiClient(base_url="http://127.0.0.1:8780", http_client=test_http)
        )
        health = client.check_health()

    assert health.status == "ok"
    assert {"PBFDAF", "NLMS"} <= set(health.engines)
    assert health.round_trip_ms > 0.0
    assert "RTT" in health.summary_label()

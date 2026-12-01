"""Kiểm thử tích hợp tầng Python DSP Backend (`aec_dsp_backend` + `aec_dsp_core`).

Bao phủ:
1. Audio Codec PCM16 Base64, Bit-packed DTD Mask & Binary WebSocket Framing roundtrip chính xác.
2. Liveness `/healthz/`, OpenAPI `/schema/`, `/swagger-ui/`, `/api/schema/redoc/` chuẩn `django-crm`.
3. FastAPI REST endpoints (`/api/v1/health`, `/demo/generate`, `/aec/process`, `/aec/demo-and-process`) + `erle_curve_db`.
4. Parity giữa Neural-Hybrid AEC (`neural_tflite`) và Wiener STFT (`wiener_stft`) qua HTTP.
5. WebSocket streaming real-time cả chế độ **Binary Frame** lẫn **Text JSON Frame**.
6. UDP Auto-Discovery responder thực tế trên loopback.
"""

from __future__ import annotations

import json
import socket

import numpy as np
from fastapi.testclient import TestClient

from aec_dsp_backend.common.codecs import (
    decode_bool_mask_b64,
    decode_pcm16_b64,
    decode_ws_binary_in,
    decode_ws_binary_out,
    encode_bool_mask_b64,
    encode_pcm16_b64,
    encode_ws_binary_in,
)
from aec_dsp_backend.config import BackendSettings, create_application
from aec_dsp_backend.discovery import DISCOVERY_PROBE, DspBackendDiscoveryResponder


def _test_app():
    return create_application(BackendSettings(enable_udp_discovery=False))


def test_audio_mask_and_ws_binary_codec_roundtrip() -> None:
    rng = np.random.default_rng(7)
    sig = rng.uniform(-0.95, 0.95, size=1025)
    b64 = encode_pcm16_b64(sig)
    restored = decode_pcm16_b64(b64)
    assert len(restored) == len(sig)
    assert float(np.max(np.abs(sig - restored))) < 1e-3

    mask = rng.random(1025) > 0.7
    mask_b64 = encode_bool_mask_b64(mask)
    restored_mask = decode_bool_mask_b64(mask_b64, len(mask))
    assert np.array_equal(mask, restored_mask)

    x_blk = rng.uniform(-0.8, 0.8, size=256)
    d_blk = rng.uniform(-0.8, 0.8, size=256)
    raw_in = encode_ws_binary_in(42, x_blk, d_blk)
    seq, x_dec, d_dec = decode_ws_binary_in(raw_in)
    assert seq == 42
    assert len(x_dec) == 256 and len(d_dec) == 256
    assert float(np.max(np.abs(x_blk - x_dec))) < 1e-3


def test_healthz_and_openapi_schema_routes() -> None:
    app = _test_app()
    with TestClient(app) as client:
        r_hz = client.get("/healthz/")
        assert r_hz.status_code == 200
        assert r_hz.json() == {"status": "ok"}

        r_schema = client.get("/schema/")
        assert r_schema.status_code == 200
        assert "/api/v1/aec/process" in r_schema.json().get("paths", {})

        assert client.get("/swagger-ui/").status_code == 200
        assert client.get("/api/schema/redoc/").status_code == 200


def test_health_and_demo_and_aec_process_endpoints() -> None:
    app = _test_app()
    with TestClient(app) as client:
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200
        h = r_health.json()
        assert h["status"] == "ok"
        assert "PBFDAF" in h["engines"]
        assert "neural_tflite" in h["postfilter_modes"]
        assert h["neural_ready"] is True
        assert h["neural_model_bytes"] > 50 * 1024

        r_demo = client.post(
            "/api/v1/demo/generate",
            json={"sample_rate": 16000, "duration_s": 3.5, "delay_ms": 25.0, "seed": 42},
        )
        assert r_demo.status_code == 200
        demo = r_demo.json()
        assert demo["num_samples"] == 56000

        r_neural = client.post(
            "/api/v1/aec/process",
            json={
                "x_far_pcm16_b64": demo["x_far_pcm16_b64"],
                "d_mic_pcm16_b64": demo["d_mic_pcm16_b64"],
                "config": {
                    "sample_rate": 16000,
                    "engine": "PBFDAF",
                    "filter_length": 1024,
                    "step_size": 0.30,
                    "postfilter_mode": "neural_tflite",
                },
            },
        )
        assert r_neural.status_code == 200
        neural_out = r_neural.json()
        assert neural_out["num_samples"] == 56000
        assert abs(neural_out["delay_samples"] - 400) <= 30
        assert neural_out["erle_db"] > 12.0
        assert neural_out["postfilter_backend"].startswith("Neural TFLite")
        assert neural_out["postfilter_ms"] > 0.0
        assert len(neural_out["erle_curve_db"]) >= 32

        r_wiener = client.post(
            "/api/v1/aec/process",
            json={
                "x_far_pcm16_b64": demo["x_far_pcm16_b64"],
                "d_mic_pcm16_b64": demo["d_mic_pcm16_b64"],
                "config": {
                    "sample_rate": 16000,
                    "engine": "PBFDAF",
                    "filter_length": 1024,
                    "step_size": 0.30,
                    "postfilter_mode": "wiener_stft",
                },
            },
        )
        assert r_wiener.status_code == 200
        wiener_out = r_wiener.json()
        assert wiener_out["erle_db"] > 10.0
        assert neural_out["erle_db"] > wiener_out["erle_db"]

        r_combo = client.post(
            "/api/v1/aec/demo-and-process",
            json={"duration_s": 2.0, "delay_ms": 25.0, "config": {"engine": "PBFDAF"}},
        )
        assert r_combo.status_code == 200
        combo = r_combo.json()
        assert combo["result"]["num_samples"] == 32000
        assert combo["result"]["erle_db"] > 10.0


def test_aec_process_rejects_short_or_invalid_payload() -> None:
    app = _test_app()
    with TestClient(app) as client:
        r_bad = client.post(
            "/api/v1/aec/process",
            json={"x_far_pcm16_b64": "!!!not-base64!!!", "d_mic_pcm16_b64": ""},
        )
        assert r_bad.status_code == 400

        tiny = encode_pcm16_b64(np.zeros(64))
        r_short = client.post(
            "/api/v1/aec/process",
            json={"x_far_pcm16_b64": tiny, "d_mic_pcm16_b64": tiny},
        )
        assert r_short.status_code == 400


def test_websocket_streaming_aec_binary_and_json() -> None:
    app = _test_app()
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/ws/stream-aec") as ws:
            ws.send_json({"type": "config", "enable_aec": True, "step_size": 0.35})
            ack = ws.receive_json()
            assert ack["type"] == "ack"

            t = np.arange(256, dtype=np.float64) / 16000.0
            x_blk = 0.4 * np.sin(2.0 * np.pi * 300.0 * t)
            d_blk = 0.6 * x_blk
            ws.send_bytes(encode_ws_binary_in(101, x_blk, d_blk))
            raw_out = ws.receive_bytes()
            seq, e_out, erle_db, dtd_active = decode_ws_binary_out(raw_out)
            assert seq == 101
            assert len(e_out) == 256
            assert isinstance(erle_db, float)
            assert isinstance(dtd_active, bool)

            ws.send_json(
                {
                    "type": "block",
                    "x_far_pcm16_b64": encode_pcm16_b64(x_blk),
                    "d_mic_pcm16_b64": encode_pcm16_b64(d_blk),
                }
            )
            reply = ws.receive_json()
            assert reply["type"] == "block_out"
            out_sig = decode_pcm16_b64(reply["e_out_pcm16_b64"])
            assert len(out_sig) == 256


def test_udp_discovery_responder() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe_sock:
        probe_sock.bind(("127.0.0.1", 0))
        free_port = probe_sock.getsockname()[1]

    responder = DspBackendDiscoveryResponder(
        http_port=8780,
        discovery_port=free_port,
        info_provider=lambda: {"neural_ready": True},
    )
    assert responder.start() is True
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client_sock:
            client_sock.settimeout(2.0)
            client_sock.sendto(DISCOVERY_PROBE, ("127.0.0.1", free_port))
            data, _ = client_sock.recvfrom(2048)
        payload = json.loads(data.decode("utf-8"))
        assert payload["service"] == "dgt501_python_dsp_backend"
        assert payload["port"] == 8780
        assert payload["neural_ready"] is True
    finally:
        responder.stop()

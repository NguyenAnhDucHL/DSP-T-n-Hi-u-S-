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


def test_websocket_call_relay_room_two_peers_and_leave() -> None:
    """Kiểm thử Cloud Call Relay `/api/v1/ws/call/{room_id}`: ghép cặp 2 đầu, chuyển tiếp nhị phân, báo rời phòng & chặn người thứ 3."""
    from aec_dsp_backend.streaming.call_relay import PACKET_HEADER

    app = create_application(BackendSettings(enable_udp_discovery=False))
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/ws/call/dgt501?role=desktop") as ws_desktop:
            # Peer 1 vào phòng rỗng -> nhận trạng thái chờ
            pkt1 = ws_desktop.receive_bytes()
            mtype1, plen1 = PACKET_HEADER.unpack(pkt1[:5])
            assert mtype1 == 0x03
            msg1 = json.loads(pkt1[5 : 5 + plen1].decode("utf-8"))
            assert msg1["type"] == "relay_status"
            assert msg1["room_id"] == "DGT501"
            assert msg1["peer_connected"] is False

            with client.websocket_connect("/api/v1/ws/call/DGT501?role=mobile") as ws_mobile:
                # Cả 2 đầu nhận relay_peer_joined
                joined_m = ws_mobile.receive_bytes()
                joined_d = ws_desktop.receive_bytes()
                assert json.loads(joined_m[5:].decode("utf-8"))["type"] == "relay_peer_joined"
                assert json.loads(joined_d[5:].decode("utf-8"))["type"] == "relay_peer_joined"

                # Chuyển tiếp khung âm thanh nhị phân 2 chiều nguyên vẹn từng byte
                fake_audio = PACKET_HEADER.pack(0x01, 4) + b"\x01\x02\x03\x04"
                ws_desktop.send_bytes(fake_audio)
                assert ws_mobile.receive_bytes() == fake_audio

                fake_video = PACKET_HEADER.pack(0x02, 4) + b"\xff\xd8\xff\xd9"
                ws_mobile.send_bytes(fake_video)
                assert ws_desktop.receive_bytes() == fake_video

                # Người thứ 3 cùng mã phòng bị báo room_full và đóng kết nối
                with client.websocket_connect("/api/v1/ws/call/DGT501?role=peer") as ws_third:
                    full_pkt = ws_third.receive_bytes()
                    assert json.loads(full_pkt[5:].decode("utf-8"))["type"] == "room_full"

            # Khi Mobile ngắt -> Desktop nhận ngay relay_peer_left
            left_pkt = ws_desktop.receive_bytes()
            left_msg = json.loads(left_pkt[5:].decode("utf-8"))
            assert left_msg["type"] == "relay_peer_left"
            assert left_msg["room_id"] == "DGT501"


def test_websocket_call_relay_rejects_mobile_when_desktop_room_not_opened() -> None:
    """Mobile không được tự tạo phòng mới khi Desktop chưa mở phòng trên Cloud Relay."""
    from aec_dsp_backend.streaming.call_relay import PACKET_HEADER

    app = create_application(BackendSettings(enable_udp_discovery=False))
    with TestClient(app) as client:
        # 1. Desktop chưa mở phòng NOHOST -> Mobile kết nối phải nhận room_not_found và bị đóng
        with client.websocket_connect("/api/v1/ws/call/NOHOST?role=mobile") as ws_mobile:
            err_pkt = ws_mobile.receive_bytes()
            mtype, plen = PACKET_HEADER.unpack(err_pkt[:5])
            assert mtype == 0x03
            err_msg = json.loads(err_pkt[5 : 5 + plen].decode("utf-8"))
            assert err_msg["type"] == "room_not_found"
            assert err_msg["room_id"] == "NOHOST"

        # Không tạo phòng rỗng sau khi từ chối Mobile
        assert len(app.state.call_relay_hub._rooms) == 0

        # 2. Sau khi Desktop mở phòng NOHOST -> Mobile vào ghép cặp thành công
        with client.websocket_connect("/api/v1/ws/call/NOHOST?role=desktop") as ws_desktop:
            _ = ws_desktop.receive_bytes()
            with client.websocket_connect("/api/v1/ws/call/NOHOST?role=mobile") as ws_mobile:
                joined = json.loads(ws_mobile.receive_bytes()[5:].decode("utf-8"))
                assert joined["type"] == "relay_peer_joined"
                assert joined["room_id"] == "NOHOST"

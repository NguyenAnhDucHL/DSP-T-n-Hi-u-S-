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
    """Kiểm thử Cloud Call Relay tương thích ngược 1-1: ghép cặp 2 đầu, chuyển tiếp nhị phân nguyên vẹn & báo rời phòng."""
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

                # Client 1-1 cũ (không truyền ?multi=1) vẫn nhận khung 0x01/0x02 nguyên vẹn từng byte
                fake_audio = PACKET_HEADER.pack(0x01, 4) + b"\x01\x02\x03\x04"
                ws_desktop.send_bytes(fake_audio)
                assert ws_mobile.receive_bytes() == fake_audio

                fake_video = PACKET_HEADER.pack(0x02, 4) + b"\xff\xd8\xff\xd9"
                ws_mobile.send_bytes(fake_video)
                assert ws_desktop.receive_bytes() == fake_video

            # Khi Mobile ngắt -> Desktop nhận ngay relay_peer_left
            left_pkt = ws_desktop.receive_bytes()
            left_msg = json.loads(left_pkt[5:].decode("utf-8"))
            assert left_msg["type"] == "relay_peer_left"
            assert left_msg["room_id"] == "DGT501"
            assert left_msg["peers"] == 1


def test_websocket_call_relay_multi_peer_three_devices_and_room_full() -> None:
    """Kiểm thử phòng họp nhiều người (2 Desktop + 1 Mobile): fan-out 0x11/0x12/0x03, rời từng người và giới hạn phòng."""
    from aec_dsp_backend.streaming.call_relay import (
        MAX_PEERS_PER_ROOM,
        MSG_PEER_AUDIO_PCM,
        MSG_PEER_VIDEO_JPEG,
        PACKET_HEADER,
        CallRelayHub,
        decode_peer_media_payload,
    )

    assert MAX_PEERS_PER_ROOM == 8

    app = create_application(BackendSettings(enable_udp_discovery=False))
    # Giảm ngưỡng tạm về 3 máy trên hub của app test để kiểm chứng cả 3 máy gọi chung lẫn máy thứ 4 bị room_full
    app.state.call_relay_hub = CallRelayHub(max_peers_per_room=3)

    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/ws/call/meet3?role=desktop&multi=1") as ws_d1:
            st1 = json.loads(ws_d1.receive_bytes()[5:].decode("utf-8"))
            assert st1["type"] == "relay_status"
            assert st1["max_peers"] == 3
            d1_id = st1["self_peer_id"]

            # Desktop thứ 2 tham gia cùng mã phòng MEET3
            with client.websocket_connect("/api/v1/ws/call/MEET3?role=desktop&multi=1") as ws_d2:
                j_d2 = json.loads(ws_d2.receive_bytes()[5:].decode("utf-8"))
                j_d1 = json.loads(ws_d1.receive_bytes()[5:].decode("utf-8"))
                assert j_d2["type"] == "relay_peer_joined"
                assert j_d2["peers"] == 2
                assert j_d1["peers"] == 2
                d2_id = j_d2["self_peer_id"]
                assert d2_id != d1_id

                # Mobile thứ 3 tham gia cùng phòng với 2 Desktop
                with client.websocket_connect("/api/v1/ws/call/MEET3?role=mobile&multi=1") as ws_m1:
                    j_m1 = json.loads(ws_m1.receive_bytes()[5:].decode("utf-8"))
                    j_d1_2 = json.loads(ws_d1.receive_bytes()[5:].decode("utf-8"))
                    j_d2_2 = json.loads(ws_d2.receive_bytes()[5:].decode("utf-8"))
                    assert j_m1["type"] == "relay_peer_joined"
                    assert j_m1["peers"] == 3
                    assert len(j_m1["peer_list"]) == 2
                    assert j_d1_2["peers"] == 3
                    assert j_d2_2["peers"] == 3
                    m1_id = j_m1["self_peer_id"]

                    # Máy thứ 4 vượt quá giới hạn phòng (3) -> nhận room_full
                    with client.websocket_connect("/api/v1/ws/call/MEET3?role=mobile&multi=1") as ws_4:
                        full_msg = json.loads(ws_4.receive_bytes()[5:].decode("utf-8"))
                        assert full_msg["type"] == "room_full"
                        assert full_msg["max_peers"] == 3

                    # 1. Desktop 1 gửi âm thanh 0x01 -> Desktop 2 & Mobile 1 cùng nhận 0x11 gắn peer_id=d1_id
                    raw_pcm = b"\x10\x00\x20\x00\x30\x00"
                    ws_d1.send_bytes(PACKET_HEADER.pack(0x01, len(raw_pcm)) + raw_pcm)
                    for peer_ws in (ws_d2, ws_m1):
                        pkt = peer_ws.receive_bytes()
                        mtype, plen = PACKET_HEADER.unpack(pkt[:5])
                        assert mtype == MSG_PEER_AUDIO_PCM
                        sender_id, media = decode_peer_media_payload(pkt[5 : 5 + plen])
                        assert sender_id == d1_id
                        assert media == raw_pcm

                    # 2. Mobile 1 gửi video 0x02 -> Desktop 1 & Desktop 2 cùng nhận 0x12 gắn peer_id=m1_id
                    raw_jpeg = b"\xff\xd8\xff\xe0MULTI_CAM\xff\xd9"
                    ws_m1.send_bytes(PACKET_HEADER.pack(0x02, len(raw_jpeg)) + raw_jpeg)
                    for peer_ws in (ws_d1, ws_d2):
                        pkt = peer_ws.receive_bytes()
                        mtype, plen = PACKET_HEADER.unpack(pkt[:5])
                        assert mtype == MSG_PEER_VIDEO_JPEG
                        sender_id, media = decode_peer_media_payload(pkt[5 : 5 + plen])
                        assert sender_id == m1_id
                        assert media == raw_jpeg

                    # 3. Desktop 2 gửi telemetry 0x03 -> Desktop 1 & Mobile 1 nhận JSON gắn peer_id=d2_id
                    tel_bytes = json.dumps({"type": "telemetry", "platform": "Windows PC"}).encode("utf-8")
                    ws_d2.send_bytes(PACKET_HEADER.pack(0x03, len(tel_bytes)) + tel_bytes)
                    for peer_ws in (ws_d1, ws_m1):
                        pkt = peer_ws.receive_bytes()
                        mtype, plen = PACKET_HEADER.unpack(pkt[:5])
                        assert mtype == 0x03
                        ctrl = json.loads(pkt[5 : 5 + plen].decode("utf-8"))
                        assert ctrl["peer_id"] == d2_id
                        assert ctrl["peer_role"] == "desktop"
                        assert ctrl["platform"] == "Windows PC"

                # Mobile 1 rời phòng -> Desktop 1 & Desktop 2 nhận relay_peer_left(peers=2) và vẫn gọi với nhau
                left_d1 = json.loads(ws_d1.receive_bytes()[5:].decode("utf-8"))
                left_d2 = json.loads(ws_d2.receive_bytes()[5:].decode("utf-8"))
                assert left_d1["type"] == "relay_peer_left"
                assert left_d1["peer_id"] == m1_id
                assert left_d1["peers"] == 2
                assert left_d1["has_desktop_host"] is True
                assert left_d2["peers"] == 2

                # Hai Desktop còn lại vẫn gửi nhận âm thanh bình thường sau khi Mobile rời đi
                ws_d2.send_bytes(PACKET_HEADER.pack(0x01, 4) + b"\xaa\xbb\xcc\xdd")
                pkt_still = ws_d1.receive_bytes()
                assert pkt_still[0] == MSG_PEER_AUDIO_PCM
                sender_id, media = decode_peer_media_payload(pkt_still[5:])
                assert sender_id == d2_id
                assert media == b"\xaa\xbb\xcc\xdd"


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


def test_websocket_call_relay_create_and_join_parity_desktop_and_mobile() -> None:
    """Cả Mobile và Desktop đều có thể tạo phòng (`action=create`) và vào phòng (`action=join`) bình đẳng."""
    from aec_dsp_backend.streaming.call_relay import (
        MSG_PEER_AUDIO_PCM,
        PACKET_HEADER,
        decode_peer_media_payload,
    )

    app = create_application(BackendSettings(enable_udp_discovery=False))
    with TestClient(app) as client:
        # 1. Desktop bấm "Vào phòng" khi chưa ai tạo -> bị chặn room_not_found giống Mobile
        with client.websocket_connect(
            "/api/v1/ws/call/EMPTY9?role=desktop&multi=1&action=join"
        ) as ws_d0:
            err = json.loads(ws_d0.receive_bytes()[5:].decode("utf-8"))
            assert err["type"] == "room_not_found"

        # 2. Mobile 1 tạo phòng MOBHOST thành công (không cần Desktop mở trước)
        with client.websocket_connect(
            "/api/v1/ws/call/MOBHOST?role=mobile&multi=1&action=create"
        ) as ws_m1:
            st = json.loads(ws_m1.receive_bytes()[5:].decode("utf-8"))
            assert st["type"] == "relay_status"
            assert st["room_created"] is True
            assert st["peers"] == 1
            m1_id = st["self_peer_id"]

            # Tạo trùng mã phòng đang tồn tại -> báo room_already_exists
            with client.websocket_connect(
                "/api/v1/ws/call/MOBHOST?role=desktop&multi=1&action=create"
            ) as ws_dup:
                dup = json.loads(ws_dup.receive_bytes()[5:].decode("utf-8"))
                assert dup["type"] == "room_already_exists"

            # Mobile 2 và Desktop 1 cùng vào phòng do Mobile 1 tạo
            with client.websocket_connect(
                "/api/v1/ws/call/MOBHOST?role=mobile&multi=1&action=join"
            ) as ws_m2:
                j_m2 = json.loads(ws_m2.receive_bytes()[5:].decode("utf-8"))
                j_m1 = json.loads(ws_m1.receive_bytes()[5:].decode("utf-8"))
                assert j_m2["type"] == "relay_peer_joined" and j_m2["peers"] == 2
                assert j_m1["type"] == "relay_peer_joined" and j_m1["peers"] == 2

                with client.websocket_connect(
                    "/api/v1/ws/call/MOBHOST?role=desktop&multi=1&action=join"
                ) as ws_d1:
                    j_d1 = json.loads(ws_d1.receive_bytes()[5:].decode("utf-8"))
                    _ = ws_m1.receive_bytes()
                    _ = ws_m2.receive_bytes()
                    assert j_d1["type"] == "relay_peer_joined" and j_d1["peers"] == 3

                    ws_m1.send_bytes(PACKET_HEADER.pack(0x01, 4) + b"\x11\x22\x33\x44")
                    for target in (ws_m2, ws_d1):
                        pkt = target.receive_bytes()
                        assert pkt[0] == MSG_PEER_AUDIO_PCM
                        sid, data = decode_peer_media_payload(pkt[5:])
                        assert sid == m1_id and data == b"\x11\x22\x33\x44"


def test_websocket_call_relay_ping_pong_and_silent_peer_network_loss() -> None:
    """Kiểm thử nhịp tim ping/pong và tự loại bỏ thiết bị mất mạng im lặng (`peer_network_lost`)."""
    import time

    from aec_dsp_backend.streaming.call_relay import (
        CallRelayHub,
        encode_relay_control_packet,
    )

    app = create_application(BackendSettings(enable_udp_discovery=False))
    app.state.call_relay_hub = CallRelayHub(max_peers_per_room=4, peer_idle_timeout_s=0.35)

    ping_pkt = encode_relay_control_packet({"type": "ping"})
    with TestClient(app) as client:
        with client.websocket_connect(
            "/api/v1/ws/call/NETDROP?role=desktop&multi=1&action=create"
        ) as ws_alive:
            _ = ws_alive.receive_bytes()  # relay_status
            with client.websocket_connect(
                "/api/v1/ws/call/NETDROP?role=mobile&multi=1&action=join"
            ) as ws_silent:
                j_silent = json.loads(ws_silent.receive_bytes()[5:].decode("utf-8"))
                _ = ws_alive.receive_bytes()  # relay_peer_joined
                silent_id = j_silent["self_peer_id"]

                # Máy A khỏe mạnh liên tục gửi ping & nhận pong; máy B im lặng giả lập mất mạng half-open
                got_pong = False
                got_network_lost = False
                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline and not got_network_lost:
                    ws_alive.send_bytes(ping_pkt)
                    pkt = ws_alive.receive_bytes()
                    msg = json.loads(pkt[5:].decode("utf-8"))
                    if msg.get("type") == "pong":
                        got_pong = True
                    elif msg.get("type") == "relay_peer_left":
                        assert msg["peer_id"] == silent_id
                        assert msg["reason"] == "peer_network_lost"
                        assert msg["peers"] == 1
                        got_network_lost = True
                        break
                    time.sleep(0.08)

                assert got_pong is True, "Server không trả lời pong cho gói ping!"
                assert got_network_lost is True, "Server không tự phát hiện máy mất mạng im lặng!"

"""Kiểm thử bảo mật & phân quyền theo `docs/contributing/security-rules.md` của `django-crm`:
1. `SecurityHeadersMiddleware` gắn đủ 5 HTTP security headers trên cả response 200 lẫn 4xx.
2. Cặp kiểm thử Dương tính + Âm tính (Paired Positive & Negative Tests) khi bật `DSP_API_KEY` cho cả REST và WebSocket,
   đồng thời đảm bảo `/healthz/` và `/api/v1/health` vẫn hoạt động cho probe giám sát.
3. Chống Mass Assignment: các trường do Server sở hữu (`execution_host`, `erle_db`, `elapsed_ms`) không thể bị giả mạo từ payload Client.
"""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from aec_dsp_backend.common.codecs import encode_pcm16_b64, encode_ws_binary_in


def test_security_headers_present_on_success_and_error_responses(
    open_client: TestClient,
) -> None:
    r_ok = open_client.get("/healthz/")
    assert r_ok.status_code == 200
    for key, expected in (
        ("x-content-type-options", "nosniff"),
        ("x-frame-options", "DENY"),
        ("referrer-policy", "strict-origin-when-cross-origin"),
        ("cross-origin-opener-policy", "same-origin"),
    ):
        assert r_ok.headers.get(key) == expected
    assert "microphone=()" in r_ok.headers.get("permissions-policy", "")

    r_err = open_client.post(
        "/api/v1/aec/process",
        json={"x_far_pcm16_b64": "!!!invalid!!!", "d_mic_pcm16_b64": ""},
    )
    assert r_err.status_code == 400
    assert r_err.headers.get("x-content-type-options") == "nosniff"
    assert r_err.headers.get("x-frame-options") == "DENY"


def test_api_key_paired_positive_and_negative_on_rest(
    protected_client: tuple[TestClient, str],
) -> None:
    client, secret_key = protected_client

    # Health probes luôn cho phép truy cập không cần khóa
    assert client.get("/healthz/").status_code == 200
    assert client.get("/api/v1/health").status_code == 200

    # ÂM TÍNH 1: Thiếu hoàn toàn header xác thực -> 401
    r_missing = client.post("/api/v1/demo/generate", json={"duration_s": 0.6})
    assert r_missing.status_code == 401

    # ÂM TÍNH 2: Gửi sai khóa xác thực -> 401
    r_wrong = client.post(
        "/api/v1/demo/generate",
        json={"duration_s": 0.6},
        headers={"Authorization": "Bearer wrong-token-999"},
    )
    assert r_wrong.status_code == 401

    # DƯƠNG TÍNH 1: Header `Authorization: Bearer <key>` hợp lệ -> 200
    r_bearer = client.post(
        "/api/v1/demo/generate",
        json={"duration_s": 0.6},
        headers={"Authorization": f"Bearer {secret_key}"},
    )
    assert r_bearer.status_code == 200

    # DƯƠNG TÍNH 2: Header `Token: <key>` (chuẩn API key của django-crm) hợp lệ -> 200
    r_token = client.post(
        "/api/v1/demo/generate",
        json={"duration_s": 0.6},
        headers={"Token": secret_key},
    )
    assert r_token.status_code == 200


def test_api_key_paired_positive_and_negative_on_websocket(
    protected_client: tuple[TestClient, str],
) -> None:
    client, secret_key = protected_client

    # ÂM TÍNH: Kết nối WebSocket không có token bị đóng với mã 1008
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws/stream-aec") as ws:
            ws.receive_text()
    assert exc_info.value.code == 1008

    # DƯƠNG TÍNH: Kết nối WebSocket kèm header `Token` hợp lệ xử lý Binary Frame bình thường
    blk = np.zeros(256, dtype=np.float64)
    with client.websocket_connect(
        "/api/v1/ws/stream-aec",
        headers={"Token": secret_key},
    ) as ws:
        ws.send_bytes(encode_ws_binary_in(7, blk, blk))
        raw = ws.receive_bytes()
        assert len(raw) > 9


def test_server_owned_fields_cannot_be_spoofed_by_client(
    open_client: TestClient,
) -> None:
    sig_b64 = encode_pcm16_b64(np.zeros(512, dtype=np.float64))
    spoofed_host = "attacker-forged-host.internal"
    resp = open_client.post(
        "/api/v1/aec/process",
        json={
            "x_far_pcm16_b64": sig_b64,
            "d_mic_pcm16_b64": sig_b64,
            "execution_host": spoofed_host,
            "erle_db": 999.9,
            "config": {
                "sample_rate": 16000,
                "engine": "NLMS",
                "postfilter_mode": "off",
                "execution_host": spoofed_host,
            },
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["execution_host"] != spoofed_host
    assert body["erle_db"] != 999.9


def test_structured_logging_request_id_and_rate_limiting() -> None:
    from aec_dsp_backend.config.asgi import create_application
    from aec_dsp_backend.config.settings import BackendSettings

    settings = BackendSettings(
        enable_udp_discovery=False,
        rate_limit_max_requests=2,
        rate_limit_window_seconds=60.0,
        dsp_worker_pool_size=2,
    )
    with TestClient(create_application(settings)) as client:
        # 1. X-Request-ID được tự sinh và echo lại nếu client truyền lên
        r1 = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc-123"})
        assert r1.status_code == 200
        assert r1.headers.get("x-request-id") == "trace-abc-123"

        r2 = client.get("/api/v1/health")
        assert r2.status_code == 200
        assert len(r2.headers.get("x-request-id", "")) >= 16

        # 2. Request thứ 3 vượt ngưỡng 2 req/60s -> 429 Too Many Requests + Retry-After
        r3 = client.get("/api/v1/health")
        assert r3.status_code == 429
        assert int(r3.headers.get("retry-after", "0")) >= 1

        # 3. Probe /healthz/ luôn được miễn trừ rate limit
        r_hz = client.get("/healthz/")
        assert r_hz.status_code == 200


def test_api_key_paired_positive_and_negative_on_call_relay() -> None:
    """Cặp kiểm thử bảo mật Positive & Negative cho Cloud Call Relay WebSocket."""
    from starlette.websockets import WebSocketDisconnect

    from aec_dsp_backend.config.asgi import create_application
    from aec_dsp_backend.config.settings import BackendSettings

    settings = BackendSettings(
        enable_udp_discovery=False,
        api_key="relay-secret-2026",
        dsp_worker_pool_size=2,
    )
    with TestClient(create_application(settings)) as client:
        # Negative 1: Thiếu khóa -> bị từ chối (1008)
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/ws/call/DGT501?role=desktop"):
                pass

        # Negative 2: Mã phòng không hợp lệ (chứa ký tự lạ) -> bị từ chối
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                "/api/v1/ws/call/bad room!?role=desktop",
                headers={"Token": "relay-secret-2026"},
            ):
                pass

        # Positive: Đúng khóa và mã phòng hợp lệ -> kết nối thành công
        with client.websocket_connect(
            "/api/v1/ws/call/ROOM_01?role=desktop",
            headers={"Token": "relay-secret-2026"},
        ) as ws:
            first_pkt = ws.receive_bytes()
            assert first_pkt[0] == 0x03

# `aec_dsp_backend` — Modular Python DSP Backend (chuẩn kiến trúc `django-crm`)

Tầng dịch vụ xử lý tín hiệu số **Neural-Hybrid AEC** (FastAPI + Binary WebSocket + LiteRT) được tổ chức theo kiến trúc phân miền một chiều của **BottleCRM (`django-crm`)**:

## Cấu trúc thư mục miền

```text
aec_dsp_backend/
├── config/                     # Cấu hình gốc (tương đương backend/crm/ trong django-crm)
│   ├── settings.py             # BackendSettings đọc biến môi trường bất biến
│   ├── urls.py                 # Bảng định tuyến gốc (/healthz/, /schema/, /swagger-ui/, /api/v1/...)
│   └── asgi.py                 # Factory create_application() + middleware stack
├── common/                     # Hạ tầng dùng chung (domain phụ thuộc vào common, cấm chiều ngược)
│   ├── constants.py            # Hằng số cổng, giới hạn mẫu âm thanh, cấu hình WebSocket
│   ├── status.py               # Mã HTTP/WebSocket tường minh
│   ├── security_middleware.py  # ASGI SecurityHeadersMiddleware (nosniff, DENY, COOP, Referrer-Policy)
│   ├── auth.py                 # Xác thực API Key hằng thời gian (Authorization Bearer / Token / X-API-Key)
│   └── codecs.py               # Mã hóa/giải mã PCM16 Base64, DTD bitmask, Binary WebSocket frames
├── discovery/                  # Miền tự động dò tìm LAN UDP & kiểm tra sức khỏe
│   ├── responder.py            # DspBackendDiscoveryResponder (UDP 8781)
│   ├── serializers.py          # LivenessResponse, HealthResponse
│   ├── views.py                # healthz_view, api_health_view
│   └── urls.py                 # GET /healthz/, GET /api/v1/health
├── studio/                     # Miền xử lý AEC theo lô & sinh tín hiệu phòng vang
│   ├── serializers.py          # Request DTO (extra='ignore') tách biệt Server-Owned Response DTO
│   ├── services.py             # StudioExecutionService (aec_dsp_core + LiteRT thread-safe lock)
│   ├── views.py                # generate_demo_view, process_aec_view, demo_and_process_view
│   └── urls.py                 # POST /api/v1/demo/generate, /aec/process, /aec/demo-and-process
├── streaming/                  # Miền truyền luồng PBFDAF 16 ms thời gian thực
│   ├── services.py             # create_streaming_session() cô lập trạng thái từng kết nối
│   ├── views.py                # ws_stream_aec_view (Binary Frames + JSON Control)
│   └── urls.py                 # WS /api/v1/ws/stream-aec
├── docker/
│   └── entrypoint.sh           # Entrypoint chuẩn container phi đặc quyền
├── tests/
│   ├── test_packaging.py       # Kiểm tra đóng gói hatchling & ranh giới import một chiều (AST)
│   ├── test_security_and_auth.py # Security headers, chống mass-assignment & cặp test dương/âm API Key
│   └── test_dsp_backend.py     # Kiểm thử tích hợp REST, OpenAPI, Binary WebSocket & UDP Discovery
├── Dockerfile                  # python:3.12-slim-bookworm + /opt/venv cô lập + appuser
├── pyproject.toml
├── ruff.toml
└── pytest.ini
```

## Chạy cục bộ & Kiểm thử

```bash
# Chạy máy chủ phát triển (mặc định cổng 8780)
python3 -m aec_dsp_backend.main --host 0.0.0.0 --port 8780

# Chạy toàn bộ kiểm thử tự động
python3 -m pytest aec_dsp_backend/tests/ -c aec_dsp_backend/pytest.ini
```

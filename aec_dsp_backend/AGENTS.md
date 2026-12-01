# DỊCH VỤ PYTHON DSP BACKEND (`aec_dsp_backend`) — QUY TẮC LẬP TRÌNH BẮT BUỘC (AGENTS.md)

Tài liệu này là **bộ quy tắc bắt buộc** dành cho mọi lập trình viên và AI Coding Agent khi chỉnh sửa thư mục `aec_dsp_backend/`. Đây là dịch vụ FastAPI ASGI phục vụ xử lý khử tiếng vang Neural-Hybrid AEC qua HTTP REST, Binary WebSocket 16 ms và UDP LAN Discovery cho cả Desktop lẫn Mobile.

---

## 1. Cấu Trúc Kiến Trúc Theo Miền Nghiệp Vụ (Domain-Driven Structure)

```text
aec_dsp_backend/
├── main.py                         # CLI khởi chạy Uvicorn cục bộ / LAN
├── Dockerfile                      # Container Python 3.12-slim + /opt/venv + non-root appuser
├── requirements.txt                # Khai báo dải phụ thuộc phát triển
├── requirements.lock               # [BẮT BUỘC KHI BUILD DOCKER/CI] Ghim chính xác phiên bản wheel
├── docker-compose.yml              # Cấu hình chạy container chuẩn (0% IP riêng tư)
├── docker/entrypoint.sh            # Entrypoint chạy Uvicorn (aec_dsp_backend.config.asgi:app)
├── config/                         # [CẤU HÌNH GỐC]
│   ├── settings.py                 # BackendSettings (frozen dataclass đọc từ biến môi trường)
│   ├── urls.py                     # Đăng ký tập trung toàn bộ router REST & WebSocket
│   └── asgi.py                     # create_application() + chuỗi Middleware chuẩn Production
├── common/                         # [HẠ TẦNG DÙNG CHUNG — TẦNG ĐÁY, 0 IMPORT NGƯỢC]
│   ├── auth.py                     # Xác thực API Key hằng thời gian (hmac.compare_digest)
│   ├── codecs.py                   # Codec PCM16 Base64, Float32 Base64, Bit-packed DTD & WS Binary
│   ├── constants.py                # Cổng mặc định (8780 / 8781), giới hạn kích thước tín hiệu
│   ├── logging_middleware.py       # StructuredLoggingMiddleware (JSON log + X-Request-ID)
│   ├── rate_limit.py               # SlidingWindowRateLimitMiddleware (429 + Retry-After)
│   ├── security_middleware.py      # SecurityHeadersMiddleware (nosniff, DENY, Referrer-Policy)
│   └── status.py                   # Hằng số mã trạng thái HTTP / WebSocket
├── discovery/                      # [MIỀN 1: TỰ ĐỘNG DÒ TÌM & SỨC KHỎE]
│   ├── serializers.py, responder.py, views.py, urls.py
├── studio/                         # [MIỀN 2: XỬ LÝ THEO LÔ REST API]
│   ├── serializers.py              # DTO Pydantic tường minh (extra="forbid")
│   ├── services.py                 # StudioExecutionService + LifoQueue[AECService] Worker Pool
│   ├── views.py, urls.py
├── streaming/                      # [MIỀN 3: WEBSOCKET NHỊ PHÂN THỰC THỜI 16 MS]
│   ├── services.py                 # StreamingSessionAdapter (cô lập trạng thái từng kết nối WS)
│   ├── views.py, urls.py
└── tests/                          # test_dsp_backend.py, test_packaging.py, test_security_and_auth.py
```

### Quy tắc phân lớp CẤM VI PHẠM (được kiểm tra tự động bởi `tests/test_packaging.py`):
1. **Không nhúng thuật toán DSP vào Backend:** Mọi phép toán lọc thích nghi, STFT, Wiener, Neural TFLite phải nằm ở `aec_dsp_core/`. Tầng `aec_dsp_backend` chỉ làm nhiệm vụ giải mã giao thức, kiểm chứng dữ liệu, quản lý Worker Pool và trả phản hồi.
2. **Chiều phụ thuộc một chiều từ các miền xuống `common/`:**
   - Thư mục `common/` **CẤM TUYỆT ĐỐI** import ngược từ `config/`, `discovery/`, `studio/` hoặc `streaming/`.
   - Toàn bộ `aec_dsp_backend/` **CẤM TUYỆT ĐỐI** import `PyQt5`, `matplotlib`, `sounddevice`, `cv2`, hay `aec_desktop_app`.
3. **Mỗi miền nghiệp vụ mới phải tách rõ 4 file:** `serializers.py` (DTO Pydantic), `services.py` (logic gọi `aec_dsp_core`), `views.py` (route handler mỏng, chuyển việc nặng sang `asyncio.to_thread` để không nghẽn event loop), và `urls.py`. **CẤM** tạo lại các file shim cũ ở gốc (`app.py`, `schemas.py`, `audio_codec.py`).

---

## 2. Quy Tắc Bảo Mật, Đồng Thời & Khả Năng Chịu Tải Production

1. **Chống giả mạo dữ liệu đầu vào (Strict DTO Validation):**
   - Mọi Request Schema trong `serializers.py` bắt buộc đặt `model_config = ConfigDict(extra="forbid")`.
   - Các trường do Server sở hữu (`erle_db`, `delay_samples`, `dtd_ratio_pct`, `execution_host`, `postfilter_backend`, `elapsed_ms`) chỉ được tính từ kết quả `AECResult` trên Server — **CẤM** nhận từ request của Client.
   - Luôn giới hạn độ dài mảng mẫu âm thanh (`MIN_SIGNAL_SAMPLES` .. `MAX_SIGNAL_SAMPLES`) trước khi giải mã hoặc đẩy vào bộ lọc để chống tấn công cạn kiệt RAM/CPU.
2. **Xử lý đồng thời an toàn với LiteRT (`StudioExecutionService`):**
   - Interpreter C++ của `ai-edge-litert` / TFLite **không thread-safe trên cùng 1 instance**. Bắt buộc mượn/trả worker qua `with self._borrow_worker() as worker:` (`LifoQueue[AECService]`) trong `studio/services.py` và chạy qua `await asyncio.to_thread(...)` ở `studio/views.py`.
   - Trên WebSocket (`/api/v1/ws/stream-aec`), mỗi kết nối client phải khởi tạo riêng một `StreamingSessionAdapter` độc lập — **CẤM** dùng chung một bộ lọc `StreamingPBFDAFAEC` cho nhiều client khác nhau.
3. **Chuỗi Middleware & Xác thực:**
   - Giữ đúng thứ tự bọc ngoài -> trong tại `config/asgi.py`: `StructuredLoggingMiddleware` -> `SecurityHeadersMiddleware` -> `SlidingWindowRateLimitMiddleware` -> `CORSMiddleware` -> Router.
   - Endpoint liveness `/healthz` và `/healthz/` phải luôn được miễn trừ Rate Limit và Auth để Docker `HEALTHCHECK` không bao giờ bị chặn nhầm.
   - So sánh `DSP_API_KEY` bắt buộc dùng `hmac.compare_digest` trong `common/auth.py` (hỗ trợ cả header `Authorization: Bearer <key>`, `Token: <key>` và `X-API-Key: <key>` trên cả REST lẫn WebSocket).
   - Mọi kiểm thử bảo mật mới trong `tests/test_security_and_auth.py` phải viết theo cặp đối chứng **Positive (hợp lệ -> 200) & Negative (sai/thiếu key -> 401/403/422/429)**.

---

## 3. Quy Tắc Docker, Lockfile & Triển Khai Hạ Tầng

1. **Cập nhật phụ thuộc Python phải đồng bộ `requirements.lock`:**
   - `Dockerfile` và GitHub Actions CI cài đặt từ `requirements.lock` với cờ `--no-deps` để tránh xung đột ghi đè phiên bản (như `ai-edge-litert` tự nâng/hạ `numpy`).
   - Nếu thêm thư viện mới vào `requirements.txt` / `pyproject.toml`, **BẮT BUỘC** giải và cập nhật đầy đủ cây phụ thuộc vào `requirements.lock`, sau đó kiểm chứng build Docker thành công.
2. **Không đưa cấu hình máy chủ riêng vào Git:**
   - Giữ `docker-compose.yml` sạch 100% (chỉ bind `127.0.0.1:8780:8780` mặc định). Mọi cấu hình mạng riêng (mạng reverse-proxy ngoài, port mapping riêng của máy chủ, `DSP_API_KEY` thật) chỉ đặt trong `docker-compose.override.yml` hoặc `.env` trên máy chủ (đã gitignore).

---

## 4. Cổng Kiểm Chứng Bắt Buộc Trước Khi Commit (Verification Gate)

Chạy từ thư mục gốc monorepo và đảm bảo xanh 100%:

```bash
ruff check aec_dsp_backend --config aec_dsp_backend/ruff.toml
pyrefly check aec_dsp_backend/
python3 -m pytest aec_dsp_backend/tests/ -c aec_dsp_backend/pytest.ini
```

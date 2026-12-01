# HỆ SINH THÁI MONOREPO KHỬ TIẾNG VANG ÂM HỌC DGT501 — QUY TẮC KỸ THUẬT CHUNG (AGENTS.md)

Tài liệu này quy định **các ranh giới kiến trúc bất biến** giữa 4 gói mã nguồn trong monorepo. Mọi lập trình viên và AI Coding Agent (Antigravity, Cursor, Claude Code, Codex) **BẮT BUỘC** đọc file này cùng file `AGENTS.md` riêng bên trong từng thư mục con trước khi chỉnh sửa code.

---

## 1. Bản Đồ 4 Gói & Chiều Phụ Thuộc Một Chiều (Strict Dependency Graph)

```text
aec_dsp_core  <───  aec_dsp_backend   (HTTP REST + Binary WebSocket + UDP Discovery)
     ▲                    ▲
     │                    │ (qua HttpApiClient / DspApiClient / DspWsStreamingClient)
     │                    ├─────────────────────────┐
aec_desktop_app (PyQt5 4-Layer MVC)          aec_mobile_app (Flutter Pure Thin Client)
     ▲                                              ▲
     └────── Giao thức TCP/UDP Gọi LAN 2 chiều ─────┘
```

### Quy tắc phụ thuộc CẤM VI PHẠM:
1. **`aec_dsp_core/` (Lõi Toán Học & AI độc lập):**
   - Chỉ phụ thuộc `numpy`, `scipy` và tùy chọn `ai-edge-litert` / `tensorflow` (nạp động an toàn).
   - **CẤM TUYỆT ĐỐI** import `fastapi`, `pydantic`, `PyQt5`, `sounddevice`, `socket`, hoặc bất kỳ module nào từ `aec_dsp_backend` / `aec_desktop_app`.
   - Giữ duy nhất **1 nguồn sự thật (Single Source of Truth)** cho mô hình học sâu tại `aec_dsp_core/assets/neural_res_aec.tflite`. **CẤM** sao chép nhân bản file `.tflite` sang các thư mục khác.
2. **`aec_dsp_backend/` (Dịch vụ Cloud / LAN FastAPI ASGI):**
   - Chỉ phụ thuộc một chiều vào `aec_dsp_core`.
   - **CẤM TUYỆT ĐỐI** import `PyQt5`, `matplotlib`, `sounddevice`, `cv2`, hay bất kỳ file nào thuộc `aec_desktop_app`.
   - Bên trong `aec_dsp_backend/`, thư mục `common/` là tầng hạ tầng dùng chung thấp nhất — **CẤM** `common/` import ngược lên `studio/`, `streaming/`, `discovery/` hoặc `config/`.
3. **`aec_desktop_app/` (Ứng dụng Desktop Python PyQt5 — 4 Tầng MVC):**
   - Tái sử dụng trực tiếp thuật toán từ `aec_dsp_core` (không viết lại hay tạo file shim trùng lặp trong `services/`).
   - Khi gọi sang `aec_dsp_backend`, **BẮT BUỘC** đi qua tầng `HttpApiClient` -> `DspApiClient` chạy trên `QThread` (`RemoteTaskWorker`), **CẤM** gọi HTTP đồng bộ chặn luồng giao diện chính (Qt Main Thread).
4. **`aec_mobile_app/` (Ứng dụng Mobile Flutter Android/iOS — Pure Thin Client):**
   - **0% thuật toán DSP viết bằng Dart**, không nhúng `.tflite` hay `flutter_litert` cục bộ.
   - Toàn bộ xử lý DSP chạy trên `aec_dsp_backend` (qua REST `DspApiClient` và luồng nhị phân 16 ms `DspWsStreamingClient`), kết hợp Hardware AEC của hệ điều hành (`VoiceProcessingIO` trên iOS / `AcousticEchoCanceler` trên Android) qua `MethodChannel`.

---

## 2. Hợp Đồng Giao Thức Xuyên Gói (Cross-Package Binary & Codec Contracts)

Khi sửa một trong các giao thức dưới đây, **BẮT BUỘC** cập nhật đồng bộ tất cả các đầu liên quan trong cùng một commit:

1. **Codec Âm Thanh REST PCM16 & Bit-packed DTD Mask:**
   - Đồng bộ bit-for-bit giữa:
     - `aec_dsp_backend/common/codecs.py`
     - `aec_desktop_app/services/pcm_audio_codec.py`
     - `aec_mobile_app/lib/core/network/pcm_audio_codec.dart`
   - Chuẩn: PCM 16-bit signed little-endian (`[-1.0, 1.0]` <-> `[-32767, 32767]`) mã hóa Base64; mặt nạ `dtd_mask` đóng gói bit theo thứ tự **LSB-first** (`bitorder="little"`).
2. **Giao Thức Binary WebSocket Streaming 16 ms (`/api/v1/ws/stream-aec`):**
   - Đồng bộ bit-for-bit giữa:
     - `aec_dsp_backend/common/codecs.py` (`WS_IN_HEADER = ">IH"`, `WS_OUT_HEADER = ">IBf"`)
     - `aec_desktop_app/services/dsp_api_client.py` (`DspWebSocketStreamSession`)
     - `aec_mobile_app/lib/core/network/ws_aec_frame_codec.dart` (`WsAecFrameCodec`)
   - Khung lên (Client -> Server): `[4B uint32 BE seq][2B uint16 BE n_samples][x_far PCM16 LE][d_mic PCM16 LE]`.
   - Khung về (Server -> Client): `[4B uint32 BE seq][1B flags (bit0=dtd)][4B float32 BE erle_db][e_out PCM16 LE]`.
3. **Giao Thức Gọi Video & Thoại LAN 2 Chiều (TCP `8765` / UDP `8766`):**
   - Đồng bộ bit-for-bit giữa:
     - `aec_desktop_app/services/lan_call_protocol.py` (`HEADER_STRUCT = ">BI"`, `DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"`)
     - `aec_mobile_app/lib/data/services/lan_call_socket_service.dart` (`LanPacketCodec` / `LanPacketDecoder`)
4. **Thông Số Bất Biến Mô Hình Neural RES (`neural_res_aec.tflite`):**
   - Đồng bộ 100% giữa `aec_dsp_core/constants.py`, `aec_dsp_core/processors/neural_res.py` và `scripts/train_neural_res_tflite.py`:
   - `SAMPLE_RATE = 16000`, `STFT_FRAME_SIZE = 512`, `STFT_HOP_SIZE = 256`, `NEURAL_N_BANDS = 32` (`ERB_BAND_EDGES`), `NEURAL_N_FEATURES = 6`, `NEURAL_CONTEXT_FRAMES = 5`, đầu vào `[1, 5, 32, 6]` float32 -> đầu ra `[1, 1, 32, 1]` float32.

---

## 3. Kỷ Luật Kích Thước File, Bảo Mật & Cổng Kiểm Thử Toàn Monorepo

1. **Giới hạn độ dài file:** Giữ mỗi file code gọn gàng, đơn trách nhiệm (ưu tiên **dưới ~350 dòng**; nếu vượt quá ~400 dòng phải tách module con rõ ràng). **CẤM** tạo lại các file shim/facade tương thích ngược dư thừa đã dọn bỏ.
2. **Bảo mật tuyệt đối trên Git (Zero Leak Policy):**
   - **CẤM** commit `.env`, `.env.local`, `.env.local.json`, khóa SSH, mật khẩu, chứng chỉ ký ứng dụng (`.jks`, `.p12`, `.mobileprovision`), file ghi âm `.wav` cá nhân, hoặc **bất kỳ địa chỉ IP tĩnh / tên nhà mạng / cấu hình hạ tầng máy chủ riêng** lên Git.
   - Cấu hình riêng của máy chủ triển khai phải nằm trong `docker-compose.override.yml` hoặc biến môi trường trên server (ngoài Git).
3. **Cổng Kiểm Thử Bắt Buộc (CI Gate tại `.github/workflows/deploy-backend.yml`):**
   - Mọi commit đẩy lên `main` bắt buộc xanh toàn bộ:
     - `ruff check` trên cả 3 gói Python (`aec_dsp_core`, `aec_dsp_backend`, `aec_desktop_app`) -> **0 errors**.
     - `pyrefly check` -> **0 errors**.
     - `pytest` trên `aec_dsp_core` + `aec_dsp_backend` + `QT_QPA_PLATFORM=offscreen pytest` trên `aec_desktop_app` -> **100% PASS**.
     - `flutter analyze` (chế độ nghiêm ngặt `strict-casts`, `strict-inference`, `strict-raw-types`) + `flutter test` trên `aec_mobile_app` -> **0 issues & 100% PASS**.

---

## 4. Danh Mục Quy Tắc Chi Tiết Theo Từng Thư Mục

- Lõi toán học DSP & Neural TFLite: [aec_dsp_core/AGENTS.md](aec_dsp_core/AGENTS.md)
- Dịch vụ Backend FastAPI / Docker / WebSocket: [aec_dsp_backend/AGENTS.md](aec_dsp_backend/AGENTS.md)
- Ứng dụng Desktop PyQt5 4-Layer MVC: [aec_desktop_app/AGENTS.md](aec_desktop_app/AGENTS.md)
- Ứng dụng Mobile Flutter Thin Client: [aec_mobile_app/AGENTS.md](aec_mobile_app/AGENTS.md)
- Tài liệu học lý thuyết môn DGT501 (`tailieu/`): [.agents/AGENTS.md](.agents/AGENTS.md)

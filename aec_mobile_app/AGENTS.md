# AEC MOBILE STUDIO (`aec_mobile_app` — FLUTTER ANDROID & iOS) — QUY TẮC LẬP TRÌNH BẮT BUỘC (AGENTS.md)

Tài liệu này là **bộ quy tắc bắt buộc** dành cho mọi lập trình viên và AI Coding Agent khi chỉnh sửa thư mục `aec_mobile_app/`. Ứng dụng tuân thủ kiến trúc **Clean Feature-First & Pure Thin Client**: giao diện, thu/phát phần cứng và vẽ sóng âm chạy trên thiết bị, còn 100% thuật toán DSP/Neural ủy quyền cho `../aec_dsp_backend/`.

---

## 1. Cấu Trúc 5 Tầng Mã Nguồn Hiện Hành (`lib/`)

```text
aec_mobile_app/
├── analysis_options.yaml                           # Bật strict-casts, strict-inference, strict-raw-types
├── ios/Runner/AppDelegate.swift                    # Native iOS: AVAudioEngine + VoiceProcessingIO + Camera JPEG
├── android/.../MainActivity.kt                     # Native Android: AudioRecord/AudioTrack + AcousticEchoCanceler + Camera2
├── lib/
│   ├── main.dart                                   # Entry point tối giản (< 15 dòng)
│   ├── app/                                        # [TẦNG APP] Khởi tạo Dependency Injection, Shell 3 tab & Design Tokens
│   │   ├── app.dart, app_shell.dart, bootstrap.dart
│   │   ├── router/app_routes.dart
│   │   └── theme/ (app_colors.dart, app_tokens.dart, app_theme.dart)
│   ├── core/                                       # [TẦNG CORE] Cấu hình, Kiểu lỗi & Giao vận mạng dùng chung
│   │   ├── config/app_config.dart                  # Đọc --dart-define-from-file=.env.local.json (DSP_API_URL, DSP_API_KEY)
│   │   ├── errors/app_error.dart                   # AppFailure & sealed AppResult<T> (AppSuccess / AppError)
│   │   └── network/
│   │       ├── http_api_client.dart                # HttpApiClient: Chuẩn hóa HTTP/HTTPS/WS/WSS URI, timeout, header Token
│   │       ├── pcm_audio_codec.dart                # PcmAudioCodec: PCM16 LE Base64, DTD bit-pack & computePcm16RmsDb
│   │       └── ws_aec_frame_codec.dart             # WsAecFrameCodec: Khung nhị phân 16 ms (>IH / >IBf)
│   ├── data/                                       # [TẦNG DATA] API Clients, Native/Socket Services & Repository
│   │   ├── api/
│   │   │   ├── dsp_api_client.dart                 # DspApiClient: /api/v1/health, /demo/generate, /aec/process
│   │   │   └── dsp_ws_streaming_client.dart        # DspWsStreamingClient: Binary WebSocket /api/v1/ws/stream-aec
│   │   ├── services/
│   │   │   ├── dsp_lan_discovery_service.dart      # Quét UDP LAN tìm Python DSP Backend (cổng 8781)
│   │   │   ├── lan_call_socket_service.dart        # Giao thức gọi LAN TCP/UDP 2 chiều với Desktop (cổng 8765/8766)
│   │   │   └── native_audio_channel_service.dart   # MethodChannel & EventChannel dgt501.aec/*
│   │   └── repositories/
│   │       ├── aec_repository.dart                 # Hợp đồng trừu tượng AecRepository
│   │       └── aec_repository_impl.dart            # Ghép DspApiClient + Discovery + NativeAudioChannelService
│   ├── features/                                   # [TẦNG FEATURES] Tách 3 tính năng (domain / application / presentation)
│   │   ├── aec_studio/                             # Tab 1: Studio xử lý theo lô + thu Micro thật gửi lên Cloud DSP
│   │   ├── live_hardware/                          # Tab 2: Hardware OS AEC + Cloud Binary WebSocket Streaming 16 ms
│   │   └── lan_call/                               # Tab 3: Gọi Video & Thoại LAN 2 chiều với Desktop
│   └── shared/                                     # [TẦNG SHARED] ScreenStatus & Shared Widgets
└── test/                                           # aec_mobile_test.dart & lan_call_test.dart
```

---

## 2. Các Quy Tắc Kiến Trúc CẤM VI PHẠM

1. **Ranh Giới Pure Thin Client (`0% Dart DSP`):**
   - **CẤM TUYỆT ĐỐI** viết lại công thức lọc NLMS, PBFDAF, STFT Wiener hay nhúng `flutter_litert` / file `.tflite` vào `aec_mobile_app/`.
   - Mọi thuật toán DSP & mô hình Neural nằm duy nhất tại `../aec_dsp_core/` và phục vụ qua `../aec_dsp_backend/`.
   - Khi không kết nối được Python Backend, phải trả `AppError` hiển thị thông báo trung thực cho người dùng — **CẤM** giả lập số liệu ERLE hay tạo sóng âm giả.
2. **Chiều Phụ Thuộc Clean Feature-First:**
   - `presentation/` -> `application/` -> `domain/` <- `data/` -> `core/`.
   - **CẤM** gọi trực tiếp `HttpClient`, `WebSocket`, `Socket` hay `MethodChannel` bên trong Widget (`presentation/`). Widget chỉ đọc `State` bất biến (`copyWith`) và bắn callback lên `Controller`.
   - **Tách riêng HTTP/WS Wrapper:** Mọi endpoint REST mới phải đặt trong `lib/data/api/dsp_api_client.dart` gọi qua `lib/core/network/http_api_client.dart`; luồng streaming thực thời đi qua `lib/data/api/dsp_ws_streaming_client.dart` + `lib/core/network/ws_aec_frame_codec.dart`.
3. **Kỷ Luật Kiểu Tĩnh Nghiêm Ngặt (Strict Dart Analyzer) & Độ Dài File:**
   - Giữ nguyên cấu hình nghiêm ngặt trong `analysis_options.yaml`: `strict-casts: true`, `strict-inference: true`, `strict-raw-types: true`, `always_declare_return_types`, `prefer_final_locals`. **CẤM** dùng `dynamic` bừa bãi hoặc gắn `// ignore_for_file` để lách lỗi kiểm kiểu.
   - Giữ từng file Screen / Widget / Controller gọn dưới ~350–400 dòng; tách các khối thẻ lớn ra thư mục con `presentation/widgets/` hoặc helper trong `application/`.
   - Dùng thống nhất Design Tokens (`AppColors`, `AppSpacing`, `AppRadius`) trong `lib/app/theme/`.
   - Luôn hủy sạch `Timer`, `StreamSubscription`, `WebSocket` và `Socket` trong `dispose()` kèm chốt `_disposed` trước `notifyListeners()`.

---

## 3. Hợp Đồng Native Channels & Giao Thức Nhị Phân

1. **Hợp đồng `MethodChannel` / `EventChannel` (`dgt501.aec/*`):**
   - Mọi tên hàm trong `lib/data/services/native_audio_channel_service.dart` phải khớp chính xác 100% với cả iOS (`ios/Runner/AppDelegate.swift`) và Android (`android/.../MainActivity.kt`).
   - Chuẩn âm thanh phần cứng bắt buộc: **16 kHz, Mono, PCM 16-bit signed little-endian**.
2. **Đồng bộ Codec xuyên nền tảng:**
   - `pcm_audio_codec.dart` và `ws_aec_frame_codec.dart` phải khớp bit-for-bit với `../aec_dsp_backend/common/codecs.py`.
   - `lan_call_socket_service.dart` phải khớp bit-for-bit với `../aec_desktop_app/services/lan_call_protocol.py`.
3. **Cấu hình Endpoint & Bảo mật trên Git:**
   - Truyền địa chỉ máy chủ thật qua `--dart-define-from-file=.env.local.json` (`DSP_API_URL`, `DSP_API_KEY`). **CẤM** commit `.env.local.json`, địa chỉ IP máy chủ riêng tư, keystore (`.jks`), chứng chỉ iOS (`.p12`, `.mobileprovision`) lên Git.

---

## 4. Cổng Kiểm Chứng Bắt Buộc Trước Khi Commit (Verification Gate)

Chạy từ thư mục `aec_mobile_app/`:

```bash
# 1. Phân tích tĩnh nghiêm ngặt (BẮT BUỘC: No issues found!)
flutter analyze

# 2. Chạy toàn bộ Unit Test REST, Binary WebSocket 16ms, LAN Framing & Widget Test (100% PASS)
flutter test

# 3. Khi có chỉnh sửa tầng Native Android / Gradle:
cd android && ./gradlew :app:compileDebugKotlin

# 4. Khi có chỉnh sửa tầng Native iOS / Swift / Podfile:
flutter build ios --release --no-codesign
```

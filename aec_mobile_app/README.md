# AEC Mobile Studio (Flutter · Android & iOS · DGT501)

Ứng dụng di động đa nền tảng **Android & iOS** thực hiện **Acoustic Echo Cancellation (AEC)**, được thiết kế theo chuẩn **Clean Feature-First Architecture** (`app / core / data / features / shared`).

---

## 📂 1. Cấu trúc mã nguồn Clean Feature-First

```text
aec_mobile_app/
├── pubspec.yaml                                  # Cấu hình dự án Flutter (Android & iOS)
├── analysis_options.yaml                         # Quy chuẩn linter `flutter_lints`
├── android/.../MainActivity.kt                   # MethodChannel Android: AudioRecord + Hardware AcousticEchoCanceler
├── ios/Runner/AppDelegate.swift                  # MethodChannel iOS: AVAudioSession(.voiceChat) + VoiceProcessingIO
├── lib/
│   ├── main.dart                                 # Entry Point gọn (~9 dòng)
│   ├── app/                                      # [TẦNG APP] Khởi tạo, Shell điều hướng, Router & Design Tokens
│   │   ├── app.dart                              # Root MaterialApp
│   │   ├── app_shell.dart                        # NavigationBar 3 tab (DSP Studio, Live Hardware & Gọi LAN)
│   │   ├── bootstrap.dart                        # AppBootstrap lắp ráp Repository & Controllers
│   │   ├── router/app_routes.dart                # Định nghĩa Route tập trung
│   │   └── theme/                                # Design Tokens: app_colors.dart, app_tokens.dart, app_theme.dart
│   ├── core/                                     # [TẦNG CORE] Hạ tầng lõi nhẹ (0% DSP Dart, 0% TFLite trên điện thoại)
│   │   ├── config/app_config.dart                # Cấu hình tập trung (`--dart-define=DSP_API_URL`, `--dart-define-from-file`)
│   │   ├── errors/app_error.dart                 # AppFailure & sealed AppResult (Success/Error)
│   │   └── network/                              # HttpApiClient (HTTP/HTTPS + Token header) & PcmAudioCodec
│   ├── data/                                     # [TẦNG DATA] Typed API Client, Services & Repository (Pure Thin Client)
│   │   ├── api/
│   │   │   └── dsp_api_client.dart               # Typed REST Client (`/api/v1/health`, `/demo/generate`, `/aec/process`)
│   │   ├── services/
│   │   │   ├── dsp_lan_discovery_service.dart    # UDP Auto-Discovery LAN (`8781`)
│   │   │   ├── lan_call_socket_service.dart      # TCP Framing + UDP Discovery gọi Video & Thoại LAN với Desktop
│   │   │   └── native_audio_channel_service.dart # MethodChannel & EventChannel ('dgt501.aec/*') xuống Android/iOS
│   │   └── repositories/
│   │       ├── aec_repository.dart               # Abstract Repository Contract
│   │       └── aec_repository_impl.dart          # Thin Client Repository duy nhất (100% DSP gọi sang Python Backend)
│   ├── features/                                 # [TẦNG FEATURES] Tách module theo từng tính năng
│   │   ├── aec_studio/                           # Feature 1: Phòng thí nghiệm DSP (Thin Client ↔ Python Backend)
│   │   │   ├── domain/aec_models.dart            # Domain Models (DspExecutionTarget, PythonBackendStatus, AecConfig, AecResult...)
│   │   │   ├── application/                      # Immutable State (aec_studio_state.dart) & Controller (aec_studio_controller.dart)
│   │   │   └── presentation/                     # Screen (aec_studio_screen.dart) & Widgets (python_backend_card.dart, dsp_controls_card.dart, waveform_panel.dart)
│   │   ├── live_hardware/                        # Feature 2: Thu-phát Live Hardware AEC & Audio Routing
│   │   │   ├── application/                      # live_hardware_state.dart & live_hardware_controller.dart
│   │   │   └── presentation/                     # live_hardware_screen.dart
│   │   └── lan_call/                             # Feature 3: Gọi Video & Thoại LAN 2 chiều (Desktop ↔ Mobile)
│   │       ├── domain/lan_call_models.dart       # DiscoveredDesktop, MobileAecCallMode, PeerTelemetry
│   │       ├── application/                      # lan_call_state.dart & lan_call_controller.dart
│   │       └── presentation/                     # lan_call_screen.dart (Video 2 chiều + Công tắc AEC nóng)
│   └── shared/                                   # [TẦNG SHARED] Model & UI Widget tái sử dụng toàn app
│       ├── models/screen_status.dart             # Enum ScreenStatus { loading, empty, ready, error, submitting }
│       └── widgets/                              # metric_card.dart, status_badge.dart, app_error_banner.dart
└── test/
    ├── aec_mobile_test.dart                      # Unit Test DSP (ERLE > 10 dB, bảo toàn Double-Talk) & Widget Test AppShell
    └── lan_call_test.dart                        # Test giao thức TCP Framing, Socket 2 chiều & UI Tab Gọi LAN
```

---

## ⚡ 2. Có cần deploy lên Server không?

**Không cần deploy lên bất kỳ Server nào.** Toàn bộ thuật toán khử tiếng vang (cả lõi DSP thuần Dart lẫn Hardware AEC của Android/iOS) đều chạy **100% cục bộ ngay trên thiết bị (On-Device)** để đạt độ trễ mili-giây và không phụ thuộc Internet khi bảo vệ đồ án.

---

## 🚀 3. Lệnh kiểm chứng & chạy ứng dụng

```bash
cd aec_mobile_app
flutter pub get
flutter analyze   # Kiểm tra 0 lỗi, 0 cảnh báo
flutter test      # Chạy Unit Test DSP + Widget Test UI
flutter run       # Chạy trên máy ảo hoặc điện thoại Android / iPhone thật
```

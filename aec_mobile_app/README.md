# AEC Mobile Studio (Flutter · Android & iOS · DGT501)

Ứng dụng di động đa nền tảng **Android & iOS** thực hiện **Acoustic Echo Cancellation (AEC)**, được thiết kế theo đúng chuẩn **Clean Feature-First Architecture** học từ dự án mẫu `SourceCodeLeos` (`app / core / data / features / shared`).

---

## 📂 1. Cấu trúc mã nguồn chuẩn `SourceCodeLeos`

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
│   ├── core/                                     # [TẦNG CORE] Hạ tầng lõi dùng chung toàn ứng dụng
│   │   ├── config/app_config.dart                # Cấu hình tập trung (không hardcode)
│   │   ├── errors/app_error.dart                 # AppFailure & sealed AppResult (Success/Error)
│   │   └── dsp/                                  # Lõi Neural-Hybrid AEC đồng bộ toán học với Desktop Python
│   │       ├── dsp_modules.dart                  # Radix-2 FFT, Butterworth High-Pass (<85Hz), Delay FFT, Geigel DTD, Wiener STFT, ERLE
│   │       ├── adaptive_filters.dart             # BaseAdaptiveFilter (OOP), NlmsFilter, PbfdafFilter (Overlap-Save)
│   │       └── neural_res_postfilter.dart        # Neural Residual Echo Suppressor (TFLite / LiteRT chạy CoreML Apple NPU / GPU / XNNPACK)
├── assets/models/neural_res_aec.tflite           # Mô hình 4D NHWC ConvNet hậu lọc vang dư (~305 KB, 12/12 nodes trên Apple Neural Engine)
│   ├── data/                                     # [TẦNG DATA] Data Services & Repository Pattern
│   │   ├── services/
│   │   │   ├── aec_dsp_service.dart              # Service chạy pipeline DSP
│   │   │   ├── demo_signal_service.dart          # Service sinh dữ liệu phòng vang RIR + nói đè
│   │   │   ├── lan_call_socket_service.dart      # TCP Framing + UDP Discovery gọi Video & Thoại LAN với Desktop
│   │   │   └── native_audio_channel_service.dart # MethodChannel & EventChannel ('dgt501.aec/*') xuống Android/iOS
│   │   └── repositories/
│   │       ├── aec_repository.dart               # Abstract Repository Contract
│   │       └── aec_repository_impl.dart          # Cài đặt cụ thể kết hợp DSP + Demo + Native Audio
│   ├── features/                                 # [TẦNG FEATURES] Tách module theo từng tính năng
│   │   ├── aec_studio/                           # Feature 1: Phòng thí nghiệm DSP & Khử tiếng vang
│   │   │   ├── domain/aec_models.dart            # Domain Models (AecConfig, AecResult, NativeAecCapabilities...)
│   │   │   ├── application/                      # Immutable State (aec_studio_state.dart) & Controller (aec_studio_controller.dart)
│   │   │   └── presentation/                     # Screen (aec_studio_screen.dart) & Widgets (waveform_panel.dart, dsp_controls_card.dart)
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

# AEC MOBILE STUDIO (FLUTTER) — AI CODING AGENT CONSTITUTION (AGENTS.md)

Tài liệu này là **Hiến pháp lập trình bắt buộc** dành cho mọi AI Coding Agent (Antigravity, Codex, Claude Code, Cursor) khi phát triển ứng dụng **AEC Mobile Studio (`aec_mobile_app` — Flutter Android & iOS · Neural-Hybrid AEC · DGT501)**.
Kiến trúc và kỷ luật kỹ thuật được chuẩn hóa theo mô hình **Clean Feature-First Architecture & Verification-First** của `SourceCodeLeos`.

---

## I. Nguyên Tắc Cốt Lõi (Core Principles)

1. **On-Device DSP First:** 100% thuật toán khử tiếng vang (lõi Dart DSP + mô hình TFLite NPU + Hardware AEC iOS/Android) chạy cục bộ trên thiết bị, không phụ thuộc server hay database trung gian.
2. **Zero-Hallucination & Real Telemetry:** Cấm tuyệt đối giả lập/fake dữ liệu khi đang ở chế độ phần cứng thật; không hardcode chỉ số ERLE, độ trễ, DTD hay huy hiệu phần cứng (`NPU · Apple Neural Engine` / `GPU` / `CPU XNNPACK`) — mọi nhãn hiển thị phải đọc từ trạng thái thực thi thật (`AecResult` / `NeuralResRuntimeInfo`).
3. **Cross-Platform Math Parity:** Mọi công thức DSP và đặc trưng mô hình AI trong `lib/core/dsp/` phải đồng bộ 100% với bản Desktop Python (`../aec_desktop_app/services/`) và script huấn luyện (`../scripts/train_neural_res_tflite.py`).
4. **In-Memory Audio Privacy:** Âm thanh thu thử ở Tab 1 (`DSP Studio`) lưu hoàn toàn trên RAM (`Float64List` / byte buffer tạm), không ghi file rác ra bộ nhớ thiết bị.
5. **Verification-First:** Không tuyên bố hoàn thành nếu chưa chạy và vượt qua đầy đủ Verification Gate cục bộ (`flutter analyze`, `flutter test`, và build native khi đụng tầng iOS/Android).

---

## II. Ma Trận Quyền Hạn (Governance Matrix)

| Vùng | Đường dẫn | Quyền hạn |
| :--- | :--- | :--- |
| **Vùng Mở (App Code)** | `lib/`, `test/`, `README.md` | ✅ Tự do phát triển, refactor, viết test theo đúng kiến trúc Clean Feature-First |
| **Vùng Cẩn Trọng (Native & Build)** | `ios/Runner/AppDelegate.swift`, `android/.../MainActivity.kt`, `pubspec.yaml`, `android/app/build.gradle.kts`, `ios/Runner.xcodeproj/project.pbxproj` | ⚠️ Chỉ sửa khi yêu cầu đụng phần cứng / dependency; bắt buộc build kiểm chứng lại iOS/Android sau khi sửa |
| **Vùng Tự Sinh (Generated/Artifacts)** | `assets/models/neural_res_aec.tflite`, `pubspec.lock`, `ios/Podfile.lock`, `build/`, `.dart_tool/` | 🚫 **CẤM sửa tay.** File `.tflite` chỉ được sinh lại bằng `python3 ../scripts/train_neural_res_tflite.py` |

---

## III. Kiến Trúc Mã Nguồn (Clean Feature-First — chuẩn `SourceCodeLeos`)

```text
aec_mobile_app/
├── assets/models/neural_res_aec.tflite           # Mô hình Neural RES (4D NHWC [1,5,32,6] -> [1,1,32,1], float32)
├── ios/Runner/AppDelegate.swift                  # Native iOS: AVAudioEngine + VoiceProcessingIO + Camera JPEG
├── android/.../MainActivity.kt                   # Native Android: AudioRecord/AudioTrack + AcousticEchoCanceler + Camera2
├── lib/
│   ├── main.dart                                 # Entry point tối giản (< 15 dòng)
│   ├── app/                                      # [TẦNG APP] Bootstrap, Shell 3 tab, Router & Design Tokens
│   │   ├── app.dart, app_shell.dart, bootstrap.dart
│   │   ├── router/app_routes.dart
│   │   └── theme/                                # app_colors.dart, app_tokens.dart, app_theme.dart
│   ├── core/                                     # [TẦNG CORE] Cấu hình, Error/Result & Lõi Neural-Hybrid DSP
│   │   ├── config/app_config.dart
│   │   ├── errors/app_error.dart                 # AppFailure & sealed AppResult<T>
│   │   └── dsp/
│   │       ├── dsp_modules.dart                  # Radix2Fft, ButterworthHighPass, DelayEstimator, GeigelDtd, WienerPostFilter, computeErleDb
│   │       ├── adaptive_filters.dart             # BaseAdaptiveFilter (OOP), NlmsFilter, PbfdafFilter (Overlap-Save FFT)
│   │       └── neural_res_postfilter.dart        # NeuralResidualEchoSuppressor (flutter_litert NPU/GPU/CPU + verifyCompiledModel)
│   ├── data/                                     # [TẦNG DATA] Data Services & Repository Pattern
│   │   ├── services/                             # aec_dsp_service, demo_signal_service, native_audio_channel_service, lan_call_socket_service
│   │   └── repositories/                         # aec_repository.dart + aec_repository_impl.dart
│   ├── features/                                 # [TẦNG FEATURES] Tách biệt 3 module chức năng
│   │   ├── aec_studio/                           # Tab 1: domain/, application/ (*_state, *_controller), presentation/
│   │   ├── live_hardware/                        # Tab 2: application/, presentation/
│   │   └── lan_call/                             # Tab 3: domain/, application/, presentation/
│   └── shared/                                   # [TẦNG SHARED] ScreenStatus & Shared Widgets
└── test/                                         # aec_mobile_test.dart (DSP + NPU TFLite + UI) & lan_call_test.dart
```

### Quy Tắc Chiều Phụ Thuộc
* `presentation/` $\rightarrow$ `application/` $\rightarrow$ `domain/` $\leftarrow$ `data/` $\rightarrow$ `core/`.
* **Presentation Widgets** (`*_screen.dart`, `widgets/*.dart`): 0% công thức DSP, 0% thao tác `MethodChannel` hay `Socket`; chỉ đọc immutable State và phát callback lên Controller.
* **Design Tokens:** Luôn dùng `AppColors`, `AppSpacing`, `AppRadius` trong `lib/app/theme/`; không hardcode mã màu hoặc kích thước rải rác.
* **Error Handling:** Mọi gọi xuống Native/Network phải bọc trả về `AppResult<T>` (`AppSuccess` / `AppError`), không để exception văng làm crash UI.

---

## IV. Hợp Đồng Kỹ Thuật Bất Biến (Technical Contracts)

### 1. Chuỗi Neural-Hybrid AEC (`lib/core/dsp/` & `aec_dsp_service.dart`)
* **Tầng 1 (DSP Cổ điển):** `ButterworthHighPass (< 85 Hz)` $\rightarrow$ `DelayEstimator (FFT Cross-Correlation)` $\rightarrow$ `PbfdafFilter` (mặc định) hoặc `NlmsFilter` kèm `GeigelDtd`.
  * *Ổn định hội tụ PBFDAF:* Luôn duy trì `regFloor` theo công suất trung bình và giới hạn bước học hiệu dụng để đảm bảo hội tụ đơn điệu ở mọi $\mu \in [0.05, 0.80]$.
* **Tầng 2 (Hậu lọc — mặc định `PostFilterMode.neuralTflite`):**
  * Dùng `package:flutter_litert/native.dart` (không import chung `flutter_litert.dart` gây trùng symbol).
  * Khung STFT cố định: `sampleRate = 16000`, `frameSize = 512`, `hopSize = 256`, cửa sổ Hann tuần hoàn, **32 dải tần ERB (`erbBandEdges`)**, **6 đặc trưng/dải**, **5 khung nhân quả** $\rightarrow$ tensor `[1, 5, 32, 6]` float32 $\rightarrow$ `[1, 1, 32, 1]` float32.
  * **Thác chọn phần cứng bắt buộc:** `CompiledModelConfig.npuWithCpuFallback()` + `verifyCompiledModel()` (Apple Neural Engine / Android NPU) $\rightarrow$ `fromBufferWithGpuFallback()` + `verifyCompiledModel()` (Metal/OpenCL GPU) $\rightarrow$ `Accelerator.cpu` (XNNPACK). Không bao giờ dùng kết quả NPU/GPU nếu `verifyCompiledModel().agrees == false`.
  * Giữ tùy chọn chuyển đổi `Neural TFLite | Wiener STFT | Tắt` trong UI để đối chứng trực tiếp.

### 2. Hợp Đồng Native Platform Channel (`dgt501.aec/*`)
* Mọi tên method trong `native_audio_channel_service.dart` (`getCapabilities`, `setAudioRoute`, `startLiveLoopback`, `stopLiveLoopback`, `startLiveProbeRecording`, `stopLiveProbeRecording`, `playPcmClip`, `stopClipPlayback`, `startLanMedia`, `stopLanMedia`, `writeRemoteAudio`, `setLanAecEnabled`) phải khớp 100% giữa **Dart**, **iOS (`AppDelegate.swift`)** và **Android (`MainActivity.kt`)**.
* Định dạng âm thanh chuẩn: **16 kHz, Mono, PCM 16-bit signed little-endian**.
* Yêu cầu cấu hình build bắt buộc cho `flutter_litert`:
  * **iOS:** `IPHONEOS_DEPLOYMENT_TARGET >= 15.0` (và `platform :ios, '15.0'` trong `ios/Podfile`).
  * **Android:** `minSdk >= 24`, dùng NDK đã cài sẵn trên máy (hiện tại `28.2.13676358`).

### 3. Giao Thức Gọi Video & Thoại LAN 2 Chiều (`lan_call_socket_service.dart`)
* Khung nhị phân cố định: `[1 byte msg_type][4 bytes uint32 big-endian payload_length][payload]`:
  * `0x01`: Audio PCM16 16 kHz Mono
  * `0x02`: Video JPEG
  * `0x03`: Control/Telemetry JSON UTF-8
* Cổng mặc định: TCP `8765`, UDP Discovery `8766` (chuỗi probe `DGT501_AEC_DISCOVER`).
* Mọi thay đổi giao thức **BẮT BUỘC** cập nhật đồng thời file `../aec_desktop_app/services/lan_call_service.py`.

---

## V. Verification Gate & Quy Trình Bàn Giao

Chạy đầy đủ các lệnh sau từ thư mục `aec_mobile_app/` trước khi kết luận hoàn thành:

```bash
# 1. Phân tích tĩnh (Bắt buộc 0 issues)
flutter analyze

# 2. Chạy toàn bộ Unit Test DSP, Neural TFLite NPU, LAN Framing & Widget Test (100% PASS)
flutter test

# 3. Khi có thay đổi tầng Android / Gradle / plugin:
cd android && ./gradlew :app:compileDebugKotlin

# 4. Khi có thay đổi tầng iOS / Swift / plugin / assets:
flutter build ios --release
```

### Quy Chuẩn Git & Bảo Mật
* **Conventional Commits:** `<type>(mobile): <mô tả ngắn chữ thường không dấu chấm>` (`feat`, `fix`, `refactor`, `test`, `docs`, `chore`).
* **No Secrets:** Không commit keystore, provisioning profile, `.p12`, `.env`, hay API key thật.
* Không để file rác/log tạm trong thư mục dự án.

---

## 6. Liên Kết Hệ Sinh Thái Agent (`GEMINI.md` & `.agents/`)
* **Entry Point & Bản Đồ Rules/Skills/Workflows:** [GEMINI.md](./GEMINI.md)
* **Rules (`always_on` & `model_decision`):** Thư mục `.agents/rules/`
* **Skills chuyên sâu:** [neural-hybrid-dsp-mobile](./.agents/skills/neural-hybrid-dsp-mobile/SKILL.md) | [mobile-release-verify](./.agents/skills/mobile-release-verify/SKILL.md)
* **Workflows:** [aec-workflow-verify-delivery.md](./.agents/workflows/aec-workflow-verify-delivery.md) | [aec-workflow-ios-deploy.md](./.agents/workflows/aec-workflow-ios-deploy.md)

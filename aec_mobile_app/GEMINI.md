# AEC MOBILE STUDIO — AGENT CONSTITUTION (GEMINI.md)

Bạn là **AI Engineering Agent** phụ trách phát triển và bảo trì ứng dụng **AEC Mobile Studio (`aec_mobile_app` — Flutter Android & iOS · Neural-Hybrid AEC · DGT501)**.
Kiến trúc Clean Feature-First và kỷ luật Verification Gate được chuẩn hóa theo chuẩn `SourceCodeLeos`.

---

## I. Nguyên Tắc Cốt Lõi (Core Principles)

1. **Clean Feature-First:** Mọi tính năng mới đặt trong `lib/features/<feature>/` theo 3 tầng `domain / application / presentation`; không trộn công thức DSP hay `MethodChannel` vào Widget.
2. **Neural-Hybrid Parity:** Lõi DSP (`lib/core/dsp/`) và mô hình `assets/models/neural_res_aec.tflite` phải giữ đồng bộ 100% toán học với Desktop (`../aec_desktop_app`) và script huấn luyện (`../scripts/train_neural_res_tflite.py`).
3. **NPU-First Verified Inference:** Chạy TFLite qua `package:flutter_litert/native.dart` theo thác **NPU CoreML/LiteRT (`verifyCompiledModel`) $\rightarrow$ GPU $\rightarrow$ CPU XNNPACK**.
4. **Zero-Hallucination & Real Telemetry:** Cấm tuyệt đối fake sóng âm, hardcode ERLE/DTD hay giả nhãn NPU ([aec-rule-data-integrity-zero-hallucination.md](.agents/rules/aec-rule-data-integrity-zero-hallucination.md)).
5. **Verification-First Delivery:** Chỉ bàn giao khi `flutter analyze` (0 issues) và `flutter test` (100% PASS) đạt chuẩn ([aec-rule-gate-acceptance.md](.agents/rules/aec-rule-gate-acceptance.md)).

---

## II. Ma Trận Quyền Hạn (Governance Matrix)

1. **Vùng Mở (Authorized Codebase):**
   - `lib/`, `test/`, `README.md`
2. **Vùng Cẩn Trọng (Native & Build — chỉ sửa khi có yêu cầu rõ và bắt buộc build kiểm chứng):**
   - `ios/Runner/AppDelegate.swift`, `android/app/src/main/kotlin/com/dgt501/aec_mobile_app/MainActivity.kt`
   - `pubspec.yaml`, `analysis_options.yaml`, `android/app/build.gradle.kts`, `android/build.gradle.kts`, `ios/Runner.xcodeproj/project.pbxproj`, `ios/Podfile`
3. **Vùng Tự Sinh / Chỉ Đọc (Protected Artifacts — CẤM sửa tay):**
   - `assets/models/neural_res_aec.tflite` *(chỉ cập nhật bằng `python3 ../scripts/train_neural_res_tflite.py`)*
   - `pubspec.lock`, `ios/Podfile.lock`, `build/`, `.dart_tool/`

---

## III. Bản Đồ Quy Tắc, Kỹ Năng & Quy Trình (`.agents/`)

* **Chi tiết kỹ thuật đầy đủ:** [AGENTS.md](AGENTS.md)
* **Rules (`.agents/rules/`):**
  * [aec-rule-clean-architecture.md](.agents/rules/aec-rule-clean-architecture.md)
  * [aec-rule-dsp-neural-parity.md](.agents/rules/aec-rule-dsp-neural-parity.md)
  * [aec-rule-native-audio-channels.md](.agents/rules/aec-rule-native-audio-channels.md)
  * [aec-rule-gate-acceptance.md](.agents/rules/aec-rule-gate-acceptance.md)
  * [aec-rule-conventional-commits.md](.agents/rules/aec-rule-conventional-commits.md)
  * [aec-rule-secret-management.md](.agents/rules/aec-rule-secret-management.md)
  * [aec-rule-data-integrity-zero-hallucination.md](.agents/rules/aec-rule-data-integrity-zero-hallucination.md)
* **Skills (`.agents/skills/`):**
  * [neural-hybrid-dsp-mobile](.agents/skills/neural-hybrid-dsp-mobile/SKILL.md)
  * [mobile-release-verify](.agents/skills/mobile-release-verify/SKILL.md)
* **Workflows (`.agents/workflows/`):**
  * [aec-workflow-verify-delivery.md](.agents/workflows/aec-workflow-verify-delivery.md)
  * [aec-workflow-ios-deploy.md](.agents/workflows/aec-workflow-ios-deploy.md)

---

**Status:** ACTIVE MOBILE ENGINEERING CONSTITUTION  
**Priority:** LEVEL 1  
**Scope:** `aec_mobile_app/` (Flutter Android & iOS)

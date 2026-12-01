---
trigger: model_decision
description: "Mandatory technical verification gate for aec_mobile_app before finishing work, committing, or deploying."
---

# AEC-RULE-GATE-ACCEPTANCE (Mobile Flutter)

## 1. Nguyên Tắc Verification-First
Không tin báo cáo miệng. Mọi thay đổi trong `aec_mobile_app/` chỉ đạt yêu cầu khi có bằng chứng chạy thực tế PASS 100%:
1. `flutter analyze` -> **0 issues** (0 errors, 0 warnings).
2. `flutter test` -> **100% PASS** (gồm test NLMS/PBFDAF stability, test nạp `neural_res_aec.tflite` trên NPU/LiteRT vượt Wiener STFT, test LAN framing, và Widget Test).
3. Nếu sửa `android/` hoặc `pubspec.yaml`: `cd android && ./gradlew :app:compileDebugKotlin` -> **BUILD SUCCESSFUL**.
4. Nếu sửa `ios/`, `pubspec.yaml` hoặc `assets/`: `flutter build ios --release` -> **Built `Runner.app` thành công**.

## 2. Cấm Né Gate
- CẤM dùng `skip: true`, hạ ngưỡng kiểm thử ERLE/Double-Talk vô lý hoặc comment bỏ test để cho PASS.
- CẤM dùng `// ignore_for_file` để che lỗi analyzer thật.

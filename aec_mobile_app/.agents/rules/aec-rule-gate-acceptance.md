---
trigger: model_decision
description: "Mandatory technical verification gate for aec_mobile_app before finishing work, committing, or deploying."
---

# AEC-RULE-GATE-ACCEPTANCE (Mobile Flutter)

## 1. Nguyên Tắc Verification-First
Mọi thay đổi trong `aec_mobile_app/` chỉ đạt yêu cầu khi chạy thực tế PASS 100%:
1. `flutter analyze` -> **No issues found!** (với `strict-casts`, `strict-inference`, `strict-raw-types`).
2. `flutter test` -> **100% PASS** (gồm test `HttpApiClient`/`DspApiClient`, `WsAecFrameCodec`/`DspWsStreamingClient` 16 ms, `LanPacketCodec`/`LanPacketDecoder`, và Widget Tests).
3. Nếu sửa `android/` hoặc `pubspec.yaml`: `cd android && ./gradlew :app:compileDebugKotlin` -> **BUILD SUCCESSFUL**.
4. Nếu sửa `ios/` hoặc `pubspec.yaml`: `flutter build ios --release --no-codesign` -> **Built thành công**.

## 2. Cấm Né Gate
- CẤM dùng `skip: true` hoặc `// ignore_for_file` để che lỗi thật của analyzer/test.

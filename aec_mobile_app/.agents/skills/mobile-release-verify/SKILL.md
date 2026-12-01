---
name: mobile-release-verify
description: >-
  Use this skill when building aec_mobile_app for Android or iOS Release, fixing Podfile/Gradle
  NDK issues, or installing the signed Release app directly onto a connected physical iPhone.
---

# Mobile Release Build & Deploy Runbook

## Các Bước Kiểm Chứng & Đóng Gói
1. **Cổng Dart & Unit Test:**
   ```bash
   flutter pub get
   flutter analyze
   flutter test
   ```
2. **Kiểm chứng Android (Kotlin + `flutter_litert`):**
   ```bash
   cd android && ./gradlew :app:compileDebugKotlin
   ```
   *Lưu ý:* Đảm bảo `minSdk >= 24` và dùng NDK `28.2.13676358` đã cài sẵn. Nếu gặp lỗi lock Gradle cũ, chạy `./gradlew --stop` trước.
3. **Build iOS Release (CoreML NPU + VoiceProcessingIO):**
   ```bash
   flutter build ios --release
   ```
   Xác nhận kết quả `✓ Built build/ios/iphoneos/Runner.app`.
4. **Cài trực tiếp lên iPhone vật lý (nếu đang ghép đôi):**
   ```bash
   xcrun devicectl list devices
   xcrun devicectl device install app --device <DEVICE_UUID> build/ios/iphoneos/Runner.app
   ```

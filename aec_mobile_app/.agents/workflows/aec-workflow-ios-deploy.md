---
description: "Quy trình build iOS Release và cài đặt trực tiếp lên iPhone vật lý qua devicectl"
---

# AEC-WORKFLOW-IOS-DEPLOY

1. **Kiểm tra phân tích tĩnh và test trước khi build:**
   // turbo
   ```bash
   flutter analyze && flutter test
   ```
2. **Build bản iOS Release:**
   ```bash
   flutter build ios --release
   ```
3. **Tìm UUID iPhone đã ghép đôi:**
   // turbo
   ```bash
   xcrun devicectl list devices
   ```
4. **Cài trực tiếp ứng dụng lên iPhone:**
   ```bash
   xcrun devicectl device install app --device <DEVICE_UUID> build/ios/iphoneos/Runner.app
   ```
5. **Xác minh:** Mở ứng dụng trên iPhone, kiểm tra nhãn `TFLite Runtime: NPU · Apple Neural Engine` trong Tab 1 và thử thu Micro thật.

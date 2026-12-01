---
trigger: model_decision
description: "Apply when adding dependencies, signing configs, or touching iOS/Android build files to prevent secret leaks."
---

# AEC-RULE-SECRET-MANAGEMENT (Mobile Flutter)

1. **No Secrets in Git:** Cấm commit `.env`, `.env.local`, `.p12`, `.mobileprovision`, `.jks`, `.keystore`, `key.properties`, `GoogleService-Info.plist`, `google-services.json`, hay API token thật.
2. **Audio Privacy:** Không lưu và không commit file ghi âm giọng nói thật của người dùng vào repository.
3. **Dependency Discipline:** Chỉ thêm package vào `pubspec.yaml` khi thực sự phục vụ yêu cầu kỹ thuật; luôn kiểm chứng build lại cả iOS lẫn Android sau khi thay đổi dependency.

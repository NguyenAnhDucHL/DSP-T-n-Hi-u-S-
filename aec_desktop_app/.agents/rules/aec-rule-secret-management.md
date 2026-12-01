---
trigger: model_decision
description: "Apply when managing dependencies, audio recordings, or config files in aec_desktop_app to protect secrets and user privacy."
---

# AEC-RULE-SECRET-MANAGEMENT (Desktop Python)

1. **No Secrets in Git:** Cấm commit `.env`, `.env.local`, API key, token, mật khẩu hay certificate thật.
2. **Audio Privacy:** Không commit file `.wav` ghi âm giọng nói cá nhân của người dùng vào repository; file test WAV phải sinh và xóa trong `tempfile.TemporaryDirectory()`.
3. **Environment Safety:** Không nâng cấp các thư viện phá vỡ ABI (`numpy>=2`) khi chưa kiểm chứng toàn bộ `pytest`, `torch` và `tensorflow`.

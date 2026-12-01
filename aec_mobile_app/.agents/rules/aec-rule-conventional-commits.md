---
trigger: model_decision
description: "Apply when creating Git commits in aec_mobile_app to enforce Conventional Commits."
---

# AEC-RULE-CONVENTIONAL-COMMITS

## 1. Cấu Trúc Commit Message
Mẫu chuẩn: `<type>(<scope>): <mô tả ngắn chữ thường, không dấu chấm cuối>`

- **Type hợp lệ:** `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`
- **Scope khuyến nghị:** `mobile`, `dsp`, `tflite`, `ios`, `android`, `lan-call`, `ui`
- **Ví dụ chuẩn:**
  - `feat(mobile): add neural residual echo suppressor tflite on coreml npu`
  - `fix(dsp): stabilize pbfdaf regularization at high step sizes`
  - `test(mobile): add double-talk and npu verification tests`
- **CẤM:** Các commit vô nghĩa như `update`, `fix bug`, `done`, `wip`.

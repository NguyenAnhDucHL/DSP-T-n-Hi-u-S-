---
trigger: model_decision
description: "Apply when creating Git commits in aec_desktop_app to enforce Conventional Commits."
---

# AEC-RULE-CONVENTIONAL-COMMITS

## 1. Cấu Trúc Commit Message
Mẫu chuẩn: `<type>(<scope>): <mô tả ngắn chữ thường, không dấu chấm cuối>`

- **Type hợp lệ:** `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`
- **Scope khuyến nghị:** `desktop`, `dsp`, `tflite`, `lan-call`, `ui`, `tests`
- **Ví dụ chuẩn:**
  - `feat(desktop): add neural residual echo suppressor tflite post-filter`
  - `fix(lan-call): handle fragmented tcp frames cleanly in read_packet`
  - `docs(desktop): align architecture documentation with flutter mobile app`
- **CẤM:** Các commit vô nghĩa như `update`, `fix bug`, `done`, `wip`.

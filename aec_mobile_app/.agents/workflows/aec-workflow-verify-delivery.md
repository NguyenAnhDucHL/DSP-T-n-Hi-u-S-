---
description: "Quy trình kiểm chứng full gate và commit chuẩn Conventional Commits cho aec_mobile_app"
---

# AEC-WORKFLOW-VERIFY-DELIVERY (Mobile)

1. **Nạp Ngữ Cảnh:** Đọc [GEMINI.md](../../GEMINI.md) và [AGENTS.md](../../AGENTS.md).
2. **Phân tích tĩnh:**
   // turbo
   ```bash
   flutter analyze
   ```
3. **Chạy toàn bộ Unit Test & Widget Test:**
   // turbo
   ```bash
   flutter test
   ```
4. **Kiểm tra Build Native (khi có chỉnh sửa tầng Native/Dependency/Assets):**
   ```bash
   cd android && ./gradlew :app:compileDebugKotlin
   cd .. && flutter build ios --release
   ```
5. **Rà soát `git status` & Secret Check:** Đảm bảo không commit `.env`, keystore, hay file rác.
6. **Commit chuẩn Conventional Commits:**
   ```bash
   git add <files>
   git commit -m "feat(mobile): <mô tả ngắn gọn>"
   ```

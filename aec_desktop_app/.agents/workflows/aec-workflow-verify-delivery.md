---
description: "Quy trình chạy đủ Verification Gate Python và commit chuẩn Conventional Commits cho aec_desktop_app"
---

# AEC-WORKFLOW-VERIFY-DELIVERY (Desktop)

1. **Nạp Ngữ Cảnh:** Đọc [GEMINI.md](../../GEMINI.md) và [AGENTS.md](../../AGENTS.md).
2. **Kiểm tra tách tầng (0% PyQt5 trong `services/` và `models/`):**
   // turbo
   ```bash
   grep -rn "PyQt5" services/ models/ && exit 1 || echo "Layer boundaries CLEAN"
   ```
3. **Chạy toàn bộ kiểm thử tự động (offscreen):**
   // turbo
   ```bash
   QT_QPA_PLATFORM=offscreen pytest -v
   ```
4. **Kiểm tra kiểu tĩnh Pyrefly:**
   // turbo
   ```bash
   PYREFLY=$(find ~/.antigravity/extensions -name pyrefly -type f | head -n 1)
   if [ -n "$PYREFLY" ]; then "$PYREFLY" check models/ services/ controllers/ views/; fi
   ```
5. **Commit chuẩn Conventional Commits:**
   ```bash
   git add <files>
   git commit -m "feat(desktop): <mô tả ngắn gọn>"
   ```

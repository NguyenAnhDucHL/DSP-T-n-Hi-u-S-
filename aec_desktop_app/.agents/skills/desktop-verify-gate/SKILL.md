---
name: desktop-verify-gate
description: >-
  Use this skill when running full verification checks on aec_desktop_app including headless
  PyQt5 offscreen tests, facade backward-compatibility tests, and Pyrefly static type checks.
---

# Desktop Verification Gate Runbook

## Trình Tự Kiểm Chứng Chuẩn
1. **Chạy bộ `pytest` đầy đủ (headless offscreen):**
   ```bash
   QT_QPA_PLATFORM=offscreen pytest -v
   ```
2. **Kiểm tra trình chạy & facade tương thích ngược:**
   ```bash
   QT_QPA_PLATFORM=offscreen python3 test_dsp_aec.py
   ```
3. **Kiểm tra kiểu tĩnh bằng Pyrefly (0 errors):**
   ```bash
   PYREFLY=$(find ~/.antigravity/extensions -name pyrefly -type f | head -n 1)
   "$PYREFLY" check models/ services/ controllers/ views/ ../scripts/train_neural_res_tflite.py
   ```
4. **Xác nhận phân tách 4 tầng:** Đảm bảo không có lệnh import `PyQt5` trong `services/` hoặc `models/`:
   ```bash
   grep -rnE "^\s*(import|from)\s+PyQt5" services/ models/ && echo "VIOLATION" || echo "CLEAN"
   ```

---
trigger: model_decision
description: "Mandatory technical verification gate for aec_desktop_app before finishing work or committing."
---

# AEC-RULE-GATE-ACCEPTANCE (Desktop Python)

## 1. Điều Kiện PASS Bắt Buộc
Mọi thay đổi trong `aec_desktop_app/` chỉ được coi là hoàn tất khi PASS 100% các kiểm chứng cục bộ:
1. `QT_QPA_PLATFORM=offscreen pytest -v` -> **100% PASS** (gồm Model/DSP, NLMS/PBFDAF, Neural-Hybrid TFLite, WAV roundtrip, PyQt5 MVC offscreen, Streaming AEC & LAN TCP roundtrip).
2. `QT_QPA_PLATFORM=offscreen python3 test_dsp_aec.py` -> **PASS** (đảm bảo facade tương thích ngược).
3. `pyrefly check models/ services/ controllers/ views/` -> **0 errors**.

## 2. Cấm Né Gate
- CẤM bỏ qua test (`@pytest.mark.skip`), hạ ngưỡng ERLE/Double-Talk bất hợp lý hoặc sửa assert để qua mặt kiểm thử.

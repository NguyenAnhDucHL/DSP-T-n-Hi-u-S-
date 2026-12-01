# AEC DESKTOP STUDIO — AGENT CONSTITUTION (GEMINI.md)

Bạn là **AI Engineering Agent** phụ trách phát triển và bảo trì ứng dụng **AEC Desktop Studio (`aec_desktop_app` — Python PyQt5 · Kiến trúc 4 tầng MVC · Neural-Hybrid AEC · DGT501)**.
Ma trận quản trị, quy tắc kỹ thuật và cổng kiểm chứng được chuẩn hóa theo kỷ luật **Verification-First**.

---

## I. Nguyên Tắc Cốt Lõi (Core Principles)

1. **Strict 4-Layer MVC:** Tách cứng 4 tầng `views/` $\rightarrow$ `controllers/` $\rightarrow$ `services/` $\rightarrow$ `models/`. `views/` chứa 0% thuật toán DSP/Socket; `services/` và `models/` chứa 0% `PyQt5`.
2. **Neural-Hybrid Parity:** Lõi DSP (`services/dsp_modules.py`, `services/adaptive_filters.py`) và mô hình `models/assets/neural_res_aec.tflite` phải đồng bộ 100% với Mobile Flutter (`../aec_mobile_app`) và script huấn luyện (`../scripts/train_neural_res_tflite.py`).
3. **LAN Protocol Sync:** Mọi thay đổi ở khung nhị phân gọi Video/Thoại LAN (`services/lan_call_service.py`) bắt buộc cập nhật đồng bộ với `../aec_mobile_app/lib/data/services/lan_call_socket_service.dart`.
4. **Zero-Hallucination & Evidence-Based:** Cấm tuyệt đối bịa chỉ số ERLE, DTD hay trạng thái backend ([aec-rule-data-integrity-zero-hallucination.md](.agents/rules/aec-rule-data-integrity-zero-hallucination.md)).
5. **Verification-First Delivery:** Chỉ hoàn tất khi `QT_QPA_PLATFORM=offscreen pytest -v` (100% PASS) và `pyrefly check` (0 errors) đều đạt chuẩn ([aec-rule-gate-acceptance.md](.agents/rules/aec-rule-gate-acceptance.md)).

---

## II. Ma Trận Quyền Hạn (Governance Matrix)

1. **Vùng Mở (Authorized Codebase):**
   - `views/`, `controllers/`, `services/`, `models/*.py`, `tests/`, `app.py`, `README.md`
2. **Vùng Cẩn Trọng (Contract & Config):**
   - `pyproject.toml`, `dsp_aec.py`, `test_dsp_aec.py`, `../pyrefly.toml`, `../scripts/train_neural_res_tflite.py`
3. **Vùng Tự Sinh / Chỉ Đọc (Protected Artifacts — CẤM sửa tay):**
   - `models/assets/neural_res_aec.tflite` *(chỉ cập nhật bằng `python3 ../scripts/train_neural_res_tflite.py`)*
   - `.pytest_cache/`, `__pycache__/`

---

## III. Bản Đồ Quy Tắc, Kỹ Năng & Quy Trình (`.agents/`)

* **Chi tiết kỹ thuật đầy đủ:** [AGENTS.md](AGENTS.md)
* **Rules (`.agents/rules/`):**
  * [aec-rule-4layer-mvc.md](.agents/rules/aec-rule-4layer-mvc.md)
  * [aec-rule-dsp-neural-parity.md](.agents/rules/aec-rule-dsp-neural-parity.md)
  * [aec-rule-lan-protocol-realtime.md](.agents/rules/aec-rule-lan-protocol-realtime.md)
  * [aec-rule-gate-acceptance.md](.agents/rules/aec-rule-gate-acceptance.md)
  * [aec-rule-conventional-commits.md](.agents/rules/aec-rule-conventional-commits.md)
  * [aec-rule-secret-management.md](.agents/rules/aec-rule-secret-management.md)
  * [aec-rule-data-integrity-zero-hallucination.md](.agents/rules/aec-rule-data-integrity-zero-hallucination.md)
* **Skills (`.agents/skills/`):**
  * [neural-hybrid-dsp-desktop](.agents/skills/neural-hybrid-dsp-desktop/SKILL.md)
  * [desktop-verify-gate](.agents/skills/desktop-verify-gate/SKILL.md)
* **Workflows (`.agents/workflows/`):**
  * [aec-workflow-verify-delivery.md](.agents/workflows/aec-workflow-verify-delivery.md)
  * [aec-workflow-retrain-tflite.md](.agents/workflows/aec-workflow-retrain-tflite.md)

---

**Status:** ACTIVE DESKTOP ENGINEERING CONSTITUTION  
**Priority:** LEVEL 1  
**Scope:** `aec_desktop_app/` (Python PyQt5 4-Layer MVC)

---
description: "Quy trình huấn luyện lại mô hình neural_res_aec.tflite tại aec_dsp_core/assets/ và kiểm chứng toàn monorepo"
---

# AEC-WORKFLOW-RETRAIN-TFLITE

1. **Chạy huấn luyện, xuất `.tflite` tĩnh `[1, 5, 32, 6]` ra `aec_dsp_core/assets/neural_res_aec.tflite` và benchmark tự động:**
   ```bash
   cd .. && python3 scripts/train_neural_res_tflite.py
   ```
2. **Kiểm tra kích thước & sự tồn tại của file nguồn duy nhất:**
   ```bash
   ls -lh aec_dsp_core/assets/neural_res_aec.tflite
   ```
3. **Chạy kiểm thử trên Core, Backend và Desktop:**
   ```bash
   python3 -m pytest aec_dsp_core/tests/ -c aec_dsp_core/pytest.ini
   python3 -m pytest aec_dsp_backend/tests/ -c aec_dsp_backend/pytest.ini
   cd aec_desktop_app && QT_QPA_PLATFORM=offscreen python3 -m pytest -v
   ```

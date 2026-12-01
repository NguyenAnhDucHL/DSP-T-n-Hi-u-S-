---
name: neural-hybrid-dsp-desktop
description: >-
  Use this skill when modifying DSP filters in aec_dsp_core, retraining neural_res_aec.tflite,
  or verifying Desktop MVC integration with aec_dsp_backend and local fallback.
---

# Neural-Hybrid DSP Desktop Runbook

1. **Giữ đồng bộ nguồn lõi duy nhất (`aec_dsp_core`):**
   - Toàn bộ hằng số (`STFT_FRAME_SIZE`, `STFT_HOP_SIZE`, `ERB_BAND_EDGES`, `NEURAL_CONTEXT_FRAMES`, `NEURAL_N_FEATURES`) nằm tại `../aec_dsp_core/constants.py` và phải khớp 100% với `../scripts/train_neural_res_tflite.py`.
2. **Huấn luyện & xuất lại `.tflite` (khi thay đổi kiến trúc/dữ liệu):**
   ```bash
   cd .. && python3 scripts/train_neural_res_tflite.py
   ```
   Xác nhận mô hình xuất ra tại nguồn duy nhất `aec_dsp_core/assets/neural_res_aec.tflite`.
3. **Kiểm thử tích hợp Desktop & Core:**
   ```bash
   python3 -m pytest aec_dsp_core/tests/ -c aec_dsp_core/pytest.ini
   cd aec_desktop_app && QT_QPA_PLATFORM=offscreen python3 -m pytest -v
   ```

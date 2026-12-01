---
name: neural-hybrid-dsp-desktop
description: >-
  Use this skill when modifying DSP filters, updating NeuralResidualEchoSuppressor in
  aec_desktop_app, retraining neural_res_aec.tflite, or benchmarking Neural-Hybrid AEC
  against classical Wiener STFT.
---

# Neural-Hybrid DSP Desktop Runbook

## Các Bước Thực Hiện
1. **Giữ đồng bộ chéo:** Khi sửa bất kỳ hằng số nào (`FRAME_SIZE`, `HOP_SIZE`, `ERB_BAND_EDGES`, `CONTEXT_FRAMES`, `N_FEATURES`) trong `services/dsp_modules.py`, phải cập nhật đồng thời:
   - `../scripts/train_neural_res_tflite.py`
   - `../aec_mobile_app/lib/core/dsp/neural_res_postfilter.dart`
2. **Huấn luyện & xuất lại `.tflite` (khi thay đổi kiến trúc/dữ liệu):**
   ```bash
   cd .. && python3 scripts/train_neural_res_tflite.py
   ```
   Kiểm tra file xuất ra tại cả `aec_desktop_app/models/assets/neural_res_aec.tflite` và `aec_mobile_app/assets/models/neural_res_aec.tflite`, đồng thời ghi nhận số liệu Benchmark 1 (tuyến tính) và Benchmark 2 (loa méo phi tuyến).
3. **Kiểm thử tích hợp Desktop:**
   ```bash
   QT_QPA_PLATFORM=offscreen pytest -v -s
   ```
   Xác nhận `[PASS] Neural-Hybrid AEC (Desktop TFLite)` đạt `ERLE > 15 dB` và giữ nguyên giọng nói đè.

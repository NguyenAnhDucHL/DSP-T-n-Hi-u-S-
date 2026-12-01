---
name: neural-hybrid-dsp-mobile
description: >-
  Use this skill when modifying DSP algorithms, retraining or updating neural_res_aec.tflite,
  debugging PBFDAF/NLMS convergence, or verifying CoreML Apple Neural Engine (NPU) inference
  in aec_mobile_app.
---

# Neural-Hybrid DSP Mobile Runbook

## Khi Nào Kích Hoạt
Dùng skill này khi chỉnh sửa `lib/core/dsp/*`, cập nhật mô hình `assets/models/neural_res_aec.tflite`, hoặc kiểm chứng hiệu năng NPU/ERLE trên Mobile Flutter.

## Các Bước Thực Hiện
1. **Kiểm tra đồng bộ toán học:** Đối chiếu 3 file song song trước khi sửa:
   - `lib/core/dsp/dsp_modules.dart` & `adaptive_filters.dart` & `neural_res_postfilter.dart`
   - `../aec_desktop_app/services/dsp_modules.py` & `adaptive_filters.py`
   - `../scripts/train_neural_res_tflite.py` (32 dải `ERB_BAND_EDGES`, STFT 512/256, input `[1, 5, 32, 6]`)
2. **Nếu cần huấn luyện lại mô hình `.tflite`:**
   ```bash
   cd .. && python3 scripts/train_neural_res_tflite.py
   ```
   Lệnh tự động xuất đồng bộ ra cả `aec_mobile_app/assets/models/neural_res_aec.tflite` và `aec_desktop_app/models/assets/neural_res_aec.tflite`, đồng thời in bảng benchmark ERLE & Double-Talk SDR.
3. **Kiểm chứng thực thi NPU & Độ chính xác trên Flutter:**
   ```bash
   flutter analyze
   flutter test -r expanded test/aec_mobile_test.dart
   ```
   Xác nhận log in ra `CoreML delegate: ... nodes delegated` (trên Apple Silicon) và mọi test ERLE + bảo toàn giọng nói đè đều PASS.

---
trigger: always_on
description: "Protect Neural-Hybrid AEC mathematical parity between aec_desktop_app, aec_mobile_app, and scripts/train_neural_res_tflite.py."
---

# AEC-RULE-DSP-NEURAL-PARITY (Desktop Python)

## 1. Đồng Bộ Toán Học Giữa Desktop & Mobile
- **Tầng 1:** `ButterworthHighPass (< 85 Hz)` -> `DelayEstimator (FFT)` -> `PBFDAFFilter` / `NLMSFilter` + `GeigelDTD`.
  - Duy trì `reg_floor` thích nghi và giới hạn bước học hiệu dụng trên `PBFDAFFilter` để hội tụ ổn định ở mọi `μ ∈ [0.05, 0.80]`.
- **Tầng 2 (`postfilter_mode`: `"neural_tflite"` mặc định | `"wiener"` | `"off"`):**
  - Lõi `NeuralResidualEchoSuppressor` nằm tập trung tại gói độc lập `../aec_dsp_core/dsp_modules.py` (nạp `../aec_dsp_core/assets/neural_res_aec.tflite`) và được tái xuất qua `services/dsp_modules.py`.
  - Thông số bất biến: `FRAME_SIZE = 512`, `HOP_SIZE = 256`, Hann tuần hoàn, `N_BANDS = 32` (`ERB_BAND_EDGES`), `N_FEATURES = 6`, `CONTEXT_FRAMES = 5`, tensor `[1, 5, 32, 6]` float32 -> `[1, 1, 32, 1]`.

## 2. An Toàn TFLite Runtime & Typing
- Thử nạp `ai_edge_litert.interpreter.Interpreter` trước, dự phòng `getattr(tf.lite, "Interpreter")` (tránh lỗi kiểm kiểu động trên Pyrefly).
- Nếu máy thiếu runtime TFLite, fallback sang `WienerResidualSuppressor` và ghi rõ nhãn `Wiener STFT (Dự phòng)` trong `AECResult.postfilter_backend`.
- Không nâng cấp `numpy >= 2` làm vỡ tương thích `torch` / `scipy` / `tensorflow` trong môi trường Conda hiện tại.

---
trigger: always_on
description: "Protect numerical stability, single-source neural_res_aec.tflite tensor shape invariants, and 16ms streaming state continuity in aec_dsp_core."
---

# CORE-RULE-MATH-AND-NEURAL-INVARIANTS (`aec_dsp_core`)

1. **Single Source of Truth cho `.tflite`:** Mô hình duy nhất nằm tại `aec_dsp_core/assets/neural_res_aec.tflite`. Cấm sửa tay hoặc nhân bản sang gói khác; chỉ sinh lại qua `scripts/train_neural_res_tflite.py`.
2. **Bất biến kiến trúc 4D NHWC:** `STFT_FRAME_SIZE = 512`, `STFT_HOP_SIZE = 256` (Hann tuần hoàn), `NEURAL_N_BANDS = 32` (`ERB_BAND_EDGES`), `NEURAL_N_FEATURES = 6`, `NEURAL_CONTEXT_FRAMES = 5` (`[1, 5, 32, 6]` -> `[1, 1, 32, 1]` float32).
3. **Nạp LiteRT an toàn & Trung thực nhãn:** Ưu tiên `ai_edge_litert.interpreter.Interpreter` -> `getattr(tf.lite, "Interpreter")` -> fallback `WienerResidualSuppressor` (bắt buộc báo rõ `"Wiener STFT (Dự phòng)"`, cấm giả nhãn Neural).
4. **Streaming 16 ms không tiếng click:** `StreamingPBFDAFAEC` phải bảo toàn trạng thái lọc `zi` và đuôi Overlap-Add giữa các khối 256 mẫu dưới `threading.Lock`.

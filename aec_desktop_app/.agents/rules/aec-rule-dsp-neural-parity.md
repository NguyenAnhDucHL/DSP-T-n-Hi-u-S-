---
trigger: always_on
description: "Protect mathematical parity with aec_dsp_core and bit-exact codec compatibility with aec_dsp_backend."
---

# AEC-RULE-DSP-NEURAL-PARITY (Desktop Python)

1. **Nguồn thuật toán duy nhất tại `aec_dsp_core`:** Toàn bộ bộ lọc thích nghi (`NLMSFilter`, `PBFDAFFilter`), tiền xử lý (`ButterworthHighPass`, `DelayEstimator`, `GeigelDTD`) và hậu lọc (`NeuralResidualEchoSuppressor` nạp `../aec_dsp_core/assets/neural_res_aec.tflite`, `WienerResidualSuppressor`) nằm tại `../aec_dsp_core/`. Không viết bản sao trong `aec_desktop_app/`.
2. **Đồng bộ Codec với Backend:** `services/pcm_audio_codec.py` và `DspWebSocketStreamSession` trong `services/dsp_api_client.py` phải khớp bit-for-bit với `../aec_dsp_backend/common/codecs.py` (bao gồm `weights_f32_b64`, `dtd_mask_bits_b64`, và khung nhị phân WebSocket `>IH` / `>IBf`).
3. **Fallback trung thực:** Chỉ khi người dùng bật chế độ Offline hoặc Backend không phản hồi mới chuyển sang thực thi cục bộ bằng `aec_dsp_core`, và phải ghi rõ nguồn thực thi trên `AECResult.execution_origin`.

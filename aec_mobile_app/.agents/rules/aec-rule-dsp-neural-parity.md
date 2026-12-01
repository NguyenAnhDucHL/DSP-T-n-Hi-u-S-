---
trigger: always_on
description: "Protect Neural-Hybrid AEC mathematical parity, TFLite NPU verification via flutter_litert, and PBFDAF stability across mobile and desktop."
---

# AEC-RULE-DSP-NEURAL-PARITY (Mobile Flutter)

## 1. Hợp Đồng Lõi Neural-Hybrid AEC (`lib/core/dsp/`)
- **Tầng 1 (DSP Tuyến tính):** `ButterworthHighPass (< 85 Hz)` -> `DelayEstimator (FFT)` -> `PbfdafFilter` / `NlmsFilter` + `GeigelDtd`.
  - Mọi thay đổi ở `PbfdafFilter` phải duy trì `regFloor` thích nghi và giới hạn bước học hiệu dụng để ổn định ở mọi `μ ∈ [0.05, 0.80]`.
- **Tầng 2 (Neural RES TFLite — mặc định `PostFilterMode.neuralTflite`):**
  - Import duy nhất `package:flutter_litert/native.dart` (không import kèm `flutter_litert.dart` trong cùng file).
  - Giữ cố định 100% thông số với `../scripts/train_neural_res_tflite.py` và `../aec_desktop_app/services/dsp_modules.py`:
    - `sampleRate = 16000`, `frameSize = 512`, `hopSize = 256`, Hann tuần hoàn.
    - 32 dải tần ERB (`erbBandEdges`, 33 phần tử `0..257`), 6 đặc trưng âm học, 5 khung nhân quả.
    - Tensor tĩnh `[1, 5, 32, 6]` float32 -> `[1, 1, 32, 1]` float32.

## 2. Thác Tăng Tốc NPU & Tự Kiểm Chứng Số Học
- Luôn ưu tiên theo thứ tự:
  1. `CompiledModelConfig.npuWithCpuFallback()` + `verifyCompiledModel()` (Apple Neural Engine / Android NPU)
  2. `fromBufferWithGpuFallback()` + `verifyCompiledModel()` (Metal / OpenCL GPU)
  3. `Accelerator.cpu` (XNNPACK)
- **CẤM** dùng backend NPU/GPU nếu `verifyCompiledModel().agrees == false`.
- Luôn giữ 3 chế độ chọn nhanh (`Neural TFLite` | `Wiener STFT` | `Tắt`) để đối chứng thực nghiệm.
- Không lưu file âm thanh thử nghiệm ra đĩa ở Tab 1 — giữ hoàn toàn trên RAM (`Float64List`).

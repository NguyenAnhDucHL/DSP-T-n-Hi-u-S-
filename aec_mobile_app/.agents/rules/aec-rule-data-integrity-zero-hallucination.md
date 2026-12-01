---
trigger: always_on
description: "Absolute zero-hallucination and real-telemetry policy for aec_mobile_app: never fake waveforms, ERLE metrics, or NPU hardware badges."
---

# AEC-RULE-DATA-INTEGRITY-ZERO-HALLUCINATION

1. **Cấm Fake Dữ Liệu Âm Thanh & Telemetry:**
   - Khi người dùng ở chế độ *Micro & Loa thật* hoặc *Live Hardware*, sóng âm, mức dB và chỉ số ERLE phải đo trực tiếp từ dữ liệu phần cứng thật.
   - Huy hiệu bộ tăng tốc (`NPU · Apple Neural Engine`, `GPU`, `CPU · LiteRT XNNPACK`) chỉ được hiển thị đúng theo `NeuralResRuntimeInfo` thực tế trả về sau khi chạy `verifyCompiledModel()`.
2. **Con Số Phải Có Nguồn Thực Đo:**
   - Mọi số liệu báo cáo (ERLE dB, DT-SDR dB, latency ms, kích thước model KB, số lượng test pass) phải lấy từ output lệnh thật vừa chạy. Nếu chưa đo được, ghi rõ `[Chờ đo thực tế]`.

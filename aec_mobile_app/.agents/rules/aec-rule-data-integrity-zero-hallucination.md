---
trigger: always_on
description: "Absolute zero-hallucination and real-telemetry policy for aec_mobile_app: never fake waveforms, ERLE metrics, or Python Backend connection badges."
---

# AEC-RULE-DATA-INTEGRITY-ZERO-HALLUCINATION

1. **Cấm Fake Dữ Liệu Âm Thanh & Telemetry:**
   - Khi người dùng ở chế độ *Micro & Loa thật*, *Live Hardware* hoặc *Cloud Binary WebSocket*, sóng âm, mức RMS dB và chỉ số ERLE phải lấy trực tiếp từ luồng phần cứng / phản hồi thực tế của `aec_dsp_backend`.
   - Huy hiệu trạng thái `PythonBackendStatus` (`neuralBackend`, `roundTripMs`, `connected`) chỉ hiển thị đúng dữ liệu nhận về từ `/api/v1/health` và `/api/v1/aec/process`.
2. **Con Số Phải Có Nguồn Thực Đo:**
   - Mọi số liệu báo cáo (ERLE dB, độ trễ ms, kích thước model KB, số lượng bài test pass) phải lấy từ output lệnh thật vừa chạy. Nếu chưa đo được, ghi rõ `[Chờ đo thực tế]`.

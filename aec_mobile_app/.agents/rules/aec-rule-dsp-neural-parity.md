---
trigger: always_on
description: "Enforce pure Thin UI Client boundary in aec_mobile_app: zero Dart DSP math, REST + 16ms Binary WebSocket delegated to aec_dsp_backend."
---

# AEC-RULE-DSP-NEURAL-PARITY (Mobile Pure Thin Client)

## 1. Tách Tuyệt Đối DSP Khỏi Flutter (`0% Dart DSP`)
- `aec_mobile_app/` là **Pure Thin UI Client**: chỉ đảm nhiệm giao diện, vẽ sóng âm, thu Micro / phát Loa và điều khiển Hardware OS AEC (`VoiceProcessingIO` / `AcousticEchoCanceler`).
- **CẤM** thêm lại thuật toán DSP viết bằng Dart (`lib/core/dsp/`), `flutter_litert` hay file `.tflite` vào `aec_mobile_app/`.

## 2. Giao Tiếp REST & Binary WebSocket 16 ms Với Python Backend
- REST theo lô: `lib/core/network/http_api_client.dart` + `pcm_audio_codec.dart` -> `lib/data/api/dsp_api_client.dart`.
- Streaming thực thời 16 ms (`/api/v1/ws/stream-aec`): `lib/core/network/ws_aec_frame_codec.dart` (`>IH` / `>IBf`) -> `lib/data/api/dsp_ws_streaming_client.dart`.
- Mọi thay đổi định dạng khung byte bắt buộc đồng bộ với `../aec_dsp_backend/common/codecs.py`.
- Khi mất kết nối Backend, trả `AppError` trung thực — tuyệt đối không giả lập kết quả.

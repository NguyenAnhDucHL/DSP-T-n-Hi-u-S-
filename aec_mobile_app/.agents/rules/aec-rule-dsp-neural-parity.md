---
trigger: always_on
description: "Enforce pure Thin UI Client boundary in aec_mobile_app: zero Dart DSP math, 100% DSP delegated to Python backend (aec_dsp_backend + aec_dsp_core)."
---

# AEC-RULE-DSP-NEURAL-PARITY (Mobile Pure Thin Client)

## 1. Tách Tuyệt Đối DSP Khỏi Flutter (`0% Dart DSP`)
- `aec_mobile_app/` đóng vai trò **Pure Thin UI Client**: chỉ đảm nhiệm giao diện, vẽ sóng âm (`CustomPainter`), thu Micro thật / phát Loa và bật Hardware OS AEC (`VoiceProcessingIO` / `AcousticEchoCanceler`).
- **CẤM** thêm lại thuật toán DSP viết bằng Dart (`lib/core/dsp/`), `flutter_litert` hay file `.tflite` vào `aec_mobile_app/`. Mọi thuật toán DSP (NLMS, PBFDAF, Geigel DTD, Neural RES LiteRT, Wiener STFT) nằm tập trung tại `../aec_dsp_core/` và phục vụ qua `../aec_dsp_backend/`.

## 2. Giao Tiếp Chuẩn Với Python DSP Backend
- Mọi lời gọi HTTP/HTTPS & UDP Discovery đi qua `lib/data/services/python_dsp_api_service.dart` và `lib/data/repositories/aec_repository_impl.dart`.
- Đồng bộ chuẩn codec với `aec_dsp_backend/audio_codec.py`: PCM16 little-endian Base64 (`[-1, 1] <-> [-32767, 32767]`) và bit-packed DTD mask (LSB-first).
- Luôn giữ `AppConfig.envDspApiUrl` (`--dart-define=DSP_API_URL=...`) và chuẩn hóa URL qua `PythonDspApiService.buildEndpointUri(...)` (hỗ trợ cả subpath Cloud như `https://dsp.example.com/aec-dsp`, `https://...` lẫn LAN IP:Port).
- Khi backend mất kết nối, báo `AppError` minh bạch cho người dùng — tuyệt đối không giả lập kết quả.

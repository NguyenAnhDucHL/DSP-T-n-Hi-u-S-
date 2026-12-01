---
name: neural-hybrid-dsp-mobile
description: >-
  Use this skill when modifying Mobile Thin Client REST/WebSocket codecs, integrating new
  aec_dsp_backend endpoints, or verifying real-time 16ms streaming on Flutter.
---

# Neural-Hybrid DSP Mobile Thin-Client Runbook

1. **Đối chiếu hợp đồng Codec xuyên nền tảng:**
   - REST PCM16 & DTD Mask: `lib/core/network/pcm_audio_codec.dart` <-> `../aec_dsp_backend/common/codecs.py`.
   - Binary WebSocket 16 ms (`/api/v1/ws/stream-aec`): `lib/core/network/ws_aec_frame_codec.dart` (`>IH` / `>IBf`) <-> `../aec_dsp_backend/common/codecs.py`.
2. **Kiểm chứng trên Flutter (Strict Analyzer + Loopback Server Test):**
   ```bash
   flutter analyze
   flutter test -r expanded test/aec_mobile_test.dart
   ```
   Xác nhận `No issues found!` và toàn bộ test REST + Binary WebSocket + Widget UI đều PASS.

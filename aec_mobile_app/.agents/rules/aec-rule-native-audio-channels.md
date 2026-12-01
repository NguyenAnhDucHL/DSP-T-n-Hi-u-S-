---
trigger: model_decision
description: "Apply when editing Native iOS Swift (AppDelegate.swift), Android Kotlin (MainActivity.kt), MethodChannel audio bridges, or LAN binary socket framing."
---

# AEC-RULE-NATIVE-AUDIO-CHANNELS (iOS / Android & LAN)

## 1. Hợp Đồng MethodChannel & EventChannel (`dgt501.aec/*`)
- Mọi tên method trong `lib/data/services/native_audio_channel_service.dart` phải khớp tuyệt đối với `ios/Runner/AppDelegate.swift` và `android/.../MainActivity.kt`:
  - `getCapabilities`, `setAudioRoute`, `startLiveLoopback`, `stopLiveLoopback`
  - `startLiveProbeRecording`, `stopLiveProbeRecording`, `playPcmClip`, `stopClipPlayback`
  - `startLanMedia`, `stopLanMedia`, `writeRemoteAudio`, `setLanAecEnabled`
- Định dạng âm thanh bắt buộc: **16 kHz, Mono, PCM 16-bit signed little-endian**.
- **iOS:** Dùng `AVAudioEngine` + `VoiceProcessingIO` (`setVoiceProcessingEnabled`); giữ `IPHONEOS_DEPLOYMENT_TARGET >= 15.0`.
- **Android:** Dùng `AudioRecord` / `AudioTrack` + `AcousticEchoCanceler`; giữ `minSdk >= 24` và NDK `28.2.13676358` để không tải lại NDK dư thừa.

## 2. Hợp Đồng Giao Thức Gọi LAN 2 Chiều (`lan_call_socket_service.dart`)
- Khung nhị phân: `[1 byte msg_type][4 bytes uint32 big-endian length][payload]` (`0x01` PCM16, `0x02` JPEG, `0x03` JSON).
- Cổng mặc định: TCP `8765`, UDP Discovery `8766` (`DGT501_AEC_DISCOVER`).
- Mọi thay đổi giao thức **BẮT BUỘC** cập nhật đồng thời `../aec_desktop_app/services/lan_call_service.py`.

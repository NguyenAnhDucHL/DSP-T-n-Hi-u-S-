---
trigger: always_on
description: "Enforce Clean Feature-First Architecture, strict Dart analyzer rules, file size discipline, Design Tokens, and sealed AppResult patterns in aec_mobile_app."
---

# AEC-RULE-CLEAN-ARCHITECTURE (Mobile Flutter)

## 1. Cấu Trúc 5 Tầng Bắt Buộc (`lib/`)
- `lib/app/`: `app.dart`, `app_shell.dart`, `bootstrap.dart`, `router/`, `theme/` (Design Tokens).
- `lib/core/`: `config/app_config.dart`, `errors/app_error.dart` (`AppFailure`, `sealed AppResult<T>`), `network/` (`http_api_client.dart`, `pcm_audio_codec.dart`, `ws_aec_frame_codec.dart`).
- `lib/data/`: `api/` (`dsp_api_client.dart`, `dsp_ws_streaming_client.dart`), `services/` (UDP Discovery, Native Channel, LAN Socket) và `repositories/` (`aec_repository.dart` + `aec_repository_impl.dart`).
- `lib/features/<feature>/`: Mỗi feature (`aec_studio`, `live_hardware`, `lan_call`) tách rõ `domain/`, `application/` (`*_state.dart`, `*_controller.dart`), `presentation/` (`*_screen.dart`, `widgets/`).
- `lib/shared/`: `models/screen_status.dart` và `widgets/`.

## 2. Chiều Phụ Thuộc, Strict Typing & Giới Hạn Độ Dài File
- `presentation` -> `application` -> `domain` <- `data` -> `core`.
- **CẤM** gọi trực tiếp `MethodChannel`, `HttpClient`, `WebSocket` hay `Socket` bên trong Widget (`presentation/`).
- Tuân thủ tuyệt đối `strict-casts`, `strict-inference`, `strict-raw-types`, `always_declare_return_types`, `prefer_final_locals` (`flutter analyze` = 0 issues).
- Giữ mỗi file gọn dưới ~350–400 dòng; hủy sạch timer/subscription/socket trong `dispose()`.

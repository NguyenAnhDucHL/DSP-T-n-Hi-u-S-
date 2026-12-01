---
trigger: always_on
description: "Enforce Clean Feature-First Architecture, dependency direction, Design Tokens, and sealed AppResult patterns in aec_mobile_app (modeled after SourceCodeLeos)."
---

# AEC-RULE-CLEAN-ARCHITECTURE (Mobile Flutter)

## 1. Cấu Trúc 5 Tầng Bắt Buộc (`lib/`)
- `lib/app/`: `app.dart`, `app_shell.dart`, `bootstrap.dart`, `router/`, `theme/` (Design Tokens).
- `lib/core/`: `config/app_config.dart`, `errors/app_error.dart` (`AppFailure`, `sealed AppResult<T>`), `dsp/` (thuật toán thuần Dart & LiteRT).
- `lib/data/`: `services/` (DSP, Demo, Native Channel, LAN Socket) và `repositories/` (`*_repository.dart` + `*_repository_impl.dart`).
- `lib/features/<feature>/`: Mỗi feature (`aec_studio`, `live_hardware`, `lan_call`) tách rõ `domain/`, `application/` (`*_state.dart`, `*_controller.dart`), `presentation/` (`*_screen.dart`, `widgets/`).
- `lib/shared/`: `models/screen_status.dart` và `widgets/`.

## 2. Chiều Phụ Thuộc & Tách Bạch Trách Nhiệm
- `presentation` -> `application` -> `domain` <- `data` -> `core`.
- **CẤM** gọi trực tiếp `MethodChannel`, `Socket`, `CompiledModel` hay công thức FFT/PBFDAF bên trong Widget (`presentation/`).
- **BẮT BUỘC** giữ State bất biến (immutable `copyWith`), quản lý vòng đời qua `ChangeNotifier` / `dispose()` giải phóng timer, stream và model LiteRT sạch sẽ.
- **Design Tokens:** Không hardcode màu Hex hoặc bán kính rải rác; luôn dùng `AppColors`, `AppSpacing`, `AppRadius` từ `lib/app/theme/`.
- **Error Handling:** Mọi thao tác I/O, Native Channel hoặc mạng phải bọc trả về `AppResult<T>` (`AppSuccess` / `AppError`).

---
trigger: always_on
description: "Enforce strict 4-layer MVC separation, non-blocking QThread HTTP calls, HttpApiClient/DspApiClient layering, and zero legacy shims in aec_desktop_app."
---

# AEC-RULE-4LAYER-MVC (Desktop Python PyQt5)

## 1. Phân Tách Cứng 4 Tầng & Bất Đồng Bộ UI
- **`views/` (Tầng 1):** Thuần PyQt5/Matplotlib (`main_window.py`, `lan_call_view.py`, `plot_canvas.py`). **0% thuật toán DSP, 0% `socket`/`urllib`, 0% `sounddevice`, 0% đọc/ghi WAV.**
- **`controllers/` (Tầng 2):** Mọi lời gọi HTTP sang `DspApiClient` (`probe_health`, `generate_demo`, `process_aec`) bắt buộc chạy trên `RemoteTaskWorker(QThread)` kèm kiểm tra `_task_seq` — **CẤM** gọi đồng bộ chặn Qt Main Thread.
- **`services/` (Tầng 3):** **CẤM `import PyQt5`.** Phân tách rõ `HttpApiClient` -> `DspApiClient` + `PcmAudioCodec`; gọi LAN tách 4 module (`lan_call_protocol`, `lan_call_transport`, `lan_call_media`, `lan_call_service`).
- **`models/` (Tầng 4):** Dataclass DTO/State thuần túy (`0% PyQt5`, `0% phần cứng`).

## 2. Dùng Trực Tiếp `aec_dsp_core` & Cấm Tái Tạo Shim
- Import thuật toán trực tiếp từ `aec_dsp_core`; **CẤM** tạo lại các file shim cũ trong `services/` hoặc nhân bản `.tflite` vào `models/assets/`.
- Giữ tương thích cho facade kiểm thử `dsp_aec.py` và `test_dsp_aec.py`; tuân thủ `ruff` và `pyrefly` (`0 errors`).

---
trigger: always_on
description: "Enforce strict 4-layer MVC separation (Views-Controllers-Services-Models), typing rules, and backward-compatible dsp_aec.py facade in aec_desktop_app."
---

# AEC-RULE-4LAYER-MVC (Desktop Python PyQt5)

## 1. Phân Tách Cứng 4 Tầng
- **`views/` (Tầng 1):** Thuần PyQt5/Matplotlib (`main_window.py`, `lan_call_view.py`, `plot_canvas.py`). **0% thuật toán DSP, 0% `socket`, 0% `sounddevice`, 0% đọc/ghi file WAV.** Chỉ phát `pyqtSignal` và hiển thị `AECResult`/`LanCallMetrics`.
- **`controllers/` (Tầng 2):** Điều phối luồng an toàn giữa View, Service và Model (`QThread` / Signal).
- **`services/` (Tầng 3):** Lõi DSP, Audio I/O và LAN Server. **CẤM `import PyQt5`.** Phải chạy và kiểm thử độc lập ở môi trường CLI/headless.
- **`models/` (Tầng 4):** Dataclass DTO/State thuần túy (`AECConfig`, `AECResult`, `AudioSessionState`, `LanCallConfig`, `LanCallMetrics`). **0% PyQt5, 0% phần cứng.**

## 2. Mở Rộng & Tương Thích Ngược
- Thuật toán lọc thích nghi mới bắt buộc kế thừa `BaseAdaptiveFilter` trong gói lõi độc lập `../aec_dsp_core/adaptive_filters.py`, đăng ký tại `../aec_dsp_core/aec_service.py` và giữ tái xuất tại `services/adaptive_filters.py`.
- Giữ nguyên tương thích ngược cho các biểu tượng re-export trong `dsp_aec.py` và `test_dsp_aec.py`.
- Luôn dùng `from __future__ import annotations`, đầy đủ type hints, tuân thủ `ruff` (`line-length = 100`) và `pyrefly` (`0 errors`).

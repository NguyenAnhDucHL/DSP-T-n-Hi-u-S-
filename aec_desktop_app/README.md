# Acoustic Echo Cancellation (AEC) — Desktop Studio (Kiến trúc 4 tầng)

Ứng dụng Desktop viết bằng **Python (`PyQt5 + NumPy + SciPy + Matplotlib + sounddevice`)**, được tổ chức theo kiến trúc phân tầng từ trên xuống (**Views – Controllers – Services – Models**) chuẩn kỹ thuật phần mềm (tương đồng với phong cách **C# WinForms / WPF** và các hệ thống phân tầng).

---

## 📂 1. Kiến trúc 4 tầng (Views – Controllers – Services – Models)

```text
aec_desktop_app/
├── pyproject.toml                   # Cấu hình dự án (dependencies, ruff, pytest, pyrefly)
├── app.py                           # [ENTRY POINT] Khởi tạo ứng dụng & lắp ráp 4 tầng (~45 dòng)
│
├── views/                           # [TẦNG 1: VIEW] Giao diện PyQt5 thuần túy (0% thuật toán DSP)
│   ├── __init__.py
│   ├── main_window.py               # MainWindowView: 2 Tab (DSP Studio & Gọi Video/Thoại LAN)
│   ├── lan_call_view.py             # LanCallView: Giao diện Video 2 chiều, công tắc AEC nóng & Telemetry
│   └── plot_canvas.py               # AECCanvas: 4 đồ thị sóng âm & phổ STFT Spectrogram
│
├── controllers/                     # [TẦNG 2: CONTROLLER] Nhạc trưởng kết nối View & Service
│   ├── __init__.py
│   ├── aec_controller.py            # AECController & LiveCaptureWorker (QThread)
│   └── lan_call_controller.py       # LanCallController: Kết nối an toàn luồng giữa LanCallView & LanCallService
│
├── services/                        # [TẦNG 3: SERVICE] Nghiệp vụ & Lõi thuật toán DSP (0% PyQt5)
│   ├── __init__.py
│   ├── adaptive_filters.py          # BaseAdaptiveFilter (OOP), NLMSFilter, PBFDAFFilter
│   ├── dsp_modules.py               # ButterworthHighPass, DelayEstimator, GeigelDTD, Wiener, ERLE
│   ├── aec_service.py               # AECService: Điều phối trọn bộ chuỗi DSP khử tiếng vang
│   ├── realtime_aec_service.py      # StreamingPBFDAFAEC: Khử tiếng vang thời gian thực theo từng khối 16 ms
│   ├── lan_call_service.py          # LanCallService: Server TCP/UDP LAN gọi Video & Thoại 2 chiều
│   ├── audio_io_service.py          # AudioIOService: Đọc/Ghi WAV, quản lý Loa/Micro sounddevice
│   └── demo_service.py              # DemoGeneratorService: Tạo tín hiệu phòng vang RIR + nói đè
│
├── models/                          # [TẦNG 4: MODEL] Dữ liệu thuần (DTO / State)
│   ├── __init__.py
│   ├── aec_models.py                # AECConfig, AECResult, AudioDeviceInfo, AudioSessionState
│   └── lan_call_models.py           # LanCallConfig, LanCallMetrics
│
├── tests/                           # [KIỂM THỬ] Kiểm thử độc lập theo từng tầng
│   ├── __init__.py
│   ├── test_aec_architecture.py     # Unit Test Model, Service, AudioIO & Integration Test View-Controller
│   └── test_lan_call.py             # Test StreamingPBFDAFAEC, giao thức TCP Video/Audio & LanCallView
│
├── dsp_aec.py                       # Facade tương thích ngược cho các script cũ
└── test_dsp_aec.py                  # Trình chạy nhanh bộ kiểm thử trong `tests/`
```

---

## 🔄 2. Luồng hoạt động giữa các tầng

1. **View (`views/main_window.py`)**: Khi người dùng bấm nút (VD: *Chạy Xử Lý AEC Ngay*, *Nghe Sau AEC*, *Xuất WAV*), View chỉ phát sự kiện (`pyqtSignal`) mà không tự xử lý.
2. **Controller (`controllers/aec_controller.py`)**: Lắng nghe sự kiện từ View -> đọc tham số `AECConfig` -> gọi `AECService` hoặc `AudioIOService`.
3. **Service (`services/`)**: Thực thi thuật toán DSP thuần NumPy/SciPy (Tiền lọc High-pass -> Căn trễ FFT -> NLMS/PBFDAF + Geigel DTD -> Hậu lọc STFT Wiener) và trả về đối tượng `AECResult`.
4. **Model (`models/aec_models.py`)**: Lưu trữ trạng thái phiên làm việc (`AudioSessionState`) và cấu trúc dữ liệu (`AECConfig`, `AECResult`).
5. **Cập nhật hiển thị**: Controller đẩy `AECResult` ngược lại `MainWindowView` để cập nhật chỉ số ERLE (dB) và vẽ lại 4 biểu đồ trên `AECCanvas`.

---

## 🚀 3. Cách khởi chạy & Kiểm thử

### Chạy ứng dụng Desktop:
```bash
cd aec_desktop_app
python3 app.py
```

### Chạy bộ kiểm thử tự động:
```bash
python3 test_dsp_aec.py
# hoặc dùng pytest:
pytest
```

---

## 📱 4. Mở rộng & Triển khai Mobile (Android / iOS)

Nhờ tầng `models/` và `services/` được tách biệt hoàn toàn khỏi PyQt5:
* Muốn đổi giao diện sang Web (FastAPI/React) hoặc PyQt6/Tkinter: chỉ viết lại tầng `views/`, giữ nguyên 100% `models/` và `services/`.
* Muốn thêm thuật toán mới (VD: RLS, Kalman, hoặc AI DTLN `.tflite`): tạo thêm class kế thừa `BaseAdaptiveFilter` trong `services/adaptive_filters.py` và đăng ký trong `AECService.create_filter()`.
* Với Mobile: Android sử dụng `AcousticEchoCanceler` / WebRTC AEC3 (NDK), iOS sử dụng `AVAudioEngine` (`setVoiceProcessingEnabled`).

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

## 📱 4. Kết nối & Triển khai Mobile Flutter (Android / iOS)

Hệ thống sở hữu ứng dụng di động hoàn chỉnh viết bằng **Flutter (`aec_mobile_app/`)** hỗ trợ đa nền tảng (**iOS & Android**), kết nối và đồng bộ trực tiếp với Desktop App qua mạng LAN:

1. **Lõi Neural-Hybrid AEC trên Mobile (Dart DSP + LiteRT / TFLite NPU)**:
   * Tầng 1: Toàn bộ thuật toán lọc thích nghi tuyến tính (**NLMS, PBFDAF Overlap-Save FFT**), tiền lọc **Butterworth High-pass**, và bộ phát hiện nói đè **Geigel DTD** được hiện thực thuần túy bằng **Dart** (`lib/core/dsp/`).
   * Tầng 2: Hậu lọc phi tuyến **Neural Residual Echo Suppressor (`neural_res_aec.tflite`, ~305 KB)** chạy qua **`flutter_litert` (CoreML Apple Neural Engine NPU trên iOS/macOS, GPU/NPU trên Android)** — đồng thời giữ tùy chọn so sánh trực tiếp với **Wiener STFT cổ điển**.
   * Đồng bộ 100% mô hình `.tflite` và công thức toán học giữa bản Flutter Mobile và bản Python Desktop.

2. **Tầng phần cứng âm thanh Native (Flutter Platform Channel)**:
   * **iOS (Swift)**: Tích hợp `AVAudioEngine` và `VoiceProcessingIO` (`setVoiceProcessingEnabled(true)`) kích hoạt bộ khử vang phần cứng Apple ở 16 kHz, cùng camera `AVCaptureSession` gửi ảnh JPEG.
   * **Android (Kotlin)**: Tích hợp `AudioRecord` / `AudioTrack` kích hoạt `AcousticEchoCanceler` phần cứng của hệ điều hành Android hoặc chuyển sang chạy luồng Dart DSP.

3. **Giao thức gọi Video & Thoại LAN 2 chiều (Desktop Python ↔ Mobile Flutter)**:
   * Kết nối trực tiếp ngang hàng qua mạng Wi-Fi cục bộ (P2P LAN) bằng giao thức nhị phân tối giản qua **TCP Socket** (cổng 8765) và tự động tìm thấy nhau qua **UDP Broadcast Discovery** (cổng 8766).
   * Truyền song công (Full-Duplex) âm thanh 16 kHz Mono PCM 16-bit, luồng video camera JPEG, và gói tin điều khiển JSON đồng bộ trạng thái Bật/Tắt AEC nóng và chỉ số ERLE trực tiếp giữa hai đầu.

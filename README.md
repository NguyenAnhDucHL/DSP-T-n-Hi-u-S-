# Kho Dữ Liệu & Đồ Án Môn Học Xử Lý Tín Hiệu Số (DSP - DGT501)

Repository tổng hợp toàn bộ bài tập, báo cáo nghiên cứu chuyên đề và đồ án lập trình ứng dụng thực tế cho môn học **Xử Lý Tín Hiệu Số (Digital Signal Processing - DGT501)**.

---

## 📂 Cấu Trúc Repository

```text
DSP-T-n-Hi-u-S-/
├── aec_dsp_core/                             # [GÓI LÕI DSP PYTHON THUẦN — 0 PyQt5, 0 FastAPI, chuẩn django-crm]
│   ├── assets/neural_res_aec.tflite          # Mô hình 4D NHWC Neural Residual Echo Suppressor (~93 KB)
│   ├── constants.py · base.py · models.py    # Hằng số ERB/STFT, BaseAdaptiveFilter, AECConfig, AECResult
│   ├── filters/                              # NLMSFilter (miền thời gian) & PBFDAFFilter (Overlap-Save FFT)
│   ├── processors/                           # HighPass, DelayEstimator, GeigelDTD, Wiener, NeuralRES, ERLE Curve
│   ├── services/                             # AECService, DemoGeneratorService, StreamingPBFDAFAEC (16 ms)
│   └── tests/                                # pytest: đóng gói hatchling, AST import 1 chiều & DSP parity
├── aec_dsp_backend/                          # [BACKEND SERVER] FastAPI + Binary WebSocket + LiteRT (chuẩn django-crm)
│   ├── config/                               # settings.py, urls.py (/healthz/, /schema/, /swagger-ui/), asgi.py
│   ├── common/                               # SecurityHeadersMiddleware, DSP_API_KEY auth, PCM16/WS Binary codecs
│   ├── discovery/                            # UDP LAN Auto-Discovery (8781) + /healthz/ + /api/v1/health
│   ├── studio/                               # REST /api/v1/demo/generate, /aec/process, /aec/demo-and-process
│   ├── streaming/                            # Binary WebSocket 16 ms (/api/v1/ws/stream-aec)
│   ├── Dockerfile & docker/entrypoint.sh     # python:3.12-slim-bookworm + /opt/venv deploy Cloud / VPS
│   └── tests/                                # pytest: packaging AST, paired auth tests, REST, WS & UDP
├── aec_desktop_app/                          # Ứng dụng Desktop Client Python (Kiến trúc 4 tầng MVC)
│   ├── app.py                                # Entry Point (đọc DSP_API_URL từ biến môi trường / .env cục bộ)
│   ├── views/                                # [Tầng 1: View] Giao diện PyQt5, Panel Server Cloud & 4 đồ thị Spectrogram
│   ├── controllers/                          # [Tầng 2: Controller] RemoteTaskWorker (QThread) <-> Local dự phòng
│   ├── services/                             # [Tầng 3: Service] HttpApiClient + DspApiClient + LAN Call + Audio I/O
│   ├── models/                               # [Tầng 4: Model] AECConfig, AECResult, AudioSessionState
│   └── tests/                                # Bộ kiểm thử tự động 4 tầng MVC (cả Remote Backend lẫn Offline)
├── aec_mobile_app/                           # Ứng dụng Mobile Flutter Pure Thin Client (Android & iOS <-> Python DSP Backend)
│   ├── lib/app/                              # App, AppShell (3 tab), Bootstrap, Router & Design Tokens Theme
│   ├── lib/core/                             # AppConfig, AppResult, core/network/ (HttpApiClient + PCM/WS Codecs)
│   ├── lib/data/                             # DspApiClient, DspWsStreamingClient (16 ms), Discovery, MethodChannel
│   ├── lib/features/                         # Feature-First: aec_studio/, live_hardware/ (WS Cloud) & lan_call/
│   ├── lib/shared/                           # ScreenStatus & Shared Widgets (MetricCard, StatusBadge, AppErrorBanner)
│   ├── android/ & ios/                       # Native Hardware AEC (Android AcousticEchoCanceler & iOS VoiceProcessingIO)
│   └── test/                                 # Unit Test Thin Client HTTP/WS/Codec & Widget Test Flutter
├── scripts/train_neural_res_tflite.py        # Script huấn luyện, xuất `.tflite` và benchmark Neural-Hybrid AEC vs Wiener STFT
├── tailieu/                                  # Toàn bộ tài liệu học tập, bài giảng DGT501, kịch bản thuyết trình, slide & hình ảnh
│   ├── DGT501/                               # Slide bài giảng gốc, giáo trình Proakis & Papers4Reading
│   ├── Ho_So_Thuyet_Trinh_Nguoi_1_STFT_Spectrogram/  # Kịch bản thuyết trình chuyên đề UAV (STFT/Spectrogram)
│   ├── thư viện/                             # Hình ảnh bảng & minh họa tín hiệu/hệ thống
│   └── *.md, *.docx, *.pptx, *.csv, *.html   # Tài liệu giải thích chi tiết, báo cáo & slide thuyết trình
├── AGENTS.md                                 # Quy tắc kiến trúc bắt buộc xuyên suốt 4 gói mã nguồn
└── .gitignore                                # Cấu hình loại trừ file rác, file tạm và dữ liệu >100MB
```

---

## 🎯 1. Đồ Án Acoustic Echo Cancellation (AEC) Desktop Studio

Ứng dụng Desktop GUI chạy thời gian thực trên macOS/Windows/Linux thực hiện triệt tiêu tiếng vang âm học trong đàm thoại song công (Full-duplex audio).

### Chuỗi giải thuật DSP (DSP Pipeline):
1. **Tiền lọc High-pass (Butterworth bậc 2, fc = 85 Hz)**: Loại bỏ bù áp DC và tiếng ù rung tần số siêu thấp.
2. **Căn trễ tự động (Delay Estimation via FFT Cross-Correlation)**: Đo độ lệch thời gian giữa loa và micro với độ phức tạp O(N log N).
3. **Lọc thích nghi (Adaptive Filter)**:
   * **NLMS (Normalized Least Mean Squares)**: Cập nhật trọng số thích nghi miền thời gian kết hợp thuật toán phát hiện nói đè Geigel DTD (Double-Talk Detector).
   * **PBFDAF (Partitioned Block Frequency-Domain Adaptive Filter)**: Lọc tích chập nhanh theo khối phân đoạn sử dụng Overlap-Save FFT, giảm tối đa độ trễ và khối lượng tính toán.
4. **Hậu lọc phi tuyến (Non-linear Residual Echo Suppression - STFT + Wiener)**: Đè bẹp tiếng vọng dư phi tuyến còn sót lại, giữ trọn vẹn giọng nói người gần.

### Khởi chạy ứng dụng:
```bash
cd aec_desktop_app
python3 app.py
```

---

## 🛸 2. Chuyên Đề: Nhận Dạng Lực Đẩy UAV Dựa Trên Phổ Spectrogram (Bài 27)

Nghiên cứu mô hình toán học và kỹ thuật xử lý tín hiệu âm thanh thu được từ cánh quạt UAV (máy bay không người lái Quadrotor) để ước lượng lực đẩy động cơ:
* Áp dụng biến đổi Fourier thời gian ngắn (**STFT - Short-Time Fourier Transform**).
* Trích xuất các dải tần số cơ bản (**Blade Pass Frequency - BPF**) và sóng hài bậc cao trên đồ thị **Spectrogram**.
* So sánh sai số giữa nhận dạng qua mô hình vật lý mức thấp (vận tốc góc cánh quạt) và mô hình hồi quy mức cao (tín hiệu điều khiển PWM).
* File slide thuyết trình chính: `tailieu/Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx`.

---

## 🛠️ Yêu Cầu Môi Trường (Prerequisites)

* Python 3.10 trở lên
* Các thư viện cần thiết:
  ```bash
  pip install numpy scipy matplotlib PyQt5 sounddevice
  ```

---

## 👤 Tác Giả & Bản Quyền
* Học viên / Sinh viên thực hiện: **Nguyễn Anh Đức**
* GitHub: [@NguyenAnhDucHL](https://github.com/NguyenAnhDucHL)

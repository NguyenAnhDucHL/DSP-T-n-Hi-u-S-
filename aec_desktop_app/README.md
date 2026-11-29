# Acoustic Echo Cancellation (AEC) — Desktop Studio (Python · DGT501)

Ứng dụng Desktop chuyên nghiệp viết bằng **Python (`PyQt5 + NumPy + SciPy + Matplotlib + sounddevice`)**, được thiết kế theo chuẩn mã nguồn mở quốc tế (**librosa & pyroomacoustics coding conventions**) để triển khai chuỗi xử lý tín hiệu triệt tiêu tiếng vang âm học thời gian thực.

---

## 📂 1. Kiến trúc Module hóa Chuẩn Open-Source (`aec_core`)

Dự án đã được tái cấu trúc từ dạng thủ tục (procedural) sang kiến trúc **Hướng đối tượng (OOP) & Pipeline Pattern**, tách biệt hoàn toàn giữa lõi thuật toán DSP và giao diện đồ họa:

```text
aec_desktop_app/
├── aec_core/                           # Thư viện lõi độc lập chuẩn Python package
│   ├── __init__.py                     # Public API exports & __version__ = "1.0.0"
│   ├── base.py                         # Abstract class BaseAdaptiveFilter, AECConfig, AECResult
│   ├── filters/                        # Các bộ lọc thích nghi kế thừa BaseAdaptiveFilter
│   │   ├── __init__.py
│   │   ├── nlms.py                     # NLMSFilter (miền thời gian + Geigel DTD)
│   │   └── pbfdaf.py                   # PBFDAFFilter (miền tần số phân đoạn + Overlap-Save FFT)
│   ├── modules/                        # Các khối tiền/hậu xử lý DSP chuyên biệt
│   │   ├── __init__.py
│   │   ├── prefilter.py                # ButterworthHighPass (lọc bỏ bù áp DC & ù rung < 85 Hz)
│   │   ├── delay.py                    # DelayEstimator (căn trễ loa-mic bằng FFT Cross-Correlation)
│   │   ├── dtd.py                      # GeigelDTD (phát hiện người nói đè chống vỡ trọng số)
│   │   └── postfilter.py               # WienerResidualSuppressor (hậu lọc STFT dập tiếng vang phi tuyến)
│   ├── pipeline.py                     # AECPipeline: Nhạc trưởng kết nối toàn bộ chuỗi DSP
│   ├── metrics.py                      # Đo đạc chỉ số ERLE (dB) theo chuẩn ITU-T G.168
│   └── demo.py                         # Trình tạo tín hiệu mô phỏng phòng vang và nói đè
├── dsp_aec.py                          # Facade tương thích ngược 100% cho các script cũ
├── app.py                              # Giao diện Desktop App đa năng (PyQt5 + Matplotlib)
└── test_dsp_aec.py                     # Bộ kiểm thử tự động toàn diện (Unit test & Integration)
```

---

## 🎯 2. Các chuẩn Coding Convention áp dụng (Học từ `librosa` & `pyroomacoustics`)

1. **Chuẩn tài liệu NumPy / SciPy Docstrings**: Mọi class và hàm đều có phần mô tả tham số `Parameters`, kết quả `Returns`, các lưu ý `Notes` chi tiết.
2. **Kiểu dữ liệu tĩnh (Type Hints)**: Đầy đủ annotation `np.ndarray`, `float`, `tuple[...]` giúp IDE gợi ý code chuẩn xác.
3. **Nguyên lý SOLID (Open/Closed Principle)**: Mọi thuật toán lọc thích nghi mới (như RLS, Kalman, DTLN AI) chỉ cần kế thừa `BaseAdaptiveFilter` mà không cần sửa code giao diện hay pipeline.
4. **Tương thích ngược (Backward Compatibility)**: File `dsp_aec.py` đóng vai trò Facade tái xuất khẩu (re-export) toàn bộ hàm và class, đảm bảo các code cũ chạy không bị lỗi.

---

## 🚀 3. Hướng dẫn Khởi chạy & Kiểm thử

### Khởi chạy ứng dụng Desktop:
```bash
cd aec_desktop_app
python3 app.py
```

### Chạy bộ kiểm thử tự động (Unit Test & Pipeline):
```bash
python3 test_dsp_aec.py
```

Kết quả kiểm thử tự động đạt:
* **OOP Filters & Modules**: Đạt 100% (cấp phát, lọc, reset trọng số về 0).
* **NLMS Pipeline**: ERLE > 15 dB (đạt chuẩn ITU-T).
* **PBFDAF Pipeline**: ERLE > 11 dB, thời gian xử lý chỉ ~19 ms.
* **Giao diện PyQt5**: Khởi tạo không lỗi, chuyển đổi engine mượt mà.

---

## 📱 4. Áp dụng cho Nền tảng Mobile (Android & iOS)

* **Android**: Có thể tích hợp qua Android NDK (C++) hoặc dùng file mô hình AI `.tflite` từ kiến trúc DTLN. Ngoài ra Android hỗ trợ sẵn API `AcousticEchoCanceler` trên phần cứng.
* **iOS**: Hỗ trợ sẵn chế độ lọc âm viễn thông thông qua `AVAudioEngine` (`setVoiceProcessingEnabled(true)`).

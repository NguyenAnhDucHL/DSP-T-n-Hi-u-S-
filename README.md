# Kho Dữ Liệu & Đồ Án Môn Học Xử Lý Tín Hiệu Số (DSP - DGT501)

Repository tổng hợp toàn bộ bài tập, báo cáo nghiên cứu chuyên đề và đồ án lập trình ứng dụng thực tế cho môn học **Xử Lý Tín Hiệu Số (Digital Signal Processing - DGT501)**.

---

## 📂 Cấu Trúc Repository

```text
DSP-T-n-Hi-u-S-/
├── aec_desktop_app/                          # Ứng dụng Desktop App Python khử tiếng vang (Kiến trúc 4 tầng)
│   ├── app.py                                # Điểm khởi chạy ứng dụng (Entry Point)
│   ├── views/                                # [Tầng 1: View] Giao diện PyQt5 & 4 đồ thị Matplotlib Spectrogram
│   ├── controllers/                          # [Tầng 2: Controller] Kết nối sự kiện View <-> Service <-> Model
│   ├── services/                             # [Tầng 3: Service] NLMS, PBFDAF, Wiener, Audio I/O, Demo Generator
│   ├── models/                               # [Tầng 4: Model] AECConfig, AECResult, AudioSessionState
│   ├── tests/                                # Bộ kiểm thử tự động theo từng tầng (pytest)
│   └── README.md                             # Hướng dẫn chi tiết chạy app và kiến trúc 4 tầng
├── sourcecodeMobileApp/                      # Ứng dụng Mobile Flutter (Android & iOS — chuẩn Clean Feature-First)
│   ├── lib/app/                              # App, AppShell (2 tab), Bootstrap, Router & Design Tokens Theme
│   ├── lib/core/                             # AppConfig, AppFailure/AppResult & Lõi DSP thuần Dart (FFT, NLMS, PBFDAF, Wiener)
│   ├── lib/data/                             # Data Services (DSP, Demo, MethodChannel) & Repository Pattern
│   ├── lib/features/                         # Feature-First: aec_studio/ & live_hardware/ (domain/application/presentation)
│   ├── lib/shared/                           # ScreenStatus & Shared Widgets (MetricCard, StatusBadge, AppErrorBanner)
│   ├── android/ & ios/                       # Native Hardware AEC: Android AcousticEchoCanceler & iOS VoiceProcessingIO
│   └── test/aec_mobile_test.dart             # Unit Test DSP & Widget Test Flutter (100% pass)
├── DGT501/                                   # Bài giảng, slide gốc và tài liệu học tập DGT501
├── Ho_So_Thuyet_Trinh_Nguoi_1_STFT_Spectrogram/  # Kịch bản thuyết trình chi tiết bài toán UAV (STFT/Spectrogram)
├── Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx # Slide thuyết trình bài 27 (15 slides hoàn thiện)
├── AEC_DSP_Zalo_Infographic.png              # Infographic tóm tắt kiến trúc DSP cho AEC
├── Thuat_Toan_DSP_Cho_Acoustic_Echo_Cancellation.md # Tài liệu phân tích toán học & luồng DSP của AEC
├── Tai_Lieu_Doi_Chieu_Cong_Thuc_Va_Cau_Hoi_Phan_Bien_Bai_27_DGT501.md # Phản biện & công thức UAV
├── Huong_Dan_Hoc_DGT501_DSP.md               # Cẩm nang tổng quan kiến thức môn DSP
├── tailieu/                                  # Tài liệu tham khảo, bài báo khoa học liên quan
├── thư viện/                                 # Các tài nguyên mã nguồn mở bổ trợ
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
* File slide thuyết trình chính: `Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx`.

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

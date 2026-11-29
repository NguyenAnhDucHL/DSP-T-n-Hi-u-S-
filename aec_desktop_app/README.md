# Acoustic Echo Cancellation (AEC) — Desktop App (Python · DGT501)

Ứng dụng Desktop viết bằng **Python (`PyQt5 + NumPy + SciPy + Matplotlib + sounddevice`)** triển khai trọn bộ thuật toán khử tiếng vang dựa trên kiến thức môn **DGT501 — Xử lý tín hiệu số**.

---

## 1. Cấu trúc thư mục

- `dsp_aec.py`: Lõi xử lý DSP tự cài đặt gồm:
  1. Tiền lọc thông cao `Butterworth` (`< 85 Hz`, *Bài 9*)
  2. Tự động căn trễ Loa–Micro bằng `Cross-Correlation + FFT` (*Bài 2 & Bài 7*)
  3. Hai bộ lọc thích nghi chọn trực tiếp trên giao diện:
     - **`NLMS + DTD`** (*Normalized LMS* kèm *Geigel Double-Talk Detector*)
     - **`PBFDAF`** (*Partitioned Block Frequency-Domain Adaptive Filter* dùng `FFT + Overlap-Save`, *Bài 6 & Bài 7*)
  4. Hậu xử lý triệt vang dư bằng **`STFT + Bộ lọc Wiener`** (*STFT & Bài 5*)
  5. Bộ tạo tín hiệu vang phòng giả lập kèm nói đè (`generate_demo_signals`) và đo chỉ số **`ERLE (dB)`**
- `app.py`: Giao diện Desktop App (`PyQt5`) hỗ trợ 3 chế độ: Demo giả lập, Nạp 2 file `.wav`, Thu–phát Live qua loa/micro (`sounddevice`), nghe kiểm chứng Trước/Sau AEC, vẽ Waveform + Spectrogram so sánh và xuất file `.wav`.
- `test_dsp_aec.py`: Bộ kiểm thử tự động cho cả `NLMS`, `PBFDAF`, `DTD` và giao diện `PyQt5`.

---

## 2. Cách chạy Desktop App

Chạy trực tiếp trong terminal (tại thư mục `montoan2026`):

```bash
python3 aec_desktop_app/app.py
```

Chạy bộ kiểm thử tự động:

```bash
python3 aec_desktop_app/test_dsp_aec.py
```

---

## 3. Lưu ý với phần Mobile (Android & iOS)

Ứng dụng Python trên đây dùng cho **Desktop (Windows / macOS)**. Khi triển khai sang **Mobile (Android / iOS)**:

- **Android:** Dùng `AcousticEchoCanceler` / `Oboe` (`VoiceCommunication`) hoặc biên dịch lõi C++ **WebRTC AEC3** qua Android NDK.
- **iOS:** Dùng `AVAudioEngine` (bật `setVoiceProcessingEnabled`) hoặc nhúng lõi C++ **WebRTC AEC3** qua Swift / Objective-C++ bridge.
- Về bản chất thuật toán, lõi **WebRTC AEC3** trên Mobile cũng chạy chính cơ chế **`PBFDAF` (`FFT + Overlap-Save`) + `DTD` + `STFT/Wiener`** đã cài đặt minh họa trong `dsp_aec.py`.

# HƯỚNG DẪN & KẾ HOẠCH THỰC HIỆN ĐỒ ÁN
## ĐỀ TÀI: ACOUSTIC ECHO CANCELLATION (AEC) TRÊN DESKTOP (PYTHON) & MOBILE (ANDROID, IOS)

---

### THÔNG TIN ĐỀ TÀI
* **Tên tiếng Việt:** Thực hiện Acoustic Echo Cancellation trên Desktop App (Python) & Mobile (Android, iOS)
* **Tên tiếng Anh chuẩn học thuật:** Implementation of Acoustic Echo Cancellation on Desktop (Python) and Mobile (Android, iOS) Applications
* **Môn học:** Xử lý tín hiệu số (DGT501 — Cao học)

---

### I. BẢN CHẤT ĐỀ BÀI LÀ GÌ? (GIẢI THÍCH DỄ HIỂU NHẤT)

* **Hiện tượng thực tế:** 
  Khi bạn đàm thoại trực tuyến (qua Zoom, Zalo, Google Meet) hoặc gọi điện thoại mà **bật loa ngoài**:
  1. Giọng người bên kia phát ra loa máy bạn.
  2. Âm thanh đó dội vào tường, bàn ghế rồi lọt ngược vào micro của bạn.
  3. Micro gửi tín hiệu này về lại cho người bên kia, khiến **họ nghe thấy tiếng của chính mình bị lặp lại sau 0.2 – 0.5 giây** (rất khó chịu).

* **Nhiệm vụ của bạn:**
  Lập trình phần mềm tự động lấy âm thanh phát ra loa, ước tính tiếng vọng dội vào mic và **lấy tín hiệu mic trừ đi tiếng vọng đó**, chỉ giữ lại giọng nói của bạn để truyền đi.

---

### II. CÁC SẢN PHẨM CỤ THỂ BẮT BUỘC PHẢI BÀN GIAO

1. **Sản phẩm 1 — Desktop App (Python):**
   * Ứng dụng chạy trên máy tính thu âm mic và phát loa thời gian thực.
   * Cài đặt thuật toán thích nghi NLMS để triệt tiêu tiếng vọng.
   * Giao diện GUI có nút Bật/Tắt AEC và hiển thị đồ thị sóng âm trước/sau khi khử vọng.

2. **Sản phẩm 2 — Mobile App (Android & iOS):**
   * Ứng dụng trên điện thoại đàm thoại bật loa ngoài không bị vọng tiếng.
   * Có thể làm theo 2 hướng: Tận dụng bộ khử vọng phần cứng (Hardware AEC) có sẵn của hệ điều hành Android/iOS, hoặc nhúng mã nguồn C++ tự viết.

3. **Sản phẩm 3 — Báo cáo môn học & Slide thuyết trình:**
   * Quyển báo cáo Word/PDF giải thích cơ sở toán học (Bài 1, 2, 7, 8 môn DGT501), kiến trúc ứng dụng và kết quả đo độ suy giảm tiếng vọng (chỉ số ERLE đạt từ 15 dB đến 25 dB).

---

### III. LỘ TRÌNH 4 BƯỚC THỰC HIỆN CHI TIẾT

```
[BƯỚC 1]                       [BƯỚC 2]                       [BƯỚC 3]                       [BƯỚC 4]
Thuật toán lõi NLMS         Làm Desktop App (Python)       Làm Mobile App (Android/iOS)   Đo đạc chỉ số ERLE
(Chạy trên file .wav)  ──>  (sounddevice + PyQt/Tkinter)──> (Hardware AEC / C++ NDK) ──>  & Viết báo cáo hoàn thiện
```

---

#### BƯỚC 1: XÂY DỰNG THUẬT TOÁN LÕI AEC BẰNG PYTHON (OFFLINE)
*Thời gian dự kiến: 1 – 2 ngày*

Trước khi làm app, cần kiểm chứng thuật toán chạy đúng trên file âm thanh ghi sẵn.

1. **Chuẩn bị dữ liệu mẫu:**
   * File âm thanh loa phát: `far_end.wav`.
   * File âm thanh mic thu: `mic_in.wav` (chứa tiếng nói gần + tiếng vọng từ loa dội lại).

2. **Công thức thuật toán NLMS (Normalized Least Mean Squares):**
```
d_hat(n) = Σ [wₖ(n) · x(n − k)]                         (Ước tính tiếng vọng từ loa)
e(n) = m(n) − d_hat(n)                                  (Tín hiệu sạch sau khi trừ vọng)
w(n + 1) = w(n) + [μ / (||x(n)||² + c)] · e(n) · x(n)   (Cập nhật trọng số bộ lọc)
```
* **Giải thích ký hiệu:**
  * `x(n)`: Tín hiệu phát ra loa tại thời điểm n.
  * `m(n)`: Tín hiệu micro thu được.
  * `w(n)`: Các hệ số của bộ lọc thích nghi tại thời điểm n (chiều dài bộ lọc L = 512 hoặc 1024 điểm).
  * `d_hat(n)`: Tiếng vọng do thuật toán dự đoán.
  * `e(n)`: Tín hiệu sai số — âm thanh đã sạch tiếng vọng.
  * `μ`: Tốc độ học (Step size, chọn từ 0.1 đến 0.4).
  * `||x(n)||²`: Năng lượng của tín hiệu loa trong bộ đệm.
  * `c`: Hằng số rất nhỏ (ví dụ 10 mũ −6) để tránh lỗi chia cho 0.

3. **Mã nguồn Python mẫu minh họa thuật toán NLMS:**
```python
import numpy as np
import soundfile as sf

def aec_nlms(x, m, filter_length=512, mu=0.2, c=1e-6):
    """
    x: mảng tín hiệu loa phát (far-end)
    m: mảng tín hiệu mic thu (near-end + echo)
    filter_length: số bậc bộ lọc (L)
    mu: tốc độ học (step size)
    """
    n_samples = min(len(x), len(m))
    w = np.zeros(filter_length)         # Khởi tạo trọng số ban đầu bằng 0
    x_buf = np.zeros(filter_length)     # Bộ đệm tín hiệu loa
    e = np.zeros(n_samples)             # Mảng chứa tín hiệu sạch sau lọc
    d_hat = np.zeros(n_samples)         # Mảng ước tính tiếng vọng

    for n in range(n_samples):
        # Đẩy mẫu x[n] mới vào đầu bộ đệm (dịch hàng đợi)
        x_buf[1:] = x_buf[:-1]
        x_buf[0] = x[n]

        # 1. Dự đoán tiếng vọng
        d_hat[n] = np.dot(w, x_buf)

        # 2. Trừ tiếng vọng để lấy tín hiệu sạch
        e[n] = m[n] - d_hat[n]

        # 3. Cập nhật trọng số thích nghi
        norm_x = np.dot(x_buf, x_buf) + c
        w += (mu / norm_x) * e[n] * x_buf

    return e, d_hat

# Cách dùng:
# x, fs = sf.read("far_end.wav")
# m, fs = sf.read("mic_in.wav")
# clean_speech, echo_est = aec_nlms(x, m)
# sf.write("clean_output.wav", clean_speech, fs)
```

---

#### BƯỚC 2: XÂY DỰNG DESKTOP APP (PYTHON REAL-TIME)
*Thời gian dự kiến: 2 – 3 ngày*

1. **Thu viện sử dụng:**
   * Âm thanh thời gian thực: `sounddevice` hoặc `pyaudio`.
   * Giao diện: `PyQt6` hoặc `Tkinter`.
   * Xử lý tín hiệu: `numpy`, `scipy`.

2. **Cách tổ chức luồng âm thanh:**
   * Mở đồng thời luồng thu (Microphone) và phát (Speaker) với tần số lấy mẫu `Fs = 16.000 Hz`.
   * Chia thành từng khối nhỏ (Block size = 256 hoặc 512 mẫu âm thanh, tương đương trễ 16 – 32 mili-giây).
   * Trong hàm callback âm thanh, đưa dữ liệu vào hàm `aec_nlms` để lọc trực tiếp trước khi gửi tín hiệu đi.

3. **Giao diện Desktop (GUI) cần có:**
   * Nút **Start / Stop** phiên đàm thoại.
   * Nút bật/tắt chế độ AEC để so sánh trực tiếp âm thanh khi có lọc và không lọc.
   * Thanh trượt điều chỉnh tốc độ học `μ` và chiều dài bộ lọc `L`.
   * Hai khung đồ thị sóng âm thời gian thực: Khung trên hiển thị tín hiệu mic thu, khung dưới hiển thị tín hiệu đã khử vọng.

---

#### BƯỚC 3: XÂY DỰNG MOBILE APP (ANDROID VÀ IOS)
*Thời gian dự kiến: 3 – 5 ngày*

Tùy theo yêu cầu của giảng viên, bạn có 2 con đường lựa chọn:

##### CON ĐƯỜNG A: Chuẩn công nghiệp (Tận dụng Hardware AEC có sẵn — Khuyên dùng)
Hệ điều hành Android và iOS đều đã tích hợp sẵn module AEC phần cứng trên chip DSP, chạy cực kỳ mượt mà, không tốn pin:
* **Trên Android (Kotlin):**
  Kích hoạt lớp `AcousticEchoCanceler` trên `AudioRecord`:
  ```kotlin
  if (AcousticEchoCanceler.isAvailable()) {
      val aec = AcousticEchoCanceler.create(audioRecord.audioSessionId)
      aec.enabled = true
  }
  ```
* **Trên iOS (Swift):**
  Cấu hình `AVAudioSession` ở chế độ thoại `voiceChat`:
  ```swift
  let session = AVAudioSession.sharedInstance()
  try session.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker])
  try session.setActive(true)
  ```
  *(Chế độ voiceChat tự động kích hoạt bộ khử tiếng vọng của chip Apple).*

##### CON ĐƯỜNG B: Thuần giải thuật DSP (Nếu bắt buộc nộp mã nguồn C++ tự viết)
* Viết thuật toán NLMS bằng mã C/C++ trong file `aec_core.c`.
* **Android:** Dùng Android NDK, gọi hàm C++ qua giao diện JNI, thu phát âm thanh bằng thư viện Oboe.
* **iOS:** Dùng Objective-C++ (`.mm`) bọc file C++ và gọi từ Swift qua Audio Unit `RemoteIO`.

---

#### BƯỚC 4: ĐO ĐẠC CHỈ SỐ KỸ THUẬT & VIẾT BÁO CÁO
*Thời gian dự kiến: 1 – 2 ngày*

1. **Chỉ số đo lường hiệu quả — ERLE (Echo Return Loss Enhancement):**
```
ERLE = 10 · log₁₀ ( Năng lượng tín hiệu mic / Năng lượng tín hiệu sau lọc )   [đơn vị: dB]
```
* Khi chỉ có người bên xa nói (không có giọng người gần), nếu ERLE đạt từ **15 dB đến 25 dB** là hệ thống đạt chuẩn xuất sắc.

2. **Hồ sơ nộp đồ án:**
   * Thư mục mã nguồn Desktop (Python) kèm file `requirements.txt`.
   * Thư mục mã nguồn Mobile (Android Studio / Xcode).
   * Quyển báo cáo Word/PDF: Đặt vấn đề, mô hình toán học (NLMS, tích chập, biến đổi Z), kiến trúc ứng dụng và kết quả đo đạc bằng đồ thị.
   * File Slide PowerPoint thuyết trình tóm tắt từ 15 – 20 trang.

---

### TỔNG KẾT: VIỆC CẦN LÀM NGAY HÔM NAY
1. Tạo một thư mục code `aec_project/`.
2. Chạy thử file Python mô phỏng thuật toán NLMS với 2 file âm thanh mẫu `.wav` để nghe rõ tiếng vọng bị triệt tiêu.
3. Sau khi thuật toán chạy tốt, lắp ghép vào giao diện Desktop Python và tiến hành làm Mobile App.

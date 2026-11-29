# Thuật Toán DSP Cho Acoustic Echo Cancellation (AEC) Trên Desktop (Python) & Mobile (Android / iOS)

**Môn học liên hệ:** DGT501 — Xử lý tín hiệu số (Digital Signal Processing)  
**Tài liệu đối chiếu:** Bộ slide & giáo trình trong thư mục `DGT501/`

---

## 1. Bản Chất Bài Toán Acoustic Echo Cancellation (AEC)

Trong một cuộc gọi thoại hoặc gọi video, tiếng nói từ đầu dây bên kia `x(n)` phát ra từ **loa** của bạn, phản xạ qua tường/bàn ghế trong phòng (qua đáp ứng xung phòng `h(n)`), rồi lọt ngược vào **micro** của bạn trộn lẫn với giọng bạn đang nói `s(n)`:

```text
d(n) = s(n) + v(n) + (x * h)(n)
```

Giải thích ký hiệu:
- `x(n)`: tín hiệu tham chiếu đầu xa phát ra ở loa (*far-end reference*) tại mẫu thời gian `n`.
- `h(n)`: đáp ứng xung của đường truyền âm học từ loa tới micro trong phòng.
- `(x * h)(n)`: tích chập tạo ra **tiếng vang** lọt vào micro.
- `s(n)`: giọng nói thật của người dùng tại chỗ (*near-end speech*).
- `v(n)`: tiếng ồn nền xung quanh (quạt gió, xe cộ...).
- `d(n)`: tín hiệu tổng hợp mà micro thu được.

**Mục tiêu của AEC:** Dùng đúng tín hiệu loa `x(n)` làm đầu vào để ước lượng ra bản sao tiếng vang `ŷ(n)`, rồi trừ đi khỏi tín hiệu micro:

```text
e(n) = d(n) − ŷ(n)
```

Trong đó `e(n)` là tín hiệu sai số sau khi khử vang — nếu ước lượng `ŷ(n)` khớp với tiếng vang thật, `e(n)` sẽ chỉ còn sạch giọng nói `s(n)` gửi đi.

---

## 2. Dây Chuyền 5 Thuật Toán DSP Dùng Để Code AEC

Để một ứng dụng AEC chạy ổn định theo thời gian thực trên cả Desktop và Mobile, hệ thống cần phối hợp 5 khối thuật toán dựa trên nền tảng môn DSP (`DGT501`):

### Bước 1: Tiền lọc cắt nhiễu tần số thấp (Lọc số FIR / IIR)
- **Mục đích:** Loại bỏ tiếng ù điện (50/60 Hz), tiếng rung bàn, tiếng gió ù ù trước khi đưa vào bộ lọc thích nghi.
- **Thuật toán:** Bộ lọc thông cao (**High-pass FIR** hoặc **IIR** bậc thấp, tần số cắt khoảng 80–100 Hz).
- **Đối chiếu bài học DGT501:**
  - Bài 8: `8_Design of Digital Filters FIR.pdf`
  - Bài 9: `9_Design of Digital Filters IIR.pdf`

### Bước 2: Căn chỉnh độ trễ giữa Loa và Micro (Tương quan chéo + FFT)
- **Vì sao cần:** Trên Python, Android hoặc iOS, âm thanh đi qua bộ đệm phần mềm/driver ra loa rồi mới bay qua không khí vào micro nên luôn có **độ trễ `D` mẫu**. Nếu `x(n)` và `d(n)` lệch nhau quá xa, bộ lọc thích nghi sẽ không hội tụ hoặc phải kéo dài quá mức cần thiết.
- **Thuật toán:** Tính **Tương quan chéo (*Cross-Correlation*)** giữa `x(n)` và `d(n)` (hoặc tính nhanh trong miền tần số bằng **FFT**) để tìm đỉnh tương quan tại độ trễ `D`, sau đó dịch tín hiệu tham chiếu cho khớp trước khi khử vang:

```text
r_xd(l) = Σ x(n − l) · d(n)
```

- **Đối chiếu bài học DGT501:**
  - Bài 2: `2_Discrete-Time Signals and Systems.pdf` (mục Tương quan, trang 29)
  - Bài 7: `7_Efficient Computation of DFT_Fast Fourier Transform.pdf` (tính nhanh bằng FFT, trang 15)

### Bước 3: Lọc thích nghi tuyến tính — "Trái tim" của AEC (`NLMS` và `PBFDAF`)
Vì mỗi căn phòng rộng/hẹp khác nhau và người dùng có thể di chuyển làm `h(n)` thay đổi liên tục, ta không thể dùng bộ lọc FIR có hệ số cố định mà phải dùng **bộ lọc FIR thích nghi (*Adaptive FIR Filter*)** có bộ trọng số `w(n) = [w₀(n), w₁(n), ..., wₖ₋₁(n)]` dài `L` mẫu:

1. **Ước lượng tiếng vang bằng tích chập FIR:**

```text
ŷ(n) = Σ wₖ(n) · x(n − k)     (k chạy từ 0 đến L − 1)
```

2. **Cách 1 — Thuật toán `NLMS` (*Normalized Least Mean Squares*) trong miền thời gian (phù hợp tự code học trên Python):**  
   Mỗi mẫu thời gian `n`, sau khi tính sai số `e(n) = d(n) − ŷ(n)`, ta cập nhật trọng số bộ lọc:

```text
w(n + 1) = w(n) + [ μ / (||x_vec(n)||² + ε) ] · e(n) · x_vec(n)
```

   Giải thích ký hiệu:
   - `x_vec(n)`: vector `L` mẫu gần nhất của tín hiệu loa `[x(n), x(n−1), ..., x(n−L+1)]`.
   - `||x_vec(n)||²`: tổng bình phương năng lượng của `x_vec(n)` (giúp chuẩn hóa bước học để bộ lọc không bị nổ số khi đầu kia đột ngột nói to).
   - `μ` (mu): tốc độ học (*step size*, thường chọn `0 < μ < 1`).
   - `ε` (epsilon): hằng số rất nhỏ (ví dụ `1e-8`) tránh chia cho `0` khi loa im lặng.

3. **Cách 2 — Thuật toán `FDAF / PBFDAF` (*Partitioned Block Frequency-Domain Adaptive Filter*) trong miền tần số (bắt buộc cho Mobile & Real-time hiệu năng cao):**  
   - Đuôi vang phòng thật kéo dài ~100–300 ms (tức ở tần số lấy mẫu 16 kHz, bộ lọc dài `L = 1600` đến `4800` hệ số). Chạy vòng lặp `NLMS` thuần từng mẫu sẽ quá nặng CPU cho điện thoại.
   - Giải pháp là chia bộ lọc dài `L` thành nhiều khối nhỏ rồi thực hiện **tích chập nhanh bằng FFT + Overlap-Save** ngay trong miền tần số, giúp giảm khối lượng tính toán đi nhiều lần mà vẫn giữ độ trễ thấp.
   - **Đối chiếu bài học DGT501:**
     - Bài 6: `6_Discrete Fourier Transform.pdf` (mục Overlap-Save / Overlap-Add, trang 11–12)
     - Bài 7: `7_Efficient Computation of DFT_Fast Fourier Transform.pdf`
     - Giáo trình: `Digital Signal Processing International Edition_Textbook.pdf` (Adaptive filtering)

### Bước 4: Phát hiện nói đè (`DTD` — *Double-Talk Detector*)
- **Vấn đề:** Khi cả hai đầu cùng nói một lúc (*double-talk*), thành phần `s(n)` (giọng bạn) có năng lượng rất lớn khiến `e(n)` tăng vọt. Nếu bộ lọc `NLMS / PBFDAF` vẫn tiếp tục cập nhật `w(n)`, nó sẽ tưởng nhầm giọng bạn là lỗi vang và phá hỏng bộ trọng số vừa học.
- **Thuật toán:** Dùng **Tương quan chéo chuẩn hóa (*Normalized Cross-Correlation* — Geigel / Benesty)** giữa tín hiệu loa `x(n)`, micro `d(n)` và sai số `e(n)` để nhận biết lúc hai người nói đè lên nhau, từ đó **tạm đóng băng việc cập nhật `w(n)`** (hoặc giảm mạnh `μ`) khi đang *double-talk*.

### Bước 5: Hậu xử lý triệt vang dư (`STFT` + Bộ lọc `Wiener`)
- **Mục đích:** Loa điện thoại nhỏ thường gây méo phi tuyến (sóng hài, rè nhẹ) mà bộ lọc tuyến tính `NLMS / PBFDAF` không khử hết được 100%.
- **Thuật toán:** Đưa tín hiệu `e(n)` qua **STFT** sang miền thời gian–tần số, sau đó áp dụng **Bộ lọc Wiener (*Wiener Filter*)** hoặc **Trừ phổ (*Spectral Subtraction*)** để tính hệ số khuếch đại `G(m, k)` giữa `0` và `1`, ép triệt nốt các thành phần vang dư còn sót.
- **Đối chiếu bài học DGT501:**
  - `ShortTimeFourierTransform.pdf` (STFT & phân tích thời gian–tần số)
  - Bài 5: `5_Frequency Analysis of Signals.pdf` (nhắc tới bộ lọc Wiener ở trang 28)

---

## 3. Triển Khai Khác Nhau Giữa Desktop (Python) Và Mobile (Android / iOS)

| Tiêu chí | Desktop App (Python) | Mobile App (Android & iOS) |
|---|---|---|
| **Mục tiêu phù hợp** | Học tập, thử nghiệm thuật toán trên file WAV hoặc app desktop gọn nhẹ | Gọi thoại/video thời gian thực, yêu cầu độ trễ cực thấp và tiết kiệm pin |
| **Cách code thuật toán** | • **Học tập/Demo:** Code trực tiếp bằng `NumPy` (`NLMS` hoặc `PBFDAF` dùng `np.fft.rfft`) kết hợp `sounddevice` / `PyAudio`.<br>• **Chạy thực tế:** Gọi thư viện C/C++ bọc qua Python (như binding của WebRTC AudioProcessing hoặc SpeexDSP). | • **Không chạy Python thuần** trên audio callback.<br>• **Cách 1 (Khuyên dùng):** Dùng AEC phần cứng/hệ điều hành có sẵn (Android: `AcousticEchoCanceler` hoặc `Oboe` chế độ thoại; iOS: `AVAudioEngine` bật `setVoiceProcessingEnabled`).<br>• **Cách 2 (Đa nền tảng chuẩn công nghiệp):** Viết/nhúng lõi **C++ WebRTC AEC3** (`PBFDAF + Shadow Filter + STFT + Wiener`) qua NDK (Android) và Objective-C++/Swift bridge (iOS). |
| **Thách thức kỹ thuật chính** | Độ trễ buffer của driver âm thanh Windows/macOS thay đổi; cần bước căn chỉnh trễ (Bước 2). | Loa và micro nằm cách nhau chỉ vài cm nên vang rất to và dễ méo phi tuyến → cần bước hậu xử lý Wiener/STFT tốt và chống nói đè (`DTD`) nhạy. |

---

## 4. Code Mẫu Minh Họa Thuật Toán `NLMS` Bằng Python (`NumPy`)

Đoạn code ngắn dưới đây minh họa lõi thuật toán `NLMS` (Bước 3) chạy trên mảng `NumPy` để kiểm chứng trực tiếp bằng Python trên Desktop:

```python
import numpy as np

def aec_nlms(x_far: np.ndarray, d_mic: np.ndarray, filter_len: int = 512, mu: float = 0.2, eps: float = 1e-8):
    """
    Khử tiếng vang cơ bản bằng thuật toán NLMS (Normalized Least Mean Squares).
    - x_far: Tín hiệu tham chiếu phát ra loa (1D array)
    - d_mic: Tín hiệu thu vào micro (1D array, cùng độ dài với x_far)
    - filter_len: Độ dài bộ lọc FIR ước lượng đáp ứng phòng (L mẫu)
    - mu: Bước học (0 < mu < 1)
    Trả về:
    - e_out: Tín hiệu sau khi khử vang
    - w: Trọng số bộ lọc đã học
    """
    n_samples = len(d_mic)
    w = np.zeros(filter_len, dtype=np.float64)
    e_out = np.zeros(n_samples, dtype=np.float64)
    x_buf = np.zeros(filter_len, dtype=np.float64)

    for n in range(n_samples):
        # Dịch cửa sổ mẫu x(n) vào đầu buffer
        x_buf[1:] = x_buf[:-1]
        x_buf[0] = x_far[n]

        # Ước lượng tiếng vang bằng tích chập FIR: y_hat(n) = w · x_buf
        y_hat = np.dot(w, x_buf)

        # Lấy tín hiệu micro trừ đi tiếng vang ước lượng
        e = d_mic[n] - y_hat
        e_out[n] = e

        # Cập nhật trọng số theo công thức NLMS (chuẩn hóa theo năng lượng)
        norm = np.dot(x_buf, x_buf) + eps
        w += (mu / norm) * e * x_buf

    return e_out, w
```

> **Ghi chú mở rộng từ bản demo trên lên app thực tế:**  
> Bản `NLMS` mẫu ở trên xử lý tốt phần lõi tuyến tính khi chỉ có đầu kia nói. Để đưa vào app gọi thoại hoàn chỉnh, bạn bổ sung thêm: **(1)** căn trễ trước bằng `Cross-Correlation`, **(2)** khóa cập nhật `w` bằng `DTD` khi hai người nói đè, và **(3)** dùng `PBFDAF` (FFT + Overlap-Save) thay cho `np.dot` dài nếu phòng vang nhiều.

---

## 5. Những Tính Năng Cần Thiết Kế Cho Ứng Dụng AEC (Desktop & Mobile)

Để biến các thuật toán DSP ở trên thành một sản phẩm hoàn chỉnh chạy trên **Desktop (Python)** và **Mobile (Android / iOS)**, cần thiết kế đủ **4 nhóm tính năng**:

### 5.1. Nhóm tính năng Lõi xử lý âm thanh (Audio DSP Core)
- **Thu–phát song công đồng bộ (*Full-Duplex Audio Stream*):** Vừa phát tín hiệu đầu xa `x(n)` ra loa vừa thu tín hiệu micro `d(n)` liên tục theo từng khung nhỏ (`10–20 ms`, tần số lấy mẫu chuẩn `16 kHz` hoặc `48 kHz`).
- **Tự động đo & bù độ trễ (*Delay Estimator*):** Dùng *Cross-Correlation / FFT* tự căn chỉnh độ lệch thời gian giữa luồng loa và luồng micro khi người dùng cắm/rút tai nghe hoặc đổi thiết bị.
- **Lọc khử vang thích nghi (`NLMS` / `PBFDAF`):** Học đáp ứng âm học của căn phòng theo thời gian thực để trừ tiếng vang.
- **Phát hiện nói đè (`DTD` — *Double-Talk Detector*):** Khóa tạm thời việc cập nhật trọng số lọc khi hai đầu cùng nói, giúp giọng nói không bị méo hoặc mất tiếng.
- **Khử vang dư & lọc ồn nền (*Residual Echo & Noise Suppression*):** Áp dụng `STFT + Bộ lọc Wiener` để xóa phần vang phi tuyến còn sót và tạp âm phòng.
- **Tự động cân bằng âm lượng (`AGC`):** Giữ mức âm lượng giọng nói ổn định khi người dùng ngồi gần hay xa micro.

### 5.2. Nhóm tính năng Điều khiển cho Người dùng (UI / UX Controls)
- **Nút Bật / Tắt AEC trực tiếp (*Real-time Toggle On/Off*):** Bật hoặc tắt nhanh bộ khử vang ngay trong lúc nói/chạy thử để nghe sự khác biệt tức thì (*Trước AEC* vs *Sau AEC*).
- **Hai chế độ chạy thử:**
  - *Chế độ Live (Microphone + Loa thật):* Dùng trực tiếp khi gọi thoại hoặc test âm thanh trong phòng.
  - *Chế độ Offline Test (Nạp cặp file `.wav` mẫu):* Nạp sẵn file đầu xa `x(n)` và file micro bị vang `d(n)` để kiểm thử và đánh giá định lượng cho đồ án DSP.
- **Tùy chỉnh mức độ khử vang (*Suppression Level*):** Chọn nhanh `Nhẹ / Chuẩn / Mạnh` (trên bản thử nghiệm Python có thể cho chuyển đổi trực tiếp giữa thuật toán `NLMS` và `PBFDAF`).
- **Chọn thiết bị âm thanh Vào / Ra (Desktop):** Cho phép chọn đúng micro và loa đang kết nối.

### 5.3. Nhóm tính năng Trực quan hóa & Đánh giá Chất lượng *(quan trọng khi báo cáo DSP)*
- **Đồ thị dạng sóng theo thời gian thực (*Live Waveform*):** Vẽ song song 3 tín hiệu: loa `x(n)`, micro bị vang `d(n)` và ngõ ra sạch `e(n)`.
- **Biểu đồ phổ `Spectrogram` (Trước vs Sau AEC):** Hiển thị trực quan bằng màu sắc để thấy các vệt năng lượng tiếng vang bị xóa sạch sau khi qua bộ lọc.
- **Chỉ số đo hiệu năng khử vang (`ERLE` và `Latency`):**
  - **Độ suy giảm vang (`ERLE` — *Echo Return Loss Enhancement*, đơn vị `dB`):** đo xem khi chỉ có đầu xa phát tiếng, bộ AEC đã triệt được bao nhiêu decibel tiếng vang:

```text
ERLE (dB) = 10 · log10( E[d²(n)] / E[e²(n)] )
```

    Trong đó `d²(n)` là công suất tín hiệu micro trước khi khử vang, `e²(n)` là công suất tín hiệu còn lại sau khi khử vang (`E[...]` là giá trị trung bình theo khung thời gian). Chỉ số `ERLE` càng cao thì bộ khử vang lọc càng sạch.
  - **Độ trễ xử lý (`Latency`, đơn vị `ms`):** theo dõi thời gian xử lý từng khung âm thanh để đảm bảo giao tiếp thoại mượt mà.
- **Ghi âm & Xuất file `.wav` đối chiếu:** Lưu đồng thời bản thu trước và sau AEC để nghe kiểm chứng.

### 5.4. Nhóm tính năng Hệ thống riêng cho từng Nền tảng
- **Trên Desktop App (Python):**
  - **Kiến trúc đa luồng + Bộ đệm vòng (*Ring Buffer*):** Tách riêng luồng callback âm thanh thời gian thực khỏi luồng vẽ đồ thị giao diện (`PyQt` / `Tkinter` / `Streamlit`) để tiếng không bị giật/rớt mẫu (*dropout*).
- **Trên Mobile App (Android / iOS):**
  - **Quản lý định tuyến thiết bị tự động (*Audio Routing*):** Nhận biết khi người dùng chuyển giữa **Loa ngoài** (tiếng vang cực lớn), **Loa trong**, **Tai nghe có dây** hoặc **Bluetooth** để tự động điều chỉnh cấu hình AEC.
  - **Quản lý quyền & Audio Session / Audio Focus:** Xin quyền micro, tự động tạm nhường luồng âm thanh khi có cuộc gọi hệ thống đến.
  - **Chạy lõi C++ thời gian thực dưới nền:** Dùng nhân **WebRTC AEC3** (hoặc hardware AEC của Android/iOS) giúp độ trễ thấp và tiết kiệm pin.

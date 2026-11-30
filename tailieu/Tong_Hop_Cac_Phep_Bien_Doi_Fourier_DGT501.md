# HỆ THỐNG TOÀN DIỆN CÁC PHÉP BIẾN ĐỔI FOURIER TRONG MÔN DGT501
**Tài liệu giáo trình căn cứ:**
- Sách giáo trình chuẩn: *Digital Signal Processing (International Edition)* – John G. Proakis & Dimitris G. Manolakis (Chương 4, 5, 7, 8).
- Slide môn học DGT501 (GV. Phan Duy Hùng):
  - Bài 5: `5_Frequency Analysis of Signals.pdf` (Phân tích tần số tín hiệu: CTFS, CTFT, DTFS, DTFT)
  - Bài 6: `6_Discrete Fourier Transform.pdf` (Biến đổi Fourier rời rạc DFT)
  - Bài 7: `7_Efficient Computation of DFT_Fast Fourier Transform.pdf` (Biến đổi Fourier nhanh FFT)
  - Chuyên đề: `ShortTimeFourierTransform.pdf` (Biến đổi Fourier thời gian ngắn STFT & Spectrogram)
  - Chuyên đề: `Wavelets.pdf` (Biến đổi Wavelet)

---

## 1. BỨC TRANH TOÀN CẢNH: CÂY PHẢ HỆ GIA ĐÌNH FOURIER

Trong môn Xử lý tín hiệu số, biến đổi Fourier **không chỉ có một công thức duy nhất**, mà là cả một **"gia đình" gồm nhiều phép biến đổi khác nhau**.

Lý do có nhiều phép biến đổi như vậy là vì tín hiệu trong tự nhiên và trong kỹ thuật được phân loại theo **2 thuộc tính cơ bản trong miền thời gian**:
1. **Trục thời gian:** Tín hiệu là **Liên tục (`Continuous-Time`)** hay **Rời rạc (`Discrete-Time`)**?
2. **Tính tuần hoàn:** Tín hiệu là **Tuần hoàn (`Periodic`)** hay **Không tuần hoàn (`Aperiodic`)**?

Tổ hợp `2 x 2` này sinh ra **Bộ tứ Fourier kinh điển (The 4 Classic Fourier Representations)**, sau đó phát triển tiếp thành các công cụ tính toán số trên máy tính (`DFT`, `FFT`) và phân tích thời gian – tần số (`STFT`, `Spectrogram`).

```text
                           HỆ THỐNG BIẾN ĐỔI FOURIER
                                       │
         ┌─────────────────────────────┴─────────────────────────────┐
         ▼                                                           ▼
TÍN HIỆU THỜI GIAN LIÊN TỤC                                 TÍN HIỆU THỜI GIAN RỜI RẠC
(Continuous-Time Signals)                                   (Discrete-Time Signals)
         │                                                           │
   ┌─────┴─────┐                                               ┌─────┴─────┐
   ▼           ▼                                               ▼           ▼
Tuần hoàn   Không tuần hoàn                             Tuần hoàn   Không tuần hoàn
 (Periodic)   (Aperiodic)                                (Periodic)   (Aperiodic)
   │           │                                               │           │
   ▼           ▼                                               ▼           ▼
 1. CTFS     2. CTFT                                         3. DTFS     4. DTFT
(Chuỗi      (Biến đổi                                       (Chuỗi      (Biến đổi
 Fourier     Fourier                                         Fourier     Fourier
 liên tục)   liên tục)                                       rời rạc)    rời rạc)
                                                                           │
                                              ┌────────────────────────────┴────────────────────────────┐
                                              ▼                                                         ▼
                                       5. DFT (Hữu hạn N mẫu)                                    7. STFT (Thời gian ngắn)
                                       Dùng trong máy tính lập trình                             Có trục thời gian + tần số
                                              │                                                         │
                                              ▼                                                         ▼
                                       6. FFT (Thuật toán nhanh)                                 SPECTROGRAM (Bản đồ nhiệt)
```

---

## 2. BỘ TỨ FOURIER KINH ĐIỂN TRONG GIÁO TRÌNH (BÀI 5)

---

### Phép biến đổi 1: CTFS — Continuous-Time Fourier Series (Chuỗi Fourier thời gian liên tục)
*(Nằm ở Slide 4 – 9 của file `5_Frequency Analysis of Signals.pdf`)*

* **Đối tượng áp dụng:** Dành cho tín hiệu **Thời gian liên tục** và **Có tính chất tuần hoàn** với chu kỳ `Tp` (ví dụ: sóng hình sin chuẩn của lưới điện 220V/50Hz).
* **Bản chất:** Nhà toán học Joseph Fourier chứng minh rằng mọi tín hiệu tuần hoàn phức tạp đều có thể biểu diễn thành tổng của các sóng hài hình sin/cosin cơ bản có tần số là bội số nguyên của `F₀ = 1 / Tp`.
* **Công thức phân tích (Tính hệ số phổ `cₖ`):**
  ```text
         1     Tp
  cₖ  =  ── ·  ∫  x(t) · e mũ (−j · 2π · k · F₀ · t) dt
         Tp    0
  ```
* **Công thức tổng hợp (Tái tạo lại tín hiệu `x(t)`):**
  ```text
          +∞
  x(t)  =  Σ  cₖ · e mũ (j · 2π · k · F₀ · t)
          k=−∞
  ```
* **Đặc tính miền tần số:** **Rời rạc (Discrete)**. Phổ tần số chỉ xuất hiện tại các vạch cô lập `k · F₀` (các sóng hài: `F₀, 2F₀, 3F₀...`).

---

### Phép biến đổi 2: CTFT — Continuous-Time Fourier Transform (Biến đổi Fourier thời gian liên tục)
*(Nằm ở Slide 10 – 13 của file `5_Frequency Analysis of Signals.pdf`)*

* **Đối tượng áp dụng:** Dành cho tín hiệu **Thời gian liên tục** nhưng **Không tuần hoàn (Aperiodic)** (ví dụ: một tiếng sấm sét nổ một lần rồi tắt, một xung tiếng nói).
* **Bản chất:** Coi tín hiệu không tuần hoàn như một tín hiệu tuần hoàn có chu kỳ `Tp` tiến ra vô cùng (`Tp ⟶ ∞`). Khi đó khoảng cách giữa các vạch sóng hài tiến về 0, biến các vạch rời rạc thành một dải phổ liên tục mượt mà.
* **Công thức phân tích (Xuôi - Forward CTFT):**
  ```text
            +∞
  X(F)  =   ∫   x(t) · e mũ (−j · 2π · F · t) dt
           −∞
  ```
  *(Nếu viết theo tần số góc `ω = 2πF`, công thức chính là: `∫ x(t) · e mũ (−j·ω·t) dt` mà ta đã thảo luận).*
* **Công thức tổng hợp (Ngược - Inverse CTFT):**
  ```text
            +∞
  x(t)  =   ∫   X(F) · e mũ (j · 2π · F · t) dF
           −∞
  ```
* **Đặc tính miền tần số:** **Liên tục (Continuous)** trải dài trên toàn bộ trục tần số từ âm vô cùng đến dương vô cùng.

---

### Phép biến đổi 3: DTFS — Discrete-Time Fourier Series (Chuỗi Fourier thời gian rời rạc)
*(Nằm ở Slide 14 – 17 của file `5_Frequency Analysis of Signals.pdf`)*

* **Đối tượng áp dụng:** Dành cho tín hiệu **Thời gian rời rạc** và **Có tính tuần hoàn** với chu kỳ đúng `N` mẫu (nghĩa là `x(n + N) = x(n)`).
* **Công thức phân tích (Tính hệ số `cₖ`):**
  ```text
         1    N−1
  cₖ  =  ─ ·   Σ   x(n) · e mũ (−j · 2π · k · n / N)
         N    n=0
  ```
* **Công thức tổng hợp:**
  ```text
        N−1
  x(n) = Σ   cₖ · e mũ (j · 2π · k · n / N)
        k=0
  ```
* **Đặc tính miền tần số:** **Rời rạc** và **Tuần hoàn với chu kỳ N**.

---

### Phép biến đổi 4: DTFT — Discrete-Time Fourier Transform (Biến đổi Fourier thời gian rời rạc)
*(Nằm ở Slide 18 – 23 của file `5_Frequency Analysis of Signals.pdf`)*

* **Đối tượng áp dụng:** Dành cho tín hiệu **Thời gian rời rạc** nhưng **Không tuần hoàn**, kéo dài vô hạn mẫu `n` từ `−∞` đến `+∞`.
* **Công thức phân tích (Xuôi - Forward DTFT):**
  ```text
            +∞
  X(ω)  =    Σ   x(n) · e mũ (−j · ω · n)
           n=−∞
  ```
* **Công thức tổng hợp (Ngược - Inverse DTFT):**
  ```text
            π
  x(n)  =  ── ·  ∫   X(ω) · e mũ (j · ω · n) dω
           2π   −π
  ```
* **Đặc tính miền tần số:** Phổ `X(ω)` là **Liên tục**, nhưng luôn luôn **Tuần hoàn với chu kỳ 2π** (chỉ cần khảo sát trong đoạn từ `−π` đến `+π` hoặc từ `0` đến `2π`).

---

## 3. CÁC BIẾN ĐỔI FOURIER THỰC CHIẾN TRÊN MÁY TÍNH (BÀI 6, BÀI 7 & STFT)

Bốn phép biến đổi ở Mục 2 rất đẹp về mặt toán học lý thuyết, nhưng **máy tính không thể lập trình chạy trực tiếp DTFT hay CTFT được** vì:
* DTFT đòi hỏi chuỗi số vô hạn từ âm đến dương vô cùng.
* DTFT cho ra phổ `X(ω)` liên tục, đòi hỏi bộ nhớ vô hạn để lưu trữ.

Do đó, các nhà khoa học máy tính đã phát triển các dạng biến đổi thực chiến:

---

### Phép biến đổi 5: DFT — Discrete Fourier Transform (Biến đổi Fourier rời rạc)
*(Nằm ở Bài 6: `6_Discrete Fourier Transform.pdf` và Slide 2 của `ShortTimeFourierTransform.pdf`)*

* **Bản chất:** Đây là **"vua của các phép biến đổi trong máy tính"**!
  * Tín hiệu thời gian được cắt thành **đúng N mẫu hữu hạn**: `x = 0, 1, ..., N−1`.
  * Miền tần số cũng được lấy mẫu thành **đúng N điểm rời rạc (bins)**: `u = 0, 1, ..., N−1`.
  * Cả hai miền đều là các con số cụ thể, lưu gọn gàng vào mảng trong bộ nhớ RAM.
* **Công thức thuận (Forward DFT):**
  ```text
           1   N−1
  F(u)  =  ── · Σ  [ f(x) · e mũ (−j · 2π · u · x / N) ]
           N   x=0
  ```
* **Công thức nghịch (Inverse DFT):**
  ```text
          N−1
  f(x)  =  Σ   [ F(u) · e mũ (j · 2π · u · x / N) ]
          u=0
  ```

---

### Phép biến đổi 6: FFT — Fast Fourier Transform (Biến đổi Fourier nhanh)
*(Nằm ở Bài 7: `7_Efficient Computation of DFT_Fast Fourier Transform.pdf`)*

* **Lưu ý cực kỳ quan trọng:** **FFT không phải là một phép biến đổi toán học mới!** Nó chính là phép biến đổi DFT ở trên, nhưng được tính bằng một **thuật toán tối ưu hóa thông minh** (do Cooley và Tukey phát minh năm 1965).
* **Tại sao FFT lại là phát minh vĩ đại của thế kỷ 20?**
  * Để tính một khối DFT gồm `N` điểm theo cách nhân chia thông thường, máy tính cần khoảng `N²` phép tính phức.
  * Thuật toán FFT tận dụng tính đối xứng và tuần hoàn của hệ số Euler để chia bài toán lớn thành các bài toán nhỏ (`Divide and Conquer`), giảm số phép tính xuống chỉ còn:
    ```text
    (N / 2) · log₂(N)
    ```
  * *Ví dụ thực tế:* Với một đoạn âm thanh `N = 1.024 mẫu`:
    * Tính DFT thông thường mất: `1.024² ≈ 1.048.576 phép tính` (hơn 1 triệu phép tính).
    * Tính bằng FFT chỉ mất: `(1.024 / 2) · 10 = 5.120 phép tính`.
    * 👉 **FFT chạy nhanh hơn gấp 200 lần!** Nhờ có FFT mà máy tính, điện thoại, máy quay có thể phân tích âm thanh trong tích tắc theo thời gian thực.

---

### Phép biến đổi 7: STFT — Short-Time Fourier Transform (Biến đổi Fourier thời gian ngắn)
*(Nằm ở tài liệu `ShortTimeFourierTransform.pdf`)*

* **Mục đích:** Cả FT, DTFT lẫn DFT đều có điểm yếu là **mất sạch thông tin thời gian** (không biết tần số xuất hiện lúc nào).
* **Giải pháp của STFT:** Lấy một chiếc cửa sổ trượt `Sliding window W(t − t')` cắt tín hiệu thành từng đoạn ngắn liên tiếp, rồi thực hiện FFT cho từng đoạn đó:
  ```text
  STFT(t', u)  =  ∫  f(t) · W(t − t') · e mũ (−j · 2π · u · t) dt
  ```
* **Sinh ra SPECTROGRAM:** Lấy bình phương độ lớn của kết quả STFT:
  ```text
  Spectrogram(t, f)  =  |STFT(t, f)|²
  ```
  Tạo nên bản đồ nhiệt 3 chiều: Trục hoành là Thời gian, Trục tung là Tần số, Độ sáng/Độ cao là Mức năng lượng.

---

## 4. BƯỚC PHÁT TRIỂN TIẾP THEO: VƯỢT QUA GIỚI HẠN CỦA FOURIER

Sau khi học xong họ các biến đổi Fourier, chương trình DGT501 mở rộng thêm 2 công cụ nâng cao:

### 1. Z-Transform (Biến đổi Z — Bài 4 `4_The Z Transform...pdf`)
* Biến đổi Z là **tổng quát hóa của DTFT**.
* Trong khi DTFT chỉ khảo sát tín hiệu trên vòng tròn đơn vị trong mặt phẳng phức (`z = e mũ (j·ω)`), thì biến đổi Z cho phép bán kính biến thiên tự do (`z = r · e mũ (j·ω)`).
* Dùng để khảo sát **Miền hội tụ (ROC)**, điểm cực (Poles), điểm không (Zeros) và đánh giá độ ổn định của các bộ lọc số FIR, IIR.

### 2. Wavelet Transform (Biến đổi Wavelet — Tài liệu `Wavelets.pdf`)
* STFT vẫn bị một giới hạn vật lý là **Nguyên lý bất định Heisenberg** (`Δt · Δf ≥ 1 / 4π`): Nếu chọn kích thước cửa sổ cố định, ta không thể vừa có độ phân giải thời gian tốt vừa có độ phân giải tần số tốt.
* **Biến đổi Wavelet giải quyết triệt để vấn đề này:** Thay vì dùng sóng sin/cosin vô tận và cửa sổ cố định, Wavelet dùng một sóng ngắn mẫu gọi là **Mother Wavelet ψ(t)**.
  * Ở dải tần số cao: Sóng tự động co hẹp lại (`Compress`) để bắt cực nhanh các biến đổi trong tích tắc.
  * Ở dải tần số thấp: Sóng tự động dãn dài ra (`Stretch`) để nhìn bao quát toàn bộ tín hiệu.

---

## 5. BẢNG SO SÁNH TỔNG HỢP "GIA ĐÌNH FOURIER"

| Tên biến đổi | Viết tắt | Miền thời gian đầu vào | Miền tần số đầu ra | Công cụ toán học | Ứng dụng thực tế tiêu biểu |
|---|---|---|---|---|---|
| **Chuỗi Fourier liên tục** | **CTFS** | Liên tục, Tuần hoàn | Rời rạc, Không tuần hoàn | Tích phân trên 1 chu kỳ `∫` | Phân tích sóng hài lưới điện, dao động cơ học điều hòa |
| **Biến đổi Fourier liên tục** | **CTFT** | Liên tục, Không tuần hoàn | Liên tục, Không tuần hoàn | Tích phân từ `−∞` đến `+∞` | Lý thuyết truyền thông analog, sóng vô tuyến AM/FM |
| **Chuỗi Fourier rời rạc** | **DTFS** | Rời rạc, Tuần hoàn | Rời rạc, Tuần hoàn | Tổng trong 1 chu kỳ `Σ` | Tín hiệu lấy mẫu có tính chu kỳ nhân tạo |
| **Biến đổi Fourier thời gian rời rạc** | **DTFT** | Rời rạc, Không tuần hoàn | Liên tục, Tuần hoàn với `2π` | Tổng vô hạn `Σ` | Thiết kế đáp ứng tần số của bộ lọc số FIR/IIR |
| **Biến đổi Fourier rời rạc** | **DFT** | Rời rạc, Hữu hạn `N` mẫu | Rời rạc, Hữu hạn `N` điểm | Tổng hữu hạn `N` điểm `Σ` | Thuật toán nền tảng chạy trong chip DSP, máy tính |
| **Biến đổi Fourier nhanh** | **FFT** | Rời rạc, Hữu hạn `N` mẫu | Rời rạc, Hữu hạn `N` điểm | Thuật toán tính nhanh DFT | Xử lý âm thanh, hình ảnh số, truyền thông 4G/5G/WiFi |
| **Biến đổi Fourier thời gian ngắn** | **STFT** | Cửa sổ trượt trên tín hiệu rời rạc | Bản đồ 2 chiều (Thời gian & Tần số) | FFT cho từng cửa sổ nhỏ | Tạo **Spectrogram**, nhận dạng tiếng nói, nhận dạng UAV |

# TÀI LIỆU TOÀN DIỆN VỀ SPECTROGRAM, STFT VÀ SỰ KHÁC NHAU GIỮA DẠNG LIÊN TỤC VÀ RỜI RẠC
**Tài liệu tham chiếu:** 
1. Bài giảng môn DGT501: `ShortTimeFourierTransform.pdf` (Giảng viên: Phan Duy Hùng)
2. Bài báo nghiên cứu: `27_UAV Thrust Model Identification Using Spectrogram Analysis.pdf` (Pizetta et al., MDPI Automation 2021)
3. Slide thuyết trình nhóm: `Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx`

---

## MỤC LỤC
1. [Bản chất của Spectrogram là gì?](#1-bản-chất-của-spectrogram-là-gì)
2. [So sánh toàn diện: Dạng lý thuyết LIÊN TỤC vs Dạng RỜI RẠC trong máy tính](#2-so-sánh-toàn-diện-dạng-lý-thuyết-liên-tục-vs-dạng-rời-rạc-trong-máy-tính)
3. [Phân tích từng Slide trong bài giảng `ShortTimeFourierTransform.pdf`](#3-phân-tích-từng-slide-trong-bài-giảng-shorttimefouriertransformpdf)
4. [Ứng dụng thực tế trong bài báo nhận dạng lực đẩy UAV](#4-ứng-dụng-thực-tế-trong-bài-báo-nhận-dạng-lực-đẩy-uav)
5. [Bảng tra cứu thuật ngữ chuyên ngành Anh – Việt](#5-bảng-tra-cứu-thuật-ngữ-chuyên-ngành-anh--việt)

---

## 1. BẢN CHẤT CỦA SPECTROGRAM LÀ GÌ?

### 1.1. Ví dụ đời thường để hình dung ngay
Bình thường khi bạn nghe tiếng máy bay cánh quạt kêu vo ve trong phòng:
* **Dạng sóng thời gian thông thường (Waveform):** Chỉ cho ta thấy một đồ thị nhấp nhô biên độ theo thời gian. Ta chỉ biết lúc nào tiếng kêu to, lúc nào tiếng kêu nhỏ, chứ hoàn toàn không biết bên trong đó có những nốt nhạc / tần số trầm bổng nào.
* **Biến đổi Fourier thông thường (Fourier Transform - FT):** Cho ta biết âm thanh gồm những tần số nào, nhưng lại gom sạch dữ liệu từ đầu đến cuối, làm mất thông tin thời gian (không biết tần số đó xuất hiện ở giây thứ mấy).
* **Spectrogram (Phổ thời gian – tần số):** Là **"bản nhạc hình ảnh"** hay **"bản đồ nhiệt (Heatmap)"** của âm thanh. Nó trả lời trọn vẹn câu hỏi:
  > **"Tần số nào (nốt nhạc nào), phát ra mạnh hay yếu (độ to), và chính xác vào giây thứ mấy (thời gian)?"**

### 1.2. Cách đọc một biểu đồ Spectrogram (3 trục thông tin)
1. **Trục ngang (Trục hoành):** `Time` *(Thời gian)* tính bằng giây, chạy từ giây thứ 0 đến hết file ghi âm.
2. **Trục đứng (Trục tung):** `Frequency` *(Tần số)* tính bằng Hertz (Hz) hoặc kiloHertz (kHz). Tần số thấp (âm trầm) nằm ở đáy; tần số cao (âm rít/bổng) nằm ở đỉnh.
3. **Màu sắc tại mỗi điểm:** `Magnitude / Power` *(Biên độ / Mức năng lượng)*:
   * **Màu sáng rực (vàng, đỏ, cam):** Âm thanh phát ra rất mạnh tại tần số đó ở thời điểm đó.
   * **Màu tối (xanh đậm, đen):** Không có âm thanh ở dải tần số đó.

---

## 2. SO SÁNH TOÀN DIỆN: DẠNG LÝ THUYẾT LIÊN TỤC VS DẠNG RỜI RẠC TRONG MÁY TÍNH

Khi đọc tài liệu xử lý tín hiệu số, người học thường rất bối rối vì thấy lúc thì viết dấu tích phân `∫`, lúc lại viết dấu tổng xích-ma `Σ`. Dưới đây là bản chất của sự khác nhau này:

### 2.1. Bản chất thế giới thực vs máy tính
* **Thế giới thực là LIÊN TỤC (Continuous-Time / Analog):** 
  * Giống như dòng nước chảy mượt mà không ngắt quãng. 
  * Giữa giây thứ 1 và giây thứ 2 có vô số thời điểm li ti (1,1; 1,15; 1,1583... giây).
  * Trong toán học lý thuyết, ta dùng biến thời gian liên tục `t` và phép tính **Tích phân: `∫`**.
* **Máy tính chỉ hiểu RỜI RẠC (Discrete-Time / Digital):**
  * Giống như chiếc đồng hồ điện tử nhảy từng giây: 1, 2, 3 giây.
  * Máy tính có bộ nhớ hữu hạn, không thể lưu trữ vô hạn các thời điểm của tự nhiên. Nó chỉ có thể lưu từng điểm số riêng lẻ được chụp lại cách đều nhau.
  * Máy tính không thể tính tích phân vô hạn giải tích, nó chỉ biết làm phép cộng số học. Do đó, dấu tích phân `∫` được chuyển thành **Dấu tổng xích-ma: `Σ`**.

### 2.2. Bảng đối chiếu chi tiết 1 – 1

| Thành phần so sánh | Dạng lý thuyết LIÊN TỤC | Dạng RỜI RẠC trong máy tính |
|---|---|---|
| **Tên tiếng Anh** | `Continuous-Time (Analog)` | `Discrete-Time (Digital)` |
| **Ký hiệu tín hiệu** | `x(t)` hoặc `f(t)` | `f(x)` hoặc `x(n)` |
| **Trục thời gian** | Biến số thực `t` chạy mượt mà từ `−∞` đến `+∞` | Chỉ số mẫu nguyên đếm được: `x = 0, 1, 2, ..., N−1` |
| **Phép toán cộng dữ liệu** | **Tích phân: `∫`** | **Tổng xích-ma: `Σ`** |
| **Trục tần số** | Tần số góc liên tục `ω` (rad/s) hoặc `F` (Hz) | Các khay/vạch tần số rời rạc: `u = 0, 1, ..., N−1` |
| **Hệ số quay pha Euler** | `e mũ (−j · ω · t)` | `e mũ (−j · 2π · u · x / N)` |
| **Tên biến đổi Fourier** | **CTFT** (Continuous-Time Fourier Transform) | **DFT / FFT** (Discrete Fourier Transform) |
| **Nơi xuất hiện trong PDF** | Xuất hiện ở **Slide 20** (`ShortTimeFourierTransform.pdf`) | Xuất hiện ở **Slide 2** (`ShortTimeFourierTransform.pdf`) |

---

### 2.3. Cầu nối giữa hai thế giới: Quá trình Lấy mẫu (Sampling)
Để đưa âm thanh liên tục ngoài đời vào máy tính, ta dùng bộ chuyển đổi **ADC (Analog-to-Digital Converter)**.  
Cứ sau một khoảng thời gian cố định `Ts` (gọi là chu kỳ lấy mẫu), bộ ADC chụp lấy một giá trị điện áp:

```text
x(n)  =  x(n · Ts)
```
* `x(t)`: Sóng âm thanh liên tục ngoài đời thực.
* `Ts`: Chu kỳ lấy mẫu (tính bằng giây).
* `fs = 1 / Ts`: Tần số lấy mẫu (tính bằng Hertz). Ví dụ trong bài báo UAV, `fs = 44.100 Hz`, nghĩa là cứ 1 giây máy quay phim chụp lấy `44.100` con số.
* `n`: Chỉ số thứ tự của mẫu (`n = 0, 1, 2, 3...`).
* `x(n)`: Con số được lưu vào mảng bộ nhớ máy tính.

---

### 2.4. Giải thích 2 công thức rời rạc ở Slide 2 (`ShortTimeFourierTransform.pdf`)

Trong Slide 2, Thầy Phan Duy Hùng đưa ra 2 công thức biến đổi rời rạc (DFT) hiển thị chuẩn mực như sau:

#### A. Công thức Biến đổi thuận (forward DFT)
$$F(u) = \frac{1}{N} \sum_{x=0}^{N-1} f(x) \cdot e^{-\frac{j 2\pi u x}{N}}, \quad u = 0, 1, \dots, N-1 \quad \text{(forward DFT)}$$

* **Sơ đồ cấu trúc công thức:**
```text
           1     N−1       ┌─────────────┐
  F(u)  = ─── ·   Σ   f(x) │ e^(-j2πux/N)│ ,   u = 0, 1, ..., N−1
           N     x=0       └─────────────┘
          │       │    │           │
          │       │    │           └──> Sóng sin/cos quay pha rời rạc (Hệ số Euler)
          │       │    └──────────────> Mẫu tín hiệu thời gian thứ x
          │       └───────────────────> Cộng dồn N mẫu (thay thế dấu tích phân)
          └───────────────────────────> Chuẩn hóa chia cho N điểm
```
* **Tác dụng:** Chuyển đổi `N` mẫu âm thanh trong miền thời gian `f(x)` thành `N` vạch biên độ và pha trong miền tần số `F(u)`.
* **Giải thích ký hiệu:**
  * `f(x)`: Giá trị mẫu âm thanh tại vị trí thứ `x` (với `x = 0, 1, ..., N−1`).
  * `F(u)`: Giá trị phổ tại vạch tần số thứ `u` (với `u = 0, 1, ..., N−1`).
  * `N`: Tổng số điểm dữ liệu được đưa vào tính toán (ví dụ `N = 4.096`).
  * `Σ (x chạy từ 0 đến N−1)`: Phép cộng dồn tất cả `N` mẫu lại (chính là phiên bản số của dấu tích phân `∫`).
  * `1 / N`: Hệ số chia tỉ lệ trung bình để chuẩn hóa biên độ.
  * `e^(-j 2π u x / N)`: Thành phần cơ sở hình sin và cosin theo công thức Euler: `cos(2π u x / N) − j · sin(2π u x / N)`.

#### B. Công thức Biến đổi nghịch (inverse DFT)
$$f(x) = \sum_{u=0}^{N-1} F(u) \cdot e^{\frac{j 2\pi u x}{N}}, \quad x = 0, 1, \dots, N-1 \quad \text{(inverse DFT)}$$

* **Tác dụng:** Tái tạo lại chuỗi âm thanh ban đầu `f(x)` từ các thành phần tần số `F(u)` mà không bị mất mát thông tin.

---

## 3. PHÂN TÍCH TỪNG SLIDE TRONG BÀI GIẢNG `ShortTimeFourierTransform.pdf`

Dưới đây là mạch tư duy liền mạch từ Slide 1 đến Slide 30 trong bài giảng của Thầy Phan Duy Hùng:

---

### Slide 1 – 5: Khái niệm biến đổi Fourier kinh điển
* **Nội dung:** 
  * Biến đổi Fourier bóc tách tín hiệu phức tạp thành các sóng hình sin/cosin thuần khiết.
  * Slide 3–5 đưa ra ví dụ: Tín hiệu `f₄(t)` gồm 3 tần số cộng lại: `5 Hz`, `25 Hz` và `50 Hz`.
* **Kết quả:** Biến đổi Fourier `F₄(u)` sẽ vẽ ra đúng 3 đỉnh nhọn tại các vị trí `5 Hz`, `25 Hz`, và `50 Hz`.

---

### Slide 6 – 8: Vì sao biến đổi Fourier kinh điển bị hạn chế?
Thầy chỉ ra 2 nhược điểm rất lớn:

1. **Slide 6:** `Cannot provide simultaneous time and frequency localization` *(Không thể cung cấp đồng thời vị trí thời gian và tần số)*.
   * Công thức Fourier tích phân quét qua toàn bộ thời gian từ `−∞` đến `+∞`:
     ```text
     +∞
      ∫  x(t) · e mũ (−j·ω·t) dt
     −∞
     ```
   * Nó gom tất cả quá khứ, hiện tại và tương lai thành một biểu đồ duy nhất.
2. **Slide 7 – 8:** `Not useful for time-variant, non-stationary signals` *(Không hữu ích cho tín hiệu biến thiên theo thời gian / tín hiệu không dừng)*.
   * Hãy quan sát **Slide 8**: Giả sử bạn có 3 đoạn âm thanh khác nhau:
     * Tín hiệu A: Phát nốt `5 Hz`, sau đó đến `25 Hz`, rồi mới đến `50 Hz`.
     * Tín hiệu B: Phát cả 3 nốt cùng một lúc.
     * Tín hiệu C: Phát nốt `50 Hz` trước, rồi đến `25 Hz`, cuối cùng là `5 Hz`.
   * 👉 **Hạn chế:** Biến đổi Fourier kinh điển biến cả 3 tín hiệu hoàn toàn khác nhau này thành **cùng một phổ duy nhất**! Đồ thị nói rằng cả 3 tần số này đều `"present at all times"` *(hiện diện ở mọi lúc)*. Bạn hoàn toàn không biết nốt nào kêu trước, nốt nào kêu sau!

---

### Slide 18 – 20: Giải pháp Biến đổi Fourier thời gian ngắn (STFT)
Để giải quyết bài toán trên, kỹ thuật **STFT (Short-Time Fourier Transform)** ra đời:

* **Ý tưởng cốt lõi (Slide 18):** `Segment signal into narrow time intervals` *(Cắt nhỏ tín hiệu thành từng đoạn thời gian ngắn)*. Trong mỗi đoạn ngắn đó, tín hiệu được coi là ổn định (`Stationary`).
* **Các bước thực hiện (Slide 19):**
  1. Chọn một hàm cửa sổ có độ dài ngắn hữu hạn `W(t)`.
  2. Đặt cửa sổ đè lên đoạn đầu của tín hiệu tại `t = 0`.
  3. Tính biến đổi Fourier chỉ riêng cho phần tín hiệu nằm bên trong cửa sổ đó.
  4. Trượt dần cửa sổ sang phải dọc theo trục thời gian và lặp lại phép tính.
* **Định nghĩa toán học của STFT (Slide 20):**

$$STFT_f^u (t', u) = \int_t \left[ f(t) \cdot W(t - t') \right] \cdot e^{-j 2\pi u t} \, dt$$

* **Sơ đồ chú thích trực quan (Y hệt như hình vẽ trong Slide 20 của Thầy):**
```text
           time          frequency
        parameter        parameter
       (Thời gian)        (Tần số)
            │                │
            ▼                ▼
    STFT f ( t'   ,          u )   =   ∫  [ f(t) · W(t − t') ] · e^(-j·2π·u·t) dt
    └──────────────────────────┘       │            └───┬───┘
            Hàm 2 chiều                │                │
           (2D function)               t                └──> Cửa sổ trượt đặt tâm tại t = t'
                                                             (Windowing centered at t = t')
```

* **Giải thích chi tiết từng thành phần:**
  * `f(t)`: Tín hiệu âm thanh gốc ban đầu trong miền thời gian.
  * `W(t − t')`: Hàm cửa sổ trượt (`Windowing function`), có tâm đặt dịch chuyển đến thời điểm `t = t'`.
  * `t'`: Tham số vị trí thời gian (`Time parameter`), cho biết cửa sổ đang dừng ở giây thứ mấy.
  * `u`: Tham số tần số (`Frequency parameter`), cho biết ta đang đo ở tần số bao nhiêu Hz.
  * `e^(-j 2π u t)`: Sóng dao động hình sin/cos cơ sở ở tần số `u`.
  * `dt`: Biến vi phân thời gian trong tích phân.
  * `STFT_f^u (t', u)`: Kết quả là một hàm số 2 chiều (`2D function`) chứa trọn vẹn cả thông tin thời gian `t'` lẫn tần số `u`!

---

### Slide 23 – 28: Kích thước cửa sổ và Sự đánh đổi độ phân giải
Khi dùng STFT, việc chọn cửa sổ rộng hay hẹp sẽ quyết định chất lượng phân tích:

* **Slide 23:** Hình dạng cửa sổ có thể là `Rectangular` *(Chữ nhật)*, `Gaussian` *(Hình chuông Gauss)*, `Hann`, `Hamming`... Mục đích là làm mượt hai biên để chống `Spectral leakage` *(Rò rỉ năng lượng phổ)*.
* **Slide 24 – 28:** **Sự đánh đổi độ phân giải (Trade-off):**
  * **Cửa sổ rộng (`Wide window`):** Cung cấp độ phân giải tần số rất tốt (`Good frequency resolution`), nhưng độ phân giải thời gian lại kém (`Poor time resolution`). Bạn sẽ biết rất rõ âm thanh là `4.152 Hz` hay `4.160 Hz`, nhưng không rõ nó xảy ra ở mili-giây nào.
  * **Cửa sổ hẹp (`Narrow window`):** Cung cấp độ phân giải thời gian rất tốt (`Good time resolution`), nhưng độ phân giải tần số lại kém (`Poor frequency resolution`). Bạn biết chính xác thời điểm xảy ra, nhưng vạch tần số bị nhòe toét, không phân biệt được các nốt gần nhau.

---

### Slide 29 – 30: Nguyên lý bất định Heisenberg / Gabor
* Trong vật lý và xử lý tín hiệu, ta không thể có một bức tranh hoàn hảo tuyệt đối cả về thời gian lẫn tần số:
$$\Delta t \cdot \Delta f \ge \frac{1}{4\pi}$$

  * `Δt`: Độ bất định về thời gian.
  * `Δf`: Độ bất định về tần số.
  * Nếu muốn `Δt` nhỏ (thời gian cực chuẩn) thì `Δf` phải phình to ra (tần số bị nhòe), và ngược lại. Ta luôn phải cân nhắc bài toán thực tế cần ưu tiên độ chính xác của đại lượng nào hơn.

---

## 4. ỨNG DỤNG THỰC TẾ TRONG BÀI BÁO NHẬN DẠNG LỰC ĐẨY UAV

Bài báo khoa học `27_UAV Thrust Model Identification Using Spectrogram Analysis.pdf` đã vận dụng trọn vẹn toàn bộ lý thuyết trên:

---

### 4.1. Công thức tính Spectrogram từ STFT (Mục 2.3 trang 3 của bài báo)
Sau khi tính toán STFT cho các đoạn tín hiệu rời rạc, ta thu được các số phức gồm biên độ và pha.  
Để vẽ thành bức tranh bản đồ nhiệt trực quan, tác giả lấy **bình phương độ lớn (mật độ phổ công suất - Power Spectral Density)**:

$$\text{Spectrogram}(t, f) = \left| \text{STFT}(t, f) \right|^2$$

* Điểm nào có năng lượng cao thì hiển thị màu sáng (vàng, đỏ).
* Điểm nào năng lượng thấp hoặc bằng 0 thì hiển thị màu tối (xanh đen).

---

### 4.2. Cách tác giả chọn cửa sổ để tối ưu độ phân giải
* Tần số lấy mẫu: `fs = 44.100 Hz`.
* Tác giả chọn kích thước cửa sổ: `N = 4.096 mẫu`.
* Thời lượng của 1 cửa sổ: `Δt = 4.096 / 44.100 ≈ 0,093 giây` (khoảng `93 mili-giây`).
* Độ phân giải tần số: `Δf = fs / N = 44.100 / 4.096 ≈ 10,8 Hz`.
* **Lý do lựa chọn (Vận dụng Slide 25):** Khi máy bay bay treo lơ lửng (`Hovering`), tốc độ quay của cánh quạt thay đổi khá chậm chạp. Vì vậy, tác giả **ưu tiên cửa sổ dài để có độ phân giải tần số cao (`10,8 Hz`)**, giúp xác định cực kỳ chính xác tốc độ vòng quay của động cơ!
* Tác giả cho các cửa sổ **chồng lấp nhau 75% (`Overlap 75%`)** để không bị mất mát thông tin tại mép của các cửa sổ Hann.

---

### 4.3. Đọc biểu đồ Spectrogram thực tế (Figure 6 trang 5 & Figure 9 trang 7)
Trên hình ảnh Spectrogram thu được từ micro máy quay:
1. **Fundamental Frequency (Tần số cơ bản):** Xuất hiện một vạch sáng rực rỡ, đậm nét chạy dài nằm ngang ở vùng:
   ```text
   ζ ≈ 4.152 Hz  (khoảng 4,15 kHz)
   ```
2. **Harmonics (Các sóng hài bậc cao):** Phía trên vạch cơ bản xuất hiện 2 vạch sáng mờ hơn chạy song song:
   * Sóng hài bậc 2 (`Harmonic 2`): ở tần số gấp đôi ≈ `8.304 Hz`.
   * Sóng hài bậc 3 (`Harmonic 3`): ở tần số gấp ba ≈ `12.456 Hz`.

---

### 4.4. Quy đổi ra tốc độ quay và tính hằng số lực đẩy Cf

#### Bước 1: Đổi tần số âm thanh (Hz) sang tốc độ vòng quay cánh quạt (rpm)
Động cơ drone nối với cánh quạt qua một hộp số giảm tốc có tỉ số truyền `r = 8,625`, và hệ số âm thanh thực nghiệm `b = 8`:
```text
Tốc độ vòng quay (rpm)  =  (ζ · 60) / (b · r)
```
* Thay số: `(4.152 · 60) / (8 · 8,625) ≈ 3.610 vòng/phút (rpm)`.
* Đổi sang vận tốc góc `ω₀`: `3.610 · 2π / 60 ≈ 378 rad/giây`.

#### Bước 2: Dùng điều kiện cân bằng bay treo để tìm Cf
Khi drone bay lơ lửng ổn định, tổng lực nâng của 4 cánh quạt cân bằng với trọng lực:

$$m \cdot g \approx 4 \cdot C_f \cdot \omega_0^2 \implies C_f = \frac{m \cdot g}{4 \cdot \omega_0^2}$$

* Khối lượng `m = 413 g`, `g = 9,81 m/s²`, `ω₀ = 378 rad/s`.
* 👉 Tính ra ngay hằng số khí động lực đẩy: `Cf ≈ 0,02852 · 10⁻² N·s²` mà **hoàn toàn không cần chạm tay vào drone hay dùng cảm biến lực đắt tiền**!

Hệ quả kiểm chứng độc lập:
$$\omega_0 \propto \sqrt{m}$$
*(Tốc độ góc bay treo tỉ lệ thuận với căn bậc hai của khối lượng).*

---

## 5. BẢNG TRA CỨU THUẬT NGỮ CHUYÊN NGÀNH ANH – VIỆT

| Thuật ngữ tiếng Anh | Thuật ngữ tiếng Việt tương đương | Giải thích ngắn gọn |
|---|---|---|
| **Continuous-Time (CT)** | Thời gian liên tục (Tương tự - Analog) | Tín hiệu tự nhiên, trôi êm mượt, vô hạn điểm |
| **Discrete-Time (DT)** | Thời gian rời rạc (Số - Digital) | Tín hiệu trong máy tính, cắt thành từng mẫu riêng lẻ |
| **Sampling** | Lấy mẫu tín hiệu | Quá trình chuyển từ tín hiệu liên tục sang rời rạc |
| **Sampling Frequency (fs)** | Tần số lấy mẫu | Số lượng mẫu được chụp trong 1 giây (Hz) |
| **Analog-to-Digital Converter (ADC)** | Bộ chuyển đổi tương tự sang số | Con chip phần cứng biến đổi điện áp thành dãy số |
| **Fourier Transform (FT)** | Biến đổi Fourier | Tách tín hiệu thành các thành phần tần số hình sin |
| **Continuous-Time Fourier Transform (CTFT)** | Biến đổi Fourier thời gian liên tục | Dạng toán tích phân lý thuyết quét từ âm đến dương vô cùng |
| **Discrete Fourier Transform (DFT)** | Biến đổi Fourier rời rạc | Dạng toán tổng xích-ma chạy trong máy tính |
| **Fast Fourier Transform (FFT)** | Biến đổi Fourier nhanh | Thuật toán tính nhanh DFT trên máy tính |
| **Stationary signal** | Tín hiệu dừng | Tín hiệu có đặc tính tần số không đổi theo thời gian |
| **Non-stationary signal** | Tín hiệu không dừng | Tín hiệu có tần số liên tục thay đổi theo thời gian (tiếng động cơ drone, tiếng nói) |
| **Short-Time Fourier Transform (STFT)** | Biến đổi Fourier thời gian ngắn | Cắt tín hiệu bằng cửa sổ trượt rồi làm Fourier từng đoạn |
| **Sliding Window** | Cửa sổ trượt | Khung thời gian ngắn di chuyển dọc theo tín hiệu |
| **Window Length / Size (N)** | Độ dài / kích thước cửa sổ | Số lượng mẫu được gom vào trong một lần tính FFT |
| **Spectral Leakage** | Rò rỉ phổ | Hiện tượng năng lượng bị tràn sang các tần số lân cận do mép cắt cửa sổ |
| **Time-Frequency Resolution** | Độ phân giải thời gian – tần số | Khả năng phân biệt rạch ròi giữa thời điểm và tần số |
| **Spectrogram** | Bản đồ phổ thời gian – tần số | Bức tranh nhiệt thể hiện năng lượng của STFT |
| **Fundamental Frequency** | Tần số cơ bản | Tần số dao động chính phát ra từ cánh quạt/motor |
| **Harmonics** | Sóng hài | Các tần số phụ xuất hiện ở bội số nguyên của tần số cơ bản (gấp 2, gấp 3 lần) |
| **Hovering** | Bay treo lơ lửng | Trạng thái drone đứng yên cố định ở một độ cao |
| **Thrust Coefficient (Cf)** | Hệ số lực đẩy khí động | Hằng số đặc trưng cho khả năng sinh lực nâng của cánh quạt |

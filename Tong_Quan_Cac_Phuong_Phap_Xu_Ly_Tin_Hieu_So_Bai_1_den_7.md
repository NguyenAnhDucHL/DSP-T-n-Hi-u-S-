# TỔNG QUAN CÁC PHƯƠNG PHÁP XỬ LÝ TÍN HIỆU SỐ TỪ BÀI 1 ĐẾN BÀI 7 (DGT501)

> **Môn học:** DGT501 — Xử lý tín hiệu số (Digital Signal Processing - DSP)  
> **Tài liệu tham khảo chính:** Slide bài giảng TS. Phan Duy Hùng & Giáo trình Proakis & Manolakis.  
> **Mục đích tài liệu:** Hệ thống hóa toàn bộ các phương pháp, công cụ và tư duy xử lý tín hiệu số được trang bị từ Bài 1 đến Bài 7.

---

## I. KHÁI QUÁT: BỨC TRANH TOÀN CẢNH TỪ BÀI 1 ĐẾN BÀI 7

Khi bắt đầu học môn Xử lý tín hiệu số, người học thường dễ bị choáng ngợp trước hàng loạt công thức biến đổi (Tích chập, Z-Transform, DTFT, DFT, FFT). Tuy nhiên, về mặt bản chất kỹ thuật, **toàn bộ 7 bài đầu tiên đang trang bị cho bạn 3 cách tiếp cận (3 "lăng kính" quan sát) để tác động và biến đổi tín hiệu số**:

```
                              THẾ GIỚI THỰC (ANALOG)
                                         │
                                         ▼
                 [Bài 1] Lấy mẫu (ADC) & Lượng tử hóa
                                         │
                                         ▼
                           TÍN HIỆU SỐ x(n) (Miền rời rạc)
                                         │
       ┌─────────────────────────────────┼─────────────────────────────────┐
       ▼                                 ▼                                 ▼
   [CÁCH 1]                          [CÁCH 2]                          [CÁCH 3]
XỬ LÝ TRONG                       XỬ LÝ TRONG                       XỬ LÝ TRONG
MIỀN THỜI GIAN                      MIỀN Z                         MIỀN TẦN SỐ
 (Bài 1, 2)                         (Bài 4)                        (Bài 5, 6, 7)
       │                                 │                                 │
 • Tích chập x(n)*h(n)             • Hàm truyền H(z)                 • Lăng kính DTFT
 • Phương trình sai phân           • Cực & Không (Poles/Zeros)       • Rời rạc hóa DFT
 • Trễ mẫu x(n-k)                  • Kiểm soát độ ổn định            • Tăng tốc độ bằng FFT
```

---

## II. PHƯƠNG PHÁP 1: XỬ LÝ TRỰC TIẾP TRONG MIỀN THỜI GIAN (BÀI 1 & BÀI 2)

* **Trục quan sát:** Trục thời gian rời rạc n (n = ..., −1, 0, 1, 2, ...).
* **Bản chất:** Giữ nguyên tín hiệu theo thứ tự trước sau của thời gian. Mỗi khi có một mẫu số mới đi vào bộ xử lý, ta dùng các phép tính số học cơ bản (Cộng, Nhân hệ số, Trễ bộ nhớ) để tính ra mẫu ngõ ra y(n).

### 1. Cầu nối đưa tín hiệu vào máy tính (Bài 1: Introduction)
Để xử lý được bằng phương pháp số, tín hiệu tương tự liên tục x(t) ngoài đời thực phải được chuyển đổi thành dãy số rời rạc x(n) thông qua bộ biến đổi A/D (Analog-to-Digital Converter):
* **Lấy mẫu (Sampling):** Đo giá trị của tín hiệu tại các khoảng thời gian đều đặn T.
  * **Định lý Nyquist–Shannon:** Tần số lấy mẫu Fs phải thỏa mãn điều kiện:
    ```
    Fs ≥ 2 · Fmax
    ```
    *(Trong đó: Fs là tần số lấy mẫu tính bằng Hz, Fmax là thành phần tần số cao nhất có trong tín hiệu).*
  * Nếu vi phạm điều kiện này, tín hiệu sẽ bị **chồng phổ (Aliasing)** — tức tần số cao giả mạo thành tần số thấp, làm hỏng hoàn toàn tín hiệu gốc.
* **Lượng tử hóa (Quantization):** Làm tròn các giá trị biên độ liên tục thành các mức số nhị phân cố định (ví dụ 8-bit, 16-bit, 24-bit).

### 2. Hai công cụ xử lý miền thời gian cốt lõi (Bài 2: Discrete-Time Signals & Systems)

#### a) Phép tích chập tuyến tính (Linear Convolution)
Mọi hệ thống tuyến tính bất biến (LTI) đều được đặc trưng hoàn toàn bởi **đáp ứng xung h(n)** (phản xạ của hệ thống khi bị gõ một xung đơn vị delta(n)). Khi đưa tín hiệu x(n) bất kỳ vào, tín hiệu ngõ ra y(n) được tính bằng tích chập:
```
y(n) = x(n) * h(n) = Σ [x(k) · h(n − k)]
```
* **Ý nghĩa từng ký hiệu:**
  * `y(n)`: Giá trị tín hiệu đầu ra tại thời điểm n.
  * `x(k)`: Giá trị tín hiệu đầu vào tại thời điểm k.
  * `h(n − k)`: Đáp ứng xung của hệ thống bị lật ngược và dịch đi n bước.
  * `Σ`: Phép tính tổng gộp theo biến k chạy từ −∞ đến +∞.
* **Ví dụ đời thường:** Hiện tượng tạo tiếng vang (Echo/Reverb) trong phòng kín. Âm thanh ra tai bạn y(n) bằng giọng trực tiếp x(n) cộng với các âm phản xạ từ tường h(n) bị suy hao và trễ thời gian.

#### b) Phương trình sai phân tuyến tính hệ số hằng (LCCDE)
Trong phần cứng vi xử lý (DSP chip, FPGA), tích chập vô hạn không thể tính trực tiếp được. Người ta dùng phương trình sai phân để xử lý theo thời gian thực:
```
y(n) = − Σ [aₖ · y(n − k)] + Σ [bₘ · x(n − m)]
```
* **Ý nghĩa:** Mẫu ra hiện tại y(n) được tính trực tiếp từ:
  * Các mẫu ngõ vào hiện tại và quá khứ: `x(n), x(n − 1), x(n − 2)...` nhân với hệ số `bₘ`.
  * Các mẫu ngõ ra đã tính ở các chu kỳ trước đó: `y(n − 1), y(n − 2)...` nhân với hệ số phản hồi `aₖ`.

---

## III. PHƯƠNG PHÁP 2: ĐẠI SỐ HÓA VÀ KIỂM SOÁT ĐỘ ỔN ĐỊNH BẰNG MIỀN Z (BÀI 4)

* **Trục quan sát:** Mặt phẳng phức z (với z = r · e mũ jω).
* **Bản chất:** Trong miền thời gian, phép tích chập rất cồng kềnh và khó phân tích hệ thống nhiều tầng. Biến đổi Z chuyển toàn bộ bài toán sai phân và tích chập thành **phép nhân đại số thông thường**.

```
y(n) = x(n) * h(n)   ──(Biến đổi Z)──►   Y(z) = X(z) · H(z)
```

### 1. Hàm truyền đạt H(z) (Transfer Function)
Hàm truyền H(z) là "chứng minh thư" của hệ thống trong miền Z:
```
H(z) = Y(z) / X(z) = B(z) / A(z)
```
Thay vì phải giải phương trình vi phân hay sai phân phức tạp, ta chỉ cần nhân đa thức X(z) với H(z) rồi biến đổi Z ngược (Inverse Z-transform) là tìm được ngõ ra y(n).

### 2. Kiểm soát độ an toàn của hệ thống qua Cực và Không (Poles & Zeros)
* **Điểm Không (Zeros):** Các giá trị z làm cho H(z) = 0 (triệt tiêu hoàn toàn tín hiệu ở tần số đó).
* **Điểm Cực (Poles):** Các giá trị z làm cho mẫu số bằng 0, khiến H(z) tiến tới vô cực (khuếch đại tín hiệu cực mạnh).
* **Quy tắc vàng về tính ổn định:**
  > Một hệ thống xử lý số nhân quả muốn **ổn định** (không bị tự dao động, không bị nổ giá trị ra vô cực khi chạy lâu) thì **TẤT CẢ CÁC ĐIỂM CỰC PHẢI NẰM HOÀN TOÀN BÊN TRONG VÒNG TRÒN ĐƠN VỊ**:
  > ```
  > |z| < 1  (Độ lớn của mọi nghiệm cực đều nhỏ hơn 1)
  > ```

---

## IV. PHƯƠNG PHÁP 3: XỬ LÝ TRONG MIỀN TẦN SỐ & BIẾN ĐỔI NHANH (BÀI 5, BÀI 6, BÀI 7)

* **Trục quan sát:** Trục tần số ω (rad/sample) hoặc tần số số k (vạch phổ).
* **Bản chất:** Thay vì quan sát tín hiệu theo từng tích tắc thời gian, ta phân rã tín hiệu thành tổ hợp của các sóng hình sin ở các tần số khác nhau. Tần số nào là giọng nói thì giữ lại, tần số nào là tiếng ồn (tiếng ù quạt, tiếng rít cao tần) thì gạt bỏ.

Phương pháp này được nâng cấp dần qua 3 bài học:

### 1. Bài 5 — Hiểu bản chất tần số (Biến đổi DTFT)
* **Công cụ:** Biến đổi Fourier thời gian rời rạc (Discrete-Time Fourier Transform - DTFT).
* **Đặc điểm:** Tín hiệu thời gian rời rạc x(n) được biến đổi thành phổ tần số liên tục X(ω). Phổ này luôn tuần hoàn với chu kỳ 2·π.
* **Mối liên hệ với Biến đổi Z:** DTFT chính là trường hợp đặc biệt của Biến đổi Z khi biến số z chạy đúng trên đường biên của vòng tròn đơn vị (`z = e mũ (j·ω)`).
* **Hạn chế:** Vì biến tần số ω là một dải liên tục từ −π đến +π, **máy tính kỹ thuật số không thể lưu trữ hay xử lý được dải liên tục này**.

### 2. Bài 6 — Đưa tần số vào máy tính (Biến đổi DFT)
* **Công cụ:** Biến đổi Fourier rời rạc (Discrete Fourier Transform - DFT).
* **Giải pháp:** Lấy mẫu phổ liên tục DTFT tại N điểm cách đều nhau trên vòng tròn đơn vị:
  ```
  ωₖ = 2 · π · k / N   (với k = 0, 1, 2, ..., N − 1)
  ```
* **Kết quả:** Biến đổi một mảng N số thời gian `x(0), x(1), ..., x(N − 1)` thành một mảng N số tần số `X(0), X(1), ..., X(N − 1)`. Máy tính giờ đây đã có thể nạp vào RAM và xử lý đại số ma trận dễ dàng!
* **Khái niệm then chốt:** Xuất hiện hiện tượng **Tích chập vòng (Circular Convolution)**. Muốn tính tích chập tuyến tính bằng DFT mà không bị méo dữ liệu do tuần hoàn, ta phải dùng kỹ thuật **độn thêm số không (Zero-padding)** để độ dài N đạt ít nhất là `L + M − 1` (với L, M lần lượt là độ dài của tín hiệu vào và đáp ứng xung).

### 3. Bài 7 — Vũ khí tăng tốc thời gian thực (Thuật toán FFT)
* **Vấn đề của DFT:** Tính toán DFT trực tiếp theo định nghĩa đòi hỏi `N²` phép nhân số phức. Khi tín hiệu lớn (ví dụ N = 1024 mẫu), máy tính phải thực hiện hơn 1.000.000 phép tính — quá chậm cho các ứng dụng xử lý âm thanh, video hay truyền thông trực tiếp.
* **Đột phá từ FFT (Fast Fourier Transform):** Dùng nguyên lý "chia để trị" (chia mảng N điểm thành các mảng chẵn và lẻ nhỏ hơn), tận dụng tính đối xứng và tuần hoàn của hệ số quay W_N.
* **Hiệu quả so sánh:**
  * Độ phức tạp tính toán giảm từ `O(N²)` xuống chỉ còn `O(N · log₂(N))`.
  * Với N = 1024 điểm: DFT tốn khoảng 1.048.576 phép tính; trong khi FFT chỉ tốn khoảng 5.120 phép tính (**nhanh hơn khoảng 200 lần!**).
* **Ý nghĩa ứng dụng:** FFT giúp việc lọc dữ liệu qua miền tần số trở nên siêu tốc:
  ```
  x(n) ──(FFT)──► X(k) ──(Nhân với H(k))──► Y(k) ──(IFFT)──► y(n) sạch nhiễu
  ```

---

## V. BẢNG SO SÁNH TỔNG HỢP 3 CÁCH XỬ LÝ (BÀI 1 ĐẾN 7)

| Tiêu chí | Cách 1: Miền Thời Gian (Bài 1, 2) | Cách 2: Miền Biến Đổi Z (Bài 4) | Cách 3: Miền Tần Số (Bài 5, 6, 7) |
|---|---|---|---|
| **Không gian làm việc** | Trục số nguyên rời rạc n | Mặt phẳng phức z | Trục tần số ω (DTFT) hoặc chỉ số vạch phổ k (DFT/FFT) |
| **Phép toán xử lý tín hiệu** | Tích chập tuyến tính `x(n) * h(n)` hoặc sai phân LCCDE | Phép nhân đại số: `Y(z) = X(z) · H(z)` | Phép nhân điểm-điểm trong miền tần số: `Y(k) = X(k) · H(k)` |
| **Ưu điểm lớn nhất** | Trực quan, trễ thấp, tính trực tiếp từng mẫu ngõ vào | Dễ khảo sát độ ổn định hệ thống (|z| < 1), đại số hóa phương trình sai phân | Tách lọc các thành phần tần số cực kỳ triệt để; tính toán siêu nhanh nhờ thuật toán FFT |
| **Hạn chế** | Khó hình dung đáp ứng tần số; tích chập tín hiệu dài tốn nhiều thời gian tính | Chỉ mang tính công cụ lý thuyết phân tích; không nạp trực tiếp z liên tục vào RAM được | Tồn tại độ trễ khối (phải gom đủ N mẫu mới tính được FFT một lần) |
| **Ứng dụng tiêu biểu** | Bộ lọc làm mượt, bộ tạo tiếng vang (delay/echo), mạch vi điều khiển đơn giản | Phân tích độ ổn định của mạch lọc, giải đáp ứng bước nhảy, tổng hợp hệ thống | Bộ lọc Equalizer âm thanh, khử ồn tai nghe ANC, nén MP3/JPEG, nhận dạng giọng nói |

---

## VI. BƯỚC CHUYỂN TIẾP: SAU BÀI 7 SẼ LÀ GÌ?

Từ Bài 1 đến Bài 7, bạn đã hoàn thiện toàn bộ **hộp đồ nghề và lý thuyết nền tảng**. Bạn đã biết:
1. Tín hiệu số đi vào máy tính ra sao (Bài 1).
2. Tác động trực tiếp lên nó bằng tích chập thế nào (Bài 2).
3. Làm sao để hệ thống không bị nổ, mất ổn định (Bài 4).
4. Phân tích và lọc nhanh tín hiệu qua miền tần số bằng FFT ra sao (Bài 5, 6, 7).

Khi bước tiếp sang **Bài 8 và Bài 9**, bạn sẽ sử dụng toàn bộ hộp đồ nghề này để **chế tạo sản phẩm thực tế**:
* **Bài 8 (Thiết kế bộ lọc FIR):** Bộ lọc có đáp ứng xung hữu hạn, luôn ổn định tuyệt đối và có pha tuyến tính hoàn hảo (không làm méo tiếng).
* **Bài 9 (Thiết kế bộ lọc IIR):** Bộ lọc có đáp ứng xung vô hạn, kế thừa từ các bộ lọc analog kinh điển (Butterworth, Chebyshev), tốn rất ít hệ số tính toán nhưng đòi hỏi kiểm soát cực kỳ chặt chẽ vị trí các điểm cực để không bị mất ổn định.

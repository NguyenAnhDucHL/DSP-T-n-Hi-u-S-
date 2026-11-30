# GIẢI THÍCH CHI TIẾT BÀI 4 (DGT501)
## Biến đổi Z và ứng dụng trong phân tích hệ thống LTI
## (The Z-Transform and Its Application to the Analysis of LTI Systems)

* **Tài liệu nguồn:** `DGT501/4_The Z Transform and its application to the analysis of LTI Systems.pdf` (22 trang) — giảng viên Phan Duy Hùng.
* **Lưu ý về số hình:** Các hình trong slide đánh số "Figure 3.x.x" vì được lấy từ **Chương 3** của giáo trình Proakis (trong bộ slide của thầy, chương này là Bài 4).
* **Quy ước:** Công thức viết bằng ký tự thường, không dùng mã LaTeX. Mỗi công thức có giải thích ký hiệu ngay bên dưới.
* **Ký hiệu chỉ số dưới dài:** khi không có ký tự chỉ số dưới phù hợp, tôi viết trong ngoặc, ví dụ b(M) nghĩa là "hệ số b thứ M", p(N) nghĩa là "cực thứ N".

---

# PHẦN 1: BÀI 4 NÓI VỀ CÁI GÌ?

**So sánh đời thường:** Phép nhân hai số lớn rất mệt, nhưng nếu đổi sang **logarit** thì phép nhân biến thành phép cộng — dễ hơn nhiều. Tính xong, ta đổi ngược lại.
**Biến đổi Z** làm đúng việc đó cho tín hiệu rời rạc:
- Phép **tích chập** (convolution) rắc rối ở Bài 2 → biến thành **phép nhân** bình thường.
- **Phương trình sai phân** (difference equation) → biến thành **phương trình đại số** (giải như phân thức lớp 9).

Bài 4 gồm 5 khối kiến thức:

1. **Biến đổi Z thuận** và **miền hội tụ ROC** (Region of Convergence) — trang 3 đến 7.
2. **Biến đổi Z ngược** — tìm lại tín hiệu x(n) từ X(z) — trang 8 và 18.
3. **Các tính chất** của biến đổi Z — trang 9.
4. **Điểm cực, điểm không** (poles and zeros) và **vị trí cực quyết định hình dạng tín hiệu** — trang 10 đến 17.
5. **Phân tích hệ thống LTI trong miền Z**: tính nhân quả, tính ổn định, hệ bậc hai — trang 19 đến 22.

---

# PHẦN 2: GIẢI THÍCH TỪNG TRANG

---

### TRANG 1: TRANG TIÊU ĐỀ
* Tên bài: *The Z-Transform and Its Application to the Analysis of LTI Systems*. Giảng viên: Phan Duy Hùng.

---

### TRANG 2: TẠI SAO CẦN BIẾN ĐỔI Z?

Slide chỉ ghi câu hỏi *"Why we need the Z transform?"* (thầy sẽ giảng trên lớp). Dưới đây là **câu trả lời bổ sung theo giáo trình**, không có trên slide:

1. **Tích chập thành phép nhân:** y(n) = x(n) * h(n) ở miền thời gian trở thành Y(z) = X(z) · H(z) ở miền Z.
2. **Phương trình sai phân thành phương trình đại số:** dễ giải, dễ tìm đáp ứng của hệ thống.
3. **Biến đổi Fourier (Bài 5) không phải lúc nào cũng tồn tại:** ví dụ tín hiệu tăng dần như 2 lũy thừa n nhân u(n) không có biến đổi Fourier, nhưng vẫn có biến đổi Z (trong một vùng nào đó).
4. **Nhìn vị trí điểm cực là biết hệ thống có ổn định không** — không cần tính toán dài dòng (xem trang 14 đến 17).

---

### TRANG 3: BIẾN ĐỔI Z THUẬN (The Direct Z-Transform)

* **Công thức trên slide:**

```
X(z) = Σ (n chạy từ −∞ đến +∞)  x(n) · z mũ (−n)
```

  - x(n): giá trị tín hiệu tại mẫu thứ n.
  - z: một **số phức** bất kỳ (có phần thực và phần ảo), có thể viết z = r · e mũ (j·ω), với r là khoảng cách từ z tới gốc tọa độ, ω là góc.
  - z mũ (−n), viết gọn z⁻ⁿ: "nhãn vị trí" đánh dấu mẫu thứ n. Mẫu x(1) đi kèm z⁻¹, mẫu x(2) đi kèm z⁻², ...
  - Σ: cộng dồn tất cả các mẫu.
  - X(z): kết quả — một hàm theo biến phức z.

* **Đọc thành lời:** "X của z bằng tổng của x(n) nhân với z mũ trừ n, với n chạy từ âm vô cùng đến dương vô cùng."

* **Ví dụ tự giả sử để minh họa** (không có trên slide): x(n) = {1, 2, 3} với x(0) = 1, x(1) = 2, x(2) = 3. Khi đó:

```
X(z) = 1 + 2·z⁻¹ + 3·z⁻²
```

  Mỗi hệ số chính là giá trị mẫu, số mũ của z cho biết mẫu đó nằm ở vị trí nào.

* **Các cách ký hiệu trên slide:**

```
X(z) = Z[ x(n) ]          (X(z) là biến đổi Z của x(n))
x(n) ⟷ X(z)               (x(n) và X(z) là một cặp biến đổi Z)
```

---

### TRANG 4: MIỀN HỘI TỤ — ROC (Figure 3.1.1)

* **Ý tưởng:** Tổng Σ ở trang 3 có vô số số hạng, nên chỉ cho kết quả hữu hạn (hội tụ) với **một số giá trị z**. Tập hợp các giá trị z đó gọi là **miền hội tụ ROC**. ROC luôn có dạng **hình tròn, phần ngoài hình tròn, hoặc hình vành khăn** (vì chỉ phụ thuộc vào độ lớn r = |z|).

* **Giải thích biểu đồ (3 hình):**
  * **Trục ngang Re(z):** phần thực của z. **Trục đứng Im(z):** phần ảo của z. Mặt phẳng này gọi là **mặt phẳng z** (z-plane).
  * **Vùng gạch chéo:** là ROC — nơi tổng hội tụ.
  * **Hình (a) — phần phản nhân quả** (anticausal, các mẫu n âm): ROC là **phần bên trong** đường tròn bán kính r₁, tức |z| < r₁.
  * **Hình (b) — phần nhân quả** (causal, các mẫu n ≥ 0): ROC là **phần bên ngoài** đường tròn bán kính r₂, tức |z| > r₂.
  * **Hình (c) — tín hiệu hai phía** (có cả n âm lẫn n dương): ROC là **giao** của hai vùng trên → **hình vành khăn** r₂ < |z| < r₁. Nếu r₂ > r₁ thì không có vùng chung → biến đổi Z không tồn tại.

* **Mẹo nhớ:** Tín hiệu **nhân quả** (chạy về tương lai) → ROC ở **ngoài**. Tín hiệu **phản nhân quả** (chạy về quá khứ) → ROC ở **trong**.

---

### TRANG 5: VÍ DỤ TÍN HIỆU MŨ NHÂN QUẢ (Figure 3.1.2)

* **Tín hiệu:** x(n) = α lũy thừa n, nhân với u(n). Nghĩa là x(n) = αⁿ khi n ≥ 0, và x(n) = 0 khi n < 0.
* **Biến đổi Z** (theo giáo trình):

```
X(z) = 1 / (1 − α·z⁻¹)          ROC:  |z| > |α|
```

  - α: hằng số, quyết định tốc độ tắt dần của tín hiệu.
  - |z| > |α|: ROC là phần bên ngoài đường tròn bán kính |α|.

* **Giải thích biểu đồ:**
  * **Hình (a):** trục ngang là n, trục đứng là x(n). Các que bằng 0 khi n âm, bắt đầu từ n = 0 với giá trị cao nhất rồi **thấp dần** (vì 0 < α < 1). Ví dụ tự giả sử α = 0.8: x(0) = 1, x(1) = 0.8, x(2) = 0.64, x(3) = 0.512...
  * **Hình (b):** mặt phẳng z, vùng gạch chéo nằm **ngoài** đường tròn bán kính |α| — đúng với mẹo "nhân quả → ROC ở ngoài".

---

### TRANG 6: VÍ DỤ TÍN HIỆU MŨ PHẢN NHÂN QUẢ (Figure 3.1.3)

* **Tín hiệu:** x(n) = −α lũy thừa n, nhân với u(−n − 1). Nghĩa là x(n) = −αⁿ khi n ≤ −1, và x(n) = 0 khi n ≥ 0.
* **Biến đổi Z** (theo giáo trình):

```
X(z) = 1 / (1 − α·z⁻¹)          ROC:  |z| < |α|
```

* **Giải thích biểu đồ:**
  * **Hình (a):** trục ngang n, trục đứng x(n). Tín hiệu bằng 0 khi n ≥ 0. Ở phía n âm, các que **hướng xuống** (giá trị âm), càng về quá khứ (n = −5, −6, ...) thì càng ngắn lại. Slide ghi 0 < α < 1.
  * **Hình (b):** vùng gạch chéo là phần **bên trong** đường tròn bán kính |α|.

> **BÀI HỌC QUAN TRỌNG NHẤT CỦA TRANG 5 VÀ 6:** Hai tín hiệu hoàn toàn khác nhau nhưng có **cùng công thức** X(z) = 1 / (1 − α·z⁻¹). Chỉ khác nhau ở **ROC**. Vì vậy khi viết biến đổi Z **bắt buộc phải ghi kèm ROC**, nếu không sẽ không biết tín hiệu gốc là cái nào.

---

### TRANG 7: VÍ DỤ TÍN HIỆU HAI PHÍA (Figure 3.1.4 — Example 3.1.5)

* **Tín hiệu** (theo giáo trình): x(n) = αⁿ · u(n) + bⁿ · u(−n − 1) — gồm một phần nhân quả (tham số α) và một phần phản nhân quả (tham số b).
  * Phần nhân quả hội tụ khi |z| > |α| (ngoài đường tròn |α|).
  * Phần phản nhân quả hội tụ khi |z| < |b| (trong đường tròn |b|).

* **Giải thích biểu đồ:**
  * **Hình (a) — trường hợp |b| < |α|:** vùng "trong |b|" và vùng "ngoài |α|" **không chồng lên nhau** (ở giữa có một vành trắng). Không có z nào làm cả hai phần cùng hội tụ → slide ghi **"X(z) does not exist"** (biến đổi Z không tồn tại).
  * **Hình (b) — trường hợp |α| < |b|:** hai vùng chồng nhau thành **hình vành khăn** |α| < |z| < |b| → đây là ROC, X(z) tồn tại:

```
X(z) = 1 / (1 − α·z⁻¹)  −  1 / (1 − b·z⁻¹)          ROC:  |α| < |z| < |b|
```

---

### TRANG 8: BIẾN ĐỔI Z NGƯỢC (Figure 3.1.5)

* **Công thức trên slide:**

```
x(n) = (1 / (2π·j)) · ∮ (trên đường cong kín C)  X(z) · z mũ (n − 1) dz
```

  - x(n): tín hiệu cần tìm lại.
  - j: đơn vị ảo (j bình phương = −1).
  - ∮: tích phân trên một **đường cong kín** C (đi một vòng khép kín).
  - z mũ (n − 1): z lũy thừa (n − 1).
  - C: đường cong kín bao quanh gốc tọa độ và **nằm trong ROC**.

* **Giải thích biểu đồ:** mặt phẳng z với ROC là vành khăn r₂ < |z| < r₁ (gạch chéo). Đường tròn C có mũi tên chạy **ngược chiều kim đồng hồ**, nằm gọn trong vành khăn.

* **Thực tế:** Công thức tích phân này rất ít khi dùng trực tiếp khi làm bài. Người ta dùng các cách đơn giản hơn ở **trang 18**.

---

### TRANG 9: CÁC TÍNH CHẤT CỦA BIẾN ĐỔI Z

Slide chỉ liệt kê tên. Công thức dưới đây **bổ sung theo giáo trình Proakis**. Ký hiệu x(n) ⟷ X(z).

| Tính chất | Miền thời gian | Miền Z | Ý nghĩa |
|---|---|---|---|
| Tuyến tính (Linear) | a₁·x₁(n) + a₂·x₂(n) | a₁·X₁(z) + a₂·X₂(z) | Tổng tín hiệu → tổng biến đổi |
| Dịch thời gian (Time shifting) | x(n − k) | z⁻ᵏ · X(z) | Trễ k mẫu = nhân thêm z mũ (−k). Vì vậy z⁻¹ là "ô nhớ trễ 1 mẫu" |
| Co giãn trong miền Z (Scaling) | a lũy thừa n, nhân x(n) | X(z / a) | — |
| Đảo thời gian (Time reversal) | x(−n) | X(1 / z) | Lật tín hiệu → ROC cũng bị "lật" trong/ngoài |
| Đạo hàm trong miền Z (Differentiation) | n · x(n) | −z · (dX(z) / dz) | — |
| Tích chập (Convolution) | x₁(n) * x₂(n) | X₁(z) · X₂(z) | **Quan trọng nhất**: tích chập → phép nhân |
| Tương quan (Correlation) | rₓ₁ₓ₂(l) | X₁(z) · X₂(1 / z) | — |
| Nhân hai dãy (Multiplication) | x₁(n) · x₂(n) | (1 / 2πj) · ∮ X₁(v) · X₂(z / v) · v⁻¹ dv | — |
| Quan hệ Parseval | Σ x₁(n) · x₂*(n) | (1 / 2πj) · ∮ X₁(v) · X₂*(1 / v*) · v⁻¹ dv | Bảo toàn năng lượng (dấu * ở đây là liên hợp phức) |
| Định lý giá trị đầu (Initial Value) | x(0), với x(n) nhân quả | x(0) = giới hạn của X(z) khi z tiến tới ∞ | Biết ngay mẫu đầu tiên mà không cần biến đổi ngược |

---

### TRANG 10: ĐIỂM CỰC VÀ ĐIỂM KHÔNG (Poles and Zeros) — Figure 3.3.1

* **Công thức trên slide:** Hầu hết X(z) gặp trong môn học là **phân thức** (tử số chia mẫu số):

```
         B(z)     b₀ + b₁·z⁻¹ + ... + b(M)·z mũ (−M)
X(z) = ------ = --------------------------------------
         A(z)     a₀ + a₁·z⁻¹ + ... + a(N)·z mũ (−N)

          b₀                       (z − z₁)·(z − z₂)·...·(z − z(M))
     =  ----- · z mũ (N − M)  ·  -----------------------------------
          a₀                       (z − p₁)·(z − p₂)·...·(z − p(N))
```

  - B(z): đa thức tử số, có M + 1 hệ số b₀, b₁, ..., b(M).
  - A(z): đa thức mẫu số, có N + 1 hệ số a₀, a₁, ..., a(N).
  - z₁, z₂, ..., z(M): **điểm không** (zeros) — giá trị z làm **tử số bằng 0** → X(z) = 0. Vẽ bằng ký hiệu **vòng tròn nhỏ o**.
  - p₁, p₂, ..., p(N): **điểm cực** (poles) — giá trị z làm **mẫu số bằng 0** → X(z) tiến tới ∞. Vẽ bằng ký hiệu **dấu ×**.

* **So sánh đời thường:** Hãy tưởng tượng |X(z)| là một **tấm bạt căng** trên mặt phẳng z. Điểm cực là nơi có **cột chống** đẩy tấm bạt lên cao vô hạn; điểm không là nơi tấm bạt bị **đóng đinh** xuống sát đất.

* **Giải thích biểu đồ Figure 3.3.1** (tín hiệu x(n) = aⁿ · u(n)):
  * Theo giáo trình: X(z) = 1 / (1 − a·z⁻¹) = z / (z − a).
  * **Điểm không (o)** tại gốc z = 0 (tử số z = 0).
  * **Điểm cực (×)** tại z = a trên trục thực (mẫu số z − a = 0).
  * **ROC** (gạch chéo) là phần ngoài đường tròn bán kính |a|. Chú ý: **ROC không bao giờ chứa điểm cực**.

---

### TRANG 11: CỰC – KHÔNG CỦA TÍN HIỆU CÓ ĐỘ DÀI HỮU HẠN (Figure 3.3.2)

* **Tín hiệu:** x(n) = aⁿ với 0 ≤ n ≤ M − 1 (a > 0). Slide chọn M = 8 → tín hiệu chỉ có 8 mẫu.
* **Biến đổi Z** (theo giáo trình):

```
X(z) = Σ (n từ 0 đến M−1) aⁿ·z⁻ⁿ  =  (z mũ M − a mũ M) / ( z mũ (M−1) · (z − a) )
```

* **Giải thích biểu đồ:**
  * **Các vòng tròn o** nằm **cách đều nhau** trên đường tròn bán kính |z| = a: đó là các nghiệm của z mũ M = a mũ M, tức zₖ = a · e mũ (j·2π·k / M), k = 0, 1, ..., M − 1.
  * Điểm không tại z = a (k = 0) **bị triệt tiêu** với điểm cực tại z = a (cùng xuất hiện ở tử và mẫu nên rút gọn mất).
  * **Tại gốc z = 0:** có **M − 1 = 7 điểm cực trùng nhau** (mũi tên chỉ "M − 1 poles").
* **Ý nghĩa:** Tín hiệu có độ dài hữu hạn thì **chỉ có cực ở gốc** → ROC là cả mặt phẳng z (trừ z = 0). Đây chính là đặc điểm của bộ lọc **FIR** (sẽ học ở Bài 8).

---

### TRANG 12: CẶP CỰC PHỨC (Figure 3.3.3 — Example 3.3.3)

* **Giải thích biểu đồ** (mặt phẳng z):
  * **Hai điểm không:** z₁ tại gốc 0, z₂ trên trục thực tại vị trí r · cos(ω₀).
  * **Hai điểm cực:** p₁ = r · e mũ (j·ω₀) (nửa trên) và p₂ = r · e mũ (−j·ω₀) (nửa dưới). Hai cực này **đối xứng nhau qua trục thực** — gọi là **cặp cực liên hợp phức**.
  * Cả hai cực cách gốc một khoảng r, tạo với trục thực góc +ω₀ và −ω₀.
  * **ROC:** phần ngoài đường tròn bán kính r.
* **Theo giáo trình**, mẫu cực – không này ứng với tín hiệu (khi hệ số khuếch đại bằng 1):

```
x(n) = r lũy thừa n · cos(ω₀·n) · u(n)
```

  - r: quyết định tín hiệu tắt dần (r < 1) hay tăng dần (r > 1).
  - ω₀: tần số dao động của tín hiệu.
* **Ý nghĩa:** Cặp cực phức ⟷ tín hiệu **dao động** (lên xuống như sóng cos).

---

### TRANG 13: ĐỒ THỊ 3D CỦA |X(z)| (Figure 3.3.4)

* **Giải thích biểu đồ:**
  * **Hai trục nằm ngang** (mặt sàn): phần thực Re(z) và phần ảo Im(z) — chính là mặt phẳng z.
  * **Trục đứng:** độ lớn |X(z)|.
  * **Hình dạng:** một tấm lưới gần như phẳng, nhô lên **hai đỉnh nhọn cao vút** tại đúng vị trí **hai điểm cực**, và có chỗ **lõm sát xuống** tại các **điểm không**.
* **Ý nghĩa:** Đây chính là hình ảnh "tấm bạt với cột chống" ở trang 10. Nếu cắt tấm bạt dọc theo **đường tròn đơn vị** |z| = 1, ta được **phổ tần số** X(ω) — sẽ học ở Bài 5. Cực nằm càng gần đường tròn đơn vị thì phổ càng có đỉnh nhọn ở tần số tương ứng.

---

### TRANG 14: VỊ TRÍ CỰC ĐƠN (CỰC THỰC) QUYẾT ĐỊNH HÌNH DẠNG TÍN HIỆU (Figure 3.3.5)

Đây là trang **quan trọng nhất của bài**. Mỗi cặp hình gồm: bên trái là mặt phẳng z (đường tròn đơn vị bán kính 1, dấu × là vị trí cực), bên phải là tín hiệu nhân quả x(n) tương ứng (trục ngang n, trục đứng x(n)).

Tín hiệu có một cực thực tại z = a là x(n) = aⁿ · u(n).

| Vị trí cực (a) | Hình dạng x(n) | Ví dụ tự giả sử |
|---|---|---|
| Trong đường tròn, phía dương (0 < a < 1) | **Tắt dần**, luôn dương | a = 0.8: 1; 0.8; 0.64; ... |
| Trong đường tròn, phía âm (−1 < a < 0) | **Tắt dần, đổi dấu** liên tục | a = −0.8: 1; −0.8; 0.64; ... |
| Ngay trên đường tròn tại z = 1 | **Không đổi**, mãi bằng 1 (chính là u(n)) | 1; 1; 1; ... |
| Ngay trên đường tròn tại z = −1 | **Đổi dấu đều**, biên độ không đổi | 1; −1; 1; −1; ... |
| Ngoài đường tròn, phía dương (a > 1) | **Tăng dần** lên vô hạn | a = 1.2: 1; 1.2; 1.44; ... |
| Ngoài đường tròn, phía âm (a < −1) | **Tăng dần, đổi dấu** | a = −1.2: 1; −1.2; 1.44; ... |

**Quy luật:**
- Cực **trong** đường tròn đơn vị → tín hiệu **tắt dần** → hệ thống **ổn định**.
- Cực **ngoài** đường tròn đơn vị → tín hiệu **bùng nổ** → hệ thống **không ổn định**.
- Cực **phía âm** của trục thực → tín hiệu **đổi dấu** sau mỗi mẫu (dao động tần số cao nhất).

---

### TRANG 15: CỰC KÉP (CỰC BỘI 2) — Figure 3.3.6

* **Cực kép** (m = 2): hai cực trùng nhau tại cùng một vị trí z = a. Theo giáo trình, tín hiệu tương ứng có dạng n · aⁿ · u(n) — có thêm thừa số **n** tăng dần.

* **Giải thích biểu đồ (6 cặp hình, đọc giống trang 14):**
  * **Cực kép trong đường tròn, phía dương:** tín hiệu **tăng lên trước** (do thừa số n) rồi mới **tắt dần** (do aⁿ nhỏ dần) → hình "quả đồi".
  * **Cực kép trong đường tròn, phía âm:** giống trên nhưng đổi dấu liên tục.
  * **Cực kép ngay tại z = 1:** tín hiệu **tăng tuyến tính** mãi mãi (như một bậc thang đi lên).
  * **Cực kép ngay tại z = −1:** tăng tuyến tính và đổi dấu.
  * **Cực kép ngoài đường tròn:** tăng vọt rất nhanh.

* **Bài học:** Cực **đơn** nằm trên đường tròn đơn vị cho tín hiệu có biên độ không đổi, nhưng cực **kép** nằm trên đường tròn đơn vị lại cho tín hiệu **tăng không giới hạn** → **không ổn định**.

---

### TRANG 16: CẶP CỰC PHỨC LIÊN HỢP → TÍN HIỆU DAO ĐỘNG (Figure 3.3.7)

* Mỗi hàng: bên trái là mặt phẳng z với **cặp cực** tại r · e mũ (±j·ω₀) (hai dấu × đối xứng qua trục thực, cách gốc khoảng r, góc ω₀); bên phải là tín hiệu x(n).
* **Đường nét đứt** bên phải là **đường bao** (envelope) có dạng ± rⁿ — giới hạn biên độ của dao động.

| Hàng | Vị trí cặp cực | Hình dạng x(n) |
|---|---|---|
| Trên | Trong đường tròn (r < 1) | **Dao động tắt dần** — đường bao co dần lại như tiếng chuông ngân nhỏ dần |
| Giữa | Trên đường tròn (r = 1) | **Dao động đều**, biên độ không đổi (đường bao nằm ngang) |
| Dưới | Ngoài đường tròn (r > 1) | **Dao động bùng nổ** — đường bao loe rộng ra |

* **Ý nghĩa:** Bán kính r quyết định **tắt dần hay bùng nổ**; góc ω₀ quyết định **dao động nhanh hay chậm**.

---

### TRANG 17: CẶP CỰC PHỨC KÉP TRÊN ĐƯỜNG TRÒN ĐƠN VỊ (Figure 3.3.8)

* **Giải thích biểu đồ:**
  * **Bên trái:** cặp cực phức nằm ngay trên đường tròn đơn vị, mỗi cực là cực kép (ghi m = 2), góc ω₀.
  * **Bên phải:** tín hiệu dao động với **đường bao là hai đường thẳng loe ra** (hình chữ V nằm ngang) → biên độ tăng tuyến tính theo n.
* **Bài học:** Giống trang 15 — cực **bội** trên đường tròn đơn vị luôn làm tín hiệu **tăng không giới hạn** → **không ổn định**.

---

### TRANG 18: CÁC PHƯƠNG PHÁP TÌM BIẾN ĐỔI Z NGƯỢC

Thay vì dùng tích phân đường ở trang 8, người ta dùng 3 cách dễ hơn:

1. **Khai triển chuỗi lũy thừa** (Power Series Expansion): chia đa thức (chia dài) để viết X(z) thành dạng x(0) + x(1)·z⁻¹ + x(2)·z⁻² + ... rồi **đọc trực tiếp** các hệ số. Dễ hiểu nhưng chỉ tìm được vài mẫu đầu, không ra công thức tổng quát.
2. **Phân tích thành phân thức tối giản** (Partial-Fraction Expansion): tách X(z) thành tổng các phân thức đơn giản dạng A / (1 − p·z⁻¹), mỗi phân thức tra bảng ra ngay một tín hiệu dạng pⁿ · u(n). **Đây là cách hay dùng nhất khi làm bài.**
3. **Phân rã biến đổi Z hữu tỉ** (Decomposition of Rational z-Transforms): tách X(z) thành tổng (hoặc tích) các khối bậc 1 và bậc 2 — dùng khi thiết kế cấu trúc mạch bộ lọc.

* **Ví dụ tự giả sử để minh họa** cách 2:

```
X(z) = 1 / ( (1 − 0.5·z⁻¹) · (1 − 0.25·z⁻¹) ),   ROC: |z| > 0.5

Tách được:  X(z) = 2 / (1 − 0.5·z⁻¹)  −  1 / (1 − 0.25·z⁻¹)

Tra bảng:   x(n) = [ 2 · (0.5)ⁿ − (0.25)ⁿ ] · u(n)
```

  Kiểm tra: x(0) = 2 − 1 = 1; x(1) = 1 − 0.25 = 0.75.

---

### TRANG 19: PHÂN TÍCH HỆ THỐNG LTI TRONG MIỀN Z

Nhắc lại Bài 2: hệ **LTI** (tuyến tính, bất biến theo thời gian) có đầu ra y(n) = x(n) * h(n), với h(n) là đáp ứng xung. Chuyển sang miền Z:

```
Y(z) = H(z) · X(z)          →          H(z) = Y(z) / X(z)
```

  - H(z): **hàm hệ thống** (system function) = biến đổi Z của đáp ứng xung h(n).
  - X(z), Y(z): biến đổi Z của đầu vào và đầu ra.

Slide liệt kê 6 chủ đề (nội dung giải thích bổ sung theo giáo trình):

1. **Đáp ứng của hệ có hàm hệ thống hữu tỉ:** đầu ra gồm 2 phần — **đáp ứng tự nhiên** (do cực của H(z), là "tính cách" của hệ) và **đáp ứng cưỡng bức** (do cực của X(z), là "dấu vết" của tín hiệu vào).
2. **Đáp ứng quá độ và xác lập** (Transient and Steady-State): phần quá độ tắt dần theo thời gian (nếu hệ ổn định), còn lại phần xác lập kéo dài mãi.
3. **Tính nhân quả và ổn định** (Causality and Stability):
   - Hệ **nhân quả** ⟺ ROC của H(z) là phần **ngoài** đường tròn đi qua cực xa gốc nhất.
   - Hệ **ổn định** ⟺ ROC của H(z) **chứa đường tròn đơn vị** |z| = 1.
   - Hệ **vừa nhân quả vừa ổn định** ⟺ **tất cả các cực nằm bên trong đường tròn đơn vị**. ← *Câu này rất hay ra thi.*
4. **Triệt tiêu cực – không** (Pole-Zero Cancellations): nếu một điểm không trùng vị trí một điểm cực thì hai cái rút gọn mất (như trang 11).
5. **Cực bội và tính ổn định** (Multiple-Order Poles): cực bội trên đường tròn đơn vị → không ổn định (trang 15, 17).
6. **Ổn định của hệ bậc hai** (Second-Order Systems): xét hệ

```
H(z) = b₀ / (1 + a₁·z⁻¹ + a₂·z⁻²)
```

   Có 3 trường hợp tùy theo hai cực p₁, p₂ — minh họa ở trang 20, 21, 22. Theo giáo trình, hệ ổn định khi |a₂| < 1 và |a₁| < 1 + a₂ (gọi là **tam giác ổn định**).

---

### TRANG 20: HỆ BẬC HAI — HAI CỰC THỰC PHÂN BIỆT (Figure 3.5.2)

* **Công thức trên slide** (p₁ = 0.5, p₂ = 0.75):

```
h(n) = [ 1 / (p₁ − p₂) ] · [ p₁ mũ (n+1)  −  p₂ mũ (n+1) ] · u(n)
```

  - p₁, p₂: hai cực thực khác nhau, đều nằm trong đường tròn đơn vị.

* **Thay số kiểm tra:** h(0) = (0.5 − 0.75) / (−0.25) = 1; h(1) = (0.25 − 0.5625) / (−0.25) = 1.25.
* **Giải thích biểu đồ:** trục ngang n từ 0 đến 50, trục đứng h(n) từ 0 đến 2. Que bắt đầu ở 1, nhích lên khoảng 1.25 tại n = 1, sau đó **giảm đều và tắt hẳn** trước khoảng n = 20. **Không đổi dấu, không dao động.**
* **Ý nghĩa:** Hai cực thực trong đường tròn → hệ ổn định, đáp ứng tắt dần êm (giống giảm xóc ô tô tốt: xe bị xóc rồi êm lại ngay, không nhún nhảy).

---

### TRANG 21: HỆ BẬC HAI — CỰC THỰC KÉP (Figure 3.5.3)

* **Công thức trên slide** (p = 3/4 = 0.75):

```
h(n) = (n + 1) · pⁿ · u(n)
```

* **Thay số kiểm tra:** h(0) = 1; h(1) = 2 · 0.75 = 1.5; h(2) = 3 · 0.5625 ≈ 1.69; h(3) = 4 · 0.421875 ≈ 1.69.
* **Giải thích biểu đồ:** trục ngang n từ 0 đến 50, trục đứng h(n). Đỉnh cao nhất khoảng 1.69 tại n = 2 và 3, rồi giảm dần và tắt khoảng n = 30. Đây là hình "quả đồi" — đúng như trang 15 (cực kép trong đường tròn).
* **Ý nghĩa:** Vẫn ổn định (vì 0.75 < 1), nhưng tắt chậm hơn trường hợp hai cực phân biệt.

---

### TRANG 22: HỆ BẬC HAI — CẶP CỰC PHỨC LIÊN HỢP (Figure 3.5.4)

* **Công thức trên slide** (b₀ = 1, ω₀ = π/4, r = 0.9):

```
h(n) = [ b₀ · rⁿ / sin(ω₀) ] · sin( (n + 1)·ω₀ ) · u(n)
```

  - r = 0.9: khoảng cách từ cực tới gốc (nằm trong đường tròn đơn vị).
  - ω₀ = π/4: góc của cực → tần số dao động.

* **Thay số kiểm tra:** h(1) = 0.9 / 0.707 · sin(π/2) ≈ 1.27; h(2) = 0.81 / 0.707 · sin(3π/4) = 0.81; h(3) = 0 (vì sin(π) = 0).
* **Giải thích biểu đồ:** trục ngang n từ 0 đến 50, trục đứng h(n) từ −1.2 đến 1.2. Tín hiệu **dao động lên xuống** qua trục 0, cứ 4 mẫu lại đi qua 0 một lần (tại n = 3, 7, 11, ...) — tức một chu kỳ dao động là 8 mẫu, vì ω₀ = π/4 = 2π / 8. Biên độ **nhỏ dần** theo 0.9 lũy thừa n, gần như tắt hẳn ở n = 50.
* **Ý nghĩa:** Cặp cực phức trong đường tròn → **dao động tắt dần** (giống giảm xóc ô tô yếu: xe nhún lên nhún xuống vài lần rồi mới êm). Khớp với hàng trên của trang 16.

---

# PHẦN 3: BẢNG TÓM TẮT

| Khái niệm | Ghi nhớ |
|---|---|
| Biến đổi Z | X(z) = Σ x(n) · z⁻ⁿ — biến tích chập thành phép nhân |
| ROC | Tập các z làm tổng hội tụ. Phải luôn ghi kèm X(z) |
| Nhân quả | ROC ở ngoài đường tròn đi qua cực xa nhất |
| Phản nhân quả | ROC ở trong đường tròn |
| Điểm không (o) | Tử số = 0 |
| Điểm cực (×) | Mẫu số = 0; ROC không chứa cực |
| Cực trong đường tròn đơn vị | Tín hiệu tắt dần → ổn định |
| Cực trên đường tròn (cực đơn) | Biên độ không đổi |
| Cực trên đường tròn (cực bội) hoặc ngoài đường tròn | Tăng không giới hạn → không ổn định |
| Cặp cực phức | Tín hiệu dao động; r quyết định tắt/bùng, ω₀ quyết định tần số |
| Hệ nhân quả và ổn định | **Tất cả cực nằm trong đường tròn đơn vị** |
| Biến đổi ngược | Thường dùng phân thức tối giản rồi tra bảng |

---

# PHẦN 4: CÂU HỎI TỰ KIỂM TRA

1. Tại sao hai tín hiệu αⁿ · u(n) và −αⁿ · u(−n − 1) có cùng công thức X(z) mà vẫn khác nhau?
2. Tín hiệu có độ dài hữu hạn thì ROC là vùng nào?
3. Một hệ nhân quả có hai cực tại z = 0.5 và z = 1.2. Hệ có ổn định không? Vì sao?
4. Cực đơn tại z = −1 cho tín hiệu có hình dạng ra sao?
5. Trong Figure 3.5.4, nếu đổi r = 0.9 thành r = 1.1 thì đồ thị h(n) thay đổi thế nào?

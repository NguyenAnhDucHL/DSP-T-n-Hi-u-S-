# TỔNG QUAN BÀI 5 (DGT501): PHÂN TÍCH TẦN SỐ CỦA TÍN HIỆU
## Frequency Analysis of Signals

* **Tài liệu nguồn:** `DGT501/5_Frequency Analysis of Signals.pdf` — giảng viên Phan Duy Hùng.
* **Quy ước:** Công thức viết bằng ký tự thường, không dùng mã LaTeX. Mỗi công thức có giải thích ký hiệu bên dưới.

---

# PHẦN 1: BÀI 5 NÓI VỀ CÁI GÌ?

Giống như **lăng kính** tách ánh sáng trắng thành 7 màu cầu vồng, phép phân tích Fourier tách một tín hiệu thành **các sóng sin / cos có tần số khác nhau**. Nhìn tín hiệu theo tần số (gọi là **phổ**) giúp ta biết tín hiệu chứa những "màu" tần số nào và mạnh yếu ra sao — đây là nền tảng để thiết kế bộ lọc ở Bài 8, Bài 9.

Bài 5 gồm 6 khối kiến thức:
1. Phân tích tần số cho tín hiệu **liên tục** (CTFS, CTFT).
2. Phân tích tần số cho tín hiệu **rời rạc** (DTFS, DTFT).
3. Mối liên hệ giữa biến đổi Fourier và biến đổi Z (Bài 4).
4. Dải thông và phân loại tín hiệu thông thấp / thông cao / thông dải.
5. Bảng tổng kết 4 công cụ Fourier.
6. Các tính chất và định lý của biến đổi Fourier.

---

# PHẦN 2: TÍN HIỆU LIÊN TỤC

### 2.1. Chuỗi Fourier liên tục (CTFS) — cho tín hiệu liên tục, tuần hoàn

```
Tổng hợp:   x(t) = Σ (k chạy từ −∞ đến +∞)  cₖ · e mũ (j·2π·k·F₀·t)

Phân tích:  cₖ = (1 / Tₚ) · ∫ (t chạy trong một chu kỳ Tₚ)  x(t) · e mũ (−j·2π·k·F₀·t) dt
```

- x(t): tín hiệu liên tục theo thời gian t.
- Tₚ: chu kỳ của tín hiệu — cứ sau Tₚ giây tín hiệu lặp lại y hệt.
- F₀ = 1 / Tₚ: tần số cơ bản.
- k: số thứ tự sóng hài (k = 0, ±1, ±2, ...). Sóng hài thứ k có tần số k·F₀.
- cₖ: hệ số Fourier thứ k — cho biết sóng hài thứ k mạnh bao nhiêu.
- e mũ (j·2π·k·F₀·t): sóng xoay phức có tần số k·F₀ (bản chất là cos + j·sin).

**Kết quả:** phổ là các **vạch rời rạc** cách nhau đúng F₀ (phổ vạch).

**Công suất (định lý Parseval cho tín hiệu tuần hoàn):**

```
Pₓ = (1 / Tₚ) · ∫ (trong một chu kỳ) |x(t)|² dt  =  Σ (k từ −∞ đến +∞) |cₖ|²
```

- Pₓ: công suất trung bình của tín hiệu. Có thể tính ở miền thời gian hoặc cộng bình phương độ lớn các vạch phổ — hai cách cho cùng kết quả.

### 2.2. Biến đổi Fourier liên tục (CTFT) — cho tín hiệu liên tục, không tuần hoàn

Ý tưởng: coi tín hiệu không tuần hoàn như tín hiệu tuần hoàn có chu kỳ Tₚ **dài vô hạn** (Tₚ tiến tới ∞). Khi đó khoảng cách giữa các vạch F₀ = 1 / Tₚ tiến về 0, các vạch dồn sát vào nhau thành **phổ liên tục**.

```
Thuận:  X(F) = ∫ (t từ −∞ đến +∞)  x(t) · e mũ (−j·2π·F·t) dt

Ngược:  x(t) = ∫ (F từ −∞ đến +∞)  X(F) · e mũ (j·2π·F·t) dF
```

- X(F): phổ liên tục của tín hiệu tại tần số F.

**Năng lượng (Parseval):**

```
Eₓ = ∫ (t từ −∞ đến +∞) |x(t)|² dt  =  ∫ (F từ −∞ đến +∞) |X(F)|² dF
```

- |X(F)|²: phổ mật độ năng lượng — năng lượng phân bố theo tần số.

### 2.3. Ví dụ kinh điển: xung chữ nhật

Xung chữ nhật (cao A, rộng τ) cho phổ có dạng hàm **sinc**:

```
X(F) = A · τ · sin(π·F·τ) / (π·F·τ)
```

- Đỉnh lớn nhất tại F = 0, sau đó dao động tắt dần, bằng 0 tại F = ±1/τ, ±2/τ, ...
- Xung càng hẹp (τ nhỏ) thì phổ càng trải rộng — thời gian và tần số "co giãn ngược nhau".

---

# PHẦN 3: TÍN HIỆU RỜI RẠC

### 3.1. Chuỗi Fourier rời rạc (DTFS) — cho tín hiệu rời rạc, tuần hoàn chu kỳ N

```
Tổng hợp:   x(n) = Σ (k chạy từ 0 đến N−1)  cₖ · e mũ (j·2π·k·n / N)

Phân tích:  cₖ = (1 / N) · Σ (n chạy từ 0 đến N−1)  x(n) · e mũ (−j·2π·k·n / N)
```

- x(n): giá trị tín hiệu tại mẫu thứ n (n là số nguyên).
- N: chu kỳ — số mẫu trong một chu kỳ.
- Chỉ cần N hệ số c₀, c₁, ..., c(N−1); phổ **rời rạc và tuần hoàn chu kỳ N** (c(k + N) = cₖ).

### 3.2. Biến đổi Fourier rời rạc theo thời gian (DTFT) — cho tín hiệu rời rạc, không tuần hoàn

```
Thuận:  X(ω) = Σ (n chạy từ −∞ đến +∞)  x(n) · e mũ (−j·ω·n)

Ngược:  x(n) = (1 / 2π) · ∫ (ω chạy từ −π đến π)  X(ω) · e mũ (j·ω·n) dω
```

- ω: tần số số (đơn vị radian / mẫu).
- X(ω): phổ **liên tục** theo ω và **tuần hoàn chu kỳ 2π** — nên chỉ cần xét ω từ −π đến π.

**Năng lượng (Parseval):**

```
Eₓ = Σ (n từ −∞ đến +∞) |x(n)|²  =  (1 / 2π) · ∫ (ω từ −π đến π) |X(ω)|² dω
```

### 3.3. Hiện tượng Gibbs

Khi chỉ cộng một số hữu hạn thành phần Fourier để dựng lại tín hiệu có bước nhảy đột ngột (ví dụ xung vuông), tại mép bước nhảy luôn xuất hiện **gợn sóng vọt lố** (khoảng 9%). Lấy thêm nhiều thành phần thì gợn sóng hẹp lại nhưng **không biến mất**.

---

# PHẦN 4: LIÊN HỆ VỚI BIẾN ĐỔI Z (BÀI 4)

```
X(ω) = X(z)   khi thay   z = e mũ (j·ω)
```

- Biến đổi Z: X(z) = Σ (n từ −∞ đến +∞) x(n) · z⁻ⁿ, với z là số phức bất kỳ.
- Khi chọn z = e mũ (j·ω), tức z nằm trên **đường tròn đơn vị** (|z| = 1), biến đổi Z trở thành DTFT.
- Đi một vòng quanh đường tròn đơn vị (ω từ −π đến π) chính là quét hết dải tần số.
- Điều kiện: đường tròn đơn vị phải nằm trong miền hội tụ (ROC) của X(z).

---

# PHẦN 5: DẢI THÔNG VÀ PHÂN LOẠI TÍN HIỆU

| Loại tín hiệu | Năng lượng phổ tập trung ở đâu | Ví dụ |
|---|---|---|
| Thông thấp (low-pass) | Quanh ω = 0 | Tín hiệu biến đổi chậm, giọng trầm |
| Thông cao (high-pass) | Quanh ω = ±π | Tín hiệu đổi dấu liên tục, nhiễu rè |
| Thông dải (band-pass) | Một dải ở giữa, quanh ±ω₀ | Sóng radio đã điều chế |

- **Dải thông (bandwidth):** độ rộng của dải tần số chứa phần lớn năng lượng tín hiệu.

---

# PHẦN 6: BẢNG TỔNG KẾT 4 CÔNG CỤ FOURIER

| Công cụ | Miền thời gian | Miền tần số (phổ) |
|---|---|---|
| CTFS | Liên tục, tuần hoàn | Rời rạc, không tuần hoàn |
| CTFT | Liên tục, không tuần hoàn | Liên tục, không tuần hoàn |
| DTFS | Rời rạc, tuần hoàn | Rời rạc, tuần hoàn |
| DTFT | Rời rạc, không tuần hoàn | Liên tục, tuần hoàn (chu kỳ 2π) |

**Quy luật đối ngẫu cần nhớ:**
- **Tuần hoàn** ở miền này ⟷ **rời rạc** ở miền kia.
- **Không tuần hoàn** ở miền này ⟷ **liên tục** ở miền kia.

---

# PHẦN 7: CÁC TÍNH CHẤT VÀ ĐỊNH LÝ CỦA DTFT

Ký hiệu: x(n) ⟷ X(ω) nghĩa là "X(ω) là biến đổi Fourier của x(n)".

| Định lý | Miền thời gian | Miền tần số | Ý nghĩa |
|---|---|---|---|
| Tuyến tính | a·x₁(n) + b·x₂(n) | a·X₁(ω) + b·X₂(ω) | Tổng tín hiệu thì tổng phổ |
| Dịch thời gian | x(n − k) | e mũ (−j·ω·k) · X(ω) | Trễ k mẫu chỉ đổi pha, độ lớn phổ giữ nguyên |
| Đảo thời gian | x(−n) | X(−ω) | Lật tín hiệu thì lật phổ |
| Dịch tần số | e mũ (j·ω₀·n) · x(n) | X(ω − ω₀) | Nhân sóng xoay thì phổ trượt đi ω₀ |
| Tích chập | x₁(n) * x₂(n) | X₁(ω) · X₂(ω) | Tích chập khó → phép nhân dễ (cơ sở thiết kế bộ lọc) |
| Điều chế | x(n) · cos(ω₀·n) | ½ · [X(ω + ω₀) + X(ω − ω₀)] | Phổ bị tách làm đôi, dời sang ±ω₀ |
| Tương quan | rₓ₁ₓ₂(l) | X₁(ω) · X₂(−ω) | — |
| Wiener–Khinchin | rₓₓ(l) (tự tương quan) | |X(ω)|² | Phổ năng lượng là biến đổi Fourier của hàm tự tương quan |
| Parseval | Σ \|x(n)\|² | (1 / 2π) · ∫ (từ −π đến π) \|X(ω)\|² dω | Năng lượng bảo toàn giữa hai miền |
| Cửa sổ (nhân hai tín hiệu) | x₁(n) · x₂(n) | (1 / 2π) · ∫ (từ −π đến π) X₁(λ) · X₂(ω − λ) dλ | Nhân ở miền thời gian → tích chập ở miền tần số |

**Tính chất đối xứng (tín hiệu thực x(n)):**
- |X(ω)| là hàm chẵn: |X(−ω)| = |X(ω)|.
- Pha của X(ω) là hàm lẻ.
- Vì vậy chỉ cần vẽ phổ trong đoạn ω từ 0 đến π là đủ.

---

# PHẦN 8: CÂU HỎI TỰ KIỂM TRA

1. Vì sao phổ của tín hiệu tuần hoàn lại là các vạch rời rạc?
2. Phổ DTFT tuần hoàn với chu kỳ bao nhiêu? Vì sao chỉ cần xét ω từ −π đến π?
3. Thay z bằng gì vào X(z) để được X(ω)? Điều kiện để phép thay này hợp lệ là gì?
4. Trễ tín hiệu đi 3 mẫu thì độ lớn phổ |X(ω)| có thay đổi không?
5. Vì sao định lý tích chập lại quan trọng khi thiết kế bộ lọc số?

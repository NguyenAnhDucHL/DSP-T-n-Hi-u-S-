# DGT501 — Quy Tắc Viết Công Thức Toán (BẮT BUỘC)

Người học **không đọc được mã LaTeX**. Các chuỗi như `$T_p$`, `$\omega$`, `$a^n$`, `$$\sum ...$$` hiện ra thành ký tự rác, rất khó nhìn.
Mọi câu trả lời trong chat và mọi file `.md` đều phải tuân thủ quy tắc dưới đây.

---

## 1. Những thứ TUYỆT ĐỐI CẤM

- Dấu đô-la `$...$` và `$$...$$` (kể cả khi chỉ bọc một chữ cái như `$n$`).
- Mọi lệnh có dấu gạch chéo ngược: `\frac`, `\omega`, `\pi`, `\sum`, `\int`, `\infty`, `\delta`, `\mathcal`, `\cdot`, `\longleftrightarrow`, `\Big|`, `\text{}`...
- Dấu `^` để viết lũy thừa (`a^n`, `z^-1`, `e^(jw)`).
- Dấu `_` để viết chỉ số dưới (`T_p`, `x_1`, `omega_0`).

## 2. Bảng ký tự thay thế

| Ý nghĩa | Viết là |
|---|---|
| Chữ Hy Lạp | ω (omega), Ω, π, δ (delta), θ, φ, α, β, λ, σ |
| Tổng | Σ |
| Tích phân | ∫ |
| Vô cùng | ∞, −∞, +∞ |
| So sánh | ≤ ≥ ≠ ≈ |
| Nhân | · hoặc chữ "nhân" |
| Chia / phân số | a / b, hoặc (tử số) / (mẫu số) |
| Căn | √ |
| Cặp biến đổi | ⟷ |
| Trị tuyệt đối | \|X(ω)\| |
| Chỉ số dưới | ₀ ₁ ₂ ₃ ₖ ₙ ₚ ₘ → Tₚ, x₁(n), ω₀, F₀, cₖ |
| Lũy thừa đơn giản | ² ³ ⁻¹ ⁻ⁿ → x², z⁻¹, z⁻ⁿ |
| Lũy thừa phức tạp | viết chữ "mũ" kèm ngoặc → e mũ (−j·ω·n), a lũy thừa n |

## 3. Cách trình bày một công thức

**Bước 1 — Viết công thức trong khối code** để các ký hiệu thẳng hàng:

```
X(ω) = Σ (n chạy từ −∞ đến +∞)  x(n) · e mũ (−j·ω·n)
```

**Bước 2 — Giải thích TỪNG ký hiệu bằng lời** ngay bên dưới:

- X(ω): phổ của tín hiệu, cho biết tín hiệu chứa bao nhiêu thành phần ở tần số ω.
- x(n): giá trị của tín hiệu tại mẫu thứ n.
- e mũ (−j·ω·n): sóng xoay phức có tần số ω, dùng làm "thước đo" để dò xem tín hiệu có tần số ω hay không.
- Σ: cộng dồn tất cả các mẫu từ n = −∞ đến n = +∞.

**Bước 3 — Đọc thành câu tiếng Việt:**
"Phổ X tại tần số ω bằng tổng của x(n) nhân với e mũ (−j·ω·n), với n chạy từ âm vô cùng đến dương vô cùng."

## 4. Ví dụ đúng / sai

| ❌ Sai | ✅ Đúng |
|---|---|
| chu kỳ `$T_p$` | chu kỳ Tₚ |
| `$T_p \to \infty$` | Tₚ tiến tới ∞ |
| `$X(\omega) = X(z)\Big|_{z = e^{j\omega}}$` | X(ω) = X(z) khi thay z = e mũ (j·ω) |
| `$\frac{\sin \phi}{\phi}$` | sin(φ) / φ |
| `$x_1(n) * x_2(n) \longleftrightarrow X_1(\omega) \cdot X_2(\omega)$` | x₁(n) * x₂(n) ⟷ X₁(ω) · X₂(ω) |
| `$E_x = \sum |x(n)|^2$` | Eₓ = Σ \|x(n)\|² |
| `$h(n) = \mathcal{T}[\delta(n)]$` | h(n) = T[ δ(n) ] (đáp ứng của hệ thống khi đầu vào là xung δ(n)) |

## 5. Tự kiểm tra trước khi gửi

Trước khi gửi câu trả lời hoặc lưu file, rà lại toàn bộ văn bản:
- Còn ký tự `$` nào không? → Xóa.
- Còn dấu `\` đứng trước chữ cái nào không? → Thay bằng ký tự Unicode.
- Còn `^` hoặc `_` dùng cho toán không? → Thay bằng ký tự mũ / chỉ số dưới Unicode hoặc viết bằng chữ.

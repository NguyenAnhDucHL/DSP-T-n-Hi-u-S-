---
name: dgt-skill-explain-lecture
description: Hướng dẫn đọc slide PDF trong thư mục DGT501 và viết file giải thích chi tiết từng trang, từng biểu đồ, từng công thức bằng tiếng Việt, không dùng ký hiệu LaTeX.
---

# Skill: Giải thích một bài giảng DGT501

## Khi nào dùng
- Người học hỏi "bài X nói về gì", "giải thích từng trang", "biểu đồ này là gì", "công thức này nghĩa là gì".

## Các bước

1. **Đọc slide gốc** bằng `view_file` với đường dẫn tuyệt đối tới file PDF trong `tailieu/DGT501/`.
   - Nếu cần đối chiếu sâu hơn, tra chương tương ứng trong `Digital Signal Processing International Edition_Textbook.pdf`.
2. **Lập dàn ý tổng quan** (3–6 khối kiến thức chính của bài).
3. **Đi lần lượt từng trang**, với mỗi trang:
   - Tiêu đề: `### TRANG X: <TÊN NỘI DUNG>`
   - **Nội dung lý thuyết:** diễn giải bằng lời.
   - **Công thức:** đặt trong khối code, viết bằng ký tự Unicode, sau đó giải thích từng ký hiệu.
   - **Giải thích biểu đồ:** trục ngang, trục đứng, hình dạng, ý nghĩa.
   - **Ý nghĩa thực tế:** ví dụ đời thường.
4. **Kết bài:** bảng tóm tắt + 3–5 câu hỏi tự kiểm tra.
5. **Lưu file** trong thư mục `tailieu/` theo tên `tailieu/Giai_Thich_Chi_Tiet_Bai_<số>_DGT501.md`.
6. **Tự kiểm tra ký hiệu** trước khi lưu: chạy lệnh tìm ký tự cấm

   ```
   grep -nE '\$|\\[a-zA-Z]+|\^|[A-Za-z]_[A-Za-z0-9{]' <tên_file>.md
   ```

   Nếu có kết quả (ngoại trừ dòng lệnh grep này hoặc tên file có dấu gạch dưới) → sửa lại theo [dgt-rule-math-notation.md](../../rules/dgt-rule-math-notation.md).

## Mẫu một mục trang

```markdown
### TRANG 10: CHUỖI FOURIER CHO TÍN HIỆU LIÊN TỤC TUẦN HOÀN

* **Nội dung lý thuyết:** Một tín hiệu lặp lại sau mỗi chu kỳ Tₚ có thể tách thành tổng của các sóng sin/cos có tần số F₀, 2F₀, 3F₀...

* **Công thức:**

      x(t) = Σ (k chạy từ −∞ đến +∞)  cₖ · e mũ (j·2π·k·F₀·t)

  - x(t): tín hiệu liên tục theo thời gian t.
  - Tₚ: chu kỳ của tín hiệu (sau Tₚ giây tín hiệu lặp lại y hệt).
  - F₀ = 1 / Tₚ: tần số cơ bản.
  - cₖ: hệ số Fourier thứ k, cho biết độ mạnh của sóng hài thứ k.

* **Giải thích biểu đồ:** Trục ngang là tần số F, trục đứng là độ lớn |cₖ|. Phổ gồm các vạch rời rạc cách nhau đúng F₀.
```

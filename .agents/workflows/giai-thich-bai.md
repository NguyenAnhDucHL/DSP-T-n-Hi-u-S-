---
description: Quy trình giải thích chi tiết một bài giảng DGT501 (từng trang, từng biểu đồ, từng công thức) và xuất ra file .md.
---

# Workflow: /giai-thich-bai

1. Xác định số bài người học muốn (1, 2, 4, 5, 6, 7, 8, 9 — **không có bài 3**). Nếu chưa rõ thì hỏi lại.
2. Đọc skill [explain-lecture](../skills/explain-lecture/SKILL.md) và quy tắc [dgt-rule-math-notation.md](../rules/dgt-rule-math-notation.md).
3. Mở file PDF tương ứng trong `tailieu/DGT501/` bằng `view_file`.
4. Viết file `tailieu/Giai_Thich_Chi_Tiet_Bai_<số>_DGT501.md` theo mẫu của skill.
5. Chạy lệnh grep tự kiểm tra ký tự cấm (`$`, `\`, `^`, `_` trong công thức) và sửa hết.
6. Trong chat chỉ gửi: đường dẫn file + tóm tắt 3–5 dòng nội dung chính. Không đổ toàn bộ nội dung ra chat.

# HỒ SƠ TỔNG HỢP: NGƯỜI 1 (SLIDE 1 – 5), BIẾN ĐỔI STFT VÀ BẢN ĐỒ NHIỆT SPECTROGRAM
**Môn học:** DGT501 — Xử lý tín hiệu số (Digital Signal Processing)  
**Đề tài:** Nhận dạng lực đẩy UAV bằng phân tích Spectrogram (Paper 27 – MDPI Automation 2021)  
**Phân công:** Người 1 (Slide 1 đến 5 — Thời lượng: 7 đến 8 phút)

---

## 📁 DANH MỤC TÀI LIỆU TRONG THƯ MỤC NÀY

1. **[01_Kich_Ban_Thuyet_Trinh_Slide_1_5.md](01_Kich_Ban_Thuyet_Trinh_Slide_1_5.md):**
   * Kịch bản thuyết trình chi tiết từng slide (Slide 1 đến Slide 5) dành riêng cho Người 1.
   * Phân bổ thời lượng chuẩn (7–8 phút), lời thoại học thuật mạch lạc và lời chuyển tiếp sang Người 2.
2. **[02_Chuyen_De_STFT_Va_Spectrogram.md](02_Chuyen_De_STFT_Va_Spectrogram.md):**
   * Giải thích chuyên sâu về bản chất của Spectrogram (Bản đồ nhiệt 3 chiều: Thời gian – Tần số – Năng lượng).
   * So sánh sự khác nhau giữa dạng lý thuyết LIÊN TỤC (Continuous - CTFT) và dạng RỜI RẠC trong máy tính (Discrete - DFT ở Slide 2).
   * Phân tích từ Slide 1 đến Slide 30 trong bài giảng lý thuyết `ShortTimeFourierTransform.pdf`.
3. **[03_He_Thong_Cac_Phep_Bien_Doi_Fourier.md](03_He_Thong_Cac_Phep_Bien_Doi_Fourier.md):**
   * Toàn cảnh 7 phép biến đổi trong họ gia đình Fourier: CTFS, CTFT, DTFS, DTFT, DFT, FFT, STFT.
   * Bản đồ phân loại theo 2 trục: Thời gian liên tục/rời rạc và Tính tuần hoàn.
4. **[04_Cau_Hoi_Phan_Bien_Va_Doi_Chieu_Cong_Thuc.md](04_Cau_Hoi_Phan_Bien_Va_Doi_Chieu_Cong_Thuc.md):**
   * Bộ câu hỏi phản biện sắc bén của Thầy Cô và câu trả lời mẫu đạt điểm tuyệt đối.
   * Bảng đối chiếu số liệu thực tế trong bài báo (khối lượng 413g, 444g, 462g; tốc độ 3610 rpm, hằng số Cf).

---

## 🎯 TRỌNG TÂM: SỬ DỤNG BIẾN ĐỔI STFT ĐỂ LÀM GÌ?

### 1. Vấn đề gốc rễ trong lý thuyết Xử lý tín hiệu số
* **Hạn chế của biến đổi Fourier thông thường (FT):** Khi ta ghi âm tiếng động cơ cánh quạt, nếu dùng biến đổi Fourier kinh điển, công thức tích phân quét qua toàn bộ thời gian từ quá khứ đến tương lai. Kết quả cho biết có những tần số nào, nhưng **làm mất hoàn toàn thông tin về thời gian** (không biết tần số xuất hiện ở giây thứ mấy).
* **Đặc tính của âm thanh drone:** Khi bay treo, drone phải liên tục tăng giảm ga nhẹ để giữ thăng bằng trước luồng gió, nên tần số của âm thanh thay đổi liên tục theo thời gian (đây là tín hiệu không dừng — `Non-stationary signal`). Biến đổi Fourier thông thường hoàn toàn bất lực!

### 2. Tác dụng của biến đổi STFT (Short-Time Fourier Transform)
STFT ra đời để giải quyết chính xác bài toán trên bằng cách:
1. **Cắt nhỏ tín hiệu:** Dùng một chiếc cửa sổ trượt ngắn `Sliding window` (ví dụ `93 mili-giây`) cắt âm thanh thành hàng nghìn đoạn nhỏ liên tiếp.
2. **Biến đổi từng đoạn:** Tại mỗi vị trí cửa sổ, máy tính thực hiện thuật toán FFT để tìm ra phổ tần số của riêng đoạn thời gian đó.
3. **Sinh ra Spectrogram:** Lấy bình phương độ lớn của STFT:
   ```text
   Spectrogram(t, f)  =  |STFT(t, f)|²
   ```
   Tạo thành một **Bản đồ nhiệt 3 chiều**: Trục hoành là Thời gian, Trục tung là Tần số, và Độ sáng là Mức năng lượng.

### 3. Tác dụng thực chiến trong bài báo nhận dạng UAV
Nhờ sử dụng STFT để vẽ ra Spectrogram:
* Nhóm tác giả **nhìn thấy rõ vạch sáng năng lượng ở vùng 4.152 Hz** chạy dài theo thời gian.
* Quy đổi từ tần số `4.152 Hz` sang tốc độ quay của rotor: `3.610 vòng/phút (rpm)` hay vận tốc góc `ω₀ ≈ 378 rad/giây`.
* Thay tốc độ quay `ω₀` vào phương trình cân bằng khi bay treo:
   ```text
   m · g  ≈  4 · Cf · ω₀²   ⟹   Cf  =  (m · g) / (4 · ω₀²)
   ```
* Tính ra ngay hằng số lực đẩy `Cf ≈ 0,02852 · 10⁻² N·s²` mà **hoàn toàn không cần chạm tay vào drone hay gắn thêm cảm biến đo lực đắt tiền**.

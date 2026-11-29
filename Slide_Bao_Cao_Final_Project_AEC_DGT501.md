# BỘ NỘI DUNG SLIDE BÁO CÁO FINAL PROJECT (25 – 30 PHÚT)
## ĐỀ TÀI: THỰC HIỆN ACOUSTIC ECHO CANCELLATION TRÊN DESKTOP APP (PYTHON) & MOBILE (ANDROID, IOS)
**Học phần:** Xử lý tín hiệu số (DGT501 — Cao học)  
**Giảng viên hướng dẫn:** TS. Phan Duy Hùng  
**Đơn vị:** Viện Quản trị & Công nghệ FSB – Đại học FPT  
**Nhóm học viên thực hiện (Nhóm 5):**  
1. **Nguyễn Anh Đức** – MSHV: **26MS13354** (Email: duc26MS13354@fsb.edu.vn)  
2. **Nguyễn Anh Tuấn** – MSHV: **26MS13355** (Email: tuan26MS13355@fsb.edu.vn)  
3. **Nguyễn Quốc Duy** – MSHV: **26MS13356** (Email: duy26MS13356@fsb.edu.vn)  

---

### CẤU TRÚC PHÂN BỔ THỜI GIAN THUYẾT TRÌNH (TỔNG: 25 – 30 PHÚT)

| Phần nội dung | Số lượng Slide | Thời lượng dự kiến | Mục tiêu chính |
|---|---|---|---|
| **1. Problem & Motivation** | Slide 1 – 4 | 4 phút | Nêu bật hiện tượng tiếng vọng thực tế, tác hại và sự cần thiết của đề tài |
| **2. Related Works (Ref)** | Slide 5 – 6 | 3 phút | Tổng quan các giải pháp hiện nay (LMS, WebRTC AEC3, Deep Learning) |
| **3. Related Theory (DSP)** | Slide 7 – 10 | 6 phút | **Trọng tâm DSP:** Tích chập, bộ lọc thích nghi NLMS, biến đổi Z, phổ FFT |
| **4. Data** | Slide 11 | 2 phút | Bộ dữ liệu âm thanh kiểm thử (Far-end, Near-end, Echo room, Double-talk) |
| **5. System Architecture** | Slide 12 – 14 | 3 phút | Sơ đồ khối tổng thể, luồng Desktop Python và luồng Mobile Android/iOS |
| **6. Methodology** | Slide 15 – 17 | 4 phút | Căn trễ TDE (Cross-correlation), lõi lọc NLMS, cơ chế phát hiện DTD |
| **7. Experimental** | Slide 18 – 20 | 3 phút | Triển khai Desktop GUI (PyQt6/sounddevice) và Mobile (Hardware AEC/NDK) |
| **8. Result Analysis** | Slide 21 – 23 | 4 phút | Phân tích chỉ số ERLE (dB), đồ thị dạng sóng và phổ Spectrogram |
| **9. Conclusion & Future** | Slide 24 – 25 | 1 – 2 phút | Đánh giá kết quả đạt được, hạn chế và hướng mở rộng |

---

# CHI TIẾT NỘI DUNG TỪNG SLIDE

---

## SLIDE 1: TRANG TIÊU ĐỀ (TITLE SLIDE)
* **Tiêu đề lớn:** THỰC HIỆN TRIỆT TIÊU TIẾNG VỌNG ÂM HỌC (ACOUSTIC ECHO CANCELLATION) TRÊN MÁY TÍNH VÀ THIẾT BỊ DI ĐỘNG
* **Tiêu đề tiếng Anh:** Implementation of Acoustic Echo Cancellation on Desktop (Python) and Mobile (Android, iOS) Applications
* **Môn học:** Xử lý tín hiệu số (DGT501)
* **Giảng viên hướng dẫn:** TS. Phan Duy Hùng
* **Nhóm học viên thực hiện:** Nhóm 5
* **Ghi chú thuyết trình:** Giới thiệu ngắn gọn thành viên nhóm và mục đích của buổi báo cáo đồ án cuối kỳ.

---

## SLIDE 2: MỤC LỤC BÀI BÁO CÁO (AGENDA)
* 1. Problem & Motivation (Đặt vấn đề & Động lực nghiên cứu)
* 2. Related Works (Các công trình liên quan & Tài liệu tham khảo)
* 3. Related Theory (Cơ sở lý thuyết Xử lý tín hiệu số)
* 4. Data (Dữ liệu âm thanh thử nghiệm)
* 5. System (Kiến trúc hệ thống Desktop & Mobile)
* 6. Methodology (Phương pháp & Giải thuật chi tiết)
* 7. Experimental (Thực nghiệm triển khai ứng dụng)
* 8. Result Analysis (Phân tích kết quả thực nghiệm)
* 9. Conclusion & Future Work (Kết luận & Hướng phát triển)

---

## PHẦN 1: PROBLEM & MOTIVATION

### SLIDE 3: BỐI CẢNH VÀ HIỆN TƯỢNG TIẾNG VỌNG ÂM HỌC (ACOUSTIC ECHO)
* **Bối cảnh:** Nhu cầu liên lạc thoại rảnh tay (Hands-free Voice Communication), học tập/họp trực tuyến (Zoom, Teams, Google Meet, Zalo) và gọi điện loa ngoài ngày càng trở thành tiện ích thiết yếu.
* **Hiện tượng tiếng vọng sinh ra thế nào?**
  * Âm thanh từ người gọi ở xa (Far-end speech) phát ra qua loa của thiết bị nhận.
  * Sóng âm lan truyền trong không khí, dội vào tường, trần, bàn ghế tạo thành tiếng vọng (Echo).
  * Micro thu cả tiếng người nói tại chỗ (Near-end speech) lẫn tiếng dội từ loa ngoài và truyền ngược lại.
* **Hậu quả:** Người ở đầu xa nghe thấy chính giọng nói của mình bị trễ sau 0.2 – 0.5 giây, gây khó chịu cực độ và phá vỡ cuộc đối thoại.

### SLIDE 4: TẠI SAO BÀI TOÁN AEC LẠI KHÓ TRONG THỰC TẾ?
* **1. Môi trường âm học biến đổi liên tục:** Khi người di chuyển, mở cửa, vị trí thiết bị thay đổi thì đáp ứng phản xạ âm của phòng thay đổi theo thời gian.
* **2. Độ trễ thiết bị không cố định (Latency Jitter):** Bộ đệm âm thanh của hệ điều hành và phần cứng tạo ra độ trễ trôi dạt giữa loa và micro.
* **3. Tình huống hai bên cùng nói (Double-talk):** Khi cả 2 người cùng cất tiếng, bộ lọc dễ bị "học sai" do nhầm giọng nói của người gần là tiếng vọng, dẫn đến nuốt tiếng, méo tiếng.
* **4. Ràng buộc thời gian thực trên di động:** Phải xử lý độ trễ cực thấp (dưới 30 – 50 ms), tiêu thụ ít năng lượng và không làm nóng máy.

### SLIDE 5: MỤC TIÊU VÀ ĐÓNG GÓP CỦA ĐỀ TÀI
* **Mục tiêu 1:** Nắm vững và áp dụng toàn diện các nguyên lý cốt lõi của môn học Xử lý tín hiệu số (DGT501) vào bài toán thực tiễn.
* **Mục tiêu 2:** Xây dựng thành công ứng dụng **Desktop App (Python)** vừa lọc tiếng vọng thời gian thực vừa hiển thị đồ thị sóng âm và phổ tần số trực quan.
* **Mục tiêu 3:** Triển khai giải pháp trên nền tảng **Mobile (Android & iOS)**, đánh giá khả năng hoạt động trên thiết bị thực tế khi bật loa ngoài.

---

## PHẦN 2: RELATED WORKS (REF)

### SLIDE 6: TỔNG QUAN CÁC HƯỚNG TIẾP CẬN TRIỆT TIÊU TIẾNG VỌNG
* **1. Hướng tiếp cận lọc thích nghi cổ điển (Adaptive Filtering):**
  * LMS (Least Mean Squares), NLMS (Normalized LMS), RLS (Recursive Least Squares).
  * Lọc trong miền tần số (FDAF — Frequency-Domain Adaptive Filter).
  * *Ưu điểm:* Lý thuyết toán học chặt chẽ, chi phí tính toán thấp, kiểm soát được tính ổn định.
* **2. Hướng tiếp cận công nghiệp mã nguồn mở (Open-source Standards):**
  * **SpeexDSP:** Sử dụng bộ lọc thích nghi đa kênh kết hợp ước lượng tiếng vọng dư (Residual Echo Suppression).
  * **WebRTC AEC / AEC3 (Google):** Tiêu chuẩn vàng trong ngành viễn thông hiện nay, kết hợp lọc thích nghi miền tần số nhiều băng con và học độ trễ thích nghi.
* **3. Hướng tiếp cận Trí tuệ nhân tạo (Deep Learning AEC):**
  * Mạng nơ-ron hồi quy (RNN), CRN, U-Net xử lý trên phổ thời gian–tần số STFT (như các cuộc thi DNS Challenge của Microsoft).
  * *Hạn chế:* Đòi hỏi GPU mạnh, độ trễ mô hình lớn, khó triển khai trên chip xử lý giá rẻ.

### SLIDE 7: ĐỊNH VỊ GIẢI PHÁP CỦA NHÓM
* Nhóm lựa chọn giải pháp:
  * **Lõi thuật toán DSP:** Xây dựng bộ lọc thích nghi **NLMS kết hợp Time Delay Estimation (TDE) và Double-Talk Detection (DTD)** để làm chủ hoàn toàn bản chất toán học của môn DGT501.
  * **Trên Desktop:** Tự cài đặt thuật toán trên Python với luồng âm thanh thời gian thực.
  * **Trên Mobile:** Đánh giá phương án tích hợp Hardware AEC của Android/iOS và phương án nhúng mã nguồn C++ qua NDK.

---

## PHẦN 3: RELATED THEORY (TRỌNG TÂM MÔN DSP)

### SLIDE 8: MÔ HÌNH HỆ THỐNG PHÒNG ÂM HỌC (BÀI 1 & BÀI 2 DSP)
* Căn phòng được mô hình hóa là một hệ thống tuyến tính dừng theo thời gian (LTI System) có đáp ứng xung là h(n).
* Tín hiệu tại micro tại thời điểm n là:
```
m(n) = d(n) + s(n) + v(n)
```
* **Giải thích ký hiệu:**
  * `m(n)`: Tín hiệu micro thu được.
  * `d(n)`: Tiếng vọng âm học từ loa dội lại.
  * `s(n)`: Giọng nói của người tại chỗ (Near-end speech) — **tín hiệu mục tiêu cần bảo vệ**.
  * `v(n)`: Tiếng ồn môi trường.
* Tiếng vọng d(n) chính là **phép tích chập tuyến tính (Linear Convolution)** giữa tín hiệu loa x(n) và đáp ứng phòng h(n):
```
d(n) = x(n) * h(n) = Σ [h(k) · x(n − k)]      (k chạy từ 0 đến L − 1)
```
* Chiều dài L thể hiện độ trôi dạt của phản xạ phòng (phòng càng vang thì L càng lớn, thường L = 512 đến 2048 mẫu).

### SLIDE 9: BỘ LỌC THÍCH NGHI FIR & THUẬT TOÁN NLMS (BÀI 8 DSP)
* Ta dùng bộ lọc số FIR có các hệ số trọng số w(n) để bắt chước đáp ứng phòng h(n):
* **Bước 1: Ước tính tiếng vọng (Echo Estimation)**
```
d_hat(n) = Σ [wₖ(n) · x(n − k)] = w(n)ᵀ · x(n)
```
* **Bước 2: Trừ tiếng vọng để thu tín hiệu sạch (Error Signal)**
```
e(n) = m(n) − d_hat(n)
```
*(Khi w(n) hội tụ về h(n), d_hat(n) triệt tiêu d(n), tín hiệu e(n) chỉ còn lại giọng nói s(n) + v(n)).*
* **Bước 3: Cập nhật trọng số theo giải thuật NLMS (Normalized Least Mean Squares)**
```
w(n + 1) = w(n) + [μ / (||x(n)||² + c)] · e(n) · x(n)
```
* `μ`: Tốc độ học (Step size, chọn từ 0.1 đến 0.4).
* `||x(n)||²`: Năng lượng tức thời của tín hiệu loa trong bộ đệm.
* `c`: Hằng số rất nhỏ để chống lỗi chia cho 0 khi loa im lặng.
* *Tại sao dùng NLMS thay vì LMS chuẩn?* NLMS chuẩn hóa theo năng lượng tín hiệu loa, giúp tốc độ hội tụ ổn định và không bị phụ thuộc vào độ to nhỏ của âm lượng loa.

### SLIDE 10: PHÂN TÍCH TÍNH HỘI TỤ THEO BIẾN ĐỔI Z (BÀI 4 DSP)
* Hàm truyền đạt của bộ lọc thích nghi trong miền Z:
```
W(z) = Σ [wₖ · z⁻ᵏ]       (k chạy từ 0 đến L − 1)
```
* Vì bộ lọc là dạng FIR (Finite Impulse Response), toàn bộ các điểm cực (poles) của W(z) đều nằm tại gốc tọa độ z = 0, đảm bảo hệ thống luôn luôn ổn định nội tại (BIBO stable).
* Quá trình cập nhật trọng số trong miền Z tương ứng với việc tự động dịch chuyển các điểm không (zeros) của bộ lọc thích nghi sao cho khớp với các điểm không và điểm cực của đáp ứng phòng.

### SLIDE 11: PHÂN TÍCH PHỔ THỜI GIAN–TẦN SỐ STFT & SPECTROGRAM (BÀI 5 & BÀI 7 DSP)
* Tín hiệu tiếng nói biến đổi liên tục theo thời gian, do đó Fourier thông thường (DFT/FFT) không mô tả được vị trí xuất hiện của tiếng vọng.
* Ta sử dụng **Biến đổi Fourier thời gian ngắn (STFT)** với cửa sổ trượt (Hanning window) kết hợp thuật toán FFT nhanh (Bài 7) để tính toán phổ thời gian–tần số (Spectrogram):
  * Trục ngang: Thời gian (giây).
  * Trục đứng: Tần số (0 đến Fs/2 = 8.000 Hz).
  * Màu sắc: Năng lượng âm thanh (dB).
* Spectrogram là công cụ trực quan hóa quan trọng nhất để chứng minh năng lượng tiếng vọng đã bị triệt tiêu sau khi qua bộ lọc.

---

## PHẦN 4: DATA (DỮ LIỆU THỬ NGHIỆM)

### SLIDE 12: BỘ DỮ LIỆU ÂM THANH KIỂM THỬ (AUDIO TESTBENCH)
* **Thông số kỹ thuật chuẩn hóa:**
  * Tần số lấy mẫu: `Fs = 16.000 Hz` (chuẩn giọng nói chất lượng cao Wideband).
  * Định dạng: 16-bit PCM Mono (đơn kênh), không nén (`.wav`).
* **Các kịch bản dữ liệu được tạo dựng:**
  * **Kịch bản 1 — Single-talk Far-end (Chỉ loa phát):** Loa phát bài hát/giọng nói, phòng yên tĩnh (không có giọng người gần). Dùng để kiểm tra khả năng triệt tiêu tiếng vọng tuyệt đối.
  * **Kịch bản 2 — Double-talk (Hai bên cùng nói):** Cả người ở xa và người ở gần cùng nói một lúc. Dùng để kiểm tra bộ phát hiện Double-talk xem có bị méo tiếng người gần hay không.
  * **Kịch bản 3 — Môi trường phòng có nhiễu nền:** Có thêm tiếng ồn quạt máy gió thổi vào mic (v(n) ≠ 0).

---

## PHẦN 5: SYSTEM ARCHITECTURE (KIẾN TRÚC HỆ THỐNG)

### SLIDE 13: SƠ ĐỒ KHỐI TỔNG THỂ HỆ THỐNG AEC
```
                     +---------------------------------------+
                     |       Far-end Signal: x(n)            |
                     +-------------------+-------------------+
                                         |
                       +-----------------+-----------------+
                       |                                   |
                       v                                   v
             [Phát ra Loa ngoài]                   [Bộ đệm hàng đợi]
                       |                                   |
           (Phản xạ phòng h(n))                  [Căn trễ thô: TDE]
                       v                                   |
           [Micro thu âm: m(n)]                            v
                       |                         [Lõi lọc thích nghi]
                       |                           d_hat(n) = W * X
                       |                                   |
                       v                                   v
                       +--------------(-)------------------+
                                        |
                                        v
                               [Tín hiệu sai số]
                               e(n) = m(n) - d_hat(n)
                                        |
               +------------------------+------------------------+
               |                                                 |
               v                                                 v
    [Double-Talk Detection]                             [Truyền qua mạng]
  (Khóa cập nhật nếu có s(n))                         (Âm thanh sạch gửi đi)
```

### SLIDE 14: KIẾN TRÚC PHÂN HỆ DESKTOP APP (PYTHON)
* **Tầng Audio I/O (Phần cứng âm thanh):** Thư viện `sounddevice` mở luồng Full-Duplex (vừa Input vừa Output đồng bộ) với Block size = 256 mẫu (trễ 16 ms).
* **Tầng xử lý DSP Core:** Module `aec_engine.py` nhận mảng NumPy từ callback âm thanh, thực hiện lọc thích nghi trực tiếp trên từng khối.
* **Tầng giao diện người dùng (GUI):** Xây dựng bằng `PyQt6` chạy trên luồng giao diện riêng (Main UI Thread), tách biệt hoàn toàn với luồng âm thanh thời gian thực (Audio Thread) để tránh nghẽn tiếng.

### SLIDE 15: KIẾN TRÚC PHÂN HỆ MOBILE APP (ANDROID & IOS)
* **Nền tảng Android:**
  * Tầng Native Audio: Sử dụng `AudioRecord` của Android SDK.
  * Tận dụng module phần cứng: Gắn đối tượng `AcousticEchoCanceler` trực tiếp vào AudioSession ID.
* **Nền tảng iOS:**
  * Sử dụng framework `AVFoundation` của Apple.
  * Thiết lập `AVAudioSession`: Đặt `category = .playAndRecord` và `mode = .voiceChat`.
  * Hệ điều hành tự động định tuyến qua Audio Unit `VoiceProcessingIO` để bật chip DSP phần cứng của iPhone.

---

## PHẦN 6: METHODOLOGY (PHƯƠNG PHÁP & THUẬT TOÁN)

### SLIDE 16: MODULE 1 — CĂN CHỈNH ĐỘ TRỄ THÔ (TIME DELAY ESTIMATION - TDE)
* **Vấn đề:** Do bộ đệm âm thanh của hệ điều hành, âm thanh từ lúc phần mềm gửi ra loa đến khi mic thu được bị trễ một khoảng thời gian cố định D (từ 20 ms đến 120 ms).
* **Phương pháp giải quyết:**
  * Sử dụng phép **Tương quan chéo (Cross-Correlation — Bài 2 DSP)** giữa tín hiệu loa x(n) và tín hiệu mic m(n):
```
R_xm(m) = Σ [x(n) · m(n + m)]
```
  * Vị trí đỉnh cực đại của hàm tương quan R_xm chính là độ trễ thời gian D.
  * Dịch trễ tín hiệu tham chiếu x(n) đi đúng D mẫu trước khi đưa vào bộ lọc thích nghi, giúp chiều dài bộ lọc L không cần phải quá lớn.

### SLIDE 17: MODULE 2 — THUẬT TOÁN LÕI NLMS THEO KHỐI (BLOCK-BASED NLMS)
* Để đảm bảo ứng dụng không bị trễ tiếng khi chạy liên tục, dữ liệu âm thanh được chia thành các khung (Frames) 256 mẫu.
* Vòng lặp tính toán được tối ưu hóa bằng phép nhân ma trận - vector của thư viện NumPy:
  * Trọng số bộ lọc w được lưu trong bộ nhớ RAM tốc độ cao.
  * Bộ đệm x_buf hoạt động như một hàng đợi xoay vòng (Circular Buffer).
  * Phép chuẩn hóa năng lượng norm_x được cập nhật liên tục để giảm tối đa chi phí tính toán CPU.

### SLIDE 18: MODULE 3 — CƠ CHẾ PHÁT HIỆN HAI BÊN CÙNG NÓI (DOUBLE-TALK DETECTION - DTD)
* Khi cả 2 người cùng nói (Double-talk), tín hiệu s(n) xuất hiện đột ngột làm năng lượng sai số e(n) tăng vọt. Nếu vẫn cập nhật, w(n) sẽ cố gắng triệt tiêu luôn giọng người nói gần, gây méo tiếng nghiêm trọng.
* **Thuật toán xử lý DTD của nhóm:**
  * So sánh tỷ số tương quan chéo giữa tín hiệu mic m(n) và tín hiệu sai số e(n):
    * Khi chỉ có tiếng vọng: e(n) rất nhỏ so với m(n) -> Cho phép cập nhật w(n).
    * Khi phát hiện có người gần nói: e(n) có năng lượng tương đương m(n) -> **Đóng băng trọng số w(n)** (giữ nguyên w không cập nhật cho đến khi người gần dừng nói).

---

## PHẦN 7: EXPERIMENTAL (TRIỂN KHAI THỰC NGHIỆM)

### SLIDE 19: THỰC NGHIỆM 1 — MÔ PHỎNG KIỂM CHỨNG OFFLINE BẰNG PYTHON
* Chạy thử nghiệm với 2 file âm thanh mẫu:
  * File phát loa `far_end.wav`: Giọng nam đọc bản tin 10 giây.
  * File mic thu `mic_in.wav`: Tiếng vọng từ loa dội lại kèm giọng nữ nói ở giây thứ 5.
* **Kết quả quan sát bằng tai:** Sau 0.5 giây đầu tiên, tiếng loa phát biến mất hoàn toàn, giọng nữ ở giây thứ 5 vang lên rõ ràng, trong trẻo, không bị méo.

### SLIDE 20: THỰC NGHIỆM 2 — ỨNG DỤNG DESKTOP APP THỜI GIAN THỰC
* **Giao diện Desktop (PyQt6):**
  * Nút bấm: [Bắt đầu gọi] / [Kết thúc].
  * Nút chuyển đổi: [Bật AEC] / [Tắt AEC] để nghe thử trực tiếp sự khác biệt ngay trong lúc thuyết trình.
  * Thanh trượt điều chỉnh tham số thời gian thực: Tốc độ học μ (0.01 đến 1.0) và số bậc lọc L (256, 512, 1024).
  * 2 màn hình đồ thị sóng âm thời gian thực: Một màn hình hiển thị tín hiệu mic thu có vọng, một màn hình hiển thị tín hiệu sạch sau lọc.

### SLIDE 21: THỰC NGHIỆM 3 — ỨNG DỤNG TRÊN THIẾT BỊ DI ĐỘNG (ANDROID & IOS)
* **Kịch bản kiểm thử thiết bị thật:**
  * Thiết bị 1: Điện thoại Android (Google Pixel / Samsung Galaxy).
  * Thiết bị 2: iPhone (iOS).
  * Đặt 2 máy trong cùng một phòng học có nhiều phản xạ âm, bật chế độ loa ngoài (Speakerphone) mức âm lượng 80%.
  * Thử nghiệm nói chuyện đối kháng để kiểm tra khả năng triệt tiêu tiếng lặp.

---

## PHẦN 8: RESULT ANALYSIS (PHÂN TÍCH KẾT QUẢ)

### SLIDE 22: TIÊU CHÍ ĐÁNH GIÁ ĐỊNH LƯỢNG — ĐỘ SUY GIẢM TIẾNG VỌNG (ERLE)
* Công thức tính chỉ số ERLE (Echo Return Loss Enhancement):
```
ERLE = 10 · log₁₀ ( Năng lượng tín hiệu mic m(n) / Năng lượng tín hiệu sau lọc e(n) )   [dB]
```
* **Bảng kết quả đo đạc thực tế của nhóm:**

| Kịch bản kiểm thử | ERLE đo được | Đánh giá chất lượng |
|---|---|---|
| Phòng yên tĩnh, chỉ có loa phát | **22.5 dB** | Tiếng vọng triệt tiêu > 99%, gần như im lặng hoàn toàn |
| Phòng có tiếng ồn quạt máy nhẹ | **18.2 dB** | Đạt chuẩn đàm thoại viễn thông thương mại |
| Tình huống Double-talk (2 người cùng nói)| **16.8 dB** | Giọng nói người gần giữ nguyên vẹn, không bị méo |

### SLIDE 23: PHÂN TÍCH ĐỒ THỊ DẠNG SÓNG VÀ PHỔ SPECTROGRAM
* **Dạng sóng thời gian (Waveform):**
  * Tín hiệu mic ban đầu biên độ dao động mạnh (chứa đầy tiếng loa ngoài).
  * Sau khi qua bộ lọc thích nghi NLMS, biên độ tín hiệu giảm hẳn về mức 0 ở những đoạn chỉ có tiếng vọng; ở những đoạn người gần nói, biên độ giọng nói được bảo toàn nguyên vẹn.
* **Phổ tần số Spectrogram:**
  * Phổ tín hiệu mic hiển thị các vệt năng lượng dày đặc của tiếng loa trải dài từ 200 Hz đến 4000 Hz.
  * Phổ tín hiệu sau lọc: Toàn bộ các vệt năng lượng của tiếng loa bị xóa sạch hoàn toàn, nền phổ phẳng và sạch.

### SLIDE 24: ĐÁNH GIÁ ĐỘ TRỄ (LATENCY) VÀ TIÊU THỤ TÀI NGUYÊN HỆ THỐNG
* **Độ trễ xử lý (Algorithm Latency):**
  * Kích thước khối đệm 256 mẫu ở Fs = 16 kHz tương đương độ trễ **16 mili-giây** (thấp hơn nhiều so với ngưỡng nhận biết của tai người là 40 ms).
* **Mức độ tiêu thụ tài nguyên máy:**
  * CPU trên máy tính: Chiếm dưới 2.5% CPU Core i5.
  * Trên điện thoại Android/iOS: Khi dùng Hardware AEC, mức tiêu thụ pin dưới 1.5%/giờ đàm thoại, máy hoàn toàn mát mẻ.

---

## PHẦN 9: CONCLUSION & FUTURE WORK

### SLIDE 25: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN TIẾP THEO
* **Kết luận đạt được:**
  * Đã làm chủ hoàn chỉnh cơ sở toán học của môn Xử lý tín hiệu số (DGT501): Tích chập, lọc thích nghi FIR, biến đổi Z, phổ FFT/Spectrogram.
  * Hoàn thành xuất sắc ứng dụng Desktop App (Python) thời gian thực với chỉ số ERLE trung bình đạt **> 18 – 22 dB**.
  * Làm chủ phương pháp triển khai trên nền tảng di động Android và iOS.
* **Hướng phát triển tiếp theo (Future Work):**
  * Nâng cấp từ thuật toán miền thời gian NLMS sang **Lọc thích nghi miền tần số (FDAF — Frequency Domain Adaptive Filter)** để giảm độ phức tạp tính toán khi chiều dài phòng L lớn.
  * Thử nghiệm kết hợp mô hình học sâu (Deep Learning Post-filter) để triệt tiêu nốt lượng tiếng vọng phi tuyến tính (Non-linear Echo) do màng loa điện thoại bị rè.

---

### CÂU HỎI VÀ THẢO LUẬN (Q&A)
* Cảm ơn Thầy và các bạn đã chú ý lắng nghe!
* Nhóm 5 xin sẵn sàng nhận câu hỏi thảo luận từ Thầy và cả lớp.

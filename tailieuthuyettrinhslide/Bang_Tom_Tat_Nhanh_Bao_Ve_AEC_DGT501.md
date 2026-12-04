# BẢNG TÓM TẮT NHANH PHỤC VỤ THUYẾT TRÌNH & DEMO ĐỒ ÁN AEC (DGT501)

Tài liệu tra cứu nhanh 1 trang dành cho nhóm trước hội đồng bảo vệ môn **DGT501 — Xử lý Tín hiệu Số**.

---

## 1. Quy tắc Vàng Bật/Tắt AEC: Ai Nghe Thấy Tiếng Vọng?

> **Quy tắc cốt lõi:** AEC trên máy của ai là để **bảo vệ NGƯỜI BÊN KIA**, không phải bảo vệ chính chủ máy đó.
> Máy nào **TẮT AEC** sẽ thu tiếng loa ngoài dội vào micro rồi gửi ngược lại, làm **người bên kia** nghe lại chính giọng nói của họ (sau khoảng `0,1 – 0,5 giây`).

### Bảng 1A. Cuộc gọi 2 người (Người A ↔ Người B, cùng mở loa ngoài)

| Máy A | Máy B | Người A nghe | Người B nghe | Giải thích ngắn |
|---|---|---|---|---|
| **Bật AEC** | **Bật AEC** | Sạch | Sạch | Cả 2 máy đều xóa tiếng vọng tại nguồn trước khi gửi đi |
| **Bật AEC** | **Tắt AEC** | **Nghe lại giọng mình** | Sạch | Tiếng của A phát ra loa B → dội tường phòng B → micro B gửi ngược về A |
| **Tắt AEC** | **Bật AEC** | Sạch | **Nghe lại giọng mình** | Tiếng của B phát ra loa A → dội tường phòng A → micro A gửi ngược về B |
| **Tắt AEC** | **Tắt AEC** | **Nghe vọng + dễ hú** | **Nghe vọng + dễ hú** | Âm thanh chạy vòng mãi `A → B → A → B...`, loa to sẽ sinh tiếng hú rít |

### Bảng 1B. Phòng gọi nhóm (3–8 người qua Cloud Relay)

| Số máy đang TẮT AEC (`k`) | Hiện tượng với các thành viên còn lại | Cách xử lý |
|---|---|---|
| `k = 0` (tất cả bật) | Cuộc gọi sạch hoàn toàn | Lý tưởng |
| `k = 1` (1 máy tắt) | Mọi người còn lại nghe lại giọng mình + nghe tiếng người khác bị đúp qua máy tắt AEC | Bật lại AEC hoặc đeo tai nghe cho máy đó |
| `k ≥ 2` (từ 2 máy tắt trở lên) | Mỗi người nghe tới `k` bản vọng chồng nhau, nguy cơ hú rít tăng rất nhanh | Giao diện Tab 2 liệt kê rõ máy nào đang tắt để bật lại ngay |

### Mẹo Demo 3 bước trước Hội đồng (Điện thoại = A · Desktop = B)
1. **Giữ BẬT AEC** trên **Điện thoại (A)**, bấm **TẮT AEC** trên **Desktop (B)**.
2. **Nói vào Điện thoại (A)** → giọng phát ra loa Desktop (B), lọt vào micro Desktop (B) rồi quay ngược về **loa Điện thoại (A)** → đưa Điện thoại cho thầy/cô nghe rõ tiếng vọng.
3. Bấm **BẬT lại AEC** trên Desktop (B) → tiếng vọng bên Điện thoại biến mất sau khoảng `0,5 – 1,5 giây`.

---

## 2. Đường đi Tiếng Vọng `A → B → A` trong Mã Nguồn

| Chặng | Diễn biến thực tế | File mã nguồn & Dòng code chính xác |
|---|---|---|
| **1. Máy A thu & gửi** | Micro A thu giọng A (`indata[:, 0]`), đóng gói PCM16 LE gửi đi | `aec_desktop_app/services/lan_call_media.py` (dòng 158–162)<br>`aec_desktop_app/services/lan_call_service.py` (`send_audio_pcm_frame`, dòng 367–373) |
| **2. Qua mạng sang B** | Cloud Relay chuyển tiếp gói byte sang các máy còn lại trong phòng (hoặc LAN TCP cổng `8765`) | `aec_dsp_backend/streaming/views.py` (`ws_call_relay_view`, dòng 321–324) |
| **3. Máy B phát loa & thu mic** | Máy B nhận gói vào bộ đệm, ghi ra **loa B** (`outdata[:, 0] = x_far`) → dội tường phòng B → lọt vào **micro B** (`d_mic = indata[:, 0]`) | `aec_desktop_app/services/lan_call_service.py` (`_on_rx_peer_audio_pcm`, dòng 515–521)<br>`aec_desktop_app/services/lan_call_media.py` (dòng 56–72, 132–158) |
| **4. Ngã rẽ AEC tại Máy B** | • **Tắt AEC:** trả nguyên `d_blk` còn vọng của A (dòng 318–320)<br>• **Bật AEC:** tính `y_blk` rồi trừ `e_blk = d_blk - y_blk` (dòng 336–338) | `aec_dsp_core/services/streaming_service.py` (`StreamingPBFDAFAEC.process_block`, dòng 290–339) |
| **5. Quay lại loa Máy A** | Máy B gửi ngược gói về Máy A → Máy A phát ra loa (`outdata[:, 0] = x_far`) → A nghe lại giọng mình nếu B tắt AEC | `aec_desktop_app/services/lan_call_service.py` (dòng 367–373, 515–521)<br>`aec_desktop_app/services/lan_call_media.py` (dòng 156) |
| **Giả lập Demo (Tab 1)** | Tạo đáp ứng xung phòng `h_room` (6 phản xạ), tính tích chập `np.convolve(x_far, h_room)` + trễ `25 ms` + giọng nói đè `1,8–3,0 s` | `aec_dsp_core/services/demo_service.py` (`DemoGeneratorService.generate`, dòng 29–57) |

---

## 3. Toàn Bộ 7 Thuật Toán & Nguồn Gốc Học từ Bài Nào (DGT501)

| STT | Công nghệ / Thuật toán | Học ở / Bắt nguồn từ bài nào (DGT501) | Vai trò trong hệ thống | File lõi (`aec_dsp_core/`) |
|---|---|---|---|---|
| **1** | **Lấy mẫu PCM16 & Mô hình phòng FIR** | **Học trực tiếp:** Bài 1 (Lấy mẫu), Bài 2 (Hệ LTI, tích chập) & Bài 8 (FIR) | Âm thanh `16 kHz / 16-bit LE`, mô hình phòng `h(n)` & bộ lọc FIR `w(n)` | `constants.py`, `demo_service.py` |
| **2** | **IIR Butterworth bậc 2 (dạng SOS, 85 Hz)** | **Học trực tiếp:** Bài 4 (Biến đổi Z) & Bài 9 (Thiết kế IIR) | Tiền lọc thông cao cắt `85 Hz`, bỏ DC & tiếng ù nền, lưu trạng thái `zi` | `processors/preprocessing.py` |
| **3** | **Căn trễ FFT / GCC-PHAT** | **Bắt nguồn từ:** Bài 2 (Tương quan chéo), Bài 5 (Fourier) & Bài 7 (FFT) + Knapp & Carter (1976) | Ước lượng & căn trễ đường âm loa → micro (tối đa `600 ms` streaming) | `processors/preprocessing.py`, `services/streaming_service.py` |
| **4** | **Lọc thích nghi NLMS** | **Bắt nguồn từ:** Bài 2 & Bài 8 (FIR) + mở rộng Lọc thích nghi (giáo trình Proakis & Manolakis) | Bộ lọc FIR tự cập nhật hệ số theo sai số `e(n)` trong miền thời gian; dùng đối chứng | `filters/nlms.py` |
| **5** | **PBFDAF (Overlap-Save FFT)** | **Bắt nguồn từ:** Bài 6 (DFT, Overlap-Save) & Bài 7 (FFT) + Soo & Pang (1990) | Lọc thích nghi miền tần số phân đoạn `16 ms` (`256` mẫu, `FFT 512`), nhanh gấp ~`19,5×` NLMS | `filters/pbfdaf.py`, `services/streaming_service.py` |
| **6** | **Geigel DTD & Hậu lọc Wiener STFT** | **Bắt nguồn từ:** Bài 2 (so sánh biên độ + Duttweiler 1978), Bài 6 (Overlap-Add) & **Bài STFT** | Geigel DTD tạm dừng cập nhật hệ số bộ lọc khi hai bên nói cùng lúc; Wiener STFT (Hann) đối chứng & dự phòng | `processors/preprocessing.py`, `processors/wiener.py` |
| **7** | **Neural RES (CNN siêu nhẹ, 305,2 KB)** | **Đầu vào từ:** **Bài STFT** & Bài 7 (FFT) + mở rộng Học sâu CNN (PercepNet, ICASSP 2021) | Trích 6 đặc trưng trên 32 dải ERB → dự đoán hệ số giữ lại theo tần số (IRM, giá trị `0–1`) để xóa tiếng vọng phi tuyến do loa méo/rè | `processors/neural_res.py`, `assets/neural_res_aec.tflite` |

---

## 4. Giải Thích Nhanh Thuật Ngữ & Đơn Vị Hay Bị Hỏi

| Thuật ngữ / Đơn vị | Ý nghĩa dễ nhớ | Con số đo thực tế trong đồ án |
|---|---|---|
| **AEC** | **Acoustic Echo Cancellation** — Khử tiếng vang âm học giữa loa ngoài và micro trong phòng | Hoạt động thời gian thực theo từng khối `16 ms` (`256` mẫu @ `16 kHz`) |
| **Neural-Hybrid AEC** | Kiến trúc lai **2 tầng**: **Tầng 1** dùng PBFDAF xóa tiếng vọng tuyến tính nhanh & giải thích được bằng toán DSP; **Tầng 2** dùng CNN siêu nhẹ `305 KB` trên 32 dải ERB xóa phần tiếng vọng phi tuyến còn sót do méo loa mà vẫn giữ giọng nói đè | Mô hình chỉ `76.849` tham số (`305,2 KB`), chạy CPU mượt, tự dự phòng Wiener STFT |
| **dB (Decibel)** | Đơn vị đo tỷ lệ theo **thang logarit**: `10·log₁₀(P₂/P₁)` theo năng lượng = `20·log₁₀(A₂/A₁)` theo biên độ.<br>• `+10 dB`: giảm `10×` năng lượng (`~3,2×` biên độ)<br>• `+20 dB`: giảm `100×` năng lượng (`10×` biên độ, chuẩn ITU-T G.168)<br>• `+30 dB`: giảm `1.000×` năng lượng (`~31,6×` biên độ) | • Demo tuyến tính + Neural RES: `+31,65 dB` ERLE<br>• 12 mẫu loa méo phi tuyến mạnh: `+23,28 dB` (so với Wiener `+0,51 dB`)<br>• Streaming phòng vang rõ: `44 – 46 dB` |
| **dBFS** | *Decibel relative to Full Scale* (luôn `≤ 0 dBFS`, `0 dBFS` là mức kịch trần dễ vỡ tiếng) | Tab 4 Kiểm tra Micro: nền im `< −50 dBFS`, giọng nói đạt `−30` đến `−3 dBFS` |
| **DT-SDR** | *Double-Talk Signal-to-Distortion Ratio* — đo độ giữ nguyên giọng người nói gần khi cả hai bên nói cùng lúc | 12 mẫu loa méo/rè nặng: Neural RES nâng từ `+6,73 dB` (Wiener) lên **`+11,27 dB`** |
| **IRM (Hệ số giữ lại `0–1`)** | *Ideal Ratio Mask* (Mặt nạ tỷ số lý tưởng) — mạng CNN xuất ra một số từ `0` đến `1` cho từng dải tần (`0`: xóa hẳn tiếng vọng; `1`: giữ nguyên giọng người nói gần) | Dùng làm đầu ra của tầng Neural RES trên 32 dải tần ERB |
| **Loa méo/rè (`tanh` + hài bậc 2)** | Khi loa nhỏ mở quá to, màng loa bị nén đỉnh sóng (mô phỏng bằng hàm bão hòa `tanh`) và tự sinh thêm tần số lạ gấp đôi tần số gốc (hài bậc 2, `x²`). Tiếng vọng không còn tỷ lệ tuyến tính với tín hiệu loa gốc nên bộ lọc tuyến tính (PBFDAF, Wiener) thất bại | Trên 12 mẫu loa méo/rè nặng: PBFDAF chỉ đạt `+0,26 dB`, Wiener `+0,51 dB`, còn Neural RES đạt **`+23,28 dB`** |
| **Tạm dừng cập nhật trọng số** | Khi Geigel DTD phát hiện cả hai bên đang nói cùng lúc, bộ lọc giữ nguyên hệ số phòng `w(n)` đã học (không học thêm lúc đó) để tránh hiểu nhầm giọng người nói gần là tiếng vọng rồi xóa mất | Ngưỡng `T = 0,85` (offline) / `0,95` (streaming) |
| **RTF** | *Real-Time Factor* (`t_xử_lý / T_khối`, bắt buộc `< 1,0`) | Streaming PBFDAF (`L = 2048`): **`0,209 ms / 16 ms` → `RTF = 0,013`** (chỉ dùng `1,3%` ngân sách CPU) |

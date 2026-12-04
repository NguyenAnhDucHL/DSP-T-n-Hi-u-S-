# Đồ án DGT501 — Hệ thống Khử Tiếng Vang Âm Học (AEC) Desktop · Mobile · Cloud

Tài liệu tổng hợp toàn bộ đồ án để thuyết trình: bài toán, lý thuyết, thuật toán, kiến trúc, chức năng từng ứng dụng, giao thức, kết quả đo, kịch bản demo và câu hỏi phản biện thường gặp.

---

## Mục lục

1. [Bài toán](#1-bài-toán)
2. [Mô hình tín hiệu](#2-mô-hình-tín-hiệu)
3. [Tổng quan hệ thống](#3-tổng-quan-hệ-thống)
4. [Chuỗi thuật toán DSP](#4-chuỗi-thuật-toán-dsp)
5. [AEC thời gian thực theo khối 16 ms](#5-aec-thời-gian-thực-theo-khối-16-ms)
6. [Hậu lọc học sâu Neural RES](#6-hậu-lọc-học-sâu-neural-res)
7. [Ứng dụng Desktop — 4 tab chức năng](#7-ứng-dụng-desktop--4-tab-chức-năng)
8. [Ứng dụng Mobile](#8-ứng-dụng-mobile)
9. [Máy chủ DSP Backend](#9-máy-chủ-dsp-backend)
10. [Gọi thoại / video: LAN và Cloud](#10-gọi-thoại--video-lan-và-cloud)
11. [Bật / tắt AEC: ai nghe thấy tiếng vọng](#11-bật--tắt-aec-ai-nghe-thấy-tiếng-vọng)
12. [Độ bền khi chạy thật](#12-độ-bền-khi-chạy-thật)
13. [Kết quả đo](#13-kết-quả-đo)
14. [Kiểm thử, CI/CD và đóng gói](#14-kiểm-thử-cicd-và-đóng-gói)
15. [Kịch bản demo trước hội đồng](#15-kịch-bản-demo-trước-hội-đồng)
16. [Câu hỏi phản biện thường gặp](#16-câu-hỏi-phản-biện-thường-gặp)
17. [Hạn chế và hướng phát triển](#17-hạn-chế-và-hướng-phát-triển)
18. [Phụ lục: bảng tham số và bản đồ mã nguồn](#18-phụ-lục-bảng-tham-số-và-bản-đồ-mã-nguồn)

---

## 1. Bài toán

**Khử tiếng vang âm học (Acoustic Echo Cancellation — AEC)** trong cuộc gọi song công, tức hai bên nói và nghe cùng lúc.

Khi gọi bằng loa ngoài, giọng của người bên kia phát ra loa, dội vào tường rồi lọt ngược vào micro. Nếu không xử lý, người bên kia nghe lại chính giọng mình sau một khoảng trễ. Với gọi qua Internet, khoảng trễ này thường 0,1–0,5 giây. Hiện tượng này gọi là **tiếng vọng (echo)**.

Hệ thống cần:
- trừ tiếng vọng khỏi micro **trước khi gửi đi**;
- **giữ nguyên giọng người nói gần**, kể cả khi hai bên nói cùng lúc (nói đè, double-talk);
- chạy **thời gian thực**, xử lý xong mỗi khối 16 ms trong vòng 16 ms;
- chạy được trên **Desktop, Mobile và Cloud**, gọi được 1–1 lẫn phòng nhiều người (tối đa 8).

Ứng dụng thực tế: Zoom, Google Meet, Teams, loa hội nghị, trợ lý giọng nói, ô tô rảnh tay.

---

## 2. Mô hình tín hiệu

```
   Người bên kia                          Phòng của bạn
  ─────────────── x(n) ──────────► [ LOA ] ))) ── đường âm h(n) ──┐
                                                                  ▼
  ◄──── e(n) ──── [ AEC ] ◄──── d(n) ──── [ MICRO ] ◄── s(n) (giọng bạn) + v(n) (nhiễu)
```

| Ký hiệu | Tên biến trong code | Ý nghĩa |
|---|---|---|
| x(n) | `x_far` | Tín hiệu **loa tham chiếu**: giọng người bên kia phát ra loa |
| h(n) | — | **Đáp ứng xung phòng** (RIR): đường âm từ loa tới micro, gồm trễ và phản xạ |
| d(n) | `d_mic` | Tín hiệu **micro**: d(n) = (h * x)(n) + s(n) + v(n) |
| ŷ(n) | `y_hat` | **Tiếng vọng ước lượng** do bộ lọc thích nghi tạo ra |
| e(n) | `e_out` | Tín hiệu **sạch** gửi đi: e(n) = d(n) − ŷ(n) |

**Ý tưởng cốt lõi:** h(n) chưa biết và thay đổi theo phòng, vị trí và âm lượng. Vì vậy dùng **bộ lọc thích nghi** w(n) tự học h(n) từ x(n) và d(n), tạo bản sao tiếng vọng ŷ(n) = (w * x)(n) rồi trừ khỏi micro.

**Liên hệ kiến thức môn DGT501:**

| Kiến thức | Dùng ở đâu trong đồ án |
|---|---|
| Tích chập, hệ LTI, đáp ứng xung | Mô hình phòng h(n), bộ lọc FIR w(n) |
| Bộ lọc số IIR Butterworth, biến đổi Z | Tiền lọc thông cao 85 Hz (dạng SOS) |
| DFT/FFT, tích chập nhanh Overlap-Save | PBFDAF, ước lượng trễ |
| Tương quan chéo, GCC-PHAT | Căn trễ loa → micro |
| STFT, Spectrogram, cửa sổ Hann | Hậu lọc Wiener, đặc trưng Neural RES, biểu đồ Tab 1 |
| Lọc thích nghi LMS/NLMS, lọc Wiener | Lõi AEC và hậu lọc |
| Lấy mẫu, lượng tử PCM 16-bit | Truyền âm thanh 16 kHz qua mạng |

---

## 3. Tổng quan hệ thống

### 3.1. Bốn gói mã nguồn (monorepo)

```text
aec_dsp_core  <───  aec_dsp_backend   (HTTP REST + Binary WebSocket + UDP Discovery + Cloud Relay)
     ▲                    ▲
     │                    ├─────────────────────────┐
aec_desktop_app (PyQt5, 4 tầng MVC)          aec_mobile_app (Flutter, Thin Client)
     ▲                                              ▲
     └────── Gọi LAN trực tiếp TCP 8765 / UDP 8766 ─┘
```

| Gói | Công nghệ | Vai trò |
|---|---|---|
| `aec_dsp_core` | Python, NumPy, SciPy, LiteRT (tùy chọn) | **Lõi toán học**: mọi thuật toán AEC; không phụ thuộc giao diện, mạng hay phần cứng |
| `aec_dsp_backend` | FastAPI (ASGI), WebSocket, Docker | **Máy chủ DSP**: xử lý AEC qua REST, stream 16 ms, chuyển tiếp phòng gọi Cloud |
| `aec_desktop_app` | PyQt5, Matplotlib, sounddevice, OpenCV | **Ứng dụng Desktop** Windows/macOS: phòng thí nghiệm, gọi LAN/Cloud, stream, kiểm tra thiết bị |
| `aec_mobile_app` | Flutter (Android/iOS), Kotlin, Swift | **Ứng dụng Mobile**: không chứa DSP; dùng AEC phần cứng của điện thoại và gọi Backend |

### 3.2. Nguyên tắc kiến trúc

- **Phụ thuộc một chiều:** `core` không biết ai dùng nó. `backend` và `desktop` dùng `core`, không chiều ngược lại.
- **Một nguồn sự thật cho mô hình học sâu:** file duy nhất `aec_dsp_core/assets/neural_res_aec.tflite`, khoảng 305 KB.
- **Desktop 4 tầng MVC:**
  - `views/` chỉ hiển thị;
  - `controllers/` điều phối qua `QThread`/`pyqtSignal`;
  - `services/` lo mạng và âm thanh, không import PyQt5;
  - `models/` là dataclass thuần.
- **Mobile là thin client:** 0% thuật toán DSP viết bằng Dart; chỉ dùng AEC phần cứng của hệ điều hành và gọi Backend.
- **Hợp đồng giao thức** (codec PCM16, khung WebSocket, khung gọi LAN) phải giống nhau từng bit ở mọi đầu.

---

## 4. Chuỗi thuật toán DSP

```
x(n), d(n) ─► [1] High-pass 85 Hz ─► [2] Căn trễ ─► [3] Lọc thích nghi + [4] DTD ─► [5] Hậu lọc ─► e(n)
                                                                                     └─► [6] Đo ERLE
```

### 4.1. Tiền lọc thông cao Butterworth bậc 2, fc = 85 Hz

- **Mục đích:** bỏ thành phần DC và tiếng ù dưới 85 Hz. Hai thành phần này không mang giọng nói nhưng làm bộ lọc thích nghi hội tụ chậm.
- **Cài đặt:** `signal.butter(2, 85, btype="highpass", output="sos")`.
- **Bản thời gian thực:** lưu trạng thái `zi` giữa các khối để không gây tiếng "tách" ở biên khối.

### 4.2. Ước lượng độ trễ (tương quan chéo bằng FFT, GCC-PHAT)

```
r(k) = Σₙ d(n) · x(n − k),     D = argmaxₖ |r(k)|
```

- **Ý nghĩa:** D là độ dịch làm tín hiệu micro và loa giống nhau nhất, tức trễ phần cứng cộng đường truyền âm. x(n) được dịch D mẫu trước khi vào bộ lọc. Nhờ vậy bộ lọc không phải tốn hệ số để học khoảng trễ.
- **Tính toán:** dùng FFT nên độ phức tạp O(N·log N) thay vì O(N²).
- **Bản thời gian thực:**
  - dùng **GCC-PHAT có điều chuẩn**, phổ chéo chuẩn hóa biên độ để đỉnh trễ sắc hơn;
  - dự phòng tương quan bao năng lượng khi loa laptop méo;
  - giảm mẫu 4× khi tính;
  - chỉ khóa trễ mới khi đỉnh đủ mạnh hoặc lặp lại 2 lần;
  - dải tìm tối đa 600 ms.

### 4.3. NLMS — lọc thích nghi miền thời gian

```
ŷ(n)   = Σₖ w(k) · x(n − k)                       (k = 0 … L−1)
e(n)   = d(n) − ŷ(n)
w(k) ← w(k) + μ / (‖x‖² + ε) · e(n) · x(n − k)
```

- **L:** độ dài bộ lọc. L = 1024 ở 16 kHz phủ được 64 ms phản xạ.
- **μ:** bước học, từ 0,05 đến 0,80. μ lớn thì học nhanh nhưng dễ dao động.
- **Chuẩn hóa theo ‖x‖²:** tiếng loa to hay nhỏ đều học ổn định. ε chống chia cho 0.
- **Ưu / nhược:** dễ hiểu, hội tụ tốt. Nhưng tốn L phép nhân mỗi mẫu, nên chậm khi L lớn.

### 4.4. PBFDAF — lọc thích nghi miền tần số phân đoạn

PBFDAF là viết tắt của Partitioned Block Frequency-Domain Adaptive Filter.

```
Chia bộ lọc dài L thành P = L/B đoạn, mỗi đoạn B = 256 mẫu. Với mỗi khối mới:
  Xₚ(k)  = FFT₅₁₂([256 mẫu loa cũ | 256 mẫu loa mới])        (hàng đợi P khối)
  Ŷ(k)   = Σₚ Wₚ(k) · Xₚ(k)
  ŷ      = nửa sau IFFT(Ŷ)                                    (Overlap-Save)
  e      = d − ŷ
  Wₚ(k) ← λ·Wₚ(k) + μ / P(k) · conj(Xₚ(k)) · E(k)            (ràng buộc gradient)
```

- **P(k):** công suất loa tại từng tần số. Mỗi tần số có bước học riêng nên hội tụ nhanh hơn NLMS.
- **λ = 0,9998 (leakage):** giữ trọng số không trôi khi chạy lâu.
- **Ưu điểm:**
  - tích chập bằng FFT, nhanh hơn NLMS khoảng 10 lần;
  - độ trễ xử lý chỉ **một khối 16 ms**;
  - là nền tảng của AEC trong WebRTC và Speex.

### 4.5. Geigel DTD — phát hiện nói đè

DTD là viết tắt của Double-Talk Detector.

```
Nói đè  ⟺  |d(n)| > T · max |x(n − k)|   (k trong cửa sổ L mẫu gần nhất)
```

- **Ngưỡng T:** 0,85 khi xử lý offline, 0,95 khi chạy thời gian thực.
- **Khi phát hiện nói đè:** **đóng băng trọng số**, không cập nhật w. Nhờ vậy bộ lọc không học nhầm giọng người gần thành tiếng vọng.
- **Bản thời gian thực có thêm:**
  - 25 khối khởi động (khoảng 0,4 s);
  - điều kiện "người gần áp đảo": micro to hơn 3,5 lần mức loa;
  - chỉ học khi tín hiệu loa thật sự có tiếng (trên khoảng −46 dB), tránh học nhiễu nền.

### 4.6. Hậu lọc vang dư (Residual Echo Suppression)

Bộ lọc tuyến tính không xóa hết tiếng vọng **phi tuyến**, ví dụ do loa méo hay vỏ máy rung. Có 2 lựa chọn hậu lọc:

**a) Wiener STFT cổ điển:**

```
G(t,f) = max( Gmin , 1 − α · Pŷ(t,f) / (Pe(t,f) + Pŷ(t,f)) ),     E_sạch = G · E
```

- Ô thời gian – tần số nào nhiều tiếng vọng dư thì giảm mạnh; ô nào chủ yếu là giọng người gần thì giữ.
- Gmin chặn mức giảm tối đa để tránh tiếng "rè" kiểu musical noise. G được làm mượt theo thời gian.

**b) Neural RES (LiteRT/TFLite):** xem mục 6.

### 4.7. ERLE — chỉ số đánh giá

ERLE là viết tắt của Echo Return Loss Enhancement.

```
ERLE (dB) = 10 · log₁₀( E[d²] / E[e²] )
```

- Chỉ tính ở đoạn có tiếng loa và không nói đè.
- **Cách đọc:**
  - 10 dB: tiếng vọng giảm khoảng 3 lần biên độ;
  - 20 dB: giảm 10 lần;
  - 30 dB: gần như không còn nghe thấy.
- **Chuẩn tham khảo:** ITU-T G.168 hướng tới ≥ 20 dB.

---

## 5. AEC thời gian thực theo khối 16 ms

Lớp `StreamingPBFDAFAEC` (`aec_dsp_core/services/streaming_service.py`) xử lý từng khối 256 mẫu (16 ms ở 16 kHz). Lớp này dùng chung cho Desktop (gọi LAN/Cloud, Tab 3) và Backend (WebSocket stream).

Mỗi lần gọi `process_block(x, d)` chạy các bước:
1. Lọc thông cao có lưu trạng thái.
2. Cập nhật bộ đệm trễ; định kỳ ước lượng lại trễ (GCC-PHAT).
3. Lấy khối loa đã căn trễ, rồi FFT vào hàng đợi phân đoạn.
4. Tính ŷ và e = d − ŷ.
5. **Chốt chống phân kỳ** (mục 12.1).
6. Phát hiện nói đè, rồi cập nhật trọng số nếu được phép.
7. Hậu lọc Wiener overlap-add với cửa sổ Hann 50%.
8. Cập nhật ERLE làm mượt; trả về `(e, erle_db, dtd_active)`.

**Đặc tính quan trọng:**
- **Bật/tắt nóng** (`update_params(enable_aec=...)`): giữ trọng số đã học, nên bật lại thì khử được ngay, không phải học lại từ đầu.
- **An toàn luồng:** mọi thao tác đều khóa `self._lock`.
- **Chi phí:** khoảng **0,23 ms mỗi khối**, tức khoảng 1,5% ngân sách 16 ms.
- **Bộ lọc dài 2048 mẫu (128 ms)** cộng căn trễ tối đa 600 ms, đủ cho card âm thanh có độ trễ lớn.

---

## 6. Hậu lọc học sâu Neural RES

**Neural Residual Echo Suppressor:** một mạng nơ-ron nhỏ dự đoán **hệ số nén** cho từng dải tần.

| Thông số | Giá trị |
|---|---|
| Tần số lấy mẫu | 16 000 Hz |
| STFT | khung 512, bước nhảy 256, cửa sổ Hann tuần hoàn |
| Dải tần | 32 dải ERB (theo cảm nhận thính giác) |
| Đặc trưng mỗi dải | 6: log công suất e, ŷ, x; tỉ lệ ŷ/(e+ŷ); tỉ lệ x/(e+x); độ kết hợp (coherence) giữa e và x |
| Ngữ cảnh | 5 khung liên tiếp |
| Đầu vào → đầu ra | `[1, 5, 32, 6]` float32 → `[1, 1, 32, 1]` float32: hệ số nén từng dải, nội suy ra 257 bin |
| File | `aec_dsp_core/assets/neural_res_aec.tflite`, khoảng 305 KB |
| Huấn luyện | `scripts/train_neural_res_tflite.py` (sinh dữ liệu, huấn luyện, xuất TFLite, đo so với Wiener) |
| Runtime | `ai_edge_litert` → dự phòng `tf.lite` → nếu thiếu cả hai thì dùng **Wiener** và ghi nhãn trung thực "Wiener STFT (Dự phòng)" |

- **Vì sao kết hợp AEC tuyến tính với Neural (hybrid):** phần tuyến tính xử lý tiếng vọng chính một cách chính xác và giải thích được. Mạng nơ-ron chỉ xử lý phần phi tuyến còn dư, nên mô hình nhỏ, nhẹ và chạy được trên CPU.
- **Chi tiết kỹ thuật trên Windows:** mô hình được nạp bằng bytes (`model_content`) thay vì đường dẫn, để chạy được trong thư mục có dấu tiếng Việt. LiteRT được nạp **trước PyQt5** để tránh xung đột thư viện `msvcp140.dll`.

---

## 7. Ứng dụng Desktop — 4 tab chức năng

Khởi chạy: `python app.py` trong `aec_desktop_app/`. Biến môi trường `DSP_API_URL` và `DSP_API_KEY` (hoặc file `.env`, không đưa lên Git) trỏ tới máy chủ Cloud.

### Tab 1 · Phân tích AEC & Biểu đồ (xử lý offline)

| Nhóm | Chức năng |
|---|---|
| **0. Máy chủ DSP** | Chọn chạy **trên Cloud/LAN Backend** hoặc **Offline cục bộ**; tự dò máy chủ trong LAN (UDP 8781); hiện trạng thái và RTT |
| **1. Nguồn âm thanh** | • **Demo giả lập phòng vang + nói đè** (4 s, trễ 25 ms, nói đè 1,8–3,0 s) • **Nạp cặp file WAV** (loa & micro; tự chuyển mono và 16 kHz) • **Thu & khử vang Live**: phát ra loa và thu micro đồng thời, 4–20 giây. Tiếng phát ra loa là **âm mẫu**, **giọng bạn tự ghi âm** hoặc **một file WAV** |
| **2. Thuật toán & tham số** | NLMS hoặc PBFDAF; L = 256/512/1024/2048; μ = 0,05–0,80; bật/tắt AEC, High-pass, tự căn trễ, DTD, hậu lọc; chọn hậu lọc **Neural RES / Wiener / Tắt** |
| **3. Thực thi & kiểm chứng** | Chạy AEC (trên luồng nền); **Nghe Loa / Nghe Mic / Nghe Sau AEC**; **Xuất WAV trước & sau** |
| **Thẻ chỉ số** | ERLE (dB), trễ ước lượng, % thời gian nói đè, thời gian xử lý, nơi thực thi (Cloud / Offline) |
| **4 biểu đồ** | (1) sóng x(n); (2) d(n) so với e(n) kèm vùng DTD; (3) Spectrogram trước AEC; (4) Spectrogram sau AEC. Hai Spectrogram dùng chung thang màu dB |

**Thu bằng giọng thật** (Live, chọn "Giọng của tôi"):
1. Bấm **Ghi âm giọng tôi** rồi nói. Giọng này đóng vai người bên kia.
2. Bấm **Phát & Thu Live**: giọng được phát ra loa và micro thu lại kèm tiếng vọng thật của phòng. Có thể nói thêm lúc này để thử nói đè.
3. AEC chạy và vẽ biểu đồ. Nghe so sánh trước và sau.

### Tab 2 · Gọi Desktop ↔ Mobile (thời gian thực)

| Nhóm | Chức năng |
|---|---|
| **1. Phòng gọi** | **LAN:** mở phòng (TCP 8765, UDP 8766) hoặc **vào phòng LAN của Desktop khác**. **Cloud Relay:** tạo hoặc vào phòng theo mã, **tối đa 8 thiết bị**, gọi được khác mạng |
| **2. Công tắc AEC nóng** | Bật/tắt AEC ngay trong cuộc gọi; **dòng chẩn đoán AEC** (giữ ổn định, không nhảy chữ); **ô AEC của bên kia** (1–1: "AEC của Desktop bên kia: TẮT. Bạn sẽ nghe giọng mình vọng lại…"; nhiều người: liệt kê thiết bị đang tắt AEC); camera, micro; L, μ, High-pass, DTD, hậu lọc; reset bộ lọc |
| **3. Chỉ số trực tiếp** | ERLE, trạng thái DTD và trễ; 3 thanh mức âm (loa, micro trước AEC, sau AEC); thông tin bên kia; số gói Audio/Video gửi/nhận |
| **Video** | 1–1: khung lớn; nhiều người: **lưới tối đa 8 ô** (ô "Bạn" + 7 thiết bị), mỗi ô có nhãn AEC BẬT/TẮT |
| **Thông báo** | Toast và lịch sử 🔔 khi thiết bị vào, rời hoặc mất mạng; khi máy chủ hoặc thiết bị âm thanh đổi trạng thái |
| **Tự vào lại** | Mất mạng thì tự vào lại phòng Cloud (8 lần trong khoảng 58 s) |

### Tab 3 · Stream thời gian thực 16 ms

- Micro → khối 16 ms → AEC (trên **Cloud qua WebSocket nhị phân**, hoặc **cục bộ** `StreamingPBFDAFAEC`) → loa.
- Có công tắc nóng và hiện ERLE, DTD, mức âm theo thời gian thực.

### Tab 4 · Kiểm tra Micro & Loa

- Thử micro (mức tín hiệu) và thử loa.
- **Đo đường tiếng vọng Loa → Micro**: phát tín hiệu thử, đo độ trễ bằng `DelayEstimator` và độ mạnh của tiếng vọng.
- Dùng để kiểm tra thiết bị trước khi demo.

---

## 8. Ứng dụng Mobile

Flutter cho Android và iOS, kiến trúc **Feature-First** (`app / core / data / features / shared`). Mobile là **Pure Thin Client**: không chứa thuật toán DSP và không nhúng `.tflite`.

| Tab | Chức năng | AEC dùng |
|---|---|---|
| **DSP Studio** | Giống Tab 1 Desktop, nhưng xử lý trên **Backend** qua REST (`/api/v1/aec/process`) | Python Backend |
| **Live Hardware** | Thu micro và phát loa trực tiếp; stream 16 ms tới Backend qua WebSocket | AEC phần cứng của OS + Backend |
| **Gọi Online** | Gọi video/thoại với Desktop qua **LAN** (tự dò Desktop) hoặc **Cloud** (theo mã phòng); bật/tắt AEC, loa ngoài/tai nghe, micro, camera | **AEC phần cứng**: Android `AcousticEchoCanceler` (`VOICE_COMMUNICATION`), iOS `VoiceProcessingIO` |

**Vì sao Mobile dùng AEC phần cứng:** chip âm thanh của điện thoại có AEC được hãng hiệu chỉnh riêng cho loa và micro của máy. AEC này có độ trễ thấp và tiết kiệm pin. Desktop thì dùng AEC tự cài đặt (PBFDAF), là phần trọng tâm của đồ án.

---

## 9. Máy chủ DSP Backend

FastAPI (ASGI) đóng gói Docker (`python:3.12-slim-bookworm`, chạy bằng user không đặc quyền). Backend được tổ chức theo miền chức năng:

| Miền | Endpoint | Chức năng |
|---|---|---|
| `discovery/` | `GET /healthz/`, `GET /api/v1/health`, UDP 8781 | Kiểm tra sức khỏe; trả lời dò tìm máy chủ trong LAN |
| `studio/` | `POST /api/v1/demo/generate`, `POST /api/v1/aec/process`, `POST /api/v1/aec/demo-and-process` | Sinh tín hiệu phòng vang; xử lý AEC theo lô (PCM16 Base64) |
| `streaming/` | `WS /api/v1/ws/stream-aec` | Stream AEC 16 ms, khung nhị phân |
| `streaming/` | `WS /api/v1/ws/call/{room_id}?role=…&multi=1&action=create\|join` | **Cloud Call Relay**: phòng gọi tối đa 8 thiết bị, chuyển tiếp âm thanh, video và điều khiển, gắn `peer_id` từng người |
| `config/` | `/schema/`, `/swagger-ui/`, `/api/schema/redoc/` | Tài liệu OpenAPI |

**Bảo mật:**
- Xác thực API Key so sánh hằng thời gian (`Authorization: Bearer`, `Token` hoặc `X-API-Key`).
- Security headers: nosniff, DENY, COOP, Referrer-Policy.
- DTO bỏ trường lạ, chống mass-assignment.
- Giới hạn kích thước khung.
- Không commit `.env`, khóa bí mật hay địa chỉ máy chủ lên Git.

---

## 10. Gọi thoại / video: LAN và Cloud

### 10.1. Gọi LAN trực tiếp (không cần máy chủ)

```
 Desktop mở phòng                                   Mobile / Desktop khác
 TCP 0.0.0.0:8765, UDP 0.0.0.0:8766
          ◄── UDP broadcast "DGT501_AEC_DISCOVER" ──
          ── UDP JSON {app, host, port, name} ─────►  hiện danh sách phòng
          ◄──────── TCP connect (TCP_NODELAY) ───────
                 ═══ âm thanh + video + điều khiển 2 chiều ═══
```

**Khung gói tin**, dùng chung cho LAN và Cloud (`HEADER_STRUCT = ">BI"`):

```
┌──────────────┬─────────────────────────────┬─────────┐
│ 1 byte: type │ 4 byte: độ dài (uint32 BE)  │ payload │
└──────────────┴─────────────────────────────┴─────────┘
```

| type | Nội dung | Tần suất |
|---|---|---|
| `0x01` | Âm thanh PCM16 LE, 16 kHz mono | mỗi 16 ms |
| `0x02` | Ảnh JPEG 320×240 | khoảng 10 fps; bỏ khung khi hàng đợi đầy để ưu tiên âm thanh |
| `0x03` | JSON telemetry: `platform`, `aec_enabled`, `aec_mode`, `erle_db`, `video_enabled`… | 4 lần/giây |

- **Phòng LAN chỉ cho 1–1.** Thiết bị thứ hai nhận thông báo "phòng đang bận".

### 10.2. Gọi Cloud qua máy chủ (khác mạng, nhiều người)

- Mỗi thiết bị mở WebSocket tới `/api/v1/ws/call/{mã phòng}`. Máy chủ **chỉ chuyển tiếp**, không xử lý âm thanh, và gắn `peer_id` cho từng gói.
- **Mỗi Desktop nhận tiếng riêng của từng người**, trộn lại rồi phát ra loa. Khi nhiều người nói cùng lúc thì dùng giới hạn mềm `tanh`. **Chính tín hiệu đã trộn này là x(n) tham chiếu cho AEC.**
- **Giữ kết nối:**
  - ping mỗi 4 s;
  - Desktop chịu được **mất tín hiệu tới 10 s** trước khi coi là rớt mạng;
  - máy chủ loại thiết bị im lặng quá 12 s;
  - Desktop tự vào lại phòng.

### 10.3. Luồng âm thanh trên Desktop trong cuộc gọi (mỗi 16 ms)

```
bộ đệm jitter từng người ─► trộn ─► x(n) ─► PHÁT RA LOA
micro ─► d(n) ─► StreamingPBFDAFAEC(x, d) ─► e(n) ─► PCM16 ─► gửi cho cả phòng
```

x(n) chính là thứ vừa phát ra loa trong **cùng một callback âm thanh**, nên x và d luôn đồng bộ theo khối. Bộ lọc chỉ cần học thêm độ trễ card âm thanh và phản xạ phòng.

---

## 11. Bật / tắt AEC: ai nghe thấy tiếng vọng

**Quy tắc:** tiếng vọng sinh ra ở **thiết bị đang tắt AEC**, và **những người khác** nghe thấy, không phải chủ thiết bị đó.

### 11.1. Gọi 2 người (A và B)

| A | B | A nghe | B nghe |
|---|---|---|---|
| Bật | Bật | Sạch | Sạch |
| **Tắt** | Bật | Sạch | **Nghe lại giọng mình** |
| Bật | **Tắt** | **Nghe lại giọng mình** | Sạch |
| Tắt | Tắt | Nghe lại giọng mình | Nghe lại giọng mình; loa to có thể **rít/hú** vì tiếng chạy vòng A → B → A |

### 11.2. Gọi nhiều người (3–8 người)

Micro của máy tắt AEC thu **tiếng của tất cả người khác** rồi gửi lại cả phòng. Vì vậy mỗi người còn lại:
1. nghe lại **giọng mình**;
2. nghe **tiếng người khác bị đúp**: một lần trực tiếp, một lần trễ qua máy tắt AEC.

Có k máy tắt AEC thì mỗi người nghe tối đa k bản vọng. Từ 2 máy tắt trở lên, nguy cơ rít/hú tăng nhanh. **Muốn phòng sạch thì tất cả phải bật AEC**, hoặc máy tắt AEC phải đeo tai nghe.

Giao diện Tab 2 hiện cả **AEC của mình** lẫn **AEC của bên kia**, kèm câu giải thích ai sẽ nghe vọng.

---

## 12. Độ bền khi chạy thật

### 12.1. Chống phân kỳ: bật AEC không bao giờ tệ hơn tắt

**Vấn đề gặp khi test thật:**
- Micro laptop (ví dụ Realtek) có **bộ khử vang và AGC riêng của driver**, đã xóa tiếng vọng trước khi tín hiệu tới app.
- Bộ lọc vẫn trừ đi phần tiếng vọng đã học, nên e = d − ŷ lại **cộng thêm** bản sao giọng người bên kia.
- Kết quả: bật AEC thì bên kia nghe vọng, tắt AEC thì hết. Trông như AEC bị "ngược".

**Giải pháp trong lõi:**
- Khối nào AEC làm tín hiệu **to hơn micro gốc** (e > 1,05·d) thì gửi micro gốc.
- Phân kỳ nặng kéo dài (ŷ và e vượt xa d trong vài khối) thì **xóa trọng số** để học lại.
- Chỉ học khi tín hiệu loa đủ mạnh; giới hạn biên độ trọng số.
- Mô phỏng tình huống driver khử vang lúc bật lúc tắt: số khối bị bơm thêm vọng giảm **từ 34 xuống 5 trên 380**. Phòng bình thường vẫn khử khoảng 40–46 dB.

### 12.2. Các xử lý khác khi dùng thực tế

| Tình huống | Cách xử lý |
|---|---|
| Mạng lag 4–10 s | Thời gian chờ ping bằng ngưỡng mất mạng của app (10 s), không rớt cuộc gọi |
| Rớt mạng hẳn | Tự vào lại phòng Cloud: thử *join* trước; phòng trống thì *create* lại đúng mã; dừng sau khoảng 58 s |
| Bật lại AEC sau khi tắt | Giữ trọng số cũ, khử lại ngay (khoảng 30–40 dB sau 0,5–1,5 s) |
| Mới vào phòng chưa biết AEC bên kia | Hiện "đang chờ" thay vì hiện nhầm "TẮT" |
| Dòng chẩn đoán nhảy chữ | Trạng thái phụ thuộc tiếng nói phải giữ 1,5 s mới đổi; trạng thái "cứng" (AEC tắt, mất kết nối) hiện ngay |
| Jitter mạng | Bộ đệm 8192 mẫu (khoảng 0,5 s) cho từng người |
| Gọi HTTP chặn giao diện | Mọi tác vụ mạng và thu âm chạy trên `QThread`; bỏ phản hồi cũ theo số thứ tự |

---

## 13. Kết quả đo

### 13.1. Tín hiệu Demo 4 s (đo trực tiếp tầng thuật toán)

| Engine | Hậu lọc | ERLE | Tỉ lệ khối nói đè | Thời gian xử lý |
|---|---|---|---|---|
| NLMS | tắt | 10,95 dB | 11,4% | khoảng 350 ms |
| NLMS | Wiener | 14,11 dB | 11,4% | khoảng 330 ms |
| PBFDAF offline | tắt | 8,32 dB | 25,2% | khoảng 33 ms |
| PBFDAF offline | Wiener | 12,20 dB | 25,2% | khoảng 36 ms |
| Streaming PBFDAF, L = 2048 | Wiener | 14,30 dB | — | **0,23 ms/khối** (ngân sách 16 ms) |

- Trễ ước lượng 406 mẫu, tức khoảng 25,4 ms, khớp trễ 25 ms của Demo.
- PBFDAF nhanh hơn NLMS khoảng 10 lần.

### 13.2. Mô phỏng phòng có tiếng vọng rõ (AEC thời gian thực)

| Kịch bản | Mức khử |
|---|---|
| Luôn bật AEC | khoảng 44–46 dB |
| Bật → tắt → bật lại | khoảng 38–41 dB, ngay 0,5–1,5 s sau khi bật lại |
| Micro bị AGC đổi mức liên tục | khoảng 24–31 dB |
| Driver khử vang lúc bật lúc tắt | khoảng 15 dB; gần như không còn khối bị bơm thêm vọng |

### 13.3. Cách tự đo trên máy

- **Tab 1:** chọn *Thu & Khử vang Live → Giọng của tôi*, ghi âm, rồi bấm *Phát & Thu Live*. Đọc ERLE và so sánh 2 Spectrogram.
- **Tab 2:** khi người bên kia nói, ERLE ở mục 3 phải **trên khoảng 15 dB** sau 1–2 s.

---

## 14. Kiểm thử, CI/CD và đóng gói

### 14.1. Kiểm thử tự động

| Gói | Công cụ | Nội dung chính |
|---|---|---|
| `aec_dsp_core` | pytest (9 bài) | NLMS, PBFDAF, Neural RES, Wiener, streaming 16 ms, căn trễ lớn, an toàn luồng, **không bơm vọng khi micro sạch**, kiểm tra ranh giới import |
| `aec_dsp_backend` | pytest (20 bài) | REST, OpenAPI, WebSocket nhị phân, UDP Discovery, phòng Cloud nhiều người, API Key, security headers |
| `aec_desktop_app` | pytest + Qt offscreen (97 bài) | 4 tầng MVC, gọi LAN/Cloud thật qua relay cục bộ, tự vào lại phòng, hiển thị AEC bên kia, chẩn đoán AEC, ghi âm giọng → AEC, lưới video… |
| `aec_mobile_app` | `flutter analyze` (strict) + `flutter test` | Codec, giao thức, widget |

Chất lượng mã:
- `ruff` (lint) và `pyrefly` (kiểm tra kiểu) cho các gói Python.
- File code giữ dưới khoảng 400 dòng; vượt thì tách module con.
- Commit theo chuẩn Conventional Commits.

### 14.2. CI/CD (`.github/workflows/deploy-backend.yml`)

- Mỗi lần đẩy lên `main`:
  - chạy ruff và pytest cho 3 gói Python;
  - chạy `flutter analyze` và `flutter test`.
- Nếu có thay đổi ở `aec_dsp_core/` hoặc `aec_dsp_backend/`, workflow **deploy Backend lên máy chủ Cloud** bằng Docker.

### 14.3. Đóng gói ứng dụng Desktop

| Nền tảng | Cách làm | Kết quả |
|---|---|---|
| Windows | `packaging/build_desktop.ps1` (PyInstaller, chế độ onedir) | Thư mục `DGT501_AEC_Desktop/` có `.exe` và file `.zip` để mang sang máy khác |
| macOS | `packaging/build_desktop.sh` chạy trên Mac (PyInstaller + ký ad-hoc + `ditto`) | `DGT501_AEC_Desktop.app`, có quyền Micro / Camera / Mạng cục bộ |
| macOS (gửi nhanh) | Gói mã nguồn kèm `run_mac.command` | Bấm đúp là tự tạo môi trường Python, cài thư viện và chạy |

File `.env` (địa chỉ máy chủ, API key) không nằm trong gói. Khi cần gọi Cloud thì gửi riêng.

---

## 15. Kịch bản demo trước hội đồng

**Chuẩn bị:**
- 1 laptop Desktop và 1 điện thoại (hoặc laptop thứ hai).
- Loa ngoài, không đeo tai nghe.
- Tắt *Audio enhancements* của micro Windows.
- Chạy Tab 4 kiểm tra micro và loa trước.

| Bước | Thời gian | Làm gì | Nói gì |
|---|---|---|---|
| 1 | 1' | Mở slide sơ đồ mục 2 | Bài toán tiếng vọng, 4 tín hiệu x, d, ŷ, e |
| 2 | 2' | **Tab 1**, Demo có sẵn → chỉ 4 biểu đồ và ERLE | Pipeline 5 bước; Spectrogram sau AEC tối đi ở vùng tiếng vọng nhưng giữ đoạn nói đè |
| 3 | 1' | Đổi NLMS ↔ PBFDAF, đổi L và μ, bật/tắt từng khối | So sánh thời gian chạy và ERLE; vai trò của DTD và hậu lọc |
| 4 | 2' | **Tab 1 Live**: "Giọng của tôi" → ghi âm → *Phát & Thu Live* (nói đè một đoạn) → *Nghe Mic* rồi *Nghe Sau AEC* | Tiếng vọng thật của phòng hội đồng bị khử; giọng nói đè vẫn còn |
| 5 | 3' | **Tab 2**: gọi Desktop ↔ Mobile (Cloud hoặc LAN), cả hai bật AEC | Âm thanh sạch, ERLE trên khoảng 15 dB ở mục 3 |
| 6 | 2' | Desktop **tắt AEC** → người cầm điện thoại nghe lại giọng mình → **bật lại** → hết ngay | Quy tắc "bên kia nghe vọng"; ô "AEC của bên kia" giải thích trên màn hình; bật lại không cần học lại |
| 7 | 1' | (Tùy chọn) phòng 3 người, một máy tắt AEC | Tiếng đúp và nhiều lớp vọng |
| 8 | 1' | Mở kiến trúc 4 gói, CI xanh | Lõi dùng chung, Mobile thin client, kiểm thử tự động |

---

## 16. Câu hỏi phản biện thường gặp

**1. Vì sao chọn PBFDAF thay vì NLMS?**
PBFDAF dùng FFT để tính tích chập và cập nhật theo khối, nên nhanh hơn khoảng 10 lần. Mỗi tần số có bước học chuẩn hóa riêng nên hội tụ nhanh hơn với giọng nói (phổ không phẳng). Độ trễ chỉ 1 khối, 16 ms. NLMS vẫn được giữ trong Tab 1 để so sánh và giảng giải.

**2. Vì sao cần DTD?**
Khi hai bên cùng nói, micro chứa giọng người gần. Nếu vẫn cập nhật trọng số, bộ lọc sẽ học nhầm giọng đó thành tiếng vọng rồi trừ đi, làm méo giọng hoặc phân kỳ. DTD đóng băng việc học trong lúc đó.

**3. Vì sao còn cần hậu lọc khi đã có bộ lọc thích nghi?**
Bộ lọc FIR chỉ mô hình được phần **tuyến tính** của đường âm. Loa méo, vỏ máy rung và AGC tạo phần **phi tuyến**. Hậu lọc Wiener hoặc Neural nén phần dư này theo từng ô thời gian – tần số.

**4. Vì sao Neural RES nhỏ như vậy mà vẫn hữu ích?**
Mạng không xử lý toàn bộ tín hiệu. Nó chỉ dự đoán hệ số nén cho 32 dải từ 6 đặc trưng đã chuẩn hóa. Phần việc nặng do bộ lọc tuyến tính làm. Kiến trúc hybrid này nhẹ, giải thích được và có Wiener làm dự phòng.

**5. Độ dài bộ lọc L chọn thế nào?**
L phải phủ thời gian vang của phòng sau khi đã căn trễ. L = 2048 ở 16 kHz bằng 128 ms, đủ cho phòng làm việc. Trễ phần cứng (có thể vài trăm ms) do bước căn trễ GCC-PHAT gánh, không tốn hệ số lọc.

**6. ERLE bao nhiêu là đạt?**
Trên 10 dB là nghe rõ khác biệt. ITU-T G.168 hướng tới ≥ 20 dB. Hệ thống đạt khoảng 14 dB trên Demo khó (có nói đè và phi tuyến) và khoảng 40 dB trong mô phỏng phòng tuyến tính.

**7. Vì sao Mobile không chạy thuật toán của nhóm?**
Điện thoại có AEC phần cứng được hãng hiệu chỉnh riêng cho loa và micro của máy, độ trễ thấp và tiết kiệm pin. Đồ án tập trung cài đặt và đánh giá AEC trên Desktop và máy chủ. Mobile đóng vai đầu cuối thực tế, còn tab DSP Studio trên Mobile gọi cùng lõi thuật toán qua Backend.

**8. Có lúc bật AEC lại nghe vọng hơn tắt, vì sao?**
Khi driver micro đã tự khử vang, bộ lọc mang trọng số cũ sẽ bơm thêm vọng. Hệ thống đã thêm chốt "không bao giờ gửi to hơn micro gốc" và tự xóa trọng số khi phân kỳ (mục 12.1).

**9. Xử lý thế nào khi mạng không ổn định?**
Có bộ đệm jitter cho từng người, ping giữ kết nối, chịu được lag tới 10 s, và tự vào lại phòng. Video bị bỏ khung trước để ưu tiên âm thanh.

**10. Đồng bộ đồng hồ giữa hai máy thì sao?**
Hiện chưa bù lệch xung nhịp (clock drift). Bộ lọc thích nghi tự bám theo khi lệch nhỏ. Đây là một hướng phát triển (mục 17).

---

## 17. Hạn chế và hướng phát triển

| Hạn chế hiện tại | Hướng cải thiện |
|---|---|
| Chưa bù lệch xung nhịp loa/micro khác thiết bị (ví dụ loa HDMI với micro laptop) | Ước lượng drift và resample thích nghi |
| Phụ thuộc chất lượng micro/driver (AGC, khử vang riêng của Realtek) | Mở micro ở chế độ *raw* (WASAPI) để bỏ qua xử lý của driver |
| Phòng LAN chỉ 1–1 | Cho phép nhiều kết nối LAN, hoặc dùng Cloud |
| Chưa khử ồn và tự cân mức (AGC) phía Desktop | Thêm khối khử ồn và AGC sau AEC |
| Neural RES huấn luyện trên dữ liệu tổng hợp | Huấn luyện thêm bằng dữ liệu thật (AEC Challenge) và lượng tử hóa int8 |
| Mobile phụ thuộc AEC phần cứng | So sánh với AEC phần mềm trên Backend qua stream 16 ms |
| Chưa có bản `.app` macOS build sẵn bằng CI | Thêm job macOS vào GitHub Actions |

---

## 18. Phụ lục: bảng tham số và bản đồ mã nguồn

### 18.1. Tham số mặc định

| Tham số | Offline (Tab 1) | Thời gian thực (gọi / stream) |
|---|---|---|
| Tần số lấy mẫu | 16 000 Hz | 16 000 Hz |
| Thuật toán | NLMS hoặc PBFDAF | PBFDAF streaming |
| Độ dài bộ lọc L | 1024 | 2048 (128 ms) |
| Bước học μ | 0,25–0,30 | 0,30 |
| Khối B | 256 | 256 (16 ms) |
| Ngưỡng DTD | 0,85 | 0,95 |
| Căn trễ tối đa | 150 ms | 600 ms |
| Hậu lọc | Neural RES / Wiener / tắt | Wiener overlap-add |
| Bộ đệm jitter | — | 8192 mẫu mỗi người |
| Phòng Cloud | — | tối đa 8 thiết bị |

### 18.2. Cổng và giao thức

| Cổng / đường dẫn | Dùng cho |
|---|---|
| TCP 8765 | Phòng gọi LAN |
| UDP 8766 | Dò tìm phòng gọi LAN (`DGT501_AEC_DISCOVER`) |
| UDP 8781 | Dò tìm máy chủ DSP trong LAN |
| HTTP 8780 | Backend mặc định khi chạy cục bộ |
| `WS /api/v1/ws/stream-aec` | Khung lên `[seq u32][n u16][x PCM16][d PCM16]`, khung về `[seq u32][flags u8][erle f32][e PCM16]` (số nguyên big-endian, PCM little-endian) |
| `WS /api/v1/ws/call/{room}` | Cloud Call Relay nhiều người |

### 18.3. Bản đồ mã nguồn chính

| Thành phần | File |
|---|---|
| AEC thời gian thực | `aec_dsp_core/services/streaming_service.py` (`StreamingPBFDAFAEC`) |
| AEC theo lô | `aec_dsp_core/services/aec_service.py`, `filters/nlms.py`, `filters/pbfdaf.py` |
| Tiền xử lý, DTD, trễ | `aec_dsp_core/processors/preprocessing.py` |
| Hậu lọc | `aec_dsp_core/processors/wiener.py`, `processors/neural_res.py` |
| Chỉ số ERLE | `aec_dsp_core/processors/metrics.py` |
| Sinh dữ liệu demo | `aec_dsp_core/services/demo_service.py` |
| Huấn luyện mô hình | `scripts/train_neural_res_tflite.py` |
| Backend | `aec_dsp_backend/` (`studio/`, `streaming/`, `discovery/`, `common/`) |
| Desktop Tab 1 | `aec_desktop_app/views/main_window.py`, `controllers/aec_controller.py`, `controllers/live_probe_controller.py`, `views/plot_canvas.py` |
| Desktop Tab 2 | `views/lan_call_view.py`, `controllers/lan_call_controller.py`, `services/lan_call_service.py`, `services/cloud_call_transport.py`, `services/lan_call_media.py`, `models/call_diagnosis.py` |
| Desktop Tab 3 / 4 | `views/live_stream_view.py`, `services/live_stream_service.py` / `views/device_test_view.py`, `services/audio_device_test_service.py` |
| Mobile | `aec_mobile_app/lib/features/` (`aec_studio`, `live_hardware`, `lan_call`), `android/.../MainActivity.kt`, `ios/Runner/AppDelegate.swift` |
| Quy tắc kiến trúc | `AGENTS.md` (gốc và từng gói) |
| Tài liệu hệ thống chi tiết | `aec_desktop_app/TAI_LIEU_HE_THONG.md` |

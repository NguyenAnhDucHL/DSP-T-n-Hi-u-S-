# HƯỚNG DẪN TRÌNH BÀY CODE ỨNG DỤNG DESKTOP AEC (DGT501)

> Tài liệu này dùng khi **mở code ra trình bày với thầy**. Nó trả lời 4 câu hỏi:
> 1. Desktop dùng **thuật toán nào**?
> 2. Code của từng thuật toán **nằm ở file nào, dòng nào**?
> 3. Âm thanh **đi qua những bước nào** (luồng xử lý) trong từng tab?
> 4. Mỗi bước **xử lý ra sao** (công thức ↔ dòng code)?
>
> Mọi đường dẫn bấm được trong VS Code. Số dòng ứng với code trên nhánh `main` ở commit `1a3f657`.

---

## 0. Tóm tắt 30 giây (câu mở đầu khi trình bày)

> "Ứng dụng Desktop viết bằng **Python + PyQt5**, chia **4 tầng MVC**: View → Controller → Service → Model.
> Desktop **không tự viết lại thuật toán**: mọi phép toán DSP nằm trong gói lõi dùng chung **`aec_dsp_core`**
> (chỉ dùng `numpy` và `scipy`). Lõi gồm 5 khối nối tiếp:
> **lọc thông cao 85 Hz → ước lượng và bù trễ → bộ lọc thích nghi PBFDAF (hoặc NLMS) → phát hiện nói đè (DTD) → hậu lọc dập vang dư (Wiener hoặc Neural TFLite)**.
> Desktop có 2 cách chạy lõi: **chạy cả đoạn âm thanh** (Tab 1, `AECService`) và **chạy từng khối 16 ms** (Tab 2 gọi thoại, Tab 3 stream; dùng `StreamingPBFDAFAEC`).
> Có thể chạy tại máy (Local) hoặc gửi lên Server FastAPI (Cloud). Nếu Server lỗi, app tự chuyển về Local."

---

## 1. Bản đồ thư mục: thuật toán ở đâu, giao diện ở đâu

```text
DSP-T-n-Hi-u-S-/
├── aec_dsp_core/                  ← LÕI TOÁN HỌC (Desktop import trực tiếp, KHÔNG sao chép)
│   ├── constants.py               ← hằng số: 16 kHz, STFT 512/256, 32 dải ERB...
│   ├── models.py                  ← AECConfig (tham số), AECResult (kết quả)
│   ├── filters/
│   │   ├── pbfdaf.py              ← ★ Bộ lọc thích nghi miền tần số PBFDAF (bản xử lý cả đoạn)
│   │   └── nlms.py                ← ★ Bộ lọc thích nghi miền thời gian NLMS
│   ├── processors/
│   │   ├── preprocessing.py       ← ★ High-pass Butterworth, ước lượng trễ, Geigel DTD
│   │   ├── wiener.py              ← ★ Hậu lọc Wiener trên STFT
│   │   ├── neural_res.py          ← ★ Hậu lọc mạng nơ-ron TFLite (32 dải ERB)
│   │   └── metrics.py             ← ERLE, RMS dB
│   ├── services/
│   │   ├── aec_service.py         ← ★ Pipeline xử lý CẢ ĐOẠN (Tab 1)
│   │   ├── streaming_service.py   ← ★★ Pipeline THỜI GIAN THỰC 16 ms (Tab 2, Tab 3)
│   │   └── demo_service.py        ← sinh tín hiệu demo (phòng vang + nói đè)
│   └── assets/neural_res_aec.tflite  ← mô hình nơ-ron (file duy nhất)
│
└── aec_desktop_app/               ← ỨNG DỤNG DESKTOP (PyQt5, 4 tầng)
    ├── app.py                     ← điểm khởi chạy: lắp ráp View + Controller + Service
    ├── views/        (Tầng 1)     ← giao diện, biểu đồ; KHÔNG chứa thuật toán
    ├── controllers/  (Tầng 2)     ← nhận sự kiện nút bấm → gọi Service → cập nhật View
    ├── services/     (Tầng 3)     ← thu/phát âm thanh, mạng, gọi lõi aec_dsp_core
    └── models/       (Tầng 4)     ← dataclass dữ liệu thuần
```

**Quy tắc kiến trúc nên nói với thầy:**
- `aec_dsp_core` **cấm** import PyQt5, sounddevice hay socket. Nhờ vậy cùng một thuật toán chạy được trên Desktop, trên Server FastAPI (cho Mobile) và trong test.
- View chỉ hiển thị và phát tín hiệu (signal). Mọi việc nặng (thu âm, gọi mạng, chạy AEC) đều chạy trên **luồng nền** (`QThread` hoặc `threading.Thread`), nên giao diện không bị đơ.

---

## 2. Ký hiệu dùng xuyên suốt (giống trong code)

| Ký hiệu | Tên biến trong code | Ý nghĩa |
|---|---|---|
| `x(n)` | `x_far` | Tín hiệu **loa** (giọng người bên kia), còn gọi là tín hiệu tham chiếu (far-end) |
| `d(n)` | `d_mic` | Tín hiệu **micro** = tiếng vọng + giọng mình + nhiễu |
| `ŷ(n)` | `y_hat`, `y_blk` | **Tiếng vọng ước lượng** do bộ lọc tạo ra |
| `e(n)` | `e_out`, `e_blk` | **Sai số** = `d − ŷ`, cũng là tín hiệu sạch gửi đi |
| `w`, `W` | `weights`, `_W` | Hệ số bộ lọc (mô phỏng đường truyền loa → phòng → mic) |
| `μ` | `step_size` | Bước học (thanh trượt "Step size", mặc định 0.30) |
| `L` | `filter_length` | Độ dài bộ lọc (Tab 1 mặc định 1024, gọi thoại 2048 mẫu = 128 ms) |
| `B` | `block_size` | 256 mẫu = **16 ms** ở 16 kHz |

Mô hình vật lý: `d(n) = h(n) * x(n) + s(n) + v(n)`, trong đó `h` là đáp ứng xung phòng, `s` là giọng mình và `v` là nhiễu.
Mục tiêu: tìm `w ≈ h` để `e(n) = d(n) − w*x(n) ≈ s(n) + v(n)`.

---

## 3. Các thuật toán: công thức ↔ vị trí code

### 3.1. Lọc thông cao Butterworth 85 Hz (tiền xử lý)
- **Mục đích:** bỏ thành phần DC và tiếng ù tần số thấp. Nếu không bỏ, bộ lọc thích nghi sẽ "học" cả nhiễu này.
- **Công thức:** Butterworth bậc 2, dạng SOS (`scipy.signal.butter(..., output="sos")`).
- **Code:**
  - Bản xử lý cả đoạn: [preprocessing.py:26](../aec_dsp_core/processors/preprocessing.py#L26) (`ButterworthHighPass`).
  - Bản thời gian thực, giữ trạng thái `zi` giữa các khối để không bị "giật" ở biên khối: [streaming_service.py:310-314](../aec_dsp_core/services/streaming_service.py#L310-L314).

### 3.2. Ước lượng và bù độ trễ loa → micro
- **Mục đích:** âm thanh ra loa phải mất 20–350 ms (driver và không khí) mới vào mic. Nếu trễ dài hơn cửa sổ bộ lọc `L` thì bộ lọc không bao giờ "thấy" được tiếng vọng.
- **Bản cả đoạn (Tab 1):** dùng tương quan chéo bằng FFT và lấy độ trễ có đỉnh lớn nhất trong khoảng `[0, max_lag]`.
  `τ̂ = argmax_τ |Σ d(n)·x(n−τ)|`, xem [preprocessing.py:59-90](../aec_dsp_core/processors/preprocessing.py#L59-L90). Sau đó dịch `x` đi `τ̂` mẫu bằng [align_reference](../aec_dsp_core/processors/preprocessing.py#L16).
- **Bản thời gian thực (gọi thoại):** dùng **GCC-PHAT** trên tín hiệu giảm mẫu 4 lần, tìm trễ tối đa 600 ms, xem [streaming_service.py:193-277](../aec_dsp_core/services/streaming_service.py#L193-L277):
  `R(τ) = IFFT{ D(f)·X*(f) / (|D(f)·X*(f)| + 0.12·mean|·| + ε) }`
  - Chia cho biên độ (PHAT) làm đỉnh trễ sắc hơn. Số hạng 0.12·mean giúp không khuếch đại nhiễu nền.
  - Nếu đỉnh yếu (tỉ số đỉnh/nền < 4), code thử thêm tương quan theo **đường bao năng lượng** (dòng 228-248), hữu ích khi loa laptop bị méo pha.
  - Độ trễ mới chỉ được chấp nhận khi **ổn định**: đỉnh rất mạnh (≥ 6.5) hoặc 2 lần đo liên tiếp lệch nhau ≤ 96 mẫu (dòng 265-271). Như vậy không bị reset bộ lọc vô cớ.
  - Phần trễ đã bù được lấy ra từ hàng đợi trễ `_x_delay_line`: [streaming_service.py:279-285](../aec_dsp_core/services/streaming_service.py#L279-L285).

### 3.3. Bộ lọc thích nghi NLMS (miền thời gian)
- **Công thức** (cập nhật từng mẫu):
  `ŷ(n) = wᵀx(n)`, `e(n) = d(n) − ŷ(n)`, `w ← w + μ·e(n)·x(n) / (‖x(n)‖² + ε)`
- **Code:** [nlms.py:47-63](../aec_dsp_core/filters/nlms.py#L47-L63). Mỗi dòng code khớp một dòng công thức.
- **Nhận xét:** dễ hiểu nhưng chậm. Mỗi mẫu tốn `O(L)` phép nhân, và hội tụ chậm với giọng nói vì phổ giọng nói không phẳng. Vì vậy NLMS chỉ dùng để **so sánh** trong Tab 1.

### 3.4. ★ Bộ lọc thích nghi PBFDAF (miền tần số, phân đoạn): thuật toán chính
**PBFDAF** = Partitioned-Block Frequency-Domain Adaptive Filter, dùng phương pháp Overlap-Save.

- **Ý tưởng:** chia bộ lọc dài `L` thành `P = L/B` đoạn, mỗi đoạn dài `B = 256`. Tích chập được tính bằng phép nhân trong miền FFT nên nhanh hơn NLMS nhiều. Mỗi tần số được chuẩn hóa bước học riêng nên hội tụ nhanh với giọng nói.
- **Các bước trong 1 khối** (code trong [pbfdaf.py:52-116](../aec_dsp_core/filters/pbfdaf.py#L52-L116); bản thời gian thực ở [streaming_service.py:328-338](../aec_dsp_core/services/streaming_service.py#L328-L338) và [streaming_service.py:409-433](../aec_dsp_core/services/streaming_service.py#L409-L433)):

| Bước | Công thức | Code ([pbfdaf.py](../aec_dsp_core/filters/pbfdaf.py)) |
|---|---|---|
| 1. Đẩy phổ loa mới vào hàng trễ FDL | `X₀ = FFT([x_cũ, x_mới])` (2B điểm) | dòng 77-80 |
| 2. Ước lượng tiếng vọng | `Ŷ = Σₚ Wₚ·Xₚ` → `ŷ = nửa sau IFFT(Ŷ)` | dòng 82-83 |
| 3. Sai số | `e = d − ŷ` | dòng 84 |
| 4. Kiểm tra nói đè, nếu có thì **không học** | Geigel DTD | dòng 89-95 |
| 5. Ước lượng công suất từng tần số | `P(k) ← 0.8·P(k) + 0.2·Σₚ|Xₚ(k)|²` | dòng 97-99 |
| 6. Bước học chuẩn hóa | `μ(k) = μ_eff / (P(k) + δ)` | dòng 104-105 |
| 7. Cập nhật có **ràng buộc gradient** | `Wₚ ← Wₚ + FFT([ IFFT(μ(k)·Xₚ*·E)[:B] , 0 ])` | dòng 107-112 |

- Bước 7 cắt nửa sau của gradient về 0 để bộ lọc vẫn là tích chập **tuyến tính** (không bị vòng). Đây là điểm khác giữa FDAF có ràng buộc và không ràng buộc.
- **Bản thời gian thực có thêm** (trong `streaming_service.py`):
  - Hệ số rò `leakage = 0.9998` (dòng 422, 427): trọng số tự giảm nhẹ để không bị "kẹt" ở giá trị cũ.
  - Giới hạn độ lớn trọng số `|W| ≤ 12` (dòng 431-433): chặn bùng nổ số học.

### 3.5. Phát hiện nói đè (Double-Talk Detector, DTD)
- **Vấn đề:** khi mình nói cùng lúc với người bên kia, `e` chứa giọng mình. Nếu bộ lọc vẫn học thì nó sẽ cố "khử" luôn giọng mình và bị lệch (phân kỳ).
- **Geigel cổ điển** (Tab 1): báo nói đè khi `|d(n)| > T · max|x(n−k)|`, với `T = 0.85`. Xem [preprocessing.py:93-101](../aec_dsp_core/processors/preprocessing.py#L93-L101).
- **DTD tự hiệu chuẩn** (thời gian thực): [streaming_service.py:385-407](../aec_dsp_core/services/streaming_service.py#L385-L407).
  - Học **độ lợi loa → mic** `echo_gain` (dòng 409-412), vì máy Windows bật Mic Boost có thể làm tiếng vọng to gấp 3–5 lần tiếng loa.
  - Báo nói đè khi mic to hơn **1.35 lần** tiếng vọng dự kiến và đỉnh mic vượt ngưỡng; hoặc khi mic to hơn **6 lần** tiếng loa.
  - Không báo nói đè nếu bộ lọc đang khử tốt (`e_rms < 0.72·d_rms`).

### 3.6. Chốt an toàn chống phân kỳ (phần nhóm tự bổ sung khi test thực tế)
Code ở [streaming_service.py:351-380](../aec_dsp_core/services/streaming_service.py#L351-L380):
1. **Phân kỳ cứng:** nếu `ŷ > 1.25·d` và `e > 1.45·d` (bộ lọc đang làm tiếng to lên), gửi `d` gốc. Nếu điều này lặp lại 5 khối liên tiếp thì **reset trọng số** và đo lại trễ.
2. **"Không bao giờ to hơn mic gốc"** (`NEVER_LOUDER_RATIO = 1.05`): nếu `e_rms > 1.05·d_rms` thì gửi `d` thay vì `e`.
   - Lý do (gặp khi test thật): driver Realtek trên Windows đã tự khử vang, nên `d` không còn tiếng vọng. Khi đó `d − ŷ` lại **bơm** tiếng vọng vào. Chốt này sửa lỗi "bật AEC lại bị vọng".

### 3.7. Hậu lọc dập vang dư (Residual Echo Suppression)
Bộ lọc tuyến tính không khử được phần **phi tuyến** (loa bị méo, rè), nên cần thêm một tầng hậu lọc trên miền STFT.

**a) Wiener STFT** ([wiener.py:28-55](../aec_dsp_core/processors/wiener.py#L28-L55)):
- Độ lợi: `G(k,t) = max( g_min , 1 − α·|Ŷ|² / (|E|² + |Ŷ|²) )`, với `α = 0.9` và `g_min = 0.08`.
- Làm mượt theo thời gian `G_t = 0.4·G_{t−1} + 0.6·G_t` để tránh "nhạc nền" (musical noise), rồi tính `e_sạch = ISTFT(E·G)`.

**b) Bản thời gian thực kiểu WebRTC AEC3** ([streaming_service.py:435-482](../aec_dsp_core/services/streaming_service.py#L435-L482)): xử lý từng khung Hann 512 điểm rồi ghép bằng Overlap-Add.
- **Chỉ có tiếng loa** (mình im): ước lượng vang `P_echo = max(|Ŷ|², c·P_loa)` và dập mạnh, `G ≥ 0.015`. Cách này khử được cả phần méo loa.
- **Nói đè:** dập nhẹ, `G ≥ 0.40`, để **giữ giọng mình**.
- Độ lợi giảm nhanh (hệ số 0.25) và tăng chậm (0.55), giúp chống tiếng vọng "lọt" ra ở đầu âm tiết.

**c) Neural RES TFLite** ([neural_res.py](../aec_dsp_core/processors/neural_res.py)), chỉ dùng ở Tab 1:
- Mỗi khung STFT được gom thành **32 dải ERB** (gần với cách tai người nghe), mỗi dải có **6 đặc trưng**: log công suất E, Ŷ, X; tỉ lệ Ŷ/(E+Ŷ); X/(E+X); độ tương quan E–X. Xem [neural_res.py:103-141](../aec_dsp_core/processors/neural_res.py#L103-L141).
- Ghép 5 khung liên tiếp thành đầu vào `[1, 5, 32, 6]`. Mô hình trả về độ lợi `[1, 1, 32, 1]` cho từng dải ([neural_res.py:178-181](../aec_dsp_core/processors/neural_res.py#L178-L181)).
- Nội suy độ lợi từ 32 dải ra 257 bin, nhân với phổ E, rồi ghép lại bằng Overlap-Add ([neural_res.py:183-196](../aec_dsp_core/processors/neural_res.py#L183-L196)).
- Nếu máy thiếu runtime TFLite, app **tự chuyển sang Wiener** ([aec_service.py:116-123](../aec_dsp_core/services/aec_service.py#L116-L123)).

### 3.8. Chỉ số đánh giá ERLE
- **Công thức:** `ERLE = 10·log₁₀( E[d²] / E[e²] )` dB. ERLE càng lớn thì càng khử được nhiều tiếng vọng: 10 dB tương đương còn 1/10 năng lượng, 20 dB còn 1/100.
- **Code:** [metrics.py:18-34](../aec_dsp_core/processors/metrics.py#L18-L34).
- **Lưu ý khi đo** ([aec_service.py:129-132](../aec_dsp_core/services/aec_service.py#L129-L132)):
  - Bỏ 0.3 giây đầu (bộ lọc đang hội tụ).
  - Chỉ tính những đoạn **có tiếng loa** và **không nói đè**. Nếu tính cả đoạn nói đè thì giọng mình bị đếm như "vang chưa khử", và ERLE sẽ thấp sai.
- Bản thời gian thực dùng trung bình trượt hàm mũ ([streaming_service.py:486-497](../aec_dsp_core/services/streaming_service.py#L486-L497)).

---

## 4. Hai "động cơ" xử lý mà Desktop gọi

| | `AECService.process()` | `StreamingPBFDAFAEC.process_block()` |
|---|---|---|
| File | [aec_service.py:55](../aec_dsp_core/services/aec_service.py#L55) | [streaming_service.py:287](../aec_dsp_core/services/streaming_service.py#L287) |
| Dữ liệu vào | **Cả đoạn** (vài giây) | **1 khối 256 mẫu = 16 ms** |
| Dùng ở | Tab 1 (phân tích và biểu đồ) | Tab 2 (gọi thoại), Tab 3 (stream) |
| Bù trễ | Tương quan chéo 1 lần | GCC-PHAT liên tục, khóa trễ khi ổn định |
| Bộ lọc | PBFDAF **hoặc** NLMS (chọn trên UI) | PBFDAF có rò, giới hạn trọng số, chốt phân kỳ |
| Hậu lọc | Neural TFLite / Wiener / Tắt | Wiener kiểu AEC3 theo khối (Overlap-Add) |
| Trả về | `AECResult` (x, d, e, ŷ, mặt nạ DTD, trọng số, ERLE...) | `(e_khối, erle_db, dtd_active)` |

**Thứ tự pipeline cả đoạn** ([aec_service.py:55-149](../aec_dsp_core/services/aec_service.py#L55-L149)):
```text
x, d ──► High-pass 85 Hz ──► Ước lượng trễ τ̂ ──► dịch x đi τ̂ ──► PBFDAF/NLMS (+DTD) ──► e, ŷ
     ──► Hậu lọc (Neural / Wiener) ──► e_sạch ──► ERLE, % nói đè ──► AECResult
```
Khi bỏ chọn "Bật AEC" thì app trả về `e = d` (chế độ bỏ qua, Bypass), xem dòng 86-101.

**Thứ tự pipeline 1 khối 16 ms** ([streaming_service.py:287-500](../aec_dsp_core/services/streaming_service.py#L287-L500)):
```text
x_khối, d_khối ─► High-pass (giữ trạng thái) ─► cập nhật hàng trễ + GCC-PHAT (định kỳ)
 ─► lấy x đã bù trễ ─► PBFDAF: ŷ, e = d − ŷ ─► chốt phân kỳ / "không to hơn mic"
 ─► DTD tự hiệu chuẩn ─► (không nói đè) cập nhật W ─► hậu lọc STFT + Overlap-Add
 ─► ERLE trượt ─► cắt [-1, 1] ─► trả e_khối
```

---

## 5. Luồng code theo từng tab của Desktop

### 5.0. Khởi động app: [app.py](../aec_desktop_app/app.py)
1. `preload_tflite_runtime()` nạp TFLite **trước** PyQt5 (dòng 24-26) để tránh xung đột DLL trên Windows.
2. `create_application()` (dòng 48-123) tạo các tầng:
   - `MainWindowView`, `AudioIOService`, `AECService` (lõi) và `DspApiClient` (gọi Server).
   - Controller cho từng tab: `AECController`, `LanCallController`, `LiveStreamController`, `DeviceTestController`.
3. 4 tab được thêm ở [main_window.py:321-330](../aec_desktop_app/views/main_window.py#L321-L330).

---

### 5.1. TAB 1 · Phân tích AEC & Biểu đồ (xử lý cả đoạn)

**Có 3 nguồn âm thanh** (combo "Nguồn âm thanh đầu vào"):
1. **Demo giả lập:** [demo_service.py](../aec_dsp_core/services/demo_service.py).
   - Tạo giọng có họa âm, cho qua đáp ứng xung phòng 6 phản xạ, trễ 25 ms.
   - Cộng thêm giọng mình nói đè từ giây 1.8 đến 3.0, và nhiễu.
2. **Nạp cặp file WAV:** loa và mic. [audio_io_service.py:48](../aec_desktop_app/services/audio_io_service.py#L48) đọc file, đổi về mono và resample về 16 kHz.
3. **Thu & Khử vang Live:** phát ra loa thật và thu bằng mic thật. Tiếng phát có thể là âm mẫu, **giọng mình tự ghi âm**, hoặc một file WAV.

**Luồng code khi bấm "Phát & Thu Live" rồi chạy AEC:**
```text
[View] main_window.btn_live_rec ──signal──► [Controller] AECController.handle_start_live_capture
        aec_controller.py:349
   │  ① lấy tín hiệu loa: live_probe.probe_for_live()  (live_probe_controller.py:121)
   │       giọng ghi âm / WAV → prepare_probe(): bỏ DC, chuẩn hóa đỉnh 0.6, cắt/đệm đủ N giây
   │  ② LiveCaptureWorker (QThread, aec_controller.py:50)
   ▼
[Service] AudioIOService.play_and_record_loopback  (audio_io_service.py:106)
        sd.playrec(): phát x ra loa ĐỒNG THỜI thu d từ mic (song công, cùng đồng hồ mẫu)
   │  ③ trả (x_far, d_mic) về Main Thread qua pyqtSignal
   ▼
[Controller] _on_live_capture_done (aec_controller.py:384) → handle_run_aec → _schedule_pipeline (:255)
   │  ④ đọc tham số UI → AECConfig  (main_window.py:357 get_aec_config)
   │  ⑤ RemoteTaskWorker (QThread) chạy _build_pipeline_job (:170):
   │       • Cloud: DspApiClient.process → POST /api/v1/aec/process (PCM16 Base64)   (dsp_api_client.py:156)
   │       • Lỗi mạng/Offline: AECService.process(x, d, config) tại máy              (aec_controller.py:231)
   ▼
[Controller] _on_remote_task_completed (:284): bỏ kết quả CŨ nếu seq_id < seq mới nhất
   ▼
[View] display_result → AECCanvas.plot_result  (plot_canvas.py:260) vẽ 4 biểu đồ + thẻ ERLE
```

**4 biểu đồ** ([plot_canvas.py:176-233](../aec_desktop_app/views/plot_canvas.py#L176-L233)):
1. Dạng sóng loa `x(n)`.
2. `d(n)` (đỏ, trước AEC) chồng với `e(n)` (xanh, sau AEC). Vùng vàng là chỗ DTD báo nói đè.
3. Spectrogram của mic **trước** AEC.
4. Spectrogram **sau** AEC.

Biểu đồ 3 và 4 dùng **cùng thang màu dB** để so sánh bằng mắt. Spectrogram được tính bằng `scipy.signal.spectrogram`, cửa sổ 512 mẫu, chồng lấp 50%.

**Tham số chỉnh trên UI** ([main_window.py:175-218](../aec_desktop_app/views/main_window.py#L175-L218)):
- Thuật toán: PBFDAF / NLMS.
- Độ dài bộ lọc: 256–2048.
- μ: 0.05–0.80.
- Các ô bật/tắt: AEC, High-pass, Căn trễ, DTD, Hậu lọc.
- Loại hậu lọc: Neural / Wiener / Tắt.

**Gợi ý demo cho thầy:** tắt từng ô một rồi chạy lại để thấy ERLE và biểu đồ thay đổi. Ví dụ: tắt DTD thì vùng nói đè bị khử mất giọng; tắt Căn trễ thì ERLE giảm.

---

### 5.2. TAB 2 · Gọi Desktop ↔ Mobile / Desktop ↔ Desktop (AEC thời gian thực trong cuộc gọi)

Đây là nơi AEC chạy **thật**: mỗi 16 ms một lần, ngay trong callback âm thanh.

```text
           NHẬN (người bên kia)                                    GỬI (mình)
mạng ─► push_remote_pcm_bytes (lan_call_media.py:56)
        PCM16 → float, mỗi người 1 hàng đệm jitter (≤ 512 ms)
                    │
                    ▼   sounddevice callback mỗi 256 mẫu (lan_call_media.py:124)
        x_far = tổng các người nói  (nhiều người → tanh() chống vỡ tiếng, dòng 153-155)
        outdata ◄── x_far        ──► LOA
        d_mic   ◄── indata       ◄── MIC  (= tiếng vọng của x_far + giọng mình)
                    │
                    ▼
        e, erle, dtd = StreamingPBFDAFAEC.process_block(x_far, d_mic)   (dòng 159)
                    │  (tắt tiếng mic → gửi toàn 0)
                    ▼
        _on_driver_tx_audio (lan_call_service.py:382) → cập nhật chỉ số UI
        send_audio_pcm_frame (lan_call_service.py:367): float → PCM16 LE → gói [1B loại][4B độ dài][dữ liệu]
                    ▼
        LAN: TCP 8765 (lan_call_transport.py)   hoặc   Cloud: WebSocket relay /api/v1/ws/call/{phòng}
                                                       (cloud_call_transport.py)
```

**Ý chính cần nói:**
- **Tín hiệu tham chiếu `x` chính là âm thanh vừa đưa ra loa** trong cùng callback. Nhờ đó `x` và `d` khớp nhau theo từng mẫu, chỉ còn độ trễ phần cứng (GCC-PHAT bù phần này).
- Bộ AEC được tạo ở [lan_call_service.py:111-122](../aec_desktop_app/services/lan_call_service.py#L111-L122) với `L = 2048` (128 ms), `μ = 0.30`, ngưỡng DTD 0.95 (giá trị mặc định ở [lan_call_models.py](../aec_desktop_app/models/lan_call_models.py)).
- Khi có người vào hoặc rời phòng, bộ lọc được **reset** vì đường truyền âm đã khác (`_on_peer_connected` và `_on_peer_disconnected`).
- **AEC xử lý ở phía mình nhưng có lợi cho người bên kia.** Mình bật AEC thì **người bên kia** không nghe thấy tiếng họ vọng lại. Vì vậy app gửi trạng thái AEC qua gói JSON telemetry ([lan_call_service.py:626](../aec_desktop_app/services/lan_call_service.py#L626)) để hiển thị "AEC bên kia: BẬT/TẮT" ([call_diagnosis.py](../aec_desktop_app/models/call_diagnosis.py)).
- Khi mạng chập chờn: WebSocket gửi ping mỗi 4 giây ([cloud_call_transport.py:33](../aec_desktop_app/services/cloud_call_transport.py#L33)). Nếu rớt mạng thì app tự vào lại phòng ([call_rejoin_controller.py](../aec_desktop_app/controllers/call_rejoin_controller.py)).
- Bật/tắt AEC giữa cuộc gọi: `update_live_config` → `StreamingPBFDAFAEC.update_params` ([lan_call_service.py:307](../aec_desktop_app/services/lan_call_service.py#L307)). Thay đổi có hiệu lực ngay ở khối kế tiếp.

---

### 5.3. TAB 3 · Stream thời gian thực 16 ms (thử AEC từng khối, Cloud hoặc Local)

```text
[View] Bắt đầu ─► LiveStreamController.handle_start_stop (live_stream_controller.py:75)
                    tạo LiveStreamConfig → LiveStreamService.start (live_stream_service.py:132)
luồng "LiveStream-DSP" ─► _open_processor (:236):
        Cloud: RemoteStreamingAecClient.connect (WebSocket /api/v1/ws/stream-aec)
        lỗi  : StreamingPBFDAFAEC cục bộ
callback âm thanh (:335): phát giọng mẫu lặp vòng ra loa + thu mic → push_block vào hàng đợi
        (callback KHÔNG BAO GIỜ chờ mạng; hàng đợi đầy thì bỏ khối cũ, đếm frames_dropped)
luồng DSP (:207-228): lấy khối → processor.process_block → ghi ERLE / DTD / mức dB / độ trễ khối
        mất mạng giữa chừng → tự chuyển sang Local (:217-226)
chỉ số ─► pyqtSignal ─► LiveStreamView.update_metrics (an toàn luồng)
```

**Khung nhị phân WebSocket** ([pcm_audio_codec.py:69-87](../aec_desktop_app/services/pcm_audio_codec.py#L69-L87)):
- Gửi lên: `[4B seq][2B n][x PCM16][d PCM16]`.
- Nhận về: `[4B seq][1B cờ DTD][4B float ERLE][e PCM16]`.

Định dạng này đồng bộ từng bit với Backend và Mobile.

---

### 5.4. TAB 4 · Kiểm tra Micro & Loa

- Đo mức micro (dBFS), phát thử loa, và **kiểm tra đường tiếng vọng**: phát âm dò ra loa, thu lại, rồi gọi `DelayEstimator` của lõi để đo trễ, tương quan và độ suy hao loa → mic ([audio_device_test_service.py:238](../aec_desktop_app/services/audio_device_test_service.py#L238)).
- Nếu tương quan < 0.15 thì "mic không nghe thấy loa" (đang đeo tai nghe). Khi đó không có tiếng vọng nên ERLE ≈ 0 dB là **đúng**, không phải lỗi.

---

## 6. Đa luồng: vì sao giao diện không bị đơ

| Việc | Chạy trên | Cách trả kết quả về giao diện |
|---|---|---|
| Chạy AEC cả đoạn, gọi HTTP Server | `RemoteTaskWorker(QThread)` | `pyqtSignal(seq_id, outcome)`, bỏ kết quả cũ theo `seq_id` |
| Phát và thu Live, ghi âm giọng | `LiveCaptureWorker`, `VoiceRecordWorker` (`QThread`) | `pyqtSignal` |
| AEC trong cuộc gọi | **Callback âm thanh** của PortAudio (luồng thời gian thực) | Cập nhật chỉ số có khóa `threading.Lock` |
| Stream Tab 3 | `threading.Thread("LiveStream-DSP")` + hàng đợi | `pyqtSignal.emit` từ luồng nền |
| Mạng TCP/WebSocket | Luồng nhận và luồng gửi riêng | callback → `pyqtSignal` |

`StreamingPBFDAFAEC` có `threading.Lock` ([streaming_service.py:43](../aec_dsp_core/services/streaming_service.py#L43)). Nhờ đó giao diện đổi tham số (`update_params`) trong lúc callback đang xử lý khối mà không bị xung đột dữ liệu.

---

## 7. Kịch bản mở code khi trình bày (khoảng 10–12 phút)

| # | Mở file | Nói gì |
|---|---|---|
| 1 | [app.py](../aec_desktop_app/app.py) | Kiến trúc 4 tầng, lắp ráp các controller, Desktop dùng chung lõi `aec_dsp_core` |
| 2 | [constants.py](../aec_dsp_core/constants.py) + [models.py](../aec_dsp_core/models.py) | 16 kHz, khối 256 = 16 ms, `AECConfig`/`AECResult` |
| 3 | [preprocessing.py](../aec_dsp_core/processors/preprocessing.py) | High-pass, ước lượng trễ bằng tương quan chéo, Geigel DTD |
| 4 | [nlms.py:47-63](../aec_dsp_core/filters/nlms.py#L47-L63) | Công thức NLMS khớp từng dòng code, nhược điểm chậm |
| 5 | [pbfdaf.py:52-116](../aec_dsp_core/filters/pbfdaf.py#L52-L116) | ★ Đi qua 7 bước ở bảng mục 3.4 |
| 6 | [wiener.py](../aec_dsp_core/processors/wiener.py) → [neural_res.py](../aec_dsp_core/processors/neural_res.py) | Hậu lọc cổ điển và hậu lọc nơ-ron |
| 7 | [aec_service.py:55-149](../aec_dsp_core/services/aec_service.py#L55-L149) | Ghép thành pipeline, cách đo ERLE đúng |
| 8 | [aec_controller.py:349-403](../aec_desktop_app/controllers/aec_controller.py#L349-L403) → [plot_canvas.py](../aec_desktop_app/views/plot_canvas.py) | Luồng Tab 1: thu thật → AEC → 4 biểu đồ (**demo trực tiếp**) |
| 9 | [streaming_service.py:287-500](../aec_dsp_core/services/streaming_service.py#L287-L500) | ★★ Bản thời gian thực: GCC-PHAT, DTD tự hiệu chuẩn, chốt an toàn, hậu lọc theo khối |
| 10 | [lan_call_media.py:124-171](../aec_desktop_app/services/lan_call_media.py#L124-L171) | AEC nằm trong callback gọi thoại: `x` = âm thanh ra loa, `d` = mic |
| 11 | `tests/` | Có test tự động (xem mục 9) |

---

## 8. Câu hỏi thầy có thể hỏi và cách trả lời

**H: Vì sao chọn PBFDAF chứ không phải NLMS?**
Đ: Có 2 lý do: tốc độ và hội tụ.
- *Tốc độ:* NLMS tốn `O(L)` phép nhân mỗi mẫu. Với `L = 2048` là khoảng 33 triệu phép nhân mỗi giây. PBFDAF tính tích chập bằng FFT nên chỉ tốn khoảng `O(P·log B)` mỗi mẫu.
- *Hội tụ:* PBFDAF chuẩn hóa bước học **theo từng tần số**. Giọng nói có phổ không phẳng nên NLMS hội tụ chậm, còn PBFDAF thì không bị ảnh hưởng nhiều.
- *Phân đoạn:* độ trễ xử lý chỉ bằng 1 khối (16 ms) chứ không phải cả độ dài bộ lọc.

**H: Ràng buộc gradient ở bước 7 để làm gì?**
Đ: Nhân hai phổ FFT tương ứng với tích chập **vòng**. Code cắt nửa sau của gradient trong miền thời gian về 0 rồi mới FFT lại ([pbfdaf.py:107-112](../aec_dsp_core/filters/pbfdaf.py#L107-L112)), để mỗi đoạn bộ lọc chỉ có `B` hệ số. Nhờ vậy Overlap-Save cho kết quả đúng là tích chập tuyến tính.

**H: Nếu không có DTD thì sao?**
Đ: Khi nói đè, `e` chứa giọng mình. Bộ lọc sẽ học sai và khử mất giọng mình (có thể demo bằng cách tắt ô DTD ở Tab 1 rồi nhìn vùng vàng). Vì vậy khi phát hiện nói đè thì **dừng cập nhật trọng số** nhưng vẫn lọc bình thường.

**H: Vì sao cần hậu lọc khi đã có bộ lọc thích nghi?**
Đ: Bộ lọc thích nghi là **tuyến tính**. Loa laptop bị méo phi tuyến, và tiếng vang đuôi có thể dài hơn `L`. Phần còn sót lại được dập trên miền STFT bằng độ lợi Wiener hoặc độ lợi do mạng nơ-ron dự đoán.

**H: ERLE đo thế nào cho công bằng?**
Đ: Chỉ đo ở những đoạn có tiếng loa, không nói đè, và bỏ giai đoạn hội tụ đầu ([aec_service.py:129-132](../aec_dsp_core/services/aec_service.py#L129-L132)). Nếu tính cả đoạn nói đè thì giọng mình bị đếm như vang chưa khử.

**H: Độ trễ loa → mic thực tế bao nhiêu và xử lý thế nào?**
Đ: Đo được khoảng 20–350 ms tùy driver. Bản thời gian thực dùng GCC-PHAT trên tín hiệu giảm mẫu 4 lần, tìm trễ tối đa 600 ms, và chỉ đổi trễ khi kết quả ổn định ([streaming_service.py:193-277](../aec_dsp_core/services/streaming_service.py#L193-L277)). Phần trễ lớn được bù bằng hàng đợi, nên bộ lọc chỉ cần học phần vang của phòng.

**H: Gặp lỗi gì khi chạy thật và đã sửa ra sao?**
Đ: Máy Windows có driver Realtek tự khử vang. Mic không còn tiếng vọng nhưng bộ lọc vẫn trừ `ŷ`, nên lại **thêm** tiếng vọng vào. Nhóm sửa bằng chốt "không bao giờ to hơn mic gốc" và chốt phân kỳ có reset ([streaming_service.py:351-380](../aec_dsp_core/services/streaming_service.py#L351-L380)). Có test `test_streaming_aec_never_injects_echo_when_mic_has_none` kiểm tra trường hợp này.

**H: Desktop và Mobile dùng chung thuật toán thế nào?**
Đ: Mobile không có code DSP. Mobile gửi âm thanh lên Server FastAPI, và Server gọi **cùng** `aec_dsp_core`. Desktop thì import thẳng `aec_dsp_core`, hoặc cũng có thể gửi lên Server (chế độ Cloud). Như vậy chỉ có **một nguồn code thuật toán**.

---

## 9. Lệnh chạy và kiểm thử (gõ trực tiếp khi trình bày)

```bash
# Chạy app Desktop (từ thư mục gốc repo)
python aec_desktop_app/app.py

# Test lõi thuật toán (PBFDAF, NLMS, streaming, chốt chống bơm vang...)
pytest aec_dsp_core/tests -c aec_dsp_core/pytest.ini

# Test Desktop (giao diện chạy ẩn)
cd aec_desktop_app && QT_QPA_PLATFORM=offscreen pytest -q
```

Một số test đáng chỉ cho thầy:
- [test_live_probe.py](../aec_desktop_app/tests/test_live_probe.py): ghi âm giọng → phát → AEC, kiểm tra ERLE > 10 dB.
- [test_call_aec.py](../aec_desktop_app/tests/test_call_aec.py): AEC trong cuộc gọi.
- [test_live_stream.py](../aec_desktop_app/tests/test_live_stream.py): stream 16 ms, tự chuyển sang Local khi mất Server.
- `aec_dsp_core/tests/test_dsp_core.py`: kiểm tra đúng đắn toán học của các bộ lọc.

---

## 10. Sơ đồ một trang (để vẽ lên bảng)

```text
                 ┌──────────────────── aec_dsp_core (numpy/scipy) ────────────────────┐
                 │ HighPass 85Hz → Delay(XCorr / GCC-PHAT) → PBFDAF|NLMS ⇄ DTD          │
                 │            → Hậu lọc (Wiener | Neural TFLite | AEC3-style) → ERLE    │
                 │   AECService (cả đoạn)            StreamingPBFDAFAEC (16 ms/khối)    │
                 └───────▲───────────────────────────────▲──────────────────▲──────────┘
                         │                               │                  │
   Tab 1: Phân tích      │       Tab 2: Gọi thoại        │  Tab 3: Stream   │ (qua Server FastAPI)
   Demo / WAV / Live ────┘   callback 16 ms: x→loa, mic→d┘  Cloud WS|Local ─┘
   → 4 biểu đồ + ERLE        e → PCM16 → TCP / WebSocket     → chỉ số trực tiếp

   View (PyQt5) ⇄ Controller (QThread, pyqtSignal) ⇄ Service (âm thanh, mạng) ⇄ Model (dataclass)
```

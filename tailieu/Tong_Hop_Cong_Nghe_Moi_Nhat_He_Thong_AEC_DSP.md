# CẨM NANG CHUYÊN SÂU: CÁC CÔNG NGHỆ MỚI NHẤT TRONG HỆ THỐNG KHỬ TIẾNG VANG ÂM HỌC (AEC-DSP)

Tài liệu này phân tích chi tiết từ **bản chất kỹ thuật**, **công thức toán học / giao thức nhị phân**, **so sánh với cách làm cũ**, cho đến **địa chỉ chính xác trong mã nguồn** của toàn bộ các công nghệ mới nhất đã triển khai thực tế trong monorepo `DSP-T-n-Hi-u-S-`.

---

## MỤC LỤC NHANH

1. [Kiến trúc Monorepo 4 gói & Mô hình Thin Client ↔ Cloud/LAN DSP](#1-kiến-trúc-monorepo-4-gói--mô-hình-thin-client--cloudlan-dsp)
2. [Nhóm 1 — Công nghệ Lõi Audio DSP & Edge AI (`aec_dsp_core`)](#2-nhóm-1--công-nghệ-lõi-audio-dsp--edge-ai-aec_dsp_core)
   - 2.1. Kiến trúc Lai 2 Tầng: Neural-Hybrid AEC
   - 2.2. Lọc thích nghi miền tần số phân đoạn PBFDAF (Overlap-Save FFT + FDL 16 ms)
   - 2.3. Đối chứng NLMS miền thời gian + Phát hiện nói đè Geigel DTD
   - 2.4. Trích xuất 6 đặc trưng âm học trên 32 dải tần cảm nhận ERB & Spectral Coherence
   - 2.5. Mạng nơ-ron Causal Residual 2D ConvNet & Runtime Google AI Edge LiteRT (`2.4.1`)
   - 2.6. Tiền lọc IIR Butterworth bậc 2 dạng chuỗi `SOS` (`zi`) & Căn trễ tự động FFT
3. [Nhóm 2 — Công nghệ Backend Production & Giao thức Nhị phân (`aec_dsp_backend`)](#3-nhóm-2--công-nghệ-backend-production--giao-thức-nhị-phân-aec_dsp_backend)
   - 3.1. Kiến trúc phân miền FastAPI ASGI & Kiểm chứng AST phụ thuộc 1 chiều
   - 3.2. Binary WebSocket Streaming 16 ms không tốn Base64 (`/api/v1/ws/stream-aec`)
   - 3.3. Cloud Call Relay Hub đa thiết bị xuyên NAT 4G/5G ↔ Wi-Fi (`/api/v1/ws/call/{room_id}`)
   - 3.4. Xử lý đồng thời LiteRT Worker Pool (`LifoQueue` + `asyncio.to_thread`)
   - 3.5. Chuỗi Middleware Bảo vệ Production, Bảo mật & Docker Lockfile
4. [Nhóm 3 — Công nghệ Mobile Flutter & Phần cứng Âm thanh Native (`aec_mobile_app`)](#4-nhóm-3--công-nghệ-mobile-flutter--phần-cứng-âm-thanh-native-aec_mobile_app)
   - 4.1. Clean Feature-First 5 tầng, Pure Thin Client & Strict Dart Analyzer (`^3.11.5`)
   - 4.2. Tầng Native iOS Swift: `AVAudioEngine` + `VoiceProcessingIO` + `LanAudioRingBuffer` (`os_unfair_lock_s`)
   - 4.3. Tầng Native Android Kotlin: `AcousticEchoCanceler` + `NoiseSuppressor` + `Camera2`
5. [Nhóm 4 — Công nghệ Desktop Đa Luồng PyQt5 (`aec_desktop_app`)](#5-nhóm-4--công-nghệ-desktop-đa-luồng-pyqt5-aec_desktop_app)
6. [Nhóm 5 — Công cụ Phân tích tĩnh Rust, CI/CD & Quản trị AI-Ready](#6-nhóm-5--công-cụ-phân-tích-tĩnh-rust-cicd--quản-trị-ai-ready)
7. [Bộ Câu Hỏi Phản Biện & Gợi Ý Trả Lời Khi Thuyết Trình / Bảo Vệ](#7-bộ-câu-hỏi-phản-biện--gợi-ý-trả-lời-khi-thuyết-trình--bảo-vệ)

---

## 1. Kiến Trúc Monorepo 4 Gói & Mô Hình Thin Client ↔ Cloud/LAN DSP

### 1.1. Sơ đồ luồng phụ thuộc một chiều (One-Directional Architecture)

```text
                        ┌──────────────────────────────────────────────┐
                        │               aec_dsp_core/                  │
                        │  Lõi toán học DSP thuần Python + LiteRT AI   │
                        │  (0% PyQt5, 0% FastAPI, 1 file .tflite gốc)  │
                        └──────────────────────▲───────────────────────┘
                                               │ import 1 chiều
                        ┌──────────────────────┴───────────────────────┐
                        │              aec_dsp_backend/                │
                        │ FastAPI ASGI · Binary WS 16 ms · Call Relay  │
                        │ LifoQueue Worker Pool · RateLimit · JSON Log │
                        └──────────▲────────────────────────▲──────────┘
            REST / Binary WS / UDP │                        │ REST / Binary WS / UDP
                                   │                        │
        ┌──────────────────────────┴───────┐    ┌───────────┴─────────────────────────┐
        │         aec_desktop_app/         │    │           aec_mobile_app/           │
        │  PyQt5 4-Layer MVC + QThread     │◄──►│  Flutter Pure Thin Client (0% DSP)  │
        │  Matplotlib STFT · LAN Call Host │TCP │  iOS VoiceProcessingIO · Android AEC│
        └──────────────────────────────────┘UDP └─────────────────────────────────────┘
```

### 1.2. Tại sao kiến trúc này ưu việt hơn cách viết nguyên khối (Monolith)?

| Tiêu chí | Cách làm cũ (Trộn chung hoặc viết lặp 2 nơi) | Kiến trúc mới trong hệ thống |
| :--- | :--- | :--- |
| **Nguồn sự thật thuật toán** | Viết song song 1 bản Python + 1 bản Dart → dễ lệch công thức | **1 lõi duy nhất** tại `aec_dsp_core/` + 1 file trọng số `neural_res_aec.tflite` |
| **Cập nhật mô hình AI** | Phải build và phát hành lại app iOS/Android | Chỉ cập nhật trên `aec_dsp_backend` là toàn bộ Desktop & Mobile hưởng lợi ngay |
| **Độ sạch mã nguồn** | Các lớp phụ thuộc chéo, khó viết unit test | Có bài kiểm thử AST tự động (`test_packaging.py`) chặn mọi import sai chiều |

---

## 2. Nhóm 1 — Công Nghệ Lõi Audio DSP & Edge AI (`aec_dsp_core`)

### 2.1. Kiến Trúc Lai 2 Tầng: Neural-Hybrid AEC

- **Vấn đề thực tế:** Khi gọi loa ngoài, tín hiệu micro thu được gồm 3 thành phần:

```text
  d(n)  =  s_near(n)  +  y_linear(n)  +  y_nonlinear(n)  +  v(n)

  Trong đó:
  - d(n)           : Tín hiệu tổng micro thu vào tại thời điểm n.
  - s_near(n)      : Giọng nói người ở đầu gần (PHẢI GIỮ NGUYÊN, không được làm méo).
  - y_linear(n)    : Tiếng vang tuyến tính từ loa phản xạ qua tường phòng (h(n) * x(n)).
  - y_nonlinear(n) : Tiếng vang méo phi tuyến (loa nhỏ mở to bị rè, cắt đỉnh clipping, sinh hài bậc 2/3).
  - v(n)           : Nhiễu nền môi trường.
```

- **Tại sao phải Lai 2 Tầng?**
  - **Tầng 1 (Lọc thích nghi tuyến tính PBFDAF / NLMS):** Giải quyết gọn phần `y_linear(n)` với đuôi vang dài hàng nghìn mẫu (`64–128 ms`) mà không tốn tải mạng nơ-ron.
  - **Tầng 2 (Hậu lọc phi tuyến Neural RES chạy trên LiteRT):** Chỉ tập trung triệt phần `y_nonlinear(n)` và vang dư còn sót lại sau Tầng 1, nhờ đó mạng AI cực kỳ gọn nhẹ (`305 KB`), độ trễ thấp và không làm méo giọng người nói gần.
- **Vị trí mã nguồn:** `aec_dsp_core/services/aec_service.py` (lớp `AECService`, phương thức `process`).

```text
  x_far(n) ──► [HighPass SOS 85Hz] ──► [DelayEstimator FFT] ──► x_aligned(n)
                                                                      │
  d_mic(n) ──► [HighPass SOS 85Hz] ───────────────────────┐           ▼
                                                          ▼    ┌──────────────┐
                                                         (+)◄──┤ Tầng 1:      │
                                                       - │     │ PBFDAF / NLMS│
                                                         │     │ + Geigel DTD │
                                                         ▼     └──────┬───────┘
                                                       e(n)           │ y_hat(n)
                                                         │            ▼
                                                         └──► [Tầng 2: Neural RES LiteRT] ──► e_clean(n)
                                                              (hoặc Wiener STFT / Off)
```

---

### 2.2. Lọc Thích Nghi Miền Tần Số Phân Đoạn PBFDAF (Overlap-Save FFT + FDL)

- **Bản chất dễ hiểu:**
  - Nếu tính tích chập trong miền thời gian (NLMS) cho bộ lọc dài `L = 1024` hệ số, mỗi giây âm thanh `16,000` mẫu cần tới hơn `32 triệu` phép nhân-cộng.
  - Nếu dùng FFT nguyên khối dài `2048` điểm (FDAF cổ điển) thì phải chờ gom đủ `1024` mẫu (`64 ms`) mới xử lý được 1 lần → gây trễ đàm thoại.
  - **PBFDAF (Partitioned Block Frequency-Domain Adaptive Filter)** giải quyết cả hai bằng cách cắt bộ lọc dài `L` thành `P` phân đoạn ngắn `B = 256` mẫu (`16 ms`), biến đổi sang miền tần số bằng `rfft` (size `2B = 512`), rồi lưu vào **Hàng đợi trễ miền tần số FDL (`X_fdl`)**.

- **Công thức cốt lõi trong code (`aec_dsp_core/filters/pbfdaf.py`):**

```text
  1. Ước lượng tiếng vang theo tích chập phân đoạn Overlap-Save:
       Y(k) = Σ (p từ 0 đến P − 1)  Wₚ(k) · X_fdl[p, k]
       y_blk = nửa sau của IRFFT( Y(k) )      (256 mẫu sạch không chồng phổ vòng)
       e_blk = d_blk − y_blk

  2. Làm mượt công suất từng vạch tần số k & sàn ổn định thích nghi:
       P_inst(k)  = Σ (p từ 0 đến P − 1) |X_fdl[p, k]|²
       P_est(k)   = 0.80 · P_est(k) + 0.20 · P_inst(k) + eps
       reg_floor  = max(eps, 10⁻⁴ · trung_bình(P_inst))

  3. Cập nhật trọng số có ràng buộc nhân quả (Gradient Constraint):
       norm_step(k) = eff_step / ( max(P_est(k), P_inst(k)) + reg_floor )
       grad_time    = nửa đầu của IRFFT( norm_step(k) · conj(X_fdl[p, k]) · E(k) )
       Wₚ(k)       += RFFT( [grad_time, 256 số 0] )
```

- **Giải thích các đại lượng:**
  - `B = 256` mẫu (`16 ms` @ `16 kHz`), `fft_size = 512`, `n_bins = 257`.
  - `P = ceil(filter_length / 256)`: số phân đoạn (`4` phân đoạn khi `L = 1024`, `8` phân đoạn khi `L = 2048`).
  - `conj(X_fdl[p, k])`: liên hợp phức của phổ tín hiệu loa tham chiếu ở phân đoạn `p`.
  - `reg_floor` & `eff_step = min(0.75, 1.4 · clip(μ, 0.02, 0.80))`: chốt chặn toán học ngăn hiện tượng chia cho số quá nhỏ ở các bin tần số im lặng, đảm bảo hội tụ đơn điệu trên toàn dải bước học `μ ∈ [0.05, 0.80]`.
- **Vị trí mã nguồn:** `aec_dsp_core/filters/pbfdaf.py` (`PBFDAFFilter`) và bản thời gian thực `aec_dsp_core/services/streaming_service.py` (`StreamingPBFDAFAEC`).

---

### 2.3. Đối Chứng NLMS Miền Thời Gian + Phát Hiện Nói Đè Geigel DTD

- **Mục đích:** Duy trì `NLMSFilter` song song `PBFDAFFilter` để người dùng và giảng viên trực tiếp so sánh tốc độ xử lý, mức giảm vang `ERLE` và đồ thị hội tụ giữa miền thời gian (`O(L)`) và miền tần số (`O(log B)`).
- **Công thức cập nhật chuẩn hóa (`aec_dsp_core/filters/nlms.py`):**

```text
  y_hat(n) = wᵀ · x_buf
  e(n)     = d_mic(n) − y_hat(n)
  energy   = (x_bufᵀ · x_buf) + eps          (eps = 10⁻⁶)
  w       += (μ / energy) · e(n) · x_buf     (chỉ cập nhật khi KHÔNG có Double-Talk)
```

- **Phát hiện nói đè Geigel DTD (`aec_dsp_core/processors/preprocessing.py`):**
  - Điều kiện phát hiện nói đè: `|d_mic| > threshold · max(|x_far|)` (mặc định `threshold = 0.85`).
  - Khi hai người nói cùng lúc, `e(n)` chứa giọng nói người gần rất mạnh; nếu vẫn cập nhật `w`, bộ lọc sẽ tưởng nhầm giọng người gần là sai số và phá hỏng toàn bộ trọng số đã học. Geigel DTD tạm đóng băng cập nhật `w` ở những mẫu/khối nói đè.

---

### 2.4. Phân Tích Tâm-Âm Học 32 Dải Tần ERB & Độ Kết Hợp Phổ Phức (Spectral Coherence)

- **Bản chất:** Tai người không cảm nhận tần số tuyến tính theo Hz mà phân giải rất mịn ở vùng trầm–trung (nơi tập trung formant giọng nói `100 Hz – 3 kHz`) và gom rộng hơn ở tần số cao.
- **Kỹ thuật Subband ERB (chuẩn của PercepNet / RNNoise):**
  - Biến đổi STFT `512` điểm (`HOP = 256`, cửa sổ Hann tuần hoàn `0.5 · (1 − cos(2π·i / 512))`) tạo ra `257` bin tần số (`31.25 Hz/bin` ở `16 kHz`).
  - Gom `257` bin thành **32 dải tần cảm nhận ERB** theo bảng biên cố định `ERB_BAND_EDGES` trong `aec_dsp_core/constants.py` (`[0, 2, 4, 6, 8, ..., 227, 248, 257]`).
- **6 đặc trưng vật lý trích xuất cho mỗi dải ERB `b` (`aec_dsp_core/processors/neural_res.py`):**

```text
  f₀(b) = clip( (log₁₀(Pₑ(b) + ε) + 6) / 6 , −1.0 , 1.5 )     -> Năng lượng log tín hiệu sai số e
  f₁(b) = clip( (log₁₀(Pᵧ(b) + ε) + 6) / 6 , −1.0 , 1.5 )     -> Năng lượng log vang ước lượng y_hat
  f₂(b) = clip( (log₁₀(Pₓ(b) + ε) + 6) / 6 , −1.0 , 1.5 )     -> Năng lượng log loa tham chiếu x
  f₃(b) = Pᵧ(b) / (Pₑ(b) + Pᵧ(b) + ε)                         -> Tỷ số vang tuyến tính / phần dư
  f₄(b) = Pₓ(b) / (Pₑ(b) + Pₓ(b) + ε)                         -> Tỷ số công suất loa / phần dư
  f₅(b) = | Σ E(k)·conj(X(k)) | / ( √(Σ|E(k)|² · Σ|X(k)|²) + ε )  -> Độ kết hợp phổ phức (Spectral Coherence)
```

- **Giá trị của đặc trưng thứ 6 (`Spectral Coherence`):** Nếu `e(n)` vẫn còn tiếng vang sót lại từ loa `x(n)`, độ tương quan pha-biên độ phức giữa `E` và `X` tiến gần về `1.0`. Ngược lại, nếu đó là giọng người gần `s_near(n)` (độc lập với loa), `Spectral Coherence` tiến về `0.0` → giúp mạng nơ-ron phân biệt cực kỳ sắc bén giữa **vang dư** và **giọng nói đè**.

---

### 2.5. Mạng Nơ-ron Causal Residual 2D ConvNet & Google AI Edge LiteRT (`2.4.1`)

- **Kiến trúc mạng nơ-ron (`scripts/train_neural_res_tflite.py` — hàm `build_keras_model`):**

| Tầng mạng | Loại lớp & Thông số | Vai trò DSP chuyên biệt |
| :--- | :--- | :--- |
| **Input** | `[1, 5, 32, 6]` (`float32`, 4D NHWC) | Cửa sổ **5 khung nhân quả** (`80 ms`, chỉ nhìn quá khứ & hiện tại — không nhìn tương lai nên chạy được thời gian thực) × 32 dải ERB × 6 đặc trưng |
| **Stem + Proj** | `Conv2D(32, 3×3)` → `Conv2D(48, 3×3)` (ReLU) | Trích xuất cấu trúc cục bộ trên mặt phẳng Thời gian–Tần số |
| **Residual Block 1 & 2** | `Conv2D(48, 3×3)` → `Conv2D(48, 1×1)` + `Add` | Học đặc trưng sâu không suy biến gradient |
| **Temporal Fuse** | `Conv2D(32, (5, 1), padding="valid")` | Nén toàn bộ ngữ cảnh `5` khung nhân quả về `1` khung hiện tại |
| **Harmonic Context** | `Conv2D(32, (1, 7), padding="same")` | Quét rộng qua `7` dải ERB liền kề để **bắt sóng hài bậc 2/bậc 3 của méo loa phi tuyến** |
| **Output Mask** | `Conv2D(1, (1, 1), activation="sigmoid")` → `[1, 1, 32, 1]` | Sinh `32` hệ số độ lợi **Ideal Ratio Mask (IRM)** trong `[0, 1]`, nội suy tuyến tính ra `257` bin phổ, làm mượt thời gian (`temporal_smooth = 0.35`, sàn `g_min = 0.04`) rồi tái tạo tín hiệu bằng Overlap-Add Hann |

- **Mục tiêu huấn luyện IRM (`scripts/train_neural_res_tflite.py`):**

```text
  IRM_target(b) = √( P_near(b) / (P_near(b) + P_residual_echo(b) + ε) )
```

  Trong đó có cơ chế **trọng số mẫu bất đối xứng** (`weight = 2.0` khi có giọng người gần, `1.4` khi có vang dư mạnh) để ưu tiên tuyệt đối việc không cắt cụt tiếng người nói.
- **Công nghệ thực thi Edge AI (`Google AI Edge LiteRT 2.4.1`):**
  - File trọng số tĩnh [neural_res_aec.tflite](file:///Users/macbookpro/DSP-T-n-Hi-u-S-/aec_dsp_core/assets/neural_res_aec.tflite) có dung lượng `312,560 bytes` (`≈ 305 KB`).
  - Trong `aec_dsp_core/processors/neural_res.py`, nạp mô hình bằng `model_content=model_bytes` (tránh lỗi mở đường dẫn có dấu tiếng Việt trên C++ Windows), ưu tiên `ai_edge_litert.interpreter.Interpreter` kèm **XNNPACK CPU Delegate**, tự động dự phòng sang `tf.lite.Interpreter` hoặc `WienerResidualSuppressor` nếu thiếu runtime.

---

### 2.6. Tiền Lọc IIR Butterworth Dạng `SOS` (`zi`) & Căn Trễ Tự Động FFT

1. **Bộ lọc thông cao IIR Butterworth bậc 2 (`fc = 85 Hz`):**
   - Biểu diễn theo chuẩn công nghiệp **Second-Order Sections (`output="sos"`)** thay vì dạng đa thức truyền đạt bậc cao `(b, a)` để tránh sai số số học làm trôi điểm cực ra ngoài vòng tròn đơn vị.
   - Ở chế độ streaming thời gian thực (`aec_dsp_core/services/streaming_service.py`), lưu và truyền liên tục vector trạng thái `self._hp_zi_x`, `self._hp_zi_d` qua từng khung `256` mẫu (`16 ms`) → tín hiệu ra mượt tuyệt đối, không phát sinh tiếng nổ biên khối.
2. **Ước lượng độ trễ tự động bằng Tương quan chéo FFT (`DelayEstimator`):**
   - Dùng `scipy.signal.correlate(d_seg, x_seg, mode="full", method="fft")` (`O(N log N)`) tìm vị trí đỉnh tương quan nhân quả trong khoảng `[0, 150 ms]`, rồi dịch phải tín hiệu loa tham chiếu (`align_reference`) trước khi đưa vào bộ lọc thích nghi.
   - Nhờ căn trễ trước, toàn bộ `1024` tap của bộ lọc thích nghi tập trung mô hình hóa phản xạ phòng thay vì bị lãng phí cho độ trễ phần cứng âm thanh.

---

## 3. Nhóm 2 — Công Nghệ Backend Production & Giao Thức Nhị Phân (`aec_dsp_backend`)

### 3.1. Kiến Trúc Phân Miền FastAPI ASGI & Kiểm Chứng AST

- Xây dựng trên bộ stack Python hiện đại ghim cứng trong `aec_dsp_backend/requirements.lock`:
  - **Python `3.12`**, **FastAPI `0.165.0`**, **Uvicorn `0.55.0`**, **Starlette `1.10.0`**, **Pydantic v2 `2.14.4`**, **WebSockets `17.4`**, **NumPy `2.5.5`**, **SciPy `1.17.1`**, **ai-edge-litert `2.4.1`**.
- Tách sạch 5 miền nghiệp vụ độc lập: `config/`, `common/`, `discovery/`, `studio/`, `streaming/`.
- **Kiểm chứng kiến trúc bằng cây cú pháp AST (`aec_dsp_backend/tests/test_packaging.py`):** Mỗi lần chạy `pytest`, bài test tự động phân tích mã nguồn bằng thư viện `ast` của Python để khẳng định `common/` không bao giờ import ngược lên các miền trên và toàn bộ backend chứa `0%` phụ thuộc GUI (`PyQt5`).

### 3.2. Giao Thức Binary WebSocket Streaming 16 ms (`/api/v1/ws/stream-aec`)

- **Tại sao không dùng JSON + Base64 cho streaming 16 ms?** Mã hóa Base64 phình dung lượng gói tin thêm **33%** và tiêu tốn CPU parse JSON tới `62.5 lần/giây`.
- **Thiết kế khung nhị phân gọn tối đa (`aec_dsp_backend/common/codecs.py`):**

```text
  [Client -> Server]  Header WS_IN_HEADER = ">IH" (6 bytes):
  +------------------+--------------------+----------------------+----------------------+
  | 4B uint32 BE seq | 2B uint16 BE n_smp | 2*n_smp B x_far PCM16| 2*n_smp B d_mic PCM16|
  +------------------+--------------------+----------------------+----------------------+
  (Với n_smp = 256 mẫu = 16 ms -> tổng khung chỉ đúng 1,030 bytes)

  [Server -> Client]  Header WS_OUT_HEADER = ">IBf" (9 bytes):
  +------------------+--------------------+----------------------+----------------------+
  | 4B uint32 BE seq | 1B flags (bit0=DTD)| 4B float32 BE erle_db| 2*n_smp B e_out PCM16|
  +------------------+--------------------+----------------------+----------------------+
  (Với n_smp = 256 mẫu = 16 ms -> tổng khung phản hồi chỉ đúng 521 bytes)
```

- Đồng bộ bit-for-bit giữa 3 đầu: Python Backend (`common/codecs.py`), Desktop Python (`dsp_api_client.py`) và Flutter Mobile (`ws_aec_frame_codec.dart`).
- Ngoài ra còn hỗ trợ khung JSON điều khiển nóng ngay trong phiên (`{"type": "config", "enable_aec": ..., "step_size": ...}`, `{"type": "reset"}`) và cô lập hoàn toàn `1` đối tượng `StreamingPBFDAFAEC` riêng cho mỗi kết nối client (`streaming/views.py`).

### 3.3. Cloud Call Relay Hub Đa Thiết Bị Xuyên NAT (`/api/v1/ws/call/{room_id}`)

- Cho phép tối đa **`MAX_PEERS_PER_ROOM = 8` thiết bị** (Desktop Windows/macOS + Mobile iOS/Android) ở khác mạng (4G/5G ↔ Wi-Fi, sau tường lửa NAT) họp Video & Thoại chung một mã phòng (`aec_dsp_backend/streaming/call_relay.py` và `streaming/views.py`):
  - Giữ tương thích 100% khung nhị phân `>BI` (`0x01` PCM16, `0x02` JPEG, `0x03` JSON) với chế độ gọi LAN cục bộ.
  - Ở chế độ đa người (`?multi=1`), đóng gói thêm `peer_id` vào gói `0x11` (Audio) và `0x12` (Video) theo cấu trúc `[1B id_len][peer_id UTF-8][media bytes]`, đồng thời gắn `peer_id`, `peer_role`, `peer_list` vào gói điều khiển `0x03`.
  - Tích hợp cơ chế nhịp tim nội bộ `ping` / `pong` và tự động ngắt dọn phòng khi mất mạng (`DEFAULT_PEER_IDLE_TIMEOUT_S = 12.0s`), giới hạn kích thước khung tối đa `512 KB`.

### 3.4. Xử Lý Đồng Thời Bằng LiteRT Worker Pool (`LifoQueue` + `asyncio.to_thread`)

- **Vấn đề kỹ thuật:** Lõi suy luận C++ của LiteRT / TFLite không an toàn khi nhiều luồng gọi `.invoke()` đồng thời trên cùng 1 interpreter; nhưng nếu chỉ dùng 1 `threading.Lock` chung thì hàng chục yêu cầu đồng thời phải xếp hàng tuần tự.
- **Giải pháp trong `aec_dsp_backend/studio/services.py`:**
  - Khởi tạo sẵn một hồ chứa **`queue.LifoQueue[AECService]`** gồm `DSP_WORKER_POOL_SIZE` (mặc định tự động theo CPU `1..4`) instance `AECService` + `NeuralResidualEchoSuppressor` độc lập.
  - Mỗi HTTP request chạy trên luồng nền qua `await asyncio.to_thread(...)` (không làm nghẽn event loop WebSocket/Healthcheck), mượn 1 worker rảnh qua context manager `with self._borrow_worker() as worker:` rồi trả lại ngay sau khi xong.

### 3.5. Lớp Bảo Vệ Production, Bảo Mật & Docker Tái Lập Tuyệt Đối

- **Thứ tự chuỗi ASGI Middleware tại `aec_dsp_backend/config/asgi.py`:**

```text
  HTTP Request -> StructuredLoggingMiddleware (JSON log + X-Request-ID)
               -> SecurityHeadersMiddleware   (X-Content-Type-Options: nosniff, X-Frame-Options: DENY, Referrer-Policy)
               -> SlidingWindowRateLimitMiddleware (Giới hạn req/cửa sổ trượt theo IP/X-Forwarded-For -> 429 + Retry-After; miễn trừ /healthz)
               -> CORSMiddleware
               -> FastAPI Router (Xác thực DSP_API_KEY bằng hmac.compare_digest chống timing attack)
```

- **Nén băng thông REST API:** Âm thanh nén PCM16 LE Base64; mặt nạ `dtd_mask` đóng gói bit **8 mẫu/byte** (`np.packbits(..., bitorder="little")`, giảm 8 lần dung lượng so với mảng boolean JSON); trọng số hội tụ `weights` đóng gói `float32` LE Base64.
- **Docker Production (`aec_dsp_backend/Dockerfile`):**
  - Base `python:3.12-slim-bookworm`, tách môi trường ảo `/opt/venv` bên ngoài `/app`.
  - Cài đặt xác định 100% từ **`requirements.lock` bằng cờ `--no-deps`** (loại bỏ hoàn toàn lỗi `ai-edge-litert` tự ghi đè `numpy` 2 lần khi build image).
  - Chạy dưới người dùng phi đặc quyền **`appuser`** (non-root) và có lệnh `HEALTHCHECK` tự kiểm tra `/healthz/`.
- **UDP LAN Auto-Discovery (`aec_dsp_backend/discovery/responder.py`):** Phản hồi gói quảng bá UDP cổng `8781` trả về danh sách IP LAN, cổng HTTP và trạng thái LiteRT để app tự tìm server trong mạng nội bộ.

---

## 4. Nhóm 3 — Công Nghệ Mobile Flutter & Phần Cứng Âm Thanh Native (`aec_mobile_app`)

### 4.1. Kiến Trúc Clean Feature-First 5 Tầng, Pure Thin Client & Strict Dart (`^3.11.5`)

- **Phân tầng sạch (`lib/`):**
  - `app/`: Bootstrap Dependency Injection, Shell 3 tab, Router và hệ thống Design Tokens (`AppColors`, `AppSpacing`, `AppRadius`).
  - `core/`: `AppConfig` (đọc `--dart-define-from-file=.env.local.json`), `sealed class AppResult<T>` (`AppSuccess` / `AppError` ép xử lý lỗi triệt để tại thời điểm biên dịch), và tầng giao vận dùng chung tách riêng: `HttpApiClient`, `PcmAudioCodec`, `WsAecFrameCodec`.
  - `data/`: `DspApiClient` (REST), `DspWsStreamingClient` (Binary WebSocket 16 ms), `DspLanDiscoveryService` (UDP 8781), `LanCallSocketService` (TCP 8765 / UDP 8766), `NativeAudioChannelService` (`MethodChannel` / `EventChannel`) và `AecRepositoryImpl`.
  - `features/`: Chia độc lập 3 tính năng (`aec_studio`, `live_hardware`, `lan_call`), mỗi tính năng tách 3 lớp `domain` / `application` (Immutable State + `ChangeNotifier`) / `presentation` (Widget gọn dưới ~300 dòng, vẽ sóng âm mượt bằng `CustomPainter`).
- **Strict Dart Analyzer (`aec_mobile_app/analysis_options.yaml`):** Bật toàn bộ chế độ kiểm kiểu chặt nhất của Dart hiện đại (`strict-casts: true`, `strict-inference: true`, `strict-raw-types: true`, `always_declare_return_types`, `prefer_final_locals`, `flutter_lints ^6.0.0`) đạt **0 issues**.

### 4.2. Tích Hợp Native iOS Swift (`ios/Runner/AppDelegate.swift`)

- **Hardware OS AEC của Apple:** Sử dụng **`AVAudioEngine`** bật chế độ **`VoiceProcessingIO`** để tận dụng trực tiếp khối DSP khử vang phần cứng của chip Apple Silicon / iPhone khi thu-phát song công 16 kHz Mono PCM16.
- **Kỹ thuật bộ đệm vòng thời gian thực không khóa nặng (`LanAudioRingBuffer`):**
  - Dùng **`AVAudioSourceNode`** kết hợp bộ đệm vòng nội suy phân số tự cài đặt, đồng bộ giữa luồng mạng và luồng Audio Render thời gian thực của CoreAudio bằng khóa mức hệ điều hành **`os_unfair_lock_s`** (tránh hiện tượng mất âm thanh của `AVAudioPlayerNode` khi đi kèm `VoiceProcessingIO` và tránh priority inversion trên luồng audio real-time).

### 4.3. Tích Hợp Native Android Kotlin (`MainActivity.kt`)

- **Hardware Audio DSP Android:** Sử dụng trực tiếp **`AudioRecord`** + **`AudioTrack`** cấu hình PCM16 `16 kHz` gắn bộ xử lý phần cứng **`android.media.audiofx.AcousticEchoCanceler`** và **`NoiseSuppressor`** ngay trên phiên thu âm.
- **Luồng Video LAN thời gian thực:** Dùng **`Camera2 API`** (`CameraManager` + `ImageReader` chạy trên `HandlerThread` nền) chuyển trực tiếp khung ảnh YUV sang JPEG truyền qua kênh TCP/Cloud Relay mà không làm giật giao diện Flutter.

---

## 5. Nhóm 4 — Công Nghệ Desktop Đa Luồng PyQt5 (`aec_desktop_app`)

- **Kiến trúc 4 tầng MVC nghiêm ngặt (`views` → `controllers` → `services` → `models`):**
  - Tầng `services/` và `models/` có **0% `import PyQt5`**, tách riêng `HttpApiClient`, `PcmAudioCodec`, `DspApiClient`, `AudioIOService` và 4 module gọi LAN (`lan_call_protocol`, `lan_call_transport`, `lan_call_media`, `lan_call_service`).
- **Tách hoàn toàn HTTP khỏi Qt Main Thread (`RemoteTaskWorker(QThread)`):**
  - Mọi tác vụ gọi mạng (`/health`, `/demo/generate`, `/aec/process`) chạy bất đồng bộ trên `QThread` tại `aec_desktop_app/controllers/aec_controller.py`, đi kèm biến đếm phiên `_task_seq` để hủy bỏ kết quả cũ nếu người dùng bấm đổi tham số liên tục, giữ giao diện PyQt5 luôn phản hồi mượt ngay cả khi mạng chậm hoặc chạy NLMS dài.
- **Thu-phát song công & Trực quan hóa DSP:**
  - Dùng **`sounddevice`** (PortAudio full-duplex) cho cả chế độ thu đo phòng thật lẫn gọi thoại LAN 2 chiều.
  - Nhúng **Matplotlib** (`views/plot_canvas.py`) vẽ 4 đồ thị đồng bộ: tín hiệu loa `x(n)`, micro `d(n)`, đầu ra sạch `e(n)` kèm vùng đánh dấu nói đè DTD, và phổ **STFT Spectrogram** đối chứng trước/sau khử vang.

---

## 6. Nhóm 5 — Công Cụ Phân Tích Tĩnh Thế Hệ Mới, CI/CD & Quản Trị AI-Ready

| Công nghệ / Công cụ | Điểm mới nổi bật | Trạng thái áp dụng trong hệ thống |
| :--- | :--- | :--- |
| **Pyrefly (Meta, viết bằng Rust)** | Bộ kiểm kiểu tĩnh Python thế hệ mới tốc độ cực nhanh thay thế mypy/pyright cũ | Quét toàn bộ `aec_dsp_core`, `aec_dsp_backend`, `aec_desktop_app`, `scripts/` đạt **0 errors** |
| **Ruff (viết bằng Rust)** | Linter & bộ chuẩn hóa import tốc độ cao thay thế flake8 + isort | Quét cả 3 gói Python với cấu hình riêng đạt **0 errors** |
| **Hatchling (`pyproject.toml` PEP 621)** | Hệ thống build gói Python hiện đại thay thế `setup.py` cũ | Chuẩn hóa đóng gói wheel cho `aec_dsp_core` và `aec_dsp_backend` |
| **GitHub Actions Monorepo CI/CD** | Tự động hóa kiểm thử đa ngôn ngữ (Python + Headless PyQt5 + Flutter) & CD qua SSH | File `.github/workflows/deploy-backend.yml` chạy song song `python-ci` (26 bài `pytest` gồm cả PyQt5 `QT_QPA_PLATFORM=offscreen`) và `flutter-ci` (`flutter analyze` strict + 9 bài test loopback HTTP/WS/Widget) |
| **Quản trị AI-Ready (`AGENTS.md` & `.agents/rules/`)** | Hệ thống hiến pháp mã nguồn chuẩn hóa cho cả kỹ sư và AI Coding Agents | Phủ đủ gốc monorepo và 4 thư mục con (`AGENTS.md` + `GEMINI.md` + `.agents/rules/*.md`), khóa chặt ranh giới kiến trúc, hợp đồng nhị phân và chính sách Zero-Leak |

---

## 7. Bộ Câu Hỏi Phản Biện & Gợi Ý Trả Lời Khi Thuyết Trình / Bảo Vệ

### Câu 1: Vì sao đồ án không chỉ dùng NLMS hay Wiener STFT mà lại làm thêm tầng Neural TFLite?
> **Trả lời gợi ý:** Bộ lọc thích nghi NLMS hay PBFDAF chỉ giải quyết được tiếng vang **tuyến tính** (phản xạ tường phòng). Trong thực tế, loa ngoài điện thoại/laptop khi mở to gây **méo hài phi tuyến** (cắt đỉnh tín hiệu, sinh sóng hài bậc 2/3) nên luôn còn tiếng vang dư lọt qua. Nếu dùng bộ lọc Wiener cổ điển kéo mạnh tay để triệt vang dư thì giọng người nói gần sẽ bị méo nặng (*musical noise*). Việc bổ sung mạng **Causal Residual 2D ConvNet (`305 KB`)** chạy trên **LiteRT** có lớp tích chập liên dải tần `(1, 7)` và đặc trưng **Spectral Coherence trên 32 dải ERB** giúp nhận diện và dập đúng phần vang dư phi tuyến mà vẫn giữ trong giọng nói đè.

### Câu 2: Tại sao dùng PBFDAF thay vì chỉ dùng NLMS hay FDAF nguyên khối?
> **Trả lời gợi ý:** NLMS miền thời gian có độ phức tạp `O(L)` cho mỗi mẫu nên rất chậm khi đáp ứng xung phòng vang dài `1024–2048` tap. FDAF nguyên khối giảm độ phức tạp nhờ FFT nhưng phải gom khối quá dài (`64–128 ms`), gây trễ đàm thoại. **PBFDAF** chia bộ lọc dài thành nhiều phân đoạn nhỏ `256` mẫu (`16 ms`) dùng **Overlap-Save FFT + Frequency Delay Line**, nên vừa chạy nhanh `O(N log N)`, vừa giữ độ trễ khối siêu thấp `16 ms` phù hợp gọi thoại thời gian thực.

### Câu 3: Tại sao phải chia 32 dải tần ERB thay vì đưa thẳng 257 bin FFT vào mạng nơ-ron?
> **Trả lời gợi ý:** Tai người phân giải theo thang cảm nhận phi tuyến (rất nhạy ở tần số trầm–trung của giọng nói, ít phân biệt từng Hz ở tần số cao). Gom `257` bin về `32` dải **ERB** giúp giảm gần 8 lần kích thước đầu vào, mô hình chỉ còn `305 KB`, chạy mượt ở thời gian thực mà không giảm chất lượng cảm nhận âm thanh.

### Câu 4: Tại sao không để thuật toán DSP chạy trực tiếp bằng Dart trên Flutter mà lại tách sang Python Backend?
> **Trả lời gợi ý:** Việc tách thành **Pure Thin Client ↔ Python DSP Backend (`aec_dsp_core`)** đảm bảo một nguồn sự thật toán học duy nhất (không bao giờ bị lệch thuật toán giữa Desktop và Mobile), tận dụng trực tiếp hệ sinh thái tính toán khoa học NumPy/SciPy và runtime C++ Google AI Edge LiteRT trên máy chủ, đồng thời phía Mobile vẫn bật được **Hardware AEC mức chip** (`VoiceProcessingIO` của iOS và `AcousticEchoCanceler` của Android) và hỗ trợ truyền khung nhị phân **Binary WebSocket 16 ms** không tốn Base64.

### Câu 5: Hệ thống Backend xử lý thế nào khi nhiều người gọi cùng lúc hoặc bị spam request?
> **Trả lời gợi ý:** Hệ thống không dùng 1 khóa đơn gây nghẽn, mà cấp phát sẵn **`LifoQueue[AECService]` Worker Pool** (mỗi worker sở hữu riêng 1 LiteRT interpreter an toàn luồng) chạy bất đồng bộ qua `asyncio.to_thread`. Đồng thời được bảo vệ bởi chuỗi ASGI Middleware gồm **Rate Limiting cửa sổ trượt (`429` + `Retry-After`)**, **JSON Structured Logging (`X-Request-ID`)**, **Security Headers**, xác thực khóa **`hmac.compare_digest`** và đóng gói Docker non-root với `requirements.lock` cố định.

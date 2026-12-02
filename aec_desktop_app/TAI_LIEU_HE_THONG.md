# Tài liệu Hệ thống AEC Desktop ↔ Mobile

> Tài liệu phân tích dùng để **xây dựng và phát triển tiếp `aec_desktop_app`**.
> Đọc theo thứ tự: Bài toán → Chức năng → Luồng Desktop ↔ Mobile → Thuật toán → Bản đồ code → **Lộ trình làm việc (mục 7)**.
> Hướng dẫn cài đặt và chạy app xem tại [README.md](README.md).
> **Cập nhật 01/12/2026:** mục 2–8 viết theo kiến trúc trước đợt refactor của `main`. Kiến trúc hiện tại, **nhật ký commit phần Desktop** và **bảng đối chiếu với Mobile** nằm ở **mục 9–10**.

---

## Mục lục

1. [Hệ thống giải quyết bài toán gì](#1-hệ-thống-giải-quyết-bài-toán-gì)
2. [Tổng quan kiến trúc](#2-tổng-quan-kiến-trúc)
3. [Danh sách chức năng](#3-danh-sách-chức-năng)
4. [Luồng xử lý Desktop ↔ Mobile](#4-luồng-xử-lý-desktop--mobile)
5. [Thuật toán sử dụng](#5-thuật-toán-sử-dụng)
6. [Bản đồ code: nút bấm → hàm xử lý](#6-bản-đồ-code-nút-bấm--hàm-xử-lý)
7. [Lộ trình xây dựng: sửa giao diện trước, chức năng sau](#7-lộ-trình-xây-dựng-sửa-giao-diện-trước-chức-năng-sau)
8. [Số liệu đo hiện tại và các vấn đề đã biết](#8-số-liệu-đo-hiện-tại-và-các-vấn-đề-đã-biết)
9. [Nhật ký thay đổi phần Desktop (nhánh `tuanna`)](#9-nhật-ký-thay-đổi-phần-desktop-nhánh-tuanna)
10. [Đối chiếu Desktop – Mobile: chức năng còn lại](#10-đối-chiếu-desktop--mobile-chức-năng-còn-lại)

---

## 1. Hệ thống giải quyết bài toán gì

**Khử tiếng vang âm học (Acoustic Echo Cancellation — AEC)** trong cuộc gọi song công (hai người nói và nghe cùng lúc).

Khi gọi bằng loa ngoài, tiếng của người đầu xa phát ra loa, dội vào tường rồi lọt ngược vào micro. Nếu không xử lý, người đầu xa sẽ nghe lại chính giọng mình sau vài chục mili-giây (tiếng vọng).

```
   Người đầu xa                         Phòng của bạn
  ─────────────── x(n) ──────────► [ LOA ] ))) ── phản xạ h(n) ──┐
                                                                  ▼
  ◄──── e(n) ──── [ AEC ] ◄──── d(n) ──── [ MICRO ] ◄── s(n) (giọng bạn)
```

Bốn tín hiệu chính dùng xuyên suốt code:

| Ký hiệu | Tên biến trong code | Ý nghĩa |
|---|---|---|
| x(n) | `x_far` | Tín hiệu **loa tham chiếu**, tức giọng người đầu xa phát ra loa |
| d(n) | `d_mic` | Tín hiệu **micro thu được** = tiếng vang + giọng người gần + nhiễu |
| ŷ(n) | `y_hat` | **Tiếng vang ước lượng** do bộ lọc thích nghi tạo ra |
| e(n) | `e_out` | Tín hiệu **sạch** gửi đi = d(n) − ŷ(n) |

Ý tưởng là bộ lọc thích nghi tự "học" đường truyền âm h(n) từ loa tới micro. Sau đó nó tạo một bản sao tiếng vang ŷ(n) rồi trừ bản sao này khỏi micro.

---

## 2. Tổng quan kiến trúc

### 2.1. Hai ứng dụng, một giao thức

```
┌──────────────────────── DESKTOP (Python) ────────────────────────┐        ┌─────────── MOBILE (Flutter) ───────────┐
│ aec_desktop_app/                                                 │        │ sourcecodeMobileApp/                   │
│  Tab 1: DSP Studio (offline, NLMS / PBFDAF)                      │        │  Tab DSP Studio  (DSP thuần Dart)       │
│  Tab 2: Gọi LAN    (realtime, StreamingPBFDAFAEC)  ◄── TCP 8765 ─┼───────►│  Tab Live Hardware (AEC phần cứng)      │
│                                                    ◄── UDP 8766 ─┼───────►│  Tab Gọi LAN  (AEC phần cứng)           │
└──────────────────────────────────────────────────────────────────┘        └────────────────────────────────────────┘
```

- **Desktop đóng vai server**: mở "phòng gọi" trên cổng TCP 8765 và trả lời gói tìm kiếm trên cổng UDP 8766.
- **Mobile đóng vai client**: tự dò tìm máy tính trong cùng Wi-Fi rồi kết nối vào.
- Không cần server trung gian hay cơ sở dữ liệu.

### 2.2. Kiến trúc 4 tầng của Desktop

```
app.py  ── lắp ráp các tầng, truyền dependency qua constructor
  │
  ├─ views/        [Tầng 1] Giao diện PyQt5. Chỉ hiển thị và phát pyqtSignal, KHÔNG chứa DSP
  │     main_window.py     MainWindowView (cửa sổ chính, Tab 1)
  │     lan_call_view.py   LanCallView (Tab 2)
  │     plot_canvas.py     AECCanvas (4 đồ thị Matplotlib)
  │          ▲ Signal                 │ gọi set_xxx / display_xxx
  ├─ controllers/  [Tầng 2] Nhận sự kiện từ View → gọi Service → đẩy kết quả lại View
  │     aec_controller.py       AECController + LiveCaptureWorker (QThread)
  │     lan_call_controller.py  LanCallController (chuyển dữ liệu từ luồng nền về UI)
  │          │
  ├─ services/     [Tầng 3] Thuật toán và I/O, KHÔNG import PyQt5
  │     adaptive_filters.py      BaseAdaptiveFilter → NLMSFilter, PBFDAFFilter
  │     dsp_modules.py           ButterworthHighPass, DelayEstimator, GeigelDTD, Wiener, ERLE
  │     aec_service.py           AECService: pipeline offline
  │     realtime_aec_service.py  StreamingPBFDAFAEC: xử lý theo khối 16 ms
  │     lan_call_service.py      LanCallService: TCP/UDP, audio song công, webcam
  │     audio_io_service.py      Đọc/ghi WAV, loa/micro (sounddevice)
  │     demo_service.py          Sinh tín hiệu giả lập phòng vang + nói đè
  │
  └─ models/       [Tầng 4] Dataclass thuần
        aec_models.py       AECConfig, AECResult, AudioDeviceInfo, AudioSessionState
        lan_call_models.py  LanCallConfig, LanCallMetrics
```

**Quy tắc phụ thuộc:** tầng trên chỉ được gọi tầng dưới. `services/` và `models/` không được import PyQt5, nhờ vậy có thể tái dùng cho CLI, Web API hay test.

---

## 3. Danh sách chức năng

### 3.1. Desktop — Tab 1 "Phòng thí nghiệm DSP & Biểu đồ" (xử lý offline)

| Nhóm trên giao diện | Chức năng | Ghi chú |
|---|---|---|
| **1. Nguồn âm thanh** | Demo giả lập phòng vang + nói đè | Tín hiệu 4 s, trễ 25 ms, nói đè đoạn 1,8 s – 3,0 s. Tự chạy khi mở app |
| | Nạp cặp file WAV (Loa & Micro) | Tự chuyển về mono và resample về 16 kHz |
| | Thu & khử vang Live 4 giây | Phát tín hiệu thử ra loa, đồng thời thu micro, chạy trên QThread |
| **2. Thuật toán & tham số** | Chọn engine NLMS hoặc PBFDAF | |
| | Độ dài bộ lọc L = 256 / 512 / 1024 / 2048 | |
| | Bước học μ = 0,05 … 0,80 | Thanh trượt |
| | Bật/tắt từng khối: AEC, High-pass, tự căn trễ, DTD, Wiener | 5 checkbox |
| **3. Thực thi & kiểm chứng** | Chạy xử lý AEC | |
| | Nghe Loa / Nghe Mic / Nghe Sau AEC / Dừng | So sánh bằng tai |
| | Xuất WAV trước & sau | Ra 2 file `before_aec_mic.wav` và `after_aec_clean.wav` |
| **4. Chỉ số** | ERLE (dB), độ trễ ước lượng, % thời gian nói đè, thời gian chạy | |
| **Khu đồ thị** | (1) x(n), (2) d(n) so với e(n) kèm vùng DTD, (3) Spectrogram trước AEC, (4) Spectrogram sau AEC | Hai spectrogram dùng chung thang màu dB để so sánh |

### 3.2. Desktop — Tab 2 "Gọi Video / Thoại LAN" (xử lý realtime)

| Nhóm | Chức năng |
|---|---|
| **1. Phòng gọi LAN** | Hiện IP LAN, chọn cổng TCP, chọn micro và loa, nút **Mở / Đóng phòng gọi** |
| **2. Công tắc AEC nóng** | Bật/tắt AEC ngay trong cuộc gọi; bật/tắt camera; tắt/mở micro; chọn L = 1024 / 2048 / 3072; chỉnh μ; bật/tắt High-pass, DTD, Wiener; reset trọng số bộ lọc |
| **3. Chỉ số đo trực tiếp** | ERLE Desktop, trạng thái DTD, 3 thanh mức âm (loa từ Mobile, micro trước AEC, sau AEC gửi đi), thông tin máy Mobile (nền tảng, AEC bật/tắt, ERLE), số gói Audio và Video gửi/nhận |
| **Video** | Khung video từ Mobile và khung camera Desktop |
| **Kịch bản demo** | Hướng dẫn các bước demo trước hội đồng |

### 3.3. Mobile (tham khảo, để hiểu đầu bên kia)

| Tab | Chức năng | AEC dùng |
|---|---|---|
| DSP Studio | Giống Tab 1 của Desktop nhưng chạy trên điện thoại | NLMS, PBFDAF, Wiener viết bằng Dart (`lib/core/dsp/`) |
| Live Hardware | Nói vào micro, nghe lại qua loa, có thể bật/tắt AEC | AEC **phần cứng** của chip |
| Gọi LAN | Dò tìm Desktop, gọi video và thoại 2 chiều, bật/tắt AEC, chuyển loa ngoài/tai nghe, tắt mic, bật/tắt camera | AEC phần cứng: Android `AcousticEchoCanceler` + `NoiseSuppressor`, iOS `setVoiceProcessingEnabled` |

---

## 4. Luồng xử lý Desktop ↔ Mobile

### 4.1. Trình tự một cuộc gọi

```
 DESKTOP (LanCallService)                                MOBILE (LanCallController + LanCallSocketService)
 ────────────────────────                                ─────────────────────────────────────────────────
 [1] Bấm "Mở Phòng Gọi LAN"
     • mở TCP 0.0.0.0:8765 (luồng LAN-Accept)
     • mở UDP 0.0.0.0:8766 (luồng LAN-Discovery)
     • mở sounddevice.Stream song công, 256 mẫu/khối
     • mở webcam (luồng LAN-Video)
                                                          [2] Bấm "Tìm máy tính LAN"
              ◄──── UDP broadcast "DGT501_AEC_DISCOVER" ──── gửi 2 lần tới 255.255.255.255:8766
 [3] trả lời ──── UDP JSON {"app":"DGT501_AEC_DESKTOP",
                  "host":IP,"port":8765,"name":hostname} ──►  hiện danh sách máy tính tìm được
                                                          [4] Chọn máy (hoặc nhập IP), bấm "Kết nối"
              ◄──────────── TCP connect (TCP_NODELAY) ──────
 [5] accept → reset bộ lọc AEC,
     gửi telemetry đầu tiên                               [6] startLanAudio (AEC phần cứng),
                                                              startLanCamera, bật timer telemetry
 ════════════════════════════ CUỘC GỌI ĐANG DIỄN RA (mục 4.3) ════════════════════════════
 [7] Ngắt: một bên đóng socket → bên kia nhận EOF → dọn dẹp, quay về trạng thái chờ
```

### 4.2. Giao thức gói tin (dùng chung cho cả hai phía)

Mọi dữ liệu đều đi chung một kết nối TCP, theo khung:

```
┌──────────────┬─────────────────────────────┬──────────────────────┐
│ 1 byte: type │ 4 byte: độ dài payload      │ payload              │
│              │ (uint32, big-endian)        │                      │
└──────────────┴─────────────────────────────┴──────────────────────┘
```

| type | Tên | Payload | Tần suất |
|---|---|---|---|
| `0x01` | `MSG_AUDIO_PCM` | Âm thanh 16 kHz, mono, PCM Int16 little-endian | Desktop: 1 gói mỗi 256 mẫu (16 ms) |
| `0x02` | `MSG_VIDEO_JPEG` | Ảnh JPEG 320×240, chất lượng 55 | khoảng 10 fps (Mobile khoảng 9 fps) |
| `0x03` | `MSG_CONTROL_JSON` | JSON UTF-8 trạng thái và chỉ số | Desktop 4 lần/giây, cộng thêm mỗi khi đổi cấu hình |

- Gói có payload lớn hơn 2 MB bị coi là lỗi.
- Code ở hai phía: Desktop dùng `encode_packet` / `read_packet` trong [services/lan_call_service.py](services/lan_call_service.py). Mobile dùng `LanPacketCodec` / `LanPacketDecoder` trong `sourcecodeMobileApp/lib/data/services/lan_call_socket_service.dart`.
- **Khi sửa giao thức, phải sửa cả hai phía cùng lúc.**

JSON telemetry do Desktop gửi:

```json
{"type":"telemetry","platform":"Desktop Python (PBFDAF)","aec_enabled":true,
 "aec_mode":"pbfdaf","erle_db":14.3,"mic_rms_db":-32.1,"out_rms_db":-45.0,"dtd_active":false}
```

Mobile gửi lại các trường `platform`, `aec_enabled`, `aec_mode` (`hardware` hoặc `off`) và `speakerphone`.
Desktop đọc các trường này trong `_handle_control_json` rồi hiển thị ở mục "Đầu Mobile".

### 4.3. Luồng âm thanh hai chiều trong cuộc gọi

**Chiều Mobile → Desktop** (phía Desktop khử vang bằng thuật toán tự viết):

```
Mobile mic ─(AEC phần cứng)─► PCM Int16 ─► TCP 0x01 ─► Desktop _recv_loop
   ─► jitter buffer (_rx_audio_samples, deque 4096 mẫu)
   ─► _audio_callback, mỗi 16 ms:
        1. lấy 256 mẫu từ jitter buffer → x(n) → PHÁT RA LOA Desktop
        2. thu 256 mẫu micro Desktop → d(n)
        3. StreamingPBFDAFAEC.process_block(x, d) → e(n), ERLE, cờ DTD
        4. nếu đang tắt mic thì gửi im lặng, ngược lại gửi e(n)
        5. e(n) → Int16 → hàng đợi gửi (_tx_queue) → luồng LAN-TX → TCP 0x01 → Mobile
```

> **Điểm quan trọng:** tín hiệu tham chiếu x(n) chính là thứ vừa phát ra loa trong cùng một callback.
> Nhờ vậy x(n) và d(n) luôn đồng bộ theo khối, và bộ lọc chỉ cần học thêm độ trễ của card âm thanh cùng phản xạ phòng.

**Chiều Desktop → Mobile** (phía Mobile khử vang bằng AEC phần cứng):

```
TCP 0x01 ─► onAudioReceived ─► writeRemoteAudio (MethodChannel)
   ─► Android AudioTrack / iOS AVAudioEngine phát ra loa điện thoại
Micro điện thoại ─► Android AudioRecord(VOICE_COMMUNICATION) + AcousticEchoCanceler
                   iOS inputNode.setVoiceProcessingEnabled(true)
   ─► micPcmStream (EventChannel) ─► sendAudioPcm ─► TCP 0x01 ─► Desktop
```

### 4.4. Video

```
Webcam Desktop (OpenCV, 320×240, JPEG) ──► on_local_video → khung "Camera Desktop"
                                       └─► TCP 0x02 → Mobile hiển thị
Camera Mobile (Camera2 / AVCapture)     ──► TCP 0x02 → on_remote_video → khung "Video từ Mobile"
```

Khi hàng đợi gửi có hơn 12 gói, Desktop **bỏ khung video** để ưu tiên âm thanh.

### 4.5. Các luồng (thread) chạy trên Desktop khi mở phòng gọi

| Luồng | Hàm | Nhiệm vụ |
|---|---|---|
| UI chính (Qt) | — | Vẽ giao diện. Chỉ nhận dữ liệu qua `pyqtSignal` |
| `LAN-Accept` | `_accept_loop` → `_recv_loop` | Chờ kết nối, đọc gói TCP đến |
| `LAN-TX` | `_tx_loop` | Lấy gói từ `_tx_queue` và `sendall` |
| `LAN-Telemetry` | `_telemetry_loop` | Mỗi 0,25 s gửi JSON và cập nhật chỉ số trên UI |
| `LAN-Discovery` | `_discovery_loop` | Trả lời gói UDP dò tìm |
| `LAN-Video` | `_video_loop` | Đọc webcam, nén JPEG |
| Callback PortAudio | `_audio_callback` | Phát loa, thu mic, chạy AEC. **Tuyệt đối không được chặn** |

Cầu nối luồng nằm ở [controllers/lan_call_controller.py](controllers/lan_call_controller.py). Service gọi các callback `on_metrics`, `on_local_video`… Các callback này chính là `pyqtSignal.emit`, nên Qt tự chuyển việc cập nhật về luồng UI.

---

## 5. Thuật toán sử dụng

### 5.1. Pipeline tổng quát

```
x(n), d(n) ─► [1] High-pass 85 Hz ─► [2] Căn trễ ─► [3] Lọc thích nghi + [4] DTD ─► [5] Hậu lọc Wiener ─► e(n)
                                                                                         └─► [6] Đo ERLE
```

| Bước | Offline (Tab 1) | Realtime (Tab 2) |
|---|---|---|
| 1. High-pass | `ButterworthHighPass`, lọc cả đoạn | Lọc SOS **có lưu trạng thái** giữa các khối, không gây tiếng "tách" |
| 2. Căn trễ | `DelayEstimator` (tương quan chéo FFT) | Không có bước riêng: bộ lọc dài 2048 mẫu (128 ms) tự học luôn độ trễ |
| 3. Lọc thích nghi | `NLMSFilter` hoặc `PBFDAFFilter` | `StreamingPBFDAFAEC` (PBFDAF có leakage) |
| 4. DTD | Geigel, ngưỡng 0,85 | Geigel, ngưỡng 0,95, có 25 khối khởi động (khoảng 0,4 s) |
| 5. Hậu lọc | Wiener trên STFT cả đoạn | Wiener overlap-add theo khối, cửa sổ Hann 50 % |
| 6. ERLE | Tính trên cả đoạn | Làm mượt EMA theo thời gian |

### 5.2. Tiền lọc thông cao Butterworth bậc 2 (fc = 85 Hz)

Bộ lọc này loại bỏ thành phần một chiều (DC) và tiếng ù tần số thấp dưới 85 Hz. Các thành phần đó không mang thông tin giọng nói nhưng lại làm bộ lọc thích nghi hội tụ chậm.
Code: `signal.butter(2, 85, btype="highpass", output="sos")` trong [services/dsp_modules.py](services/dsp_modules.py).

### 5.3. Ước lượng độ trễ bằng tương quan chéo (FFT)

```
r(k) = Σ (n)  d(n) · x(n − k)          với 0 ≤ k ≤ kmax (kmax ứng với 150 ms)
D = giá trị k làm |r(k)| lớn nhất
```

- r(k): mức độ giống nhau giữa micro và loa khi dịch loa đi k mẫu.
- D: độ trễ ước lượng (tính bằng số mẫu). Sau bước này, x(n) được dịch phải D mẫu (hàm `align_reference`).
- Tính bằng FFT nên độ phức tạp là N·log(N) thay vì N².

Đọc là: "Độ trễ D là độ dịch k làm cho tín hiệu micro và tín hiệu loa giống nhau nhất."

### 5.4. NLMS — lọc thích nghi miền thời gian (`NLMSFilter`)

```
ŷ(n)     = Σ (k từ 0 đến L−1)  w(k) · x(n − k)          (ước lượng tiếng vang)
e(n)     = d(n) − ŷ(n)                                  (tín hiệu sạch)
w(k) mới = w(k) + μ / (‖x‖² + ε) · e(n) · x(n − k)      (cập nhật trọng số)
```

- w(k): L hệ số bộ lọc, tức đáp ứng xung phòng mà bộ lọc đang ước lượng.
- L: độ dài bộ lọc. L = 1024 ở 16 kHz bằng 64 ms phản xạ.
- μ: bước học. μ lớn thì học nhanh nhưng dễ dao động.
- ‖x‖²: năng lượng L mẫu loa gần nhất, dùng để chuẩn hóa bước học, nên tiếng to hay nhỏ đều học ổn định.
- ε: số rất nhỏ (10⁻⁶) để tránh chia cho 0.

Đọc là: "Mỗi mẫu, bộ lọc sửa trọng số theo hướng làm giảm sai số e(n), với bước sửa tỉ lệ nghịch với năng lượng tín hiệu loa."

Ưu điểm: dễ hiểu, hội tụ tốt.
Nhược điểm: mỗi mẫu tốn L phép nhân. Bản Python đang lặp từng mẫu nên chậm (khoảng 340 ms cho 4 s âm thanh).

### 5.5. PBFDAF — lọc thích nghi miền tần số phân đoạn (`PBFDAFFilter`, `StreamingPBFDAFAEC`)

PBFDAF là viết tắt của Partitioned Block Frequency-Domain Adaptive Filter.

```
Chia bộ lọc dài L thành P = L / B đoạn, mỗi đoạn dài B = 256 mẫu.
Với mỗi khối mới:
  Xₚ(k)   = FFT 512 điểm của [256 mẫu loa cũ, 256 mẫu loa mới], lưu thành hàng đợi P khối
  Ŷ(k)    = Σ (p từ 0 đến P−1)  Wₚ(k) · Xₚ(k)
  ŷ       = nửa sau của IFFT(Ŷ)                      (Overlap-Save)
  e       = d − ŷ
  Wₚ(k) mới = Wₚ(k) + μ / P(k) · conj(Xₚ(k)) · E(k)  (sau đó ràng buộc gradient về 256 hệ số đầu)
```

- Wₚ(k): trọng số của đoạn thứ p tại tần số thứ k.
- P(k): công suất tín hiệu loa tại tần số k (làm mượt), dùng để chuẩn hóa riêng từng tần số.
- conj: liên hợp phức.
- Bản realtime nhân thêm hệ số leakage 0,9998 vào W mỗi khối, để trọng số không trôi khi chạy lâu.

Ưu điểm: tích chập bằng FFT nhanh hơn NLMS khoảng 10 lần. Độ trễ xử lý chỉ một khối (16 ms), nên phù hợp gọi thời gian thực.

### 5.6. Geigel DTD — chống nói đè (`GeigelDTD`)

DTD là viết tắt của Double-Talk Detector.

```
Nói đè  ⟺  |d(n)| > T · max |x(n − k)|      (k chạy trong cửa sổ L mẫu gần nhất)
```

- T: ngưỡng (0,85 offline, 0,95 realtime).
- Khi micro to bất thường so với loa, nghĩa là người gần đang nói. Lúc đó hệ thống **đóng băng trọng số** (không cập nhật w) để bộ lọc không "học nhầm" giọng người gần thành tiếng vang.

### 5.7. Hậu lọc Wiener khử vang dư (`WienerResidualSuppressor`)

Bộ lọc tuyến tính không xóa hết được tiếng vang phi tuyến (do loa bị méo, rung vỏ máy). Hậu lọc xử lý trên từng ô thời gian – tần số của STFT:

```
G(t, f) = max( Gmin , 1 − α · Pŷ(t, f) / (Pe(t, f) + Pŷ(t, f)) )
E sạch(t, f) = G(t, f) · E(t, f)
```

- Pŷ, Pe: công suất của tiếng vang ước lượng và của tín hiệu lỗi tại ô (t, f).
- α: độ mạnh (0,90 offline, 0,85 realtime). Gmin: mức giảm tối đa (0,08 offline, 0,10 realtime), giúp không xóa sạch hoàn toàn và tránh tiếng "rè" kiểu musical noise.
- G được làm mượt theo thời gian để tránh nhấp nháy.

Đọc là: "Ô nào có nhiều tiếng vang dư thì giảm biên độ mạnh, ô nào chủ yếu là giọng người gần thì giữ nguyên."

### 5.8. ERLE — chỉ số đánh giá (`compute_erle_db`)

ERLE là viết tắt của Echo Return Loss Enhancement.

```
ERLE (dB) = 10 · log₁₀( E[d²] / E[e²] )
```

- E[d²], E[e²]: công suất trung bình của micro trước và sau AEC.
- Chỉ tính ở các đoạn có tiếng loa và không nói đè. Bản offline bỏ 0,3 s đầu vì khi đó bộ lọc đang hội tụ.
- Mức tham khảo: 10 dB là tiếng vang giảm khoảng 3 lần biên độ, 20 dB là giảm 10 lần. Chuẩn ITU-T G.168 hướng tới ≥ 20 dB.

### 5.9. Bảng tham số mặc định

| Tham số | Offline (`AECConfig`) | Realtime (`LanCallConfig`) |
|---|---|---|
| Tần số lấy mẫu | 16 000 Hz | 16 000 Hz |
| Engine | NLMS | PBFDAF streaming |
| Độ dài bộ lọc L | 1024 | 2048 |
| Bước học μ | 0,25 | 0,30 |
| Kích thước khối B | 256 (chỉ PBFDAF) | 256 |
| Ngưỡng DTD | 0,85 | 0,95 |
| Hậu lọc Wiener | tắt trong `AECConfig`, nhưng checkbox trên UI mặc định bật | bật |

---

## 6. Bản đồ code: nút bấm → hàm xử lý

Dùng bảng này khi cần sửa một chức năng: tìm nút, đi theo hàng ngang để biết phải sửa những file nào.

### 6.1. Tab 1 — DSP Studio

| Nút / điều khiển (View) | Signal | Hàm Controller | Service được gọi |
|---|---|---|---|
| Combobox nguồn âm thanh | `mode_changed(int)` | `handle_mode_changed` | `DemoGeneratorService.generate` |
| Chọn Loa / Chọn Mic (.wav) | `browse_wav_requested(str)` | `handle_browse_wav` | `AudioIOService.load_wav_mono` |
| Phát & Thu Live | `live_capture_requested` | `handle_start_live_capture` → `LiveCaptureWorker` | `AudioIOService.play_and_record_loopback` |
| Chạy xử lý AEC | `run_aec_requested` | `handle_run_aec` | `AECService.process` |
| Nghe Loa / Mic / Sau AEC | `play_requested(str)` | `handle_play_signal` | `AudioIOService.play` |
| Dừng phát | `stop_requested` | `handle_stop_audio` | `AudioIOService.stop` |
| Xuất WAV | `export_requested` | `handle_export_wavs` | `AudioIOService.export_before_after` |
| Kết quả | — | gọi `view.display_result(result)` | `AECCanvas.plot_result` vẽ 4 đồ thị |

Tham số DSP được đọc **một lần lúc bấm chạy**, qua `MainWindowView.get_aec_config()`, rồi đóng gói thành `AECConfig`.

### 6.2. Tab 2 — Gọi LAN

| Nút / điều khiển (View) | Signal | Hàm Controller | Service được gọi |
|---|---|---|---|
| Mở / Đóng phòng gọi | `toggle_server_requested` | `handle_toggle_server` | `LanCallService.start` / `stop` |
| Công tắc AEC | `aec_toggled(bool)` | `handle_aec_toggled` | `update_live_config(enable_aec=…)` |
| L, μ, High-pass, DTD, Wiener | `dsp_params_changed` | `handle_dsp_params_changed` | `update_live_config(…)` → `StreamingPBFDAFAEC.update_params` |
| Reset bộ lọc | `reset_filter_requested` | `handle_reset_filter` | `reset_aec_filter` |
| Camera | `video_toggled(bool)` | `handle_video_toggled` | `update_live_config(enable_video=…)` |
| Micro | `mute_toggled(bool)` | `handle_mute_toggled` | `update_live_config(mute_mic=…)` |
| Đóng cửa sổ | `window_closing` | `shutdown` | `LanCallService.stop` |

Chiều ngược lại, từ Service về View: `_metrics_signal` → `update_metrics`, `_local_video_signal` → `update_local_video`, `_remote_video_signal` → `update_remote_video`, `_status_signal` → `set_status`.

### 6.3. Công thức thêm một chức năng mới (áp dụng cho mọi bước ở mục 7)

1. **Model:** thêm trường vào dataclass nếu có tham số hoặc kết quả mới (`models/…`).
2. **Service:** viết logic thuần NumPy và thêm test trong `tests/` (không cần giao diện).
3. **View:** thêm widget. Khai báo `pyqtSignal` mới (nếu cần), hàm `get_…` để đọc giá trị và hàm `set_… / display_…` để hiển thị.
4. **Controller:** nối signal với một hàm `handle_…`, trong đó gọi Service rồi gọi lại View.
5. **app.py:** chỉ phải sửa khi có thêm Service hoặc Controller mới.

---

## 7. Lộ trình xây dựng: sửa giao diện trước, chức năng sau

### Giai đoạn 0 — Chuẩn bị môi trường (làm trước tiên)

Hiện trên máy mới có numpy, scipy và matplotlib. **Còn thiếu `PyQt5`, `sounddevice`, `opencv-python` và `pytest`.**

```bash
cd aec_desktop_app
py -3.12 -m venv .venv            # Khuyên dùng Python 3.11 hoặc 3.12 (ruff đang đặt target py312)
.venv\Scripts\activate
pip install numpy scipy matplotlib PyQt5 sounddevice opencv-python pytest ruff
pytest                            # 7 test phải pass
python app.py                     # mở được cửa sổ 2 tab
```

Việc cần làm trong code:
- Bổ sung `opencv-python` vào `dependencies` trong [pyproject.toml](pyproject.toml).
- Thêm nhóm dev gồm `pytest` và `ruff`.

**Xong khi:** `pytest` pass hết và `python app.py` chạy được, Tab 1 hiện 4 đồ thị Demo.

---

### Giai đoạn 1 — Sửa giao diện (chỉ đụng `views/`)

Nguyên tắc: ở giai đoạn này **chỉ sửa trong `views/`**. Giữ nguyên tên các `pyqtSignal` và các hàm công khai `get_… / set_… / display_…`, nhờ vậy Controller và test không bị ảnh hưởng.

| Bước | Việc làm | File | Xong khi |
|---|---|---|---|
| 1.1 | **Tách style** ra một chỗ. Hiện màu và font đang viết rải rác trong `setStyleSheet(...)`. Tạo `views/theme.py` chứa bảng màu và một stylesheet QSS chung, rồi áp dụng cho `QApplication` | `views/theme.py` (mới), `main_window.py`, `lan_call_view.py`, `app.py` | Đổi màu chủ đạo ở một chỗ thì cả app đổi theo |
| 1.2 | **Bố cục Tab 1:** cho sidebar cuộn được (`QScrollArea`) khi màn hình nhỏ. Nhóm lại các nút nghe/xuất. Thêm tooltip giải thích cho từng checkbox DSP | `views/main_window.py` | Cửa sổ 1280×720 vẫn thấy đủ các nút |
| 1.3 | **Đồ thị:** thêm thanh công cụ zoom/pan của Matplotlib (`NavigationToolbar2QT`). Thêm tùy chọn hiện ŷ(n) và đồ thị trọng số w(k) (đáp ứng xung phòng đã học, dữ liệu có sẵn trong `AECResult.weights`) | `views/plot_canvas.py`, `main_window.py` | Phóng to được, thấy được w(k) |
| 1.4 | **Hiển thị tham số còn ẩn:** thêm ô nhập ngưỡng DTD và độ trễ tối đa (ms). `AECConfig` đã có hai trường này nhưng UI chưa cho chỉnh | `main_window.py` → `get_aec_config()` | Đổi ngưỡng DTD thì % DTD thay đổi |
| 1.5 | **Thêm thanh trạng thái và thanh tiến trình** (`QStatusBar` + `QProgressBar`), mở sẵn hàm `set_busy(bool)` để chuẩn bị cho Giai đoạn 2.1 | `main_window.py` | Hàm tồn tại, có thể gọi được |
| 1.6 | **Tab 2:** sắp lại bố cục video lớn và bảng điều khiển gọn. Đổi màu nút AEC rõ hơn giữa trạng thái BẬT và TẮT. Hiện mã kết nối (để dùng ở 3.1) | `views/lan_call_view.py` | Demo trên máy chiếu nhìn rõ |
| 1.7 | **Chạy lại test giao diện** | `tests/` | `pytest` vẫn pass |

> Mẹo: muốn xem giao diện mà không cần card âm thanh, cứ chạy `python app.py`. Tab 1 dùng dữ liệu Demo, không cần micro.

---

### Giai đoạn 2 — Hoàn thiện chức năng Tab 1 (offline)

Làm theo thứ tự, vì bước sau dựa trên bước trước:

| Bước | Việc làm | File chính | Xong khi |
|---|---|---|---|
| 2.1 | **Chạy AEC trên luồng nền.** Hiện `handle_run_aec` chạy ngay trên luồng UI, nên giao diện đơ khoảng 0,35 s với 4 s âm thanh và khoảng 5 s với file 60 s. Tạo `AECWorker(QThread)` giống `LiveCaptureWorker`, rồi gọi `view.set_busy(True/False)` | `controllers/aec_controller.py` | Nạp WAV 60 s, giao diện vẫn kéo được |
| 2.2 | **Gộp lõi DSP thành một bản.** Hiện có hai bản PBFDAF, Wiener và High-pass với hằng số khác nhau (xem mục 8.2), nên kết quả ở Tab 1 không giống lúc gọi thật. Cách gộp: để `AECService` có thêm engine `PBFDAF-Streaming` chạy bằng cách lặp `StreamingPBFDAFAEC.process_block` trên toàn đoạn | `services/aec_service.py`, `adaptive_filters.py`, `realtime_aec_service.py` | Tab 1 chọn engine Streaming cho ERLE khớp với Tab 2 |
| 2.3 | **Truyền đủ tham số** từ `AECConfig` xuống: `block_size` cho PBFDAF, `dtd_threshold`, `max_delay_ms` | `services/aec_service.py`, `models/aec_models.py` | Thêm test thay đổi tham số |
| 2.4 | **Đánh giá có ground truth.** `DemoGeneratorService.generate` đã trả về s(n), tức giọng người gần thật, nhưng đang bị bỏ qua. Lưu s(n) vào `AudioSessionState` để tính thêm chỉ số so sánh e(n) với s(n) (ví dụ SNR hoặc tương quan) | `models/aec_models.py`, `aec_controller.py`, `dsp_modules.py` | Tab 1 hiển thị thêm một chỉ số chất lượng giọng |
| 2.5 | **So sánh nhiều engine:** chạy NLMS, PBFDAF và Streaming trên cùng dữ liệu rồi hiển thị bảng ERLE và thời gian chạy | Service mới hoặc `aec_service.py`, View hiển thị bảng | Có bảng so sánh để đưa vào báo cáo |
| 2.6 | **Xuất báo cáo:** lưu ảnh 4 đồ thị (PNG) và file JSON tham số/chỉ số cùng lúc với WAV | `audio_io_service.py`, `plot_canvas.py` | Một nút xuất ra đủ bộ minh chứng |

---

### Giai đoạn 3 — Củng cố Tab 2 (gọi LAN Desktop ↔ Mobile)

> Mọi thay đổi giao thức phải sửa đồng thời `services/lan_call_service.py` (Python) và `sourcecodeMobileApp/lib/data/services/lan_call_socket_service.dart` (Dart).

| Bước | Việc làm | File chính | Xong khi |
|---|---|---|---|
| 3.1 | **Xác thực kết nối.** Server đang mở trên mọi địa chỉ mạng mà không kiểm tra gì, nên bất kỳ máy nào cùng Wi-Fi kết nối vào đều nhận được mic và webcam. Thêm mã PIN 4–6 số hiện trên Desktop, Mobile gửi PIN trong gói `0x03` đầu tiên, sai thì đóng kết nối | `lan_call_service.py` (`_accept_loop`), `lan_call_view.py`, phía Dart | Nhập sai PIN thì bị từ chối |
| 3.2 | **Jitter buffer hiệu quả hơn.** Hiện code lấy từng mẫu bằng vòng lặp Python ngay trong audio callback. Chuyển sang ring buffer NumPy để lấy 256 mẫu bằng một phép cắt mảng | `lan_call_service.py` (`_audio_callback`, `_recv_loop`) | Callback ổn định, không bị underflow |
| 3.3 | **Bù lệch xung nhịp.** Card âm thanh của hai máy chạy lệch nhau vài ppm, nên gọi lâu thì buffer dần đầy hoặc dần cạn, gây giật. Đặt mức mục tiêu (ví dụ 60–80 ms): buffer vượt mức thì bỏ bớt mẫu, thiếu thì chèn thêm hoặc resample nhẹ | `lan_call_service.py` | Gọi 10 phút không tăng độ trễ |
| 3.4 | **Hiện thêm chỉ số mạng:** độ đầy jitter buffer, số lần buffer cạn, độ trễ vòng (gửi `ping` / `pong` qua `0x03`) | `lan_call_models.py`, `lan_call_view.py` | Thấy được độ trễ mạng trên UI |
| 3.5 | **Ghi âm cuộc gọi** (tùy chọn): lưu x(n), d(n), e(n) ra WAV để mở lại trong Tab 1 phân tích | `lan_call_service.py`, `audio_io_service.py` | Mở file ghi âm trong Tab 1 được |
| 3.6 | **Test:** mở rộng `tests/test_lan_call.py` cho PIN và jitter buffer | `tests/` | `pytest` pass |

---

### Giai đoạn 4 — Mở rộng thuật toán (sau khi các giai đoạn trên đã ổn định)

- Thêm **RLS** hoặc **Kalman** (lọc thích nghi miền tần số): kế thừa `BaseAdaptiveFilter`, đăng ký trong `AECService.create_filter()`, và thêm vào combobox engine.
- Thêm DTD dựa trên tương quan thay cho Geigel, nhạy hơn khi giọng người gần nhỏ.
- Thêm mô hình học sâu (DTLN, `.onnx` / `.tflite`) làm hậu lọc thay Wiener.

---

## 8. Số liệu đo hiện tại và các vấn đề đã biết

### 8.1. Kết quả đo trên tín hiệu Demo 4 s (đo trực tiếp tầng Service)

| Engine | Wiener | ERLE | DTD | Thời gian xử lý |
|---|---|---|---|---|
| NLMS | tắt | 10,95 dB | 11,4 % | khoảng 350 ms |
| NLMS | bật | 14,11 dB | 11,4 % | khoảng 330 ms |
| PBFDAF offline | tắt | 8,32 dB | 25,2 % | khoảng 33 ms |
| PBFDAF offline | bật | 12,20 dB | 25,2 % | khoảng 36 ms |
| Streaming PBFDAF, L = 2048 | bật | 14,30 dB | — | **0,23 ms mỗi khối** (giới hạn 16 ms) |

Độ trễ ước lượng là 406 mẫu, tức khoảng 25,4 ms, khớp với độ trễ 25 ms của Demo.
Bản realtime chỉ dùng khoảng 1,5 % thời gian cho phép, nên còn dư nhiều chỗ để thêm thuật toán nặng hơn.

### 8.2. Vấn đề đã biết (đã đưa vào lộ trình)

| # | Vấn đề | Vị trí | Xử lý ở bước |
|---|---|---|---|
| 1 | Thiếu thư viện trong môi trường. `pyproject.toml` thiếu `opencv-python` và `pytest` | [pyproject.toml](pyproject.toml) | 0 |
| 2 | AEC offline chạy trên luồng UI nên giao diện bị đơ | [controllers/aec_controller.py:176](controllers/aec_controller.py#L176) | 2.1 |
| 3 | Hai bản PBFDAF khác hằng số: hệ số bước 1,5 so với 1,25, chỉ bản realtime có leakage và khởi động DTD, tham số Wiener khác nhau | [services/adaptive_filters.py:190](services/adaptive_filters.py#L190), [services/realtime_aec_service.py:196](services/realtime_aec_service.py#L196) | 2.2 |
| 4 | Ngưỡng DTD và độ trễ tối đa chưa có trên UI, `block_size` chưa được truyền vào PBFDAF | `views/main_window.py` (`get_aec_config`), `services/aec_service.py` | 1.4, 2.3 |
| 5 | Phòng gọi không có xác thực | [services/lan_call_service.py:196](services/lan_call_service.py#L196) | 3.1 |
| 6 | Jitter buffer lấy từng mẫu bằng Python. Comment ghi 160 ms nhưng `maxlen = 4096` thực tế là 256 ms | [services/lan_call_service.py:157](services/lan_call_service.py#L157), [dòng 596](services/lan_call_service.py#L596) | 3.2 |
| 7 | Chưa bù lệch xung nhịp giữa hai máy | `_audio_callback` | 3.3 |
| 8 | Mỗi lúc chỉ một Mobile kết nối được: `_accept_loop` gọi `_recv_loop` đồng bộ | [services/lan_call_service.py:456](services/lan_call_service.py#L456) | Giữ nguyên nếu chỉ demo 1–1 |
| 9 | Controller import trực tiếp lớp View cụ thể. Có thể dùng `typing.Protocol` để dễ test hơn | [controllers/aec_controller.py:21](controllers/aec_controller.py#L21) | Tùy chọn |

---

## 9. Nhật ký thay đổi phần Desktop (nhánh `tuanna`)

> **Quy ước:** mỗi commit đụng tới phần Desktop đều phải ghi thêm **1 dòng vào bảng 9.2** và **1 mục chi tiết vào 9.3**. Mỗi mục gồm: mã commit, loại commit, phần xử lý (tầng và file), lý do, cách kiểm chứng.
> Đây là tài liệu duy nhất dùng để theo dõi tiến độ phần Desktop.

### 9.1. Kiến trúc hiện tại (sau đợt refactor của `main`, commit `d1f4293`)

Các mục 2–8 ở trên viết theo kiến trúc **trước** đợt refactor. Hiện tại repo gồm 4 gói:

| Gói | Vai trò | Ghi chú cho phần Desktop |
|---|---|---|
| `aec_dsp_core/` | Thuật toán duy nhất: NLMS, PBFDAF, High-pass, căn trễ, Geigel DTD, Wiener, Neural RES (TFLite), ERLE, `StreamingPBFDAFAEC` | Desktop **dùng trực tiếp**, không viết lại thuật toán |
| `aec_dsp_backend/` | Máy chủ FastAPI: `GET /api/v1/health`, `POST /api/v1/demo/generate`, `POST /api/v1/aec/process`, WebSocket `/api/v1/ws/stream-aec` (khối 16 ms), dò LAN UDP 8781 | Desktop gọi qua `HttpApiClient` → `DspApiClient` |
| `aec_desktop_app/` | Ứng dụng PyQt5 4 tầng (View – Controller – Service – Model) | **Phần việc của tôi** |
| `aec_mobile_app/` | Flutter, client mỏng: không có thuật toán DSP viết bằng Dart | Dùng để đối chiếu chức năng |

Desktop hiện có 3 tab:
1. **Phòng thí nghiệm DSP & Biểu đồ:** xử lý cả đoạn tín hiệu, trên Server hoặc Offline bằng `aec_dsp_core`.
2. **Gọi Video / Thoại LAN:** Desktop làm server TCP 8765 / UDP 8766 cho Mobile gọi vào.
3. **Live Streaming 16 ms:** loa phát, micro thu thật, khử vang từng khối 16 ms trên Server (WebSocket) hoặc cục bộ.

### 9.2. Bảng tổng hợp commit

| # | Commit | Loại | Phần xử lý | Tóm tắt |
|---|---|---|---|---|
| 1 | `90022cb` | docs | Tài liệu | Tạo tài liệu này (`TAI_LIEU_HE_THONG.md`) |
| 2 | `517ed98` | fix | Core: `aec_dsp_core/processors/neural_res.py` | Nạp mô hình TFLite bằng bytes, chạy được khi đường dẫn có dấu tiếng Việt |
| 3 | `3efc865` | feat | Model + Service + View + Controller | Nút "Tìm LAN": tự dò máy chủ DSP qua UDP 8781 |
| 4 | `17b1555` | feat | Service + Controller | Trạng thái máy chủ: RTT, engine, trạng thái Neural |
| 5 | `fd59069` | feat | Model + Service + View + Controller | Tách "Nơi thực thi" và "Hậu lọc + thời gian hậu lọc" |
| 6 | `2b2136f` | feat | Cả 4 tầng (tab mới) | Tab 3 Live Streaming 16 ms: WebSocket lên Server, tự dự phòng cục bộ |
| 7 | `a509245` | fix | Entry `app.py` + `tflite_preload.py` + tests | Nạp LiteRT trước PyQt5, tránh crash trên Windows |
| 8 | `00a6022` | docs | Tài liệu | Thêm nhật ký commit và bảng đối chiếu Desktop – Mobile |
| 9 | `56995b7` | fix | View: `views/lan_call_view.py` | Cột trái Tab 2 (Gọi LAN) không còn bị tràn và cắt chữ |
| 10 | `f532cc2` | docs | Tài liệu | Điền mã commit 9, ghi nhận merge commit 1–10 vào `main` |
| 11 | `b55547a` | feat | Cả 4 tầng (Tab 4 mới) | Tab 4 Kiểm tra Micro & Loa: thử micro, thử loa, đo đường tiếng vọng Loa→Micro |
| 12 | `adddbb4` | docs | Tài liệu | Điền mã commit 11 |
| 13 | `95419b0` | feat | Cả 4 tầng | Trung tâm thông báo kết nối: toast, nút 🔔 lịch sử, thông báo Windows |
| 14 | `e73efa5` | docs | Tài liệu | Điền mã commit 13 |
| 15 | `6e4f423` | style | View (+ `app.py` bật theme) | Thiết kế lại giao diện: hệ màu chung, dải thẻ kết quả Tab 1, tên tab gọn |
| 16 | `6bf957b` | docs | View: nội dung hướng dẫn | Viết lại kịch bản demo cho người xem phổ thông, giải thích biểu đồ và chỉ số theo số đo thật |
| 17 | `e696022` | style | View: `theme.py` + cỡ chữ các tab | Tăng cỡ chữ toàn app, đánh số bước demo liền mạch |
| 18 | `8e15c39` + `605a0e0` | style + test | `theme.py`, `tests/test_live_stream.py` | Chữ thường 14 px theo chuẩn Windows 11; nới thời gian chờ test WebSocket |
| 19 | `a0ce1fd` | docs | Tài liệu | Điền mã commit 18 |
| 20 | `b492544` | feat | View: `remote_video_grid.py`, `lan_call_view.py` + model | Lưới phòng họp 8 người: ô "Bạn" trong lưới, xếp 4×2, mã phòng và số thiết bị |
| 21 | `5f49975` | feat | Model `call_diagnosis.py` + driver/service + View Tab 2 | Chẩn đoán AEC trực tiếp trong cuộc gọi; báo lỗi micro/loa lâu dài; giải thích AEC bật/tắt |
| 22 | `974324b` | feat | Service `call_rejoin.py` + Controller `call_rejoin_controller.py` + View/app | Tự vào lại phòng Cloud sau khi chính máy này mất mạng, có thông báo; cảnh báo không chặn màn hình |
| 23 | `4f82699` | feat | Model + transport/service + `notification_controller.py` | Thông báo từng thiết bị vào phòng, rời phòng, hoặc bị mất kết nối mạng |
| 24 | `1207a9e` | feat | Cả 4 tầng: `lan_join_transport.py`, `lan_join_panel.py`, service, controller | Desktop vào phòng LAN do máy khác mở: tìm phòng qua UDP, Vào/Rời phòng, tự vào lại khi rớt kết nối |
| 25 | *(commit này)* | fix | Service `lan_call_transport.py`, `lan_call_service.py` + controller | Phòng LAN báo "đang bận" cho thiết bị thứ hai thay vì để treo; chủ phòng đóng phòng không bị hiểu nhầm là mất mạng |

> **Merge vào `main` (01/12/2026):** toàn bộ commit 1–10 được đưa vào `main` theo kiểu fast-forward (lúc merge, `main` chưa có commit mới nào sau `d1f4293`, nên không có xung đột). Trước khi merge đã đối chiếu từng byte các giao thức Desktop dùng để làm việc với Mobile: Gọi LAN `>BI` + `DGT501_AEC_DISCOVER` (TCP 8765 / UDP 8766), WebSocket `>IH` / `>IBf`, dò máy chủ `DGT501_DSP_API_DISCOVER` (UDP 8781). Cả ba khớp giữa Desktop, Backend và Mobile.

### 9.3. Chi tiết từng commit

#### Commit 2 — `517ed98` fix(dsp): nạp mô hình TFLite bằng bytes

- **Vấn đề:** repo nằm trong thư mục `thạc sĩ`. Runtime C++ của LiteRT trên Windows không mở được đường dẫn có ký tự Unicode, nên hậu lọc Neural **không bao giờ chạy**: luôn rơi về "Wiener STFT (Dự phòng)" và 3 bộ test (core, backend, desktop) đều fail ngay trên code gốc.
- **Sửa ở đâu:** `aec_dsp_core/processors/neural_res.py`, hàm `_load_model`. Đọc file mô hình bằng Python rồi truyền `model_content=` thay cho `model_path=`.
- **Kiểm chứng:** core 5/5, backend 14/14, desktop 7/7 pass. Nhãn hậu lọc là "Neural TFLite · LiteRT".
- **Lưu ý:** commit này phải đi cùng commit 7. Nếu chỉ có commit này, app trên Windows sẽ crash khi chạy Neural cục bộ.

#### Commit 3 — `3efc865` feat(desktop): tự dò máy chủ DSP trong LAN

- **Mục tiêu:** đồng bộ với chức năng quét máy chủ của Mobile (`DspLanDiscoveryService`).
- **Sửa ở đâu:**
  - Model: `models/aec_models.py`, thêm `DiscoveredDspServer` (host, port, tên máy, trạng thái Neural).
  - Service: `services/dsp_api_client.py`, thêm `DspLanDiscoveryService`. Hàm này gửi gói `DGT501_DSP_API_DISCOVER` tới cổng 8781 (broadcast, 127.0.0.1 và broadcast /24 của từng IP LAN) rồi lọc các phản hồi có `service = dgt501_python_dsp_backend`.
  - View: tách nhóm "0. Máy chủ DSP Backend" ra file mới `views/backend_server_panel.py` (vì `main_window.py` đã vượt 400 dòng), thêm nút "Tìm LAN" và danh sách máy chủ tìm được.
  - Controller: file mới `controllers/backend_discovery_controller.py`. Việc dò chạy trên `QThread`; tìm thấy máy chủ thì tự kết nối máy đầu tiên, giống Mobile.
- **Kiểm chứng:** 5 test mới trong `tests/test_backend_discovery.py`, gồm một test gửi gói UDP thật tới bộ phản hồi của Backend. Desktop 12/12 pass.

#### Commit 4 — `17b1555` feat(desktop): trạng thái máy chủ chi tiết kèm RTT

- **Mục tiêu:** giống thẻ "Python Backend" của Mobile.
- **Sửa ở đâu:**
  - Service: `services/dsp_api_client.py`. `RemoteServerHealth` có thêm `round_trip_ms` (đo quanh `GET /api/v1/health`) và hàm `summary_label()`.
  - Controller: `controllers/aec_controller.py` gọi `summary_label()`. Phần định dạng chuyển sang Service để controller không vượt 400 dòng.
- **Hiển thị:** "Trực tuyến · tên máy · Neural TFLite (305 KB) / Engine: PBFDAF, NLMS · RTT x ms". Khi mô hình Neural chưa sẵn sàng thì ghi rõ "Neural chưa sẵn sàng".
- **Kiểm chứng:** 3 test mới trong `tests/test_backend_health.py`. Desktop 15/15 pass.

#### Commit 5 — `fd59069` feat(desktop): nơi thực thi và thời gian hậu lọc

- **Mục tiêu:** giống Mobile, gồm `executionOrigin`, `postFilterBackend` và `postFilterMs`. Đồng thời tuân thủ quy tắc trung thực số liệu: luôn ghi rõ DSP chạy ở đâu.
- **Sửa ở đâu:**
  - Model: `models/aec_models.py`, thêm `AECRunResult` (là `AECResult` kèm `execution_origin`) và hằng `OFFLINE_LOCAL_ORIGIN`.
  - Service: `DspApiClient.process()` trả về `execution_origin = "Cloud DSP (<host> · <url>)"`. `postfilter_backend` giữ nguyên nhãn do Server trả về.
  - Controller: khi chạy cục bộ hoặc dự phòng, kết quả được gắn nhãn "Offline Python Local (aec_dsp_core)".
  - View: nhóm "4. Chỉ số" thêm dòng **Hậu lọc** (tên bộ hậu lọc và số ms). Dòng **Nơi thực thi DSP** hiện `execution_origin`.
- **Kiểm chứng:** `test_aec_architecture.py` kiểm tra nhãn ở cả chế độ Offline lẫn Cloud. Desktop 15/15 pass.

#### Commit 6 — `2b2136f` feat(desktop): tab Live Streaming 16 ms

- **Mục tiêu:** phiên bản Desktop của tab "Live Hardware" và WebSocket streaming bên Mobile.
- **Luồng xử lý:**
  - Callback `sounddevice` chạy mỗi 256 mẫu (16 ms). Mỗi lần, nó phát một khối x(n) (giọng đầu xa mô phỏng lấy từ `aec_dsp_core`) ra loa, thu một khối micro thật d(n), rồi đẩy cặp (x, d) vào hàng đợi. Callback không bao giờ chờ mạng.
  - Luồng `LiveStream-DSP` gửi từng khối lên `/api/v1/ws/stream-aec` và nhận về e(n), ERLE và cờ DTD.
  - Không kết nối được, hoặc mất kết nối giữa chừng, thì chuyển sang `StreamingPBFDAFAEC` cục bộ và đổi nhãn nơi thực thi.
  - Khi hàng đợi đầy thì bỏ khối cũ nhất và đếm số khối bị bỏ.
  - Tham số nóng (AEC, High-pass, DTD, hậu lọc, μ) và lệnh reset được áp dụng **giữa các khối**, nên không chen ngang khung WebSocket đang truyền.
  - Khác Mobile: d(n) luôn là micro thật. Mobile đang gửi sóng sin giả.
- **Sửa ở đâu:**
  - Model: `models/live_stream_models.py` (`LiveStreamConfig`, `LiveStreamMetrics`).
  - Service: `services/live_stream_service.py` (`LiveStreamService`, `ReferenceLoop`), cùng hàm `build_stream_ws_url()` trong `dsp_api_client.py`.
  - View: `views/live_stream_view.py` (công tắc nóng; ERLE, DTD, 3 thanh mức x/d/e, số khối, thời gian xử lý mỗi khối, nơi thực thi).
  - Controller: `controllers/live_stream_controller.py`. Chế độ Cloud/Offline và URL lấy chung từ panel máy chủ ở Tab 1.
- **Kiểm chứng:** 6 test mới trong `tests/test_live_stream.py`: xử lý cục bộ, WebSocket thật tới Backend chạy bằng uvicorn, tắt AEC giữa phiên, dự phòng khi Server chết, bỏ khối khi đầy hàng đợi, và giao diện offscreen. Desktop 21/21 pass.
- **Chưa kiểm chứng:** chưa chạy với loa và micro thật.

#### Commit 7 — `a509245` fix(desktop): nạp LiteRT trước PyQt5

- **Vấn đề:** PyQt5 mang theo `Qt5/bin/msvcp140.dll` bản **14.26**, còn Windows có bản **14.50**. Khi Qt được import trước, LiteRT (build bằng MSVC mới) bị gắn với bản DLL cũ, nên `allocate_tensors()` crash với access violation `0xC0000005`. Lỗi xảy ra mỗi khi hậu lọc Neural chạy cục bộ: ở chế độ Offline, hoặc khi dự phòng lúc Server tắt.
- **Sửa ở đâu:**
  - File mới `tflite_preload.py`.
  - `app.py` gọi `preload_tflite_runtime()` trước mọi lệnh import PyQt5.
  - File mới `tests/conftest.py` làm tương tự cho bộ test.
- **Kiểm chứng:** `tests/test_tflite_qt_preload.py` chạy trong tiến trình con, đúng thứ tự import của app, và xử lý Neural trong `QThread`. Có bản sửa thì pass; bỏ bản sửa thì tiến trình con chết với mã `0xC0000005`. Smoke test `app.py` khi Server tắt: tự dự phòng, Neural chạy được, ERLE +15,46 dB. Desktop 22/22 pass.

#### Commit 9 — fix(desktop): cột trái Tab 2 Gọi LAN bị tràn, cắt chữ

- **Vấn đề:** cột điều khiển bên trái bị khóa cứng 385 px. Ba thành phần rộng hơn mức đó: dòng "Địa chỉ LAN" (in mọi IP trên một dòng), nút "AEC ĐANG BẬT · KHỬ TIẾNG VỌNG" và ô chọn Micro/Loa (tên thiết bị Windows rất dài). Kết quả là toàn bộ nội dung rộng tới 564 px, bị đẩy sang phải và cắt mất chữ; nút "Mở Phòng Gọi LAN" và "Reset" cũng bị lệch.
- **Sửa ở đâu (chỉ tầng View):** `views/lan_call_view.py`
  - Cột trái: bỏ chiều rộng cố định, cho co giãn trong khoảng 380–440 px và tắt thanh cuộn ngang.
  - Địa chỉ LAN: IP chính ở dòng đầu, các IP khác xuống dòng "IP khác: ...", nhãn tự xuống dòng.
  - Nút AEC: chia 2 dòng ("AEC ĐANG BẬT / Khử tiếng vọng", "AEC ĐANG TẮT / Nghe tiếng vọng gốc").
  - Ô Micro/Loa: không tự kéo giãn theo tên thiết bị (`AdjustToMinimumContentsLengthWithIcon`); bấm vào vẫn xem đủ tên.
  - Tiêu đề xanh tự xuống dòng, phòng khi Windows bật phóng to chữ 125–150%.
- **Kiểm chứng:** dựng Tab 2 trên nền Windows thật với tên thiết bị dài và 4 IP: nội dung cột trái rộng 395 px, vừa khít khung 395 px (trước khi sửa là 564 px trong khung 385 px). Ruff sạch, desktop 22/22 pass, `test_dsp_aec.py` PASS.
- **Ghi chú môi trường:** nếu `python app.py` báo `No module named 'httpx'` thì Python đang thiếu thư viện mà bản refactor của `main` mới thêm. Chạy `python -m pip install -e .` trong thư mục `aec_desktop_app`, hoặc `python -m pip install httpx websockets ai-edge-litert`.

#### Commit 11 — `b55547a` feat(desktop): Tab 4 Kiểm tra Micro & Loa

- **Vấn đề:** khi gọi LAN, máy không có micro mặc định nên Desktop không mở được luồng loa + micro: không gửi được tiếng sang Mobile, mọi thanh mức đứng ở −60 dB. Lỗi gốc của PortAudio chỉ là "Error querying device -1" và bị thông báo "Đã kết nối" đè mất, người dùng không biết vì sao. Ngoài ra, muốn demo AEC thì **micro phải nghe thấy loa**; đeo tai nghe thì không có tiếng vọng và ERLE ≈ 0 dB là đúng, nhưng trước đây không có cách kiểm tra.
- **Chức năng (Tab 4):**
  - **Thiết bị:** báo micro/loa mặc định của Windows và số thiết bị. Nút **Làm mới thiết bị** khởi động lại PortAudio để nhận thiết bị vừa cắm mà không cần tắt app; danh sách Micro/Loa ở Tab 1, 2, 3 được cập nhật theo. Nút này bị chặn khi đang gọi (Tab 2) hoặc đang stream (Tab 3).
  - **Thử Micro:** thu 3 s, thanh mức cập nhật mỗi 50 ms, đánh giá theo mức đỉnh, mức giọng nói (phân vị 90) và mức nền (phân vị 10): im lặng (đỏ), quá nhỏ hoặc bị rè (vàng), tốt (xanh). Có nút **Nghe lại bản thu**.
  - **Thử Loa:** phát âm 1 kHz trong 1 s.
  - **Đo đường tiếng vọng Loa → Micro:** phát quét tần 300–3400 Hz ra loa và thu micro cùng lúc, dùng `DelayEstimator` (tương quan chéo FFT) của `aec_dsp_core` — cùng thuật toán căn trễ trong chuỗi AEC — để đo trễ Loa→Micro, độ suy hao (dB) và hệ số tương quan chuẩn hóa. Tương quan < 0,15 nghĩa là micro không nghe thấy loa.
  - Lỗi PortAudio được đổi thành hướng dẫn tiếng Việt (ví dụ "Windows chưa có micro mặc định. Cắm micro rồi bấm 'Làm mới thiết bị'").
- **Sửa ở đâu:**
  - Model: `models/device_test_models.py` (`AudioDeviceStatus`, `MicTestResult`, `EchoPathResult`, ba mức `ok` / `warn` / `fail`).
  - Service: `services/audio_device_test_service.py` (`AudioDeviceTestService`, không import PyQt5; nhận `backend` giả lập để test).
  - Controller: `controllers/device_test_controller.py` (`DeviceTestWorker(QThread)`, mọi bài kiểm tra chạy nền, không chặn giao diện).
  - View: `views/device_test_view.py`; `main_window.py` thêm Tab 4; `app.py` nối controller và đồng bộ danh sách thiết bị cho các tab khác.
  - Làm Tab riêng vì `lan_call_view.py` đã 762 dòng, `main_window.py` và `aec_controller.py` đã chạm giới hạn ~400 dòng.
- **Kiểm chứng:** 8 test mới trong `tests/test_device_test.py` với thiết bị âm thanh giả lập: ngưỡng đánh giá micro, mức micro tốt, không có micro mặc định, micro im lặng, đo trễ tiếng vọng 40 ms và 180 ms (sai số ≤ 2 mẫu, suy hao ≈ −20 dB), micro không nghe thấy loa, và Tab 4 chạy thật trong app (thử micro, nghe lại, làm mới thiết bị cập nhật Tab 2). Chạy trên máy thật khi chưa cắm micro: Tab 4 báo đúng "Windows chưa có micro mặc định", loa phát được. Ruff sạch, pyrefly 35 lỗi thật = đúng bằng code gốc, core 7/7, backend 16/16, desktop 36/37, `test_dsp_aec.py` PASS.
- **Test fail có sẵn:** `tests/test_responsive_views.py::test_tab1_sidebar_scrollable_and_no_vertical_squashing_on_compact_window` (do commit của `main` thêm). Test này fail cả khi bỏ toàn bộ thay đổi của commit này (nhãn cao 11 px < 12 px trên Windows), nên không do Tab 4 gây ra.

#### Commit 13 — `95419b0` feat(desktop): trung tâm thông báo kết nối

- **Mục tiêu:** biết ngay khi kết nối được (hoặc mất kết nối) với thiết bị nào, dù đang ở tab nào hay đang thu nhỏ cửa sổ.
- **Ba cách hiển thị:**
  - **Toast** góc trên bên phải: tự ẩn sau 4,5 s, tối đa 3 cái cùng lúc, bấm vào để đóng sớm. Màu theo mức: xanh lá (thành công), xanh dương (thông tin), vàng (cảnh báo), đỏ (lỗi).
  - **Nút 🔔 Thông báo (n)** ở góc thanh tab: đếm số chưa đọc, bấm để xem lịch sử 50 thông báo gần nhất kèm giờ, có nút "Xóa tất cả".
  - **Thông báo Windows** (khay hệ thống): chỉ hiện khi cửa sổ app đang thu nhỏ hoặc không được chọn.
- **Các sự kiện được báo** (chỉ báo khi trạng thái thật sự thay đổi, không báo lại mỗi lần telemetry cập nhật):

| Nguồn | Thông báo |
|---|---|
| Máy chủ DSP (Tab 1) | Đã kết nối máy chủ (tên máy, Neural, RTT); đổi sang máy chủ khác; mất kết nối và tự chuyển xử lý cục bộ; đang dùng chế độ Offline |
| Tìm LAN | Tìm thấy N máy chủ (liệt kê); không tìm thấy; lỗi |
| Gọi LAN / Cloud Relay (Tab 2) | Đã mở / đóng phòng gọi; **Mobile đã kết nối cuộc gọi** (nền tảng + địa chỉ); Mobile đã rời cuộc gọi |
| Stream 16 ms (Tab 3) | Bắt đầu / dừng; đã kết nối máy chủ; mất kết nối máy chủ và chuyển xử lý cục bộ |
| Thiết bị âm thanh (Tab 4) | Khi bấm "Làm mới thiết bị": micro/loa mới cắm, thiết bị vừa rút, hoặc không có gì thay đổi |

- **Sửa ở đâu:**
  - Model: `models/notification_models.py` (`AppNotification`, `NotificationLog`).
  - View: `views/notification_widgets.py` (`ToastCard`, `ToastOverlay`, `NotificationBell`, `SystemTrayNotifier`, `install_notification_ui`).
  - Controller: `controllers/notification_controller.py` (lọc thay đổi trạng thái của từng nguồn).
  - Điểm báo sự kiện thêm vào code có sẵn (không đổi hành vi cũ): signal `server_status_changed` ở `BackendServerPanel`, signal `scan_finished` ở `BackendDiscoveryController`, hàm `add_metrics_listener` ở `LanCallController` và `LiveStreamController`. `app.py` nối tất cả **trước** khi các controller khởi động để bắt được trạng thái máy chủ lúc mở app.
- **Lỗi tìm ra khi kiểm thử:** bản đầu dùng `QTimer.singleShot` với lambda để tự đóng toast. Khi cửa sổ bị hủy lúc toast còn hiện, hẹn giờ vẫn gọi vào đối tượng đã xóa và PyQt5 dừng cả tiến trình (bộ test chết giữa chừng). Đã sửa: mỗi toast sở hữu `QTimer` riêng, toast bị hủy thì hẹn giờ hủy theo.
- **Kiểm chứng:** 7 test mới trong `tests/test_notifications.py`: lịch sử và số chưa đọc; máy chủ chỉ báo khi đổi (cùng máy chủ khác RTT thì không báo); Mobile kết nối / rời cuộc gọi (telemetry lặp lại không báo thêm); stream Cloud rồi chuyển cục bộ; cắm / rút thiết bị âm thanh (bỏ qua chỉ số `[n]` đổi sau khi làm mới); kết quả Tìm LAN; và app thật có nút 🔔, báo trạng thái lúc khởi động và báo Mobile kết nối. Chụp giao diện trên Windows thật: toast và nút 🔔 hiển thị đúng, khay hệ thống khả dụng. Ruff sạch, pyrefly 35 lỗi thật = đúng bằng code gốc, core 7/7, backend 16/16, desktop 43/44 (chỉ còn test responsive có sẵn), `test_dsp_aec.py` PASS. Chạy lại cả bộ 3 lần đều ổn định.

#### Commit 15 — `6e4f423` style(desktop): thiết kế lại giao diện theo hệ thiết kế chung

- **Phân tích trước khi sửa:** (1) mỗi tab một màu, nút chính lúc tím, lúc xanh dương, lúc xanh lá; (2) kết quả quan trọng nhất của Tab 1 (ERLE, độ trễ) nằm cuối thanh bên trái, phải cuộn mới thấy; (3) tên tab quá dài; (4) nhóm chức năng là khung xám mờ, khó phân biệt; (5) mọi màu viết cứng trong từng file; (6) nút "Chạy Xử Lý AEC" bị đẩy xuống dưới.
- **Nguyên tắc:** chỉ sửa tầng View. Giữ nguyên tên widget, signal, nội dung chữ mà controller và test dùng; không đụng controller, service, model.
- **Thay đổi:**
  - File mới `views/theme.py`: bảng màu (chính: chàm #4F46E5; thành công, nguy hiểm, nhấn, trung tính), font Segoe UI, QSS toàn app. Nhóm chức năng thành thẻ trắng bo góc; thanh tab có gạch chân màu chính; ô nhập, thanh trượt, hộp kiểm đồng bộ; mũi tên và dấu tích vẽ bằng SVG. Các nút gắn **vai trò** (`set_variant`: primary/success/danger/accent/neutral) thay cho mã màu cứng; tiêu đề trang thống nhất (`make_page_header`) cho cả 4 tab.
  - File mới `views/metric_cards.py`: Tab 1 có **dải thẻ kết quả phía trên đồ thị**: ERLE là thẻ lớn; độ trễ, khung nói đè, thời gian chạy, hậu lọc, nơi thực thi là các thẻ nhỏ. Vẫn là các nhãn `lbl_erle`, `lbl_delay`... cũ, `display_result` không đổi.
  - Tab 1: nhóm "Thực thi & Kiểm chứng" cố định ở đáy cột trái, nút Chạy luôn hiện.
  - Tên tab ngắn gọn: "1 · Phòng thí nghiệm & Biểu đồ", "2 · Gọi Desktop ↔ Mobile", "3 · Stream thời gian thực 16 ms", "4 · Kiểm tra Micro & Loa".
  - Toast thông báo chuyển xuống góc dưới bên phải để không che dải kết quả.
  - Nền đồ thị Matplotlib màu trắng cho khớp thẻ.
- **Lỗi bố cục tìm ra khi kiểm thử:** bản đầu làm dải thẻ và nhóm Thực thi có chiều rộng tối thiểu quá lớn, thanh chia phải chia đôi màn hình và vùng đồ thị hẹp lại (test `test_plot_canvas_switches_2x2_and_4x1...` báo 491 px < 560 px). Đã sửa: tiêu đề thẻ được xuống dòng, hai cột có chiều rộng tối thiểu tường minh 320 px và 360 px. Ngoài ra tên tab bị cắt chữ vì Qt tính độ rộng tab theo chữ thường nhưng vẽ bằng chữ đậm, nên bỏ chữ đậm ở tab.
- **Kiểm chứng:** chụp cả 4 tab trên Windows thật ở 1400×860 và 1100×680, trước và sau khi sửa. Ruff sạch; pyrefly còn 34 lỗi thật (ít hơn mốc 35 của code gốc); core 7/7, backend 17/17, desktop 43/44 (chỉ còn `test_tab1_sidebar_scrollable...` fail với đúng số đo như trước khi sửa: nhãn 673 × 11 px), `test_dsp_aec.py` PASS.

#### Commit 16 — `6bf957b` docs(desktop): viết lại nội dung hướng dẫn cho người xem phổ thông

- **Vấn đề:** kịch bản demo ở Tab 2 viết theo kiểu ghi chú nội bộ: gọi app là "Flutter" (tên công nghệ), dùng "gạt nút" cho nút bấm, chen thuật ngữ "PBFDAF + GCC-PHAT + Wiener" giữa các bước, không nhắc phải dùng loa ngoài. Ở chế độ Cloud Relay, mã phòng mẫu dễ đoán trong khi **ai nhập trùng mã đều vào được phòng**. Tab 1 tên "Phòng thí nghiệm" khó hiểu, không có giải thích bốn biểu đồ và các chỉ số.
- **Thay đổi (chỉ chữ hiển thị, không đổi logic):**
  - File mới `views/help_texts.py` gom mọi câu chữ hướng dẫn. Kịch bản demo chia 3 phần **Chuẩn bị / Kết nối / Thử khử tiếng vọng**, tên nút in đậm đúng như trên app (kể cả nút bên điện thoại: "Kết nối & Gọi Video / Thoại LAN", "Vào phòng & Gọi qua Cloud"), thuật ngữ để ở dòng ghi chú kỹ thuật cuối. Chế độ Cloud có cảnh báo dùng mã phòng riêng khi demo nơi công cộng. Mã phòng người dùng nhập được `html.escape` trước khi hiển thị.
  - Tab 1 đổi tên thành **"1 · Phân tích AEC & Biểu đồ"**, tiêu đề "Phân tích khử tiếng vang". Thêm nút **"Cách đọc biểu đồ và chỉ số"** mở hộp thoại giải thích: tab dùng để làm gì, ý nghĩa 4 biểu đồ và kết quả tốt trông thế nào, ý nghĩa từng chỉ số, và đổi tham số thì kết quả thay đổi ra sao. Rê chuột lên từng thẻ chỉ số có giải thích ngắn.
  - Các chữ "Mobile Flutter" người dùng nhìn thấy ở Tab 2 (và 3 câu trạng thái trong `lan_call_service.py`) đổi thành "điện thoại" hoặc tên app "AEC Mobile Studio". Tiêu đề cửa sổ bỏ cụm kỹ thuật "(Remote DSP + MVC)".
- **Số liệu trong hộp thoại là số đo thật**, không ghi theo lý thuyết. Đo bằng `aec_dsp_core` trên tín hiệu demo 4 s, trễ 25 ms (mặc định PBFDAF, L = 1024, μ = 0,30, Neural: ERLE +15,46 dB):

| Thay đổi | ERLE đo được |
|---|---|
| Tắt chống nói đè (DTD) | +3,18 dB (ảnh hưởng lớn nhất) |
| Hậu lọc Neural / Wiener / Tắt | +15,46 / +11,94 / +7,22 dB |
| NLMS thay PBFDAF | +17,18 dB, chậm hơn khoảng 1,7 lần (647 ms so với 382 ms) |
| L = 256 / 1024 / 2048 | +19,70 / +15,46 / +14,65 dB |
| μ = 0,05 / 0,80 | +15,28 / +15,33 dB |
| Tắt tự căn trễ | +15,94 dB (trễ 25 ms vẫn nằm trong độ dài bộ lọc) |
| Tắt AEC | 0 dB |

  Lúc đầu dự định ghi theo lý thuyết ("L ngắn thì ERLE giảm", "tắt căn trễ thì ERLE giảm mạnh", "μ ảnh hưởng rõ"), nhưng đo thật thì sai với tín hiệu demo nên đã sửa; phần lý thuyết cho phòng thật được ghi rõ là "theo lý thuyết".
- **Kiểm chứng:** chụp Tab 1, Tab 2 (LAN và Cloud) và hộp thoại trên Windows thật; nhập mã phòng có ký tự `<b>` vẫn hiển thị đúng dạng chữ. Ruff sạch, pyrefly 34 lỗi thật (mốc gốc 35), desktop 43/44 (chỉ còn test responsive có sẵn), core 7/7, backend 17/17, `test_dsp_aec.py` PASS.

#### Commit 17 — `e696022` style(desktop): tăng cỡ chữ cho dễ đọc

- **Vấn đề:** chữ toàn app 9 pt, chữ phụ chỉ 10–11 px, chữ trên đồ thị 7–8 pt nên khó đọc, nhất là khi trình chiếu. Kịch bản demo ở Tab 2 bị **đánh số lại từ 1** ở mỗi phần (bộ hiển thị chữ của Qt bỏ qua `<ol start>`).
- **Thang chữ mới (một chỗ trong `views/theme.py`):** chữ thường 9 → 10 pt; tiêu đề nhóm 10,5 pt đậm; chữ phụ 8,5 → 9,5 pt; giá trị thẻ chỉ số 11 → 12,5 pt; ERLE lớn 22 → 26 pt; tiêu đề trang 13 → 15 pt; thanh tab 10,5 pt (đặt cho cả thanh để Qt tính đúng độ rộng, không cắt chữ). Các cỡ chữ cứng theo px trong Tab 2, 3, 4, panel máy chủ và toast tăng theo bảng 10→12, 11→13, 12→13, 14→15, 16→18 px. Chữ trên đồ thị Matplotlib tăng 1 pt ở mọi mức co giãn; chú thích 7,5 → 8,5 pt.
- **Sửa đánh số:** các bước trong kịch bản demo đánh số thủ công, liền mạch 1 → 7. Tiêu đề Tab 2 rút gọn còn "Gọi video & thoại" để không xuống dòng.
- **Kiểm chứng:** chụp các tab trên Windows thật ở 1400×900. Ruff sạch, pyrefly 34 lỗi thật (mốc gốc 35), core 7/7, backend 17/17, **desktop 44/44** — test `test_tab1_sidebar_scrollable...` fail từ trước nay đã đạt vì nhãn đủ cao (≥ 12 px) với cỡ chữ mới, `test_dsp_aec.py` PASS.

#### Commit 18 — `8e15c39` + `605a0e0` style(desktop): cỡ chữ theo chuẩn Windows 11

- **Đối chiếu với chuẩn:** màn hình chính 1920×1080, Windows scale 100% (96 DPI), nên 1 pt = 1,33 px. So với thang chữ Fluent Design của Windows 11 (font Segoe UI): tiêu đề nhóm và thanh tab 14 px đậm = Body Strong; chữ phụ 12–13 px ≥ Caption 12 px; tiêu đề trang 20 px = Subtitle; giá trị thẻ 16,7 px gần Body Large 18 px; ERLE 34,7 px nằm giữa Title 28 px và Title Large 40 px. **Chỉ chữ thường 13,3 px (10 pt) thấp hơn chuẩn Body 14 px.**
- **Sửa:** chữ thường 10 → **10,5 pt = 14 px** (đặt bằng `setPointSizeF` vì `QFont` chỉ nhận cỡ nguyên). Chụp lại ở 1400×900 và 1100×700: không chữ nào bị cắt, cột trái vẫn vừa.
- **Test không ổn định tìm thấy khi kiểm chứng:** `test_remote_stream_over_real_websocket_and_hot_params` (viết ở commit 6) đòi xử lý 150 khối qua WebSocket trong 20 s; khi máy bận (bộ test chạy 51 s thay vì 26 s) thì quá giờ. Đã nới lên 60 s trong commit riêng `test(desktop)`. Ngoài ra có 1 lần tiến trình test dừng đột ngột ở `test_notifications.py` nhưng chạy lại 6 lần không tái hiện, faulthandler không ghi nhận gì — ghi lại để theo dõi.
- **Kiểm chứng:** ruff sạch, pyrefly 34 lỗi thật (mốc gốc 35), core 7/7, backend 17/17, desktop 44/44 ở 4/6 lần chạy liên tiếp (2 lần còn lại như mô tả ở trên).

#### Commit 20 — `b492544` feat(desktop): lưới video phòng họp tối đa 8 người

- **Bối cảnh:** chủ repo đã nâng Cloud Relay thành phòng nhiều người (tối đa 8 thiết bị), thêm Tạo/Vào phòng, báo phòng đầy và phát hiện mất mạng (`074154c`, `9129ebc`, `2f4df1a`, `3a3b195`). Đợt này rà phía Desktop xem còn thiếu gì.
- **Vấn đề tìm thấy khi giả lập 7 thiết bị khác cùng vào phòng:**
  - Lưới chỉ có 7 ô của người khác, xếp 3 cột → 3 hàng, dư 2 ô trống; bản thân mình nằm ở ô riêng phía dưới, không giống bố cục phòng họp.
  - Tiêu đề khung "Video phòng gọi (Desktop & Mobile)" hiển thị thành "Desktop _Mobile" vì Qt coi `&` là phím tắt.
  - Dòng trạng thái in "8 thiết bị **()**" (địa chỉ rỗng ở chế độ Cloud).
- **Sửa (chỉ tầng View + 2 hằng số Model):**
  - Ô **"Bạn (Desktop)"** đứng đầu lưới, hiện camera và trạng thái AEC của chính máy này; `tile_count` vẫn chỉ đếm thiết bị khác.
  - Xếp cột theo **tổng số người**: 3–4 người 2×2, 5–6 người 3×2, **7–8 người 4×2** (lấp kín màn hình rộng).
  - Dòng trạng thái: "PHÒNG HỌP TRỰC TIẾP · Phòng #MÃ · 8 thiết bị (tối đa 8) · 00:00".
  - `CLOUD_ROOM_CAPACITY = 8` trong `models/lan_call_models.py`, khớp `MAX_PEERS_PER_ROOM` của backend.
- **Kiểm chứng:** chụp Tab 2 với 3 và 7 thiết bị khác; test mới `tests/test_call_grid.py` (số cột theo số người; phòng đủ 8 người xếp đúng 4×2 với ô "Bạn" đầu tiên; người rời phòng thì lưới thu lại, còn 1 người thì về chế độ 1–1). `test_lan_call.py` của chủ repo vẫn đạt (18/18).
- **Ghi chú cho chủ repo:** test backend `test_websocket_call_relay_multi_peer_three_devices_and_room_full` lúc đạt lúc fail (đợi khoảng 12 s rồi `WebSocketDisconnect`), nhiều khả năng vì heartbeat mới loại kết nối test không gửi ping. Thuộc phần backend nên không sửa ở đây.

#### Commit 21 — `5f49975` feat(desktop): chẩn đoán AEC trực tiếp trong cuộc gọi

- **Câu hỏi:** "AEC hình như chưa hoạt động". Đã kiểm chứng bằng cách giả lập trọn cuộc gọi qua chính `FullDuplexAudioDriver` (điện thoại nói → loa máy tính phát → micro thu lại tiếng loa trễ 30 ms, nhỏ đi một nửa → AEC → gửi đi):

| Tình huống | Micro thu | Gửi cho người kia | ERLE |
|---|---|---|---|
| AEC BẬT | −29,2 dB | −52,9 dB (tiếng vọng giảm 24 dB) | +15,1 dB |
| AEC TẮT | −29,2 dB | −29,3 dB (tiếng vọng gửi nguyên) | 0 dB |
| AEC bật, phía bên kia không nói | −50,5 dB | −50,5 dB | 0 dB |

- **Kết luận:** thuật toán chạy đúng. Cảm giác "không hoạt động" đến từ điều kiện thử: máy không có micro (luồng âm thanh không mở được), chưa ai nói từ phía bên kia (không có tiếng vọng để khử), đeo tai nghe hoặc dùng máy ảo chung loa với máy tính. App không cho biết điều đó: lỗi mở micro chỉ là một dòng trạng thái và bị đè mất, ERLE 0 dB trông như hỏng.
- **Sửa:**
  - `models/call_diagnosis.py` (mới): `diagnose_call_aec(metrics)` trả về mức (ok/info/warn/fail) và câu giải thích: thiếu micro/loa; chưa vào phòng; chờ người khác; AEC TẮT thì người khác nghe giọng mình vọng về; AEC BẬT nhưng chưa ai nói (ERLE 0 là bình thường); có tiếng loa nhưng micro không thu (tai nghe?); đang nói đè; đang khử X dB; đang học.
  - `FullDuplexAudioDriver.last_error` giữ lỗi mở thiết bị (lỗi "device -1" được đổi thành "Windows chưa có micro hoặc loa mặc định"); `LanCallService` đưa vào trường mới `LanCallMetrics.audio_error`.
  - Tab 2: dòng chẩn đoán màu ngay dưới nút AEC, cập nhật theo từng gói chỉ số; tooltip nút AEC giải thích bật/tắt.
- **Kiểm chứng:** `tests/test_call_aec.py` (12 test): giả lập cuộc gọi chứng minh AEC BẬT làm tín hiệu gửi đi nhỏ hơn micro ≥ 15 dB còn AEC TẮT gửi nguyên; phía bên kia im lặng thì ERLE = 0; 9 quy tắc chẩn đoán; thiếu micro (giả lập lỗi `device -1`) thì metrics mang lỗi và Tab 2 hiện dòng đỏ, dừng phòng thì lỗi được xóa. Cùng `test_lan_call.py` và `test_call_grid.py`: 30/30 đạt.

#### Commit 22 — `974324b` feat(desktop): tự vào lại phòng Cloud sau khi mất mạng

- **Trước đây:** chủ repo đã làm phần **phát hiện** mất mạng (heartbeat `3a3b195`): người khác rớt mạng thì máy chủ loại họ sau 12 s và Desktop cập nhật số người; chính máy này rớt mạng thì Desktop dừng phòng và hiện hộp cảnh báo **chặn màn hình**, người dùng phải tự bấm lại. Bấm "Tạo Phòng Cloud" lúc đó sẽ bị từ chối `room_already_exists` vì người khác vẫn đang trong phòng; vào lại ngay khi phòng đủ 8 người có thể bị `room_full` vì kết nối cũ của chính mình còn treo trên máy chủ tới 12 s.
- **Sửa:**
  - `services/call_rejoin.py` (mới, không PyQt5): `CloudRejoinPolicy` thử sau 1, 2, 4, 6, 8, 10, 12, 15 s (~58 s, dài hơn 12 s máy chủ dọn kết nối treo). Luôn **vào lại** (`join`) trước; máy chủ báo phòng trống (`room_not_found`) thì **mở lại** (`create`) cùng mã; phòng đầy hoặc chưa có mạng thì chờ rồi thử tiếp.
  - `controllers/call_rejoin_controller.py` (mới): `CloudRejoinCoordinator` hẹn giờ bằng `QTimer`, mỗi lần thử chạy `LanCallService.start` trong `RejoinAttemptWorker(QThread)` nên giao diện không đứng. Thông báo (toast + 🔔 + Windows) chỉ cho 3 sự kiện: mất mạng đang tự vào lại, **đã vào lại phòng**, **không vào lại được** (sau đủ số lần). Tiến trình từng lần thử chỉ hiện ở dòng trạng thái Tab 2.
  - `LanCallController`: mất mạng thì tự bắt đầu chuỗi vào lại; bấm Tạo/Vào/Rời phòng hoặc đóng app thì hủy chuỗi; đóng app chờ lần thử đang chạy kết thúc.
  - Hộp cảnh báo ở Tab 2 đổi sang **không chặn màn hình** và tự đóng khi đã vào lại được.
- **Hai lỗi sập tìm ra khi kiểm thử (đã sửa trước khi commit):** (1) đặt tên signal là `event` trùng `QObject.event()` mà Qt gọi cho mọi sự kiện → app sập ngay khi tạo controller; đổi thành `notice`. (2) bỏ tham chiếu `QThread` ngay khi nhận kết quả trong khi luồng chưa kết thúc hẳn → Qt dừng cả app; giữ tham chiếu tới khi có tín hiệu `finished`.
- **Kiểm chứng:** `tests/test_call_rejoin.py` (5 test, dùng backend uvicorn thật): chính sách thử lại; điện thoại vẫn trong phòng khi Desktop rớt mạng → Desktop tự vào lại và hai bên gặp lại nhau; Desktop rớt mạng thật (đóng thẳng socket) khi phòng chỉ có mình → phòng trống → tự **mở lại** cùng mã; máy chủ sập hẳn → dừng sau đủ số lần và báo "Không vào lại được phòng"; người dùng tự bấm nút thì chuỗi tự vào lại bị hủy. Toàn bộ desktop **72/72** (chạy 2 lần), pyrefly không tăng (41), `test_dsp_aec.py` PASS.
- **Giới hạn:** chế độ LAN nội bộ vẫn là gọi 1–1 (Desktop làm máy chủ TCP, chưa có heartbeat); phòng nhiều người và tự vào lại chỉ áp dụng cho Cloud Relay. Muốn phòng 8 người trong cùng Wi-Fi: chạy backend trên một máy trong LAN rồi dùng chế độ Cloud Relay trỏ tới máy đó.

#### Commit 23 — `4f82699` feat(desktop): thông báo từng thiết bị vào / rời / mất mạng trong phòng

- **Trước đây:** trung tâm thông báo chỉ báo khi cuộc gọi chuyển giữa "có người" và "không có ai". Trong phòng nhiều người, thêm người hay một người mất mạng chỉ hiện ở dòng trạng thái Tab 2 rồi bị dòng sau đè. Máy chủ có gửi lý do `peer_network_lost` khi loại một thiết bị im lặng (mất mạng), nhưng lý do này không đi tới chỉ số.
- **Sửa:**
  - `CloudRelayPeerTransport.last_left_reason`: lý do của **đúng** lần rời phòng vừa xảy ra (không dùng `last_disconnect_reason` vì giá trị đó có thể còn sót từ lần trước).
  - `LanCallService` ghi vào 2 trường mới của `LanCallMetrics`: `last_left_peer_id`, `last_left_network_lost`.
  - `NotificationController` so danh sách thiết bị trước/sau: "**X đã vào phòng** (phòng hiện có N/8)", "**X bị mất kết nối mạng** (họ có thể vào lại bằng cùng mã, các thiết bị còn lại vẫn gọi)", "**X đã rời phòng**". Người cuối cùng rời vì mất mạng thì báo "Thiết bị bị mất kết nối mạng — phòng vẫn mở". Người vào lại sau khi mất mạng sẽ được báo "đã vào phòng" lần nữa.
- **Kiểm chứng:** test mới trong `test_notifications.py` (chuỗi vào/rời/mất mạng của 3 thiết bị) và `test_call_rejoin.py` (backend thật: 2 điện thoại vào phòng, một máy ngừng gửi tín hiệu → máy chủ loại với lý do mất mạng → Desktop nhận đúng `last_left_network_lost`). Toàn bộ desktop **74/74** (chạy 2 lần), pyrefly không tăng (41).

#### Commit 24 — `1207a9e` feat(desktop): vào phòng LAN của máy khác

- **Trước đây:** ở chế độ LAN, Desktop chỉ có "Mở Phòng Gọi LAN" (làm máy chủ TCP), chỉ điện thoại vào được phòng. Hai máy tính không gọi nhau qua LAN được.
- **Sửa (không đổi định dạng khung nào, nên không phải sửa Mobile):**
  - `services/lan_join_transport.py` (mới): `LanTcpJoinTransport` kế thừa `LanTcpPeerTransport`, chỉ thay "chờ người kết nối" bằng "tự kết nối tới máy chủ phòng" và dùng lại nguyên luồng nhận/gửi; `discover_lan_rooms()` gửi gói `DGT501_AEC_DISCOVER` (UDP 8766) giống nút "Tìm máy tính LAN" của điện thoại và gom phản hồi của các máy đang mở phòng.
  - Model: `LanRoomInfo` và `LanCallConfig.lan_join_host` / `lan_join_port`, chế độ `transport_mode = "lan_join"`.
  - `LanCallService`: nhánh `lan_join` khi bắt đầu; rớt kết nối tới phòng thì báo như mất mạng; chủ phòng gửi `bye` (chủ động kết thúc) thì dừng và **không** tự vào lại (`last_end_allows_rejoin = False`).
  - View: `views/lan_join_panel.py` (mới) đặt dưới nút "Mở Phòng Gọi LAN", chỉ hiện ở chế độ LAN: danh sách phòng tìm được hoặc nhập IP, cổng, "Tìm phòng LAN", "Vào/Rời Phòng LAN". Đang là khách thì khóa nút tự mở phòng và ô chọn chế độ; đang làm chủ phòng thì khóa nút vào phòng khác.
  - Controller: `handle_join_lan_room`, `handle_scan_lan_rooms` (tìm phòng chạy trong `LanRoomScanWorker(QThread)`); rớt kết nối tới phòng LAN dùng lại chuỗi tự vào lại của commit 22 (nhãn phòng "LAN ip:cổng").
  - Kịch bản demo LAN thêm hướng dẫn gọi giữa hai máy tính.
- **Kiểm chứng:** `tests/test_lan_join.py` (5 test, hai `LanCallService` thật gọi nhau qua TCP): đọc phản hồi tìm phòng; tìm thấy phòng đang mở qua UDP; khách vào phòng, hai bên nhận ra nhau là "Desktop Python", âm thanh từ chủ phòng tới được khách; chủ phòng kết thúc thì khách dừng và không tự vào lại; chủ phòng rớt mạng rồi mở lại phòng thì khách tự vào lại, sau đó bấm "Rời Phòng LAN" thì nút tự mở phòng được bật lại. Chụp giao diện: cột trái không tràn (nội dung 390 px = khung 390 px). Toàn bộ desktop **79/79** (2 lần), pyrefly không tăng (41).
- **Giới hạn:** phòng LAN vẫn là cuộc gọi 1–1; phòng nhiều người (tối đa 8) dùng Cloud Relay.

#### Commit 25 — fix(desktop): phòng LAN báo bận cho thiết bị thứ hai

- **Lỗi có từ trước, lộ ra khi Desktop cũng vào phòng LAN được:** vòng nhận kết nối của máy chủ phòng (`_accept_loop`) chạy luôn vòng nhận dữ liệu của người đang gọi bên trong nó, nên trong lúc gọi không xử lý kết nối mới. Thiết bị thứ hai vẫn "kết nối được" (hệ điều hành xếp vào hàng chờ TCP) và tưởng đã vào phòng, nhưng không có tiếng/hình, không có thông báo; khi người đang gọi rời đi thì nó mới bất ngờ được nối vào.
- **Sửa:**
  - Nhận dữ liệu của người đang gọi ở luồng riêng (`LAN-RX`) để vòng nhận kết nối luôn trả lời được.
  - Đang gọi mà **thiết bị khác** (khác IP) kết nối: gửi gói điều khiển `{"type": "room_busy", "detail": ...}` rồi đóng kết nối đó; cuộc gọi hiện tại không bị ảnh hưởng; chủ phòng thấy dòng "Đã từ chối thiết bị …". **Chính thiết bị đang gọi** kết nối lại (cùng IP, ví dụ sau khi rớt mạng) vẫn được thay kết nối cũ như trước.
  - Desktop đang vào phòng mà nhận `room_busy`: dừng, hiện cảnh báo "Phòng LAN đang bận" kèm lý do, **không** tự thử vào lại.
  - Đóng phòng: sau khi gửi `bye`, chờ tối đa 0,3 s cho đối phương tự đóng. Trước đây đóng ngay lúc còn dữ liệu chưa đọc làm TCP gửi RST, đối phương có thể nhận lỗi trước khi đọc `bye` và tưởng là mất mạng (test `test_host_ending_call_stops_guest_without_rejoin` lúc đạt lúc fail vì lý do này).
- **Ghi chú cho người làm Mobile:** gói `room_busy` là loại gói điều khiển mới (khung `0x03` JSON, không đổi định dạng khung). Điện thoại nhận được sẽ bỏ qua loại gói lạ rồi thấy kết nối đóng; nếu muốn hiện đúng câu "Phòng đang bận" thì xử lý thêm `type == "room_busy"` ở `lan_call_socket_service.dart`.
- **Kiểm chứng:** 3 test mới trong `tests/test_lan_join.py` (dùng `127.0.0.2` để giả lập thiết bị khác IP): thiết bị thứ hai nhận `room_busy`, cuộc gọi đang diễn ra không rớt; Desktop vào phòng đang bận được báo lý do và không thử lại; cùng thiết bị kết nối lại thì không bị báo bận. `test_lan_join.py` chạy 8 lần liên tiếp đều 8/8; toàn bộ desktop **82/82** (2 lần), pyrefly không tăng (41).

### 9.4. Cách kiểm chứng trước mỗi commit

Chạy từ thư mục gốc repo (Windows nên đặt `PYTHONIOENCODING=utf-8` để in được tiếng Việt):

```bash
ruff check aec_desktop_app aec_dsp_core --config aec_dsp_core/ruff.toml
pyrefly check aec_desktop_app/models/ aec_desktop_app/services/ aec_desktop_app/controllers/ aec_desktop_app/views/
python -m pytest aec_dsp_core/tests/ -c aec_dsp_core/pytest.ini
python -m pytest aec_dsp_backend/tests/ -c aec_dsp_backend/pytest.ini
cd aec_desktop_app && QT_QPA_PLATFORM=offscreen python -m pytest && QT_QPA_PLATFORM=offscreen python test_dsp_aec.py
```

Kết quả tại commit 7: ruff sạch, core 5/5, backend 14/14, desktop 22/22, `test_dsp_aec.py` PASS.
pyrefly báo 8 lỗi thật có sẵn từ trước, không tăng. Các lỗi `pyqtSignal ... connect/emit` là báo nhầm do stub của PyQt5.

---

## 10. Đối chiếu Desktop – Mobile: chức năng còn lại

Tiêu chí chọn việc: phục vụ **đề tài môn học** (khử tiếng vang bằng lọc thích nghi, đo bằng ERLE và phổ STFT), và chỉ làm ở **phần Desktop**.

### 10.1. Đã đồng bộ với Mobile

| Chức năng Mobile | Desktop | Commit |
|---|---|---|
| Quét máy chủ DSP trong LAN (UDP 8781) | Nút "Tìm LAN", tự kết nối máy đầu tiên | `3efc865` |
| Thẻ trạng thái Backend (Neural, engine, RTT) | Dòng trạng thái máy chủ | `17b1555` |
| `executionOrigin`, `postFilterBackend`, `postFilterMs` | Dòng "Hậu lọc" và "Nơi thực thi DSP" | `fd59069` |
| WebSocket streaming khối 16 ms | Tab 3 Live Streaming (micro thật, tự dự phòng cục bộ) | `2b2136f` |
| Chọn engine PBFDAF/NLMS, μ, 4 công tắc, chế độ hậu lọc Neural/Wiener/Tắt | Có từ trước ở Tab 1 | — |
| Gọi video và thoại LAN 2 chiều, bật/tắt AEC nóng, telemetry | Tab 2 (Desktop làm server) | — |

### 10.2. Còn thiếu ở Desktop — nên làm

Thứ tự ưu tiên tính theo mức liên quan đến đề tài.

| Ưu tiên | Chức năng | Mobile | Desktop hiện tại | Phần sẽ xử lý |
|---|---|---|---|---|
| **1** | **Đồ thị ERLE(t) theo thời gian:** cho thấy tốc độ hội tụ của bộ lọc, so được NLMS với PBFDAF | Backend trả `erle_curve_db`; Mobile đọc nhưng chưa vẽ | Chưa đọc, chưa vẽ | Service: đọc `erle_curve_db` (Offline thì tính bằng `compute_erle_curve_db`). Model: thêm trường vào `AECRunResult`. View: vẽ trong `plot_canvas.py` |
| **2** | **Chỉnh ngưỡng DTD và độ trễ tối đa** trên giao diện | Chưa có | Chưa có (`AECConfig` đã có sẵn hai trường này, Backend cũng nhận) | View: thêm 2 ô nhập ở nhóm "2. Thuật toán". `get_aec_config()` đọc thêm 2 giá trị |
| **3** | **Thu micro thật độ dài tùy ý:** bấm Bắt đầu / Dừng, tối đa 30 s, có đồng hồ giây và mức dB trực tiếp | Có (Tab DSP Studio) | Cố định 4 s, không có đồng hồ | Service: thu theo luồng có thể dừng giữa chừng. Controller: thay `LiveCaptureWorker`. View: nút Bắt đầu/Dừng và đồng hồ |
| **4** | **Phát lại có thanh tiến trình và tua** | Có | Chỉ có Phát / Dừng | Service: phát từ vị trí bất kỳ và báo vị trí đang phát. View: thanh trượt |
| **5** | **Sóng âm trực tiếp** ở Tab 3 (thấy e(n) nhỏ đi khi bật AEC) | Có (sóng micro real-time) | Chỉ có 3 thanh mức | View: vẽ sóng d(n) và e(n) theo thời gian. Service: giữ vòng đệm mẫu gần nhất |
| 6 | **So sánh nhiều engine** trên cùng tín hiệu (bảng ERLE và thời gian chạy), dùng cho báo cáo | Chưa có | Chưa có | Controller chạy lần lượt từng engine. View: bảng kết quả |

### 10.3. Không làm ở Desktop (và lý do)

| Chức năng Mobile | Lý do |
|---|---|
| Hardware AEC và Noise Suppressor của hệ điều hành | Đây là API riêng của Android (`AcousticEchoCanceler`) và iOS (`VoiceProcessingIO`). Thư viện `sounddevice` trên Desktop không có API tương đương. Desktop đã dùng thuật toán của đề tài (`StreamingPBFDAFAEC`), sát nội dung môn học hơn |
| Engine "Hardware OS" trong Studio | Cùng lý do như trên |
| Định tuyến âm thanh (loa ngoài / loa trong / tai nghe) | Đặc thù điện thoại. Desktop chọn trực tiếp thiết bị loa và micro |
| Thẻ năng lực thiết bị (model máy, quyền micro) | Đặc thù điện thoại. Desktop đã có danh sách thiết bị âm thanh |

### 10.4. Desktop có mà Mobile không có

- Spectrogram trước và sau AEC (minh họa trực quan cho STFT).
- Nạp và xuất file WAV trước/sau AEC.
- Chọn độ dài bộ lọc L.
- Chọn thiết bị loa/micro.
- Làm server cho cuộc gọi LAN.
- Tab 4 Kiểm tra Micro & Loa, đo trễ và độ suy hao đường tiếng vọng Loa → Micro (commit 11).
- Trung tâm thông báo kết nối: toast, nút 🔔 lịch sử, thông báo Windows (commit 13).
- Giao diện theo hệ thiết kế chung, dải thẻ kết quả ERLE phía trên đồ thị (commit 15).

### 10.5. Ghi chú về Mobile (không thuộc phần việc của tôi)

Tab Live Hardware của Mobile, khi stream WebSocket, đang gửi **tín hiệu loa giả** (sóng sin 320 Hz và 640 Hz). Khi chưa có khối micro, nó còn lấy d(n) = 0,62 · x(n) (file `aec_mobile_app/lib/features/live_hardware/application/live_hardware_controller.dart`). Vì vậy ERLE hiện trên tab đó không phản ánh âm thanh thật. Cần báo cho người phụ trách Mobile.

Tab DSP Studio của Mobile báo lỗi giao diện **"BOTTOM OVERFLOWED BY 16 PIXELS"** ở thẻ *Độ trễ ước lượng* khi con số dài (ví dụ `4071 mẫu (254.4 ms)` khi thu micro thật trên máy ảo).

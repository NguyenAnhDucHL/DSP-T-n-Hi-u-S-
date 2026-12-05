# CÁC CHỨC NĂNG CỦA ỨNG DỤNG DESKTOP: THUẬT TOÁN, CÁC BƯỚC XỬ LÝ VÀ VỊ TRÍ CODE

> File này đi theo **từng nút bấm / từng chức năng** trên giao diện Desktop. Mỗi chức năng trả lời 5 câu:
>
> | Mục | Ý nghĩa |
> |---|---|
> | **Dùng để làm gì** | Người dùng bấm vào thì được gì |
> | **Thuật toán / kỹ thuật** | Dùng phép toán, giao thức hay kỹ thuật nào |
> | **Các bước xử lý** | Dữ liệu đi qua những bước nào, theo thứ tự |
> | **Code ở đâu** | Đường dẫn và số dòng (bấm được trong VS Code) |
> | **Giải thích chi tiết** | Vì sao làm vậy, con số đó từ đâu ra |
>
> Phần **công thức toán của lõi AEC** (PBFDAF, NLMS, DTD, Wiener, GCC-PHAT...) đã giải thích kỹ trong
> [Huong_Dan_Trinh_Bay_Code_Desktop_AEC_DGT501.md](Huong_Dan_Trinh_Bay_Code_Desktop_AEC_DGT501.md).
> File này tập trung vào **chức năng nào dùng thuật toán nào và chạy qua code ra sao**.
> Số dòng ứng với nhánh `main` hiện tại.

---

## MỤC LỤC

- [0. Bức tranh chung: 4 tab và 2 "bộ máy" AEC](#0-bức-tranh-chung-4-tab-và-2-bộ-máy-aec)
- [TAB 1: Phân tích AEC & Biểu đồ (thử với giọng nói của chính bạn)](#tab-1-phân-tích-aec--biểu-đồ-thử-với-giọng-nói-của-chính-bạn)
- [TAB 2: Gọi qua Cloud Relay (khác mạng) có khử tiếng vọng](#tab-2-gọi-qua-cloud-relay-khác-mạng-có-khử-tiếng-vọng)
- [TAB 3: Stream thời gian thực 16 ms](#tab-3-stream-thời-gian-thực-16-ms)
- [TAB 4: Kiểm tra Micro & Loa](#tab-4-kiểm-tra-micro--loa)
- [Chức năng dùng chung](#chức-năng-dùng-chung)
- [Bảng tổng hợp: chức năng → thuật toán → file](#bảng-tổng-hợp-chức-năng--thuật-toán--file)

---

## 0. Bức tranh chung: 4 tab và 2 "bộ máy" AEC

| Tab | Mục đích | Bộ máy AEC dùng |
|---|---|---|
| **1 · Phân tích AEC & Biểu đồ** | Lấy **một đoạn** âm thanh, khử vang, rồi vẽ biểu đồ trước và sau | `AECService.process()`: xử lý **cả đoạn một lần** |
| **2 · Gọi Desktop ↔ Mobile** | Gọi thoại và video thật, AEC chạy **trong lúc gọi** | `StreamingPBFDAFAEC.process_block()`: **mỗi 16 ms một khối** |
| **3 · Stream 16 ms** | Thử AEC từng khối, chạy trên Server (Cloud) hoặc tại máy | `StreamingPBFDAFAEC` (tại máy) hoặc cùng bộ máy đó trên Server |
| **4 · Kiểm tra Micro & Loa** | Kiểm tra thiết bị trước khi demo | Dùng `DelayEstimator` và `rms_db` của lõi |

Hai bộ máy AEC đều nằm trong gói lõi `aec_dsp_core`:
- [aec_service.py](../aec_dsp_core/services/aec_service.py) chạy cả đoạn.
- [streaming_service.py](../aec_dsp_core/services/streaming_service.py) chạy thời gian thực.

**Quy ước chung:** 16 kHz, mono, biên độ float trong `[-1, 1]`. Mỗi khối 256 mẫu dài 16 ms.

---

# TAB 1: Phân tích AEC & Biểu đồ (thử với giọng nói của chính bạn)

> Mục này chỉ đi theo **một chức năng**: **ghi âm giọng mình → phát ra loa → mic thu lại → khử vang → xem biểu đồ**.
> Các nguồn khác của Tab 1 (Demo giả lập, nạp file WAV) được tóm tắt ngắn ở mục 1.8.

## 1.1. Ý tưởng trong 1 câu

Máy **giả làm người bên kia**: phát giọng bạn vừa ghi ra **loa**. Tiếng đó dội trong phòng rồi lọt vào **micro**, tạo thành **tiếng vọng**.
Thuật toán AEC biết trước máy đã phát gì (`x`), nên đoán được tiếng vọng trông thế nào (`ŷ`) và **trừ nó khỏi tiếng mic** (`e = d − ŷ`).

```text
 Giọng bạn ghi âm ──► x(n) ──► LOA ──► (phòng dội âm) ──► MIC ──► d(n) = tiếng vọng + giọng bạn (nếu nói) + nhiễu
                         │                                          │
                         └──────────► Thuật toán AEC ◄──────────────┘
                                          │
                                          ▼
                               e(n) = d(n) − ŷ(n)   (tiếng vọng đã bị trừ)
```

| Ký hiệu | Là gì | Xem ở đâu trên màn hình |
|---|---|---|
| `x(n)` | Tiếng **loa** phát ra (giọng bạn đã ghi) | Biểu đồ 1, nút "Nghe Loa" |
| `d(n)` | Tiếng **mic** thu được (có tiếng vọng) | Đường **đỏ** ở biểu đồ 2, biểu đồ 3, nút "Nghe Mic" |
| `e(n)` | Tiếng **sau khi khử vang** | Đường **xanh** ở biểu đồ 2, biểu đồ 4, nút "Nghe Sau AEC" |

## 1.2. Cách sử dụng (6 bước)

| Bước | Làm gì trên giao diện | Ghi chú |
|---|---|---|
| 1 | **Nguồn âm thanh đầu vào** → chọn **"Thu & Khử vang Live (Loa → Phòng → Mic)"** | |
| 2 | **Micro vào / Loa phát** → để "Mặc định hệ thống" hoặc chọn thiết bị | **Dùng loa ngoài, KHÔNG đeo tai nghe.** Đeo tai nghe thì mic không nghe thấy loa, nên không có tiếng vọng để khử |
| 3 | **Tiếng phát ra loa** → **"Giọng của tôi (ghi âm)"**. **Thời lượng** → 4, 8, 12 hoặc 20 giây | Nên chọn 8 giây trở lên để bộ lọc kịp học |
| 4 | Bấm **"Ghi âm giọng tôi"** rồi nói bình thường cho đến hết thời lượng | Xong sẽ hiện *"Đã có giọng bạn vừa ghi (… giây)"* |
| 5 | Bấm **"Phát & Thu Live"** và **giữ im lặng** | Loa phát lại giọng bạn, mic thu cùng lúc. Muốn thử **nói đè** thì nói vào mic trong lúc này |
| 6 | Thu xong, app **tự chạy AEC** và vẽ 4 biểu đồ cùng các ô chỉ số | Có thể đổi tham số ở **"2. Thuật toán & Tham số DSP"** rồi bấm **"Chạy Xử Lý AEC Ngay"**. Không cần ghi lại; app dùng lại bản thu cũ |

Sau đó có thể bấm **Nghe Loa / Nghe Mic / Nghe Sau AEC** để so bằng tai, hoặc **Xuất WAV Trước & Sau** để lưu 2 file.

## 1.3. Bên trong máy làm gì: thuật toán từng bước + code

```text
 A. Ghi âm ──► B. Chuẩn bị tín hiệu ──► C. Phát & thu cùng lúc ──► D. Khử vang (6 khối) ──► E. Vẽ biểu đồ
```

### A. Ghi âm giọng bạn
- **Làm gì:** thu micro trong N giây, ở 16 000 mẫu/giây, 1 kênh.
- **Kỹ thuật:** `sounddevice.rec()`. Chạy trên **luồng nền** (`VoiceRecordWorker`) nên giao diện không bị đơ.
- **Kiểm tra:** nếu bản ghi quá nhỏ (dưới −50 dB) thì báo *"Không nghe thấy tiếng… kiểm tra micro"*.
- **Code:**
  - Nút bấm gọi [handle_record_voice](../aec_desktop_app/controllers/live_probe_controller.py#L77).
  - Ghi âm: [AudioIOService.record](../aec_desktop_app/services/audio_io_service.py#L93).
  - Kiểm tra im lặng: [is_silent](../aec_desktop_app/models/live_probe.py#L38).

### B. Chuẩn bị tín hiệu phát ra loa
- **Làm gì** ([prepare_probe](../aec_desktop_app/models/live_probe.py#L23)):
  1. **Bỏ DC:** trừ đi giá trị trung bình để sóng dao động quanh 0.
  2. **Cắt hoặc đệm im lặng** cho đúng thời lượng đã chọn.
  3. **Chuẩn hóa đỉnh về 0.6:** giọng nhỏ hay to đều được đưa về cùng mức, đủ to để có tiếng vọng mà không làm loa bị rè.
- Vì vậy **biểu đồ 1 luôn có biên độ khoảng ±0.5–0.6**, dù lúc ghi bạn nói to hay nhỏ.

### C. Phát ra loa và thu mic cùng lúc
- **Kỹ thuật:** `sounddevice.playrec()`. Lệnh này **vừa phát `x` vừa thu `d`** trên cùng một đồng hồ, nên hai tín hiệu khớp nhau theo từng mẫu. Độ lệch còn lại chỉ là trễ của loa, mic và driver.
- **Code:**
  - Nút "Phát & Thu Live" gọi [handle_start_live_capture](../aec_desktop_app/controllers/aec_controller.py#L349).
  - Phát và thu: [play_and_record_loopback](../aec_desktop_app/services/audio_io_service.py#L106), chạy trong `LiveCaptureWorker`.

### D. Khử vang: 6 khối nối tiếp
Code: [AECService.process](../aec_dsp_core/services/aec_service.py#L55). Chạy **tại máy** hoặc **trên Server** (Server cũng gọi đúng hàm này), xem ô "NƠI THỰC THI DSP".

| # | Khối | Làm gì (dễ hiểu) | Thuật toán / công thức | Hiện ở ô nào | Code |
|---|---|---|---|---|---|
| 1 | **Lọc thông cao 85 Hz** | Bỏ tiếng ù trầm và DC, chỉ giữ dải giọng nói | Butterworth bậc 2 | (chạy ngầm) | [preprocessing.py:26](../aec_dsp_core/processors/preprocessing.py#L26) |
| 2 | **Căn trễ** | Đo xem tiếng loa mất bao lâu mới vào mic, rồi dịch `x` cho khớp | Tương quan chéo bằng FFT: `τ = argmax Σ d(n)·x(n−τ)`, tìm trong **0–150 ms** | **ĐỘ TRỄ ƯỚC LƯỢNG** | [preprocessing.py:59](../aec_dsp_core/processors/preprocessing.py#L59) |
| 3 | **Bộ lọc thích nghi** | "Học" xem phòng làm tiếng loa biến đổi thế nào, tạo bản sao tiếng vọng `ŷ`, rồi trừ đi | **PBFDAF** (miền tần số, mặc định) hoặc **NLMS**: `e = d − ŷ`; `w ← w + μ·e·x/‖x‖²` | đường xanh `e(n)` | [pbfdaf.py:52](../aec_dsp_core/filters/pbfdaf.py#L52), [nlms.py:47](../aec_dsp_core/filters/nlms.py#L47) |
| 4 | **Phát hiện nói đè (DTD)** | Khi bạn nói cùng lúc với loa thì **tạm ngừng học**, để thuật toán không xóa mất giọng bạn | Geigel: `|d| > 0.85·max|x|` thì coi là nói đè | **KHUNG NÓI ĐÈ (DTD)**, vùng vàng ở biểu đồ 2 | [preprocessing.py:93](../aec_dsp_core/processors/preprocessing.py#L93) |
| 5 | **Hậu lọc** | Dập nốt phần vang còn sót mà bộ lọc ở khối 3 không trừ hết (do loa méo, rè) | **Wiener STFT:** `G = max(0.08, 1 − 0.9·|Ŷ|²/(|E|²+|Ŷ|²))`, hoặc **Neural TFLite** | **HẬU LỌC** | [wiener.py:28](../aec_dsp_core/processors/wiener.py#L28), [neural_res.py](../aec_dsp_core/processors/neural_res.py) |
| 6 | **Chấm điểm** | Tiếng vọng giảm được bao nhiêu | `ERLE = 10·log10( năng lượng d / năng lượng e )`, chỉ tính lúc loa có tiếng và không nói đè | **ERLE · MỨC GIẢM TIẾNG VANG** | [metrics.py:18](../aec_dsp_core/processors/metrics.py#L18), [aec_service.py:129](../aec_dsp_core/services/aec_service.py#L129) |

Các tham số ở **"2. Thuật toán & Tham số DSP"** điều khiển đúng các khối trên:

| Tham số | Tác động |
|---|---|
| Thuật toán | PBFDAF hoặc NLMS (khối 3) |
| Độ dài bộ lọc | Bộ lọc nhớ được bao lâu. 1024 mẫu = 64 ms |
| Step size μ | Tốc độ học |
| Các ô bật/tắt | Bật/tắt từng khối 1–5 |

Code đọc tham số từ giao diện: [main_window.py:357](../aec_desktop_app/views/main_window.py#L357).

### E. Vẽ biểu đồ
- **Code:** [plot_canvas.py:260](../aec_desktop_app/views/plot_canvas.py#L260) (`plot_result`) và [plot_canvas.py:176](../aec_desktop_app/views/plot_canvas.py#L176) (vẽ).
- **Spectrogram:** chia âm thanh thành các khung 32 ms (512 mẫu), chồng nhau một nửa, rồi lấy **FFT** từng khung để biết mỗi lúc có những tần số nào và mạnh bao nhiêu (đổi sang dB). Ở đây dùng hàm `scipy.signal.spectrogram`.

## 1.4. Biểu đồ và các ô chỉ số thể hiện gì

### Các ô chỉ số (hàng trên cùng)

| Ô | Ý nghĩa | Kết quả tốt |
|---|---|---|
| **ERLE · Mức giảm tiếng vang** | Tiếng vọng nhỏ đi bao nhiêu dB. 10 dB nghĩa là còn 1/10 năng lượng, 20 dB còn 1/100 | **Dương, từ 10 đến 25 dB.** Gần 0 tức chưa khử được. **Âm tức đầu ra còn to hơn mic** (xấu) |
| **Độ trễ ước lượng** | Tiếng loa mất bao lâu mới vào mic | Thường từ vài chục đến vài trăm ms trên laptop Windows |
| **Khung nói đè (DTD)** | Bao nhiêu % thời gian bị coi là bạn nói cùng lúc với loa | 0% nếu bạn im lặng lúc phát. Có nói đè thì phải lớn hơn 0 |
| **Thời gian chạy** | Thời gian thuật toán xử lý cả đoạn | Vài chục ms là bình thường |
| **Hậu lọc** | Đã dùng Wiener hay Neural, mất bao nhiêu ms | |
| **Nơi thực thi DSP** | Chạy trên Server (Cloud) hay tại máy (Offline) | |

### Bốn biểu đồ

| Biểu đồ | Thể hiện | Kết quả tốt trông thế nào |
|---|---|---|
| **1. Tín hiệu Loa x(n)** | Giọng bạn đã ghi, đúng thứ phát ra loa | Thấy rõ các cụm âm tiết, biên độ khoảng ±0.6 |
| **2. Mic d(n) đỏ và Sau AEC e(n) xanh** | Sóng mic trước và sau khi khử, vẽ chồng lên nhau | **Xanh thấp hơn đỏ rõ rệt.** Vùng vàng là chỗ nói đè; ở đó xanh phải **còn lại** (giọng bạn) |
| **3. Spectrogram TRƯỚC AEC** | Mic thu được những tần số nào theo thời gian. Sáng là mạnh, tối là yếu | Có các vệt sáng trùng nhịp với giọng ở biểu đồ 1, đó chính là tiếng vọng |
| **4. Spectrogram SAU AEC** | Như biểu đồ 3, nhưng sau khi khử | **Các vệt của tiếng vọng tối đi rõ.** Biểu đồ 3 và 4 dùng chung thang màu nên tối hơn nghĩa là thật sự nhỏ hơn |

## 1.5. Đọc thử kết quả bạn vừa chạy

Kết quả trong ảnh chụp: **ERLE −4.72 dB**, độ trễ **52 mẫu (3.2 ms)**, nói đè **0 %**, hậu lọc **Wiener**, chạy trên **Cloud**.

| Quan sát | Nghĩa là |
|---|---|
| Biểu đồ 1 đạt khoảng ±0.5 | Đúng như thiết kế: giọng đã được chuẩn hóa đỉnh về 0.6 |
| Biểu đồ 2: mic chỉ khoảng **±0.01** | Mic nghe loa **rất nhỏ**, nhỏ hơn loa khoảng **34 dB** (50 lần về biên độ). Tiếng vọng gần như lẫn vào nhiễu nền |
| Đỏ và xanh gần như trùng nhau | Thuật toán **chưa trừ được** tiếng vọng |
| **ERLE âm (−4.72 dB)** | Đầu ra còn **to hơn** mic một chút. Bộ lọc không tìm thấy tiếng vọng rõ ràng, nên nó "học" theo nhiễu và cộng thêm tạp âm |
| Độ trễ 3.2 ms | **Gần như chắc chắn là số đoán nhầm.** Âm thanh từ loa vào mic trên laptop Windows thường mất 50–300 ms. Tab 1 chỉ tìm trễ trong khoảng **0–150 ms**, nên nếu trễ thật lớn hơn thì thuật toán bắt nhầm vào một đỉnh nhiễu |
| Nói đè 0 % | Đúng, vì bạn im lặng lúc phát. Thêm nữa, mic nhỏ hơn loa rất nhiều nên DTD Geigel không bao giờ báo |
| Vệt sáng ngắn ở giây 0.2–0.6 (biểu đồ 3) | Một tiếng động to và ngắn lúc vừa bắt đầu phát. Thường là tiếng "bụp" khi loa/mic vừa mở, hoặc tiếng bấm chuột |

**Cách để có kết quả tốt khi demo:**
1. **Tab 4 → "Đo đường tiếng vọng"** trước. Kết quả cần báo *"Micro nghe thấy loa"* và cho biết **độ trễ thật**.
2. Mở **loa ngoài** khoảng 60–70%, đặt mic gần loa, **không** đeo tai nghe.
3. Trong Windows Sound → Microphone → Properties: tắt **Audio Enhancements** / Noise Suppression (driver Realtek tự khử vang sẽ "giành việc" của thuật toán).
4. Chọn **PBFDAF**, độ dài bộ lọc **2048**, μ khoảng **0.3**, thời lượng **8 giây** trở lên.
5. Nếu Tab 4 báo độ trễ **lớn hơn khoảng 150 ms** thì Tab 1 hiện **không bù được**. Đây là giới hạn của chế độ Live hiện tại.

Kết quả tốt sẽ trông như sau: ERLE **dương, từ 10 dB trở lên**; đường xanh thấp hẳn so với đường đỏ; spectrogram sau AEC tối hơn rõ.

## 1.6. Bản đồ code của chức năng này

| Lớp | File | Vai trò |
|---|---|---|
| View | [live_source_panel.py](../aec_desktop_app/views/live_source_panel.py) | Combo "Tiếng phát ra loa", "Thời lượng", nút "Ghi âm giọng tôi" |
| View | [main_window.py](../aec_desktop_app/views/main_window.py) | Nút "Phát & Thu Live", nhóm tham số, các ô chỉ số |
| View | [plot_canvas.py](../aec_desktop_app/views/plot_canvas.py) | Vẽ 4 biểu đồ |
| Controller | [live_probe_controller.py](../aec_desktop_app/controllers/live_probe_controller.py) | Ghi âm trên luồng nền, giữ bản ghi, đưa tín hiệu loa cho bước phát |
| Controller | [aec_controller.py](../aec_desktop_app/controllers/aec_controller.py) | Phát & thu, gửi đi xử lý (Cloud hoặc tại máy), nhận kết quả, cập nhật màn hình |
| Model | [live_probe.py](../aec_desktop_app/models/live_probe.py) | `prepare_probe` (bỏ DC, cắt/đệm, chuẩn hóa), `is_silent` |
| Service | [audio_io_service.py](../aec_desktop_app/services/audio_io_service.py) | `record`, `play_and_record_loopback`, `play`, xuất WAV |
| Service | [dsp_api_client.py](../aec_desktop_app/services/dsp_api_client.py) | Gửi lên Server: `POST /api/v1/aec/process` |
| Lõi | [aec_service.py](../aec_dsp_core/services/aec_service.py) | 6 khối khử vang ở mục 1.3 D |
| Test | [test_live_probe.py](../aec_desktop_app/tests/test_live_probe.py) | Giả lập ghi âm → phát → AEC, kiểm tra ERLE > 10 dB |

## 1.7. Câu nói khi trình bày (khoảng 1 phút)

> "Ở Tab 1 em ghi âm giọng của chính em. Máy phát giọng đó ra loa, đóng vai người bên kia, đồng thời thu lại bằng micro.
> Hai tín hiệu được thu trên cùng một đồng hồ, nên loa `x` và mic `d` khớp nhau theo từng mẫu.
> Sau đó chạy chuỗi AEC: lọc thông cao 85 Hz, ước lượng trễ bằng tương quan chéo, bộ lọc thích nghi PBFDAF
> tạo bản sao tiếng vọng `ŷ` và trừ đi, `e = d − ŷ`. DTD dừng học khi em nói đè, và hậu lọc Wiener dập phần vang còn sót.
> Biểu đồ 2 so sánh mic trước và sau, biểu đồ 3 và 4 là spectrogram trước và sau với cùng thang màu.
> ERLE đo mức giảm năng lượng tiếng vọng tính bằng dB."

## 1.8. Các nguồn khác của Tab 1 (tóm tắt)

| Nguồn | Khác gì so với ghi âm giọng | Code |
|---|---|---|
| **Demo giả lập phòng vang** | Không cần loa hay mic. Máy tự tạo giọng, cho qua phòng giả có 6 lần dội âm, trễ 25 ms, kèm một đoạn nói đè ở giây 1.8–3.0 | [demo_service.py](../aec_dsp_core/services/demo_service.py) |
| **Nạp cặp file WAV** | Chọn sẵn file loa và file mic. App gộp về 1 kênh, đổi về 16 kHz, rồi chạy cùng chuỗi AEC | [audio_io_service.py:48](../aec_desktop_app/services/audio_io_service.py#L48) |
| **Live với âm mẫu tổng hợp** | Giống ghi âm giọng, nhưng tiếng phát ra loa là giọng tổng hợp có sẵn | [aec_controller.py:360](../aec_desktop_app/controllers/aec_controller.py#L360) |

Nút **Kết nối / Tìm LAN** (chọn chạy trên Server hay tại máy) được giải thích ở [Huong_Dan_Trinh_Bay_Code_Desktop_AEC_DGT501.md](Huong_Dan_Trinh_Bay_Code_Desktop_AEC_DGT501.md).

---

# TAB 2: Gọi qua Cloud Relay (khác mạng) có khử tiếng vọng

> Mục này chỉ nói về chế độ **Cloud Relay**. Hai máy ở **hai mạng khác nhau** (ví dụ một máy dùng Wi-Fi ở nhà, một máy dùng 4G) vẫn gọi được cho nhau.
> Phần đầu giải thích bằng lời thường cho người nghe hiểu. **Vị trí code được gom ở mục cuối (2.8).**

## 2.1. Cloud Relay là gì? (1 câu)

Hai máy **không nói chuyện trực tiếp** với nhau. Cả hai cùng nối lên **một máy chủ trung gian (Server)**, và Server **chuyển tiếp** tiếng và hình của máy này sang máy kia, giống một **bưu điện chuyển thư**.

```text
   Máy A (Wi-Fi nhà)                 SERVER (Cloud Relay)                 Máy B (4G)
  ┌───────────────┐   tiếng + hình   ┌──────────────────┐   tiếng + hình   ┌───────────────┐
  │ Mic → AEC → ──┼────────────────► │  phòng "DGT501"  │ ────────────────►┼─► Loa         │
  │ Loa ◄─────────┼◄──────────────── │  chuyển tiếp gói │ ◄────────────────┼── AEC ← Mic   │
  └───────────────┘                  └──────────────────┘                  └───────────────┘
```

- **Mỗi máy tự khử tiếng vọng ở chính nó** trước khi gửi đi. Server chỉ chuyển tiếp, không xử lý âm thanh.
- Một phòng chứa **tối đa 8 thiết bị**: Windows, Mac, iPhone hay Android đều vào được.

## 2.2. Cách sử dụng (5 bước)

| Bước | Làm gì | Ghi chú |
|---|---|---|
| 1 | Ở **Tab 1**, bấm **"Kết nối"** tới máy chủ | Tab 2 dùng chung địa chỉ máy chủ của Tab 1 (hiện ở dòng "Máy chủ Cloud") |
| 2 | Tab 2 → **Chế độ gọi** → **"Cloud Relay (Khác mạng · 4G/5G ↔ Wi-Fi)"** | |
| 3 | Nhập **Mã phòng Cloud** (ví dụ `DGT501`). Chọn **Micro vào / Loa phát** | Dùng **loa ngoài**, không đeo tai nghe. Có loa ngoài thì mới có tiếng vọng để demo |
| 4 | **Máy thứ nhất** bấm **"Tạo Phòng Cloud"**. **Các máy còn lại** nhập **đúng mã đó** rồi bấm **"Vào Phòng Cloud"** | Trên điện thoại: tab Gọi LAN → chọn Cloud → nhập cùng mã |
| 5 | Nói chuyện bình thường. Bấm nút **AEC BẬT/TẮT** để người nghe so sánh | Xem mục 2.3 |

**Thông báo lỗi có thể gặp:**

| Thông báo | Nghĩa là |
|---|---|
| "Phòng đã đầy" | Phòng đã đủ 8 máy |
| "Phòng chưa được tạo" | Chưa ai bấm "Tạo Phòng Cloud" với mã này |
| "Phòng đã có người mở" | Mã đã có người dùng. Hãy bấm "Vào Phòng Cloud" thay vì "Tạo" |

## 2.3. ★ Bật / tắt AEC thì chuyện gì xảy ra?

### Tiếng vọng sinh ra thế nào
Bạn **B** nói → tiếng của B phát ra **loa máy A** → **mic máy A** thu lại tiếng đó → gửi ngược về B → **B nghe lại chính giọng mình** sau khoảng 0.1–0.3 giây. Đó là **tiếng vọng**.

### Quy tắc dễ nhớ
> **AEC ở máy nào thì bảo vệ NGƯỜI BÊN KIA.**
> Máy A **tắt** AEC thì **B** (người bên kia) bị nghe vọng, còn **A** vẫn nghe bình thường.

### Bảng các trường hợp (gọi 2 người A và B, cả hai dùng loa ngoài)

| AEC máy A | AEC máy B | A nghe thấy | B nghe thấy |
|---|---|---|---|
| **BẬT** | **BẬT** | Trong | Trong |
| **TẮT** | BẬT | Trong | **Giọng B bị vọng lại** (từ loa và mic của A) |
| BẬT | **TẮT** | **Giọng A bị vọng lại** | Trong |
| **TẮT** | **TẮT** | Bị vọng | Bị vọng |

- **Nhiều người trong phòng:** bạn sẽ nghe giọng mình vọng lại **từ mỗi máy đang TẮT AEC**.
- **Đeo tai nghe:** loa không lọt vào mic, nên **không có vọng** dù bật hay tắt AEC.

### Trên màn hình khi tắt AEC

| Chỗ trên màn hình | Hiển thị |
|---|---|
| Nút AEC | Chuyển sang **"AEC ĐANG TẮT – Nghe tiếng vọng gốc"** (màu đỏ) |
| Dòng chẩn đoán | *"AEC đang TẮT: tiếng người khác phát ra loa lọt vào micro và được gửi nguyên lại, nên họ nghe thấy giọng mình vọng về."* |
| ERLE Desktop | **0.00 dB (AEC TẮT)** |
| Hai thanh "Micro trước AEC" và "Sau AEC gửi đi" | **Gần bằng nhau**, vì tiếng mic được gửi nguyên |
| Máy bên kia | Dòng **"AEC bên kia"** chuyển sang *"TẮT. Bạn sẽ nghe giọng mình vọng lại từ máy đó"* |

Bật lại AEC thì có tác dụng **ngay trong khoảng 16 ms**. Bộ lọc cần khoảng **1–2 giây** để học lại rồi mới khử tốt.

### Kịch bản demo trước người nghe (1 phút)
1. Cả hai máy **BẬT** AEC. Người bên kia nói, nghe trong.
2. Bên mình bấm **"AEC ĐANG TẮT"**. Người bên kia nói, **họ nghe giọng họ vọng lại**.
3. Bấm **"AEC ĐANG BẬT"** lại. Sau 1–2 giây **hết vọng**, thanh "Sau AEC gửi đi" thấp hẳn so với "Micro trước AEC".

## 2.4. Thuật toán dùng trong cuộc gọi

Mỗi **16 mili-giây** (256 mẫu âm thanh), máy làm một vòng:

```text
 Tiếng bên kia gửi tới ──► đưa ra LOA  =  x  (máy biết chính xác mình vừa phát gì)
 MIC thu được          ──►               d  = tiếng vọng của x + giọng mình + tiếng ồn
                              │
                              ▼
    ① Lọc thông cao 85 Hz   bỏ tiếng ù trầm
    ② Căn trễ (GCC-PHAT)    đo xem tiếng loa mất bao lâu mới vào mic (có thể 20–600 ms)
    ③ Bộ lọc PBFDAF         đoán tiếng vọng ŷ rồi trừ đi:  e = d − ŷ
    ④ DTD (chống nói đè)    nếu mình đang nói thì KHÔNG cho bộ lọc học
    ⑤ Chốt an toàn          nếu kết quả to hơn tiếng mic gốc thì gửi tiếng mic gốc
    ⑥ Hậu lọc Wiener        dập nốt phần vọng còn sót
                              │
                              ▼
                        gửi e lên Server ──► người bên kia
```

| Khối | Tên đầy đủ | Giải thích một dòng |
|---|---|---|
| ① | High-pass Butterworth 85 Hz | Bỏ tiếng ù, tiếng rung tần số thấp, không ảnh hưởng giọng nói |
| ② | GCC-PHAT (tương quan chéo có chuẩn hóa pha) | Tìm độ trễ loa → mic, rồi dịch tiếng loa cho khớp với mic |
| ③ | **PBFDAF**: bộ lọc thích nghi miền tần số, phân đoạn | "Học" xem phòng biến đổi tiếng loa thế nào, tạo bản sao tiếng vọng để trừ |
| ④ | DTD: phát hiện nói đè | Không để bộ lọc học nhầm giọng mình thành tiếng vọng |
| ⑤ | Chốt "không bao giờ to hơn mic gốc" | Tránh trường hợp thuật toán làm tiếng **to hơn**. Ví dụ driver Windows đã tự khử vang, mà bộ lọc vẫn trừ thêm |
| ⑥ | Hậu lọc Wiener (Overlap-Add) | Dập phần vọng **phi tuyến** do loa méo, rè mà bộ lọc ③ không trừ được |

**Phía điện thoại:** điện thoại dùng bộ khử vang **có sẵn của hệ điều hành** (iOS VoiceProcessingIO, Android AcousticEchoCanceler).

## 2.5. Bộ lọc "học" như thế nào? (các bước học)

Hãy hình dung bộ lọc là **một người tập bắt chước tiếng vọng**. Mỗi 16 ms, người đó:

| Bước | Làm gì | Ví dụ dễ hiểu |
|---|---|---|
| 1. **Đoán** | Từ tiếng loa `x` và "kinh nghiệm" hiện có (trọng số `W`), đoán tiếng vọng `ŷ` | "Loa vừa phát chữ *alo*, chắc mic sẽ nghe *alo* nhỏ hơn và trễ một chút" |
| 2. **So sánh** | Lấy tiếng mic trừ đi phần đoán: `e = d − ŷ` | Phần còn dư `e` cho biết đoán sai bao nhiêu |
| 3. **Kiểm tra nói đè** | Nếu mình đang nói thì **bỏ qua bước 4** | Giọng mình không phải tiếng vọng, không được học theo |
| 4. **Sửa** | Chỉnh `W` theo hướng làm `e` nhỏ đi. Mức chỉnh lớn hay nhỏ tùy **bước học μ** | Đoán to quá thì lần sau đoán nhỏ lại |
| 5. **Lặp lại** | Lặp 62.5 lần mỗi giây | Sau khoảng **1–2 giây** đoán gần đúng, tiếng vọng bị trừ gần hết |

Công thức ngắn gọn (để nói nếu được hỏi):
- Đoán và trừ: `ŷ = W·X` → `e = d − ŷ`.
- Sửa trọng số: `W ← W + μ · X* · E / (công suất X)`. Phép tính làm trên miền tần số (FFT), nên mỗi dải tần tự chuẩn hóa bước học riêng.

**Bộ lọc phải học lại từ đầu khi:**
- Có người vào hoặc rời phòng (tiếng phát ra loa thay đổi).
- Bấm nút **Reset**.
- Độ trễ đo được đổi hẳn.
- Bộ lọc bị "học sai" 5 khối liên tiếp (chốt an toàn tự reset).

## 2.6. Các nút và ô tích ở mục "2. Công tắc AEC nóng"

Mọi thay đổi có hiệu lực **ngay lập tức**, không cần gọi lại. Các nút này **chỉ ảnh hưởng máy của bạn**.

| Nút / ô | Mặc định | Ý nghĩa | Bật/tắt thì sao |
|---|---|---|---|
| **AEC: BẬT/TẮT** | BẬT | Công tắc chính của khử vang | TẮT thì tiếng mic được gửi nguyên, người bên kia nghe vọng |
| **Chiều dài bộ lọc L** | 2048 | Bộ lọc "nhớ" được bao lâu: 1024 = 64 ms, **2048 = 128 ms**, 3072 = 192 ms | Phòng to, vang dài thì cần L lớn. L lớn tính nặng hơn và học chậm hơn |
| **Bước học μ** | 0.30 | Mỗi lần sửa nhiều hay ít (0.05–0.70) | μ lớn: học nhanh nhưng dễ chập chờn. μ nhỏ: ổn định nhưng học chậm |
| ☑ **Tiền lọc High-pass (< 85 Hz)** | Bật | Bỏ tiếng ù trầm | Tắt thì bộ lọc tốn công học cả tiếng ù, khử kém hơn |
| ☑ **Chống nói đè (Geigel DTD)** | Bật | Hai người nói cùng lúc thì ngừng học | Tắt thì lúc nói đè bộ lọc học nhầm, **giọng mình bị méo hoặc nhỏ đi** |
| ☑ **Hậu lọc vang dư (Wiener Overlap-Add)** | Bật | Dập phần vọng còn sót | Tắt thì có thể nghe tiếng vọng nhỏ, "rè rè" còn sót |
| **Reset trọng số bộ lọc PBFDAF** | | Xóa hết những gì bộ lọc đã học | Dùng khi đổi chỗ ngồi hoặc đổi loa. Bộ lọc học lại trong 1–2 giây |
| **Camera: BẬT/TẮT** | BẬT | Gửi hình webcam (320×240, khoảng 10 hình/giây) | Không ảnh hưởng AEC |
| **Micro: MỞ/TẮT** | MỞ | Tắt tiếng mic | Gửi đi im lặng. AEC vẫn chạy ngầm |

Ngay dưới nút AEC có **2 dòng trạng thái**:
- **Chẩn đoán AEC của mình.** Ví dụ: "đang khử tiếng vọng", "đang học đặc tính phòng", "hai bên đang cùng nói", "chưa ai nói nên chưa có vọng để khử". Câu chữ được giữ đứng yên ít nhất 1.5 giây để kịp đọc.
- **AEC bên kia:** máy bên kia đang BẬT hay TẮT AEC, và vì vậy **mình** có bị nghe vọng không.

## 2.7. Mục "3. Chỉ số đo trực tiếp 2 đầu"

"2 đầu" nghĩa là đo **cả tiếng từ bên kia tới** (đầu xa) lẫn **tiếng bên mình gửi đi** (đầu gần). Các con số cập nhật **4 lần mỗi giây**.

| Dòng | Đo cái gì | Đọc thế nào |
|---|---|---|
| **ERLE Desktop** | Tiếng vọng ở máy mình được giảm bao nhiêu dB | **Càng cao càng tốt.** Khoảng 10–30 dB là tốt. Chỉ có ý nghĩa **khi bên kia đang nói** (lúc đó mới có tiếng vọng) |
| **Trạng thái DTD** | Bộ lọc đang học hay đang tạm dừng | *"Đang học đáp ứng phòng (căn trễ … ms)"* là bình thường, kèm độ trễ loa → mic đo được. *"ĐANG NÓI ĐÈ (Khóa trọng số)"* nghĩa là hai bên cùng nói, tạm ngừng học |
| **Loa (tiếng bên kia)** — thanh xanh dương | Độ to của tiếng **bên kia** đang phát ra loa | Bên kia nói thì thanh lên cao |
| **Micro trước AEC** — thanh đỏ | Độ to mic thu được (gồm tiếng vọng và giọng mình) | |
| **Sau AEC gửi đi** — thanh xanh lá | Độ to của tiếng **thật sự gửi sang** bên kia | **So với thanh đỏ:** xanh lá thấp hơn đỏ nhiều tức AEC đang khử tốt |
| **Bên kia** | Danh sách thiết bị trong phòng, kèm AEC của từng máy | Ví dụ: "• iPhone (AEC: BẬT)" |
| **Lưu lượng** | Số gói Audio / Video đã gửi (TX) và nhận (RX) | Số tăng đều tức mạng thông. Đứng yên tức mạng có vấn đề |

Thang đo các thanh: **−60 dB = 0%**, **0 dB = 100%**. Số dB càng gần 0 thì càng to.

**Cách đọc nhanh khi demo** (bên kia đang nói, mình im lặng):

| Trạng thái | Loa | Micro trước AEC | Sau AEC gửi đi | ERLE |
|---|---|---|---|---|
| AEC **BẬT**, đã học xong | Cao | Trung bình (tiếng vọng) | **Thấp hẳn** | **Cao (khoảng 15–30 dB)** |
| AEC **TẮT** | Cao | Trung bình | **≈ bằng Micro** | 0.00 dB (AEC TẮT) |
| Đeo tai nghe | Cao | Rất thấp (mic không nghe loa) | Rất thấp | Gần 0: **không có vọng để khử**, đây là bình thường |

Thông tin "AEC bên kia" có được là nhờ mỗi máy gửi một **gói báo cáo nhỏ (telemetry)** 4 lần mỗi giây. Gói này cho biết AEC bật hay tắt, ERLE, mức mic và có đang nói đè không.

## 2.8. Code xử lý ở đâu

| Phần | File | Hàm / vị trí chính |
|---|---|---|
| Giao diện Tab 2 (nút, ô tích, thanh đo) | [lan_call_view.py](../aec_desktop_app/views/lan_call_view.py) | Nhóm "2. Công tắc AEC nóng" [L192-L275](../aec_desktop_app/views/lan_call_view.py#L192-L275); nhóm "3. Chỉ số đo trực tiếp 2 đầu" [L278-L307](../aec_desktop_app/views/lan_call_view.py#L278-L307); cập nhật số đo [update_metrics L670](../aec_desktop_app/views/lan_call_view.py#L670) |
| Bắt sự kiện nút bấm | [lan_call_controller.py](../aec_desktop_app/controllers/lan_call_controller.py) | Tạo/Vào phòng [L188](../aec_desktop_app/controllers/lan_call_controller.py#L188), [L261](../aec_desktop_app/controllers/lan_call_controller.py#L261); AEC bật/tắt [L271](../aec_desktop_app/controllers/lan_call_controller.py#L271); ô tích [L274](../aec_desktop_app/controllers/lan_call_controller.py#L274); Reset [L284](../aec_desktop_app/controllers/lan_call_controller.py#L284) |
| Điều phối cuộc gọi | [lan_call_service.py](../aec_desktop_app/services/lan_call_service.py) | Tạo bộ AEC [L111](../aec_desktop_app/services/lan_call_service.py#L111); đổi tham số khi đang gọi [L307](../aec_desktop_app/services/lan_call_service.py#L307); gửi âm thanh [L367](../aec_desktop_app/services/lan_call_service.py#L367); nhận telemetry [L550](../aec_desktop_app/services/lan_call_service.py#L550); gửi telemetry [L626](../aec_desktop_app/services/lan_call_service.py#L626) |
| **Chỗ AEC chạy mỗi 16 ms** | [lan_call_media.py](../aec_desktop_app/services/lan_call_media.py) | Callback âm thanh [L124-L171](../aec_desktop_app/services/lan_call_media.py#L124-L171): trộn tiếng ra loa → `process_block` → gửi |
| Kết nối Cloud Relay | [cloud_call_transport.py](../aec_desktop_app/services/cloud_call_transport.py) | Vào phòng [start L158](../aec_desktop_app/services/cloud_call_transport.py#L158); danh sách người trong phòng [L354](../aec_desktop_app/services/cloud_call_transport.py#L354); phát hiện mất mạng [L473](../aec_desktop_app/services/cloud_call_transport.py#L473) |
| Tự vào lại phòng khi rớt mạng | [call_rejoin.py](../aec_desktop_app/services/call_rejoin.py), [call_rejoin_controller.py](../aec_desktop_app/controllers/call_rejoin_controller.py) | Thử lại sau 1, 2, 4, … 15 giây |
| Câu chẩn đoán + "AEC bên kia" | [call_diagnosis.py](../aec_desktop_app/models/call_diagnosis.py) | `diagnose_call_aec` [L28](../aec_desktop_app/models/call_diagnosis.py#L28), `describe_peer_aec` [L119](../aec_desktop_app/models/call_diagnosis.py#L119) |
| Tham số mặc định (L = 2048, μ = 0.30...) | [lan_call_models.py](../aec_desktop_app/models/lan_call_models.py) | `LanCallConfig` |
| **Thuật toán AEC thời gian thực** | [streaming_service.py](../aec_dsp_core/services/streaming_service.py) | `process_block` [L287](../aec_dsp_core/services/streaming_service.py#L287): ① High-pass [L310](../aec_dsp_core/services/streaming_service.py#L310) · ② GCC-PHAT [L193](../aec_dsp_core/services/streaming_service.py#L193) · ③ PBFDAF đoán và trừ [L328-L338](../aec_dsp_core/services/streaming_service.py#L328-L338) · ⑤ chốt an toàn [L351-L380](../aec_dsp_core/services/streaming_service.py#L351-L380) · ④ DTD [L385-L407](../aec_dsp_core/services/streaming_service.py#L385-L407) · **bước học** [L409-L433](../aec_dsp_core/services/streaming_service.py#L409-L433) · ⑥ hậu lọc [L435-L482](../aec_dsp_core/services/streaming_service.py#L435-L482) · ERLE [L486-L497](../aec_dsp_core/services/streaming_service.py#L486-L497) |
| Server chuyển tiếp (phía máy chủ) | [call_relay.py](../aec_dsp_backend/streaming/call_relay.py) | Phòng tối đa 8 thiết bị |

---

# TAB 3: Stream thời gian thực 16 ms

Giao diện: [live_stream_view.py](../aec_desktop_app/views/live_stream_view.py). Điều khiển: [live_stream_controller.py](../aec_desktop_app/controllers/live_stream_controller.py). Dịch vụ: [live_stream_service.py](../aec_desktop_app/services/live_stream_service.py).

## 3.1. Nút "Bắt đầu / Dừng stream"

- **Dùng để làm gì:** đo AEC **từng khối 16 ms** trên phần cứng thật, giống một cuộc gọi nhưng không cần người thứ hai. Chạy được trên Server (Cloud) hoặc tại máy.
- **Các bước:**
  1. [handle_start_stop](../aec_desktop_app/controllers/live_stream_controller.py#L75) đọc tham số giao diện thành `LiveStreamConfig`. Địa chỉ WebSocket lấy theo ô URL của Tab 1.
  2. [LiveStreamService.start](../aec_desktop_app/services/live_stream_service.py#L132) mở luồng nền `LiveStream-DSP`.
  3. [_open_processor](../aec_desktop_app/services/live_stream_service.py#L236):
     - Cloud: [RemoteStreamingAecClient.connect](../aec_desktop_app/services/dsp_api_client.py#L227) nối WebSocket `/api/v1/ws/stream-aec`.
     - Nối lỗi: dùng `StreamingPBFDAFAEC` tại máy.
  4. [_start_audio](../aec_desktop_app/services/live_stream_service.py#L300) mở `sd.Stream` song công, khối 256 mẫu, độ trễ thấp.
  5. **Callback** ([_audio_callback](../aec_desktop_app/services/live_stream_service.py#L335)): phát giọng mẫu **lặp vòng** ra loa ([ReferenceLoop](../aec_desktop_app/services/live_stream_service.py#L49)), thu mic, rồi đẩy cặp `(x, d)` vào **hàng đợi**. Callback **không bao giờ chờ mạng**.
  6. **Luồng DSP** ([_run](../aec_desktop_app/services/live_stream_service.py#L193)): lấy từng khối → `process_block` → ghi ERLE, DTD, mức dB và thời gian xử lý khối.
- **Giải thích các kỹ thuật:**
  - **Tách callback và luồng xử lý bằng hàng đợi:** callback âm thanh phải xong trong dưới 16 ms, còn gọi mạng có lúc mất 50 ms. Hàng đợi chứa 32 khối; đầy thì bỏ khối cũ nhất và đếm `frames_dropped` ([push_block](../aec_desktop_app/services/live_stream_service.py#L163)).
  - **Tự chuyển sang tại máy giữa chừng:** đang stream mà Server lỗi thì đóng WebSocket, tạo `StreamingPBFDAFAEC` tại máy, rồi xử lý tiếp **ngay khối đó** ([live_stream_service.py:217-226](../aec_desktop_app/services/live_stream_service.py#L217-L226)).
  - **Khung nhị phân WebSocket** ([pcm_audio_codec.py:69-87](../aec_desktop_app/services/pcm_audio_codec.py#L69-L87)): dùng byte thô chứ không dùng JSON, để nhẹ và nhanh.
    - Gửi lên: `[4B seq][2B n][x PCM16][d PCM16]`. Với 256 mẫu là 6 + 1024 byte.
    - Nhận về: `[4B seq][1B cờ DTD][4B float ERLE][e PCM16]`.

## 3.2. Bật/tắt AEC, các ô tham số và nút Reset trong lúc stream

- [update_params](../aec_desktop_app/services/live_stream_service.py#L152) chỉ **ghi nhận** thay đổi vào `_pending_params`. Luồng DSP áp dụng thay đổi **trước khối kế tiếp** ([_apply_pending](../aec_desktop_app/services/live_stream_service.py#L264)).
- Cách này tránh chen ngang giữa một lượt gửi và nhận WebSocket. Với Cloud, thay đổi được gửi lên dưới dạng JSON `{"type":"config",...}` hoặc `{"type":"reset"}`.

## 3.3. Các chỉ số hiển thị

| Chỉ số | Cách tính | Code |
|---|---|---|
| ERLE (dB) | Trung bình trượt hàm mũ của `P_d/P_e` (chỉ lúc có loa, không nói đè) | [streaming_service.py:486-497](../aec_dsp_core/services/streaming_service.py#L486-L497) |
| Mức Loa / Mic / Đầu ra | `20·log10(RMS)` của khối 16 ms | [metrics.py:8](../aec_dsp_core/processors/metrics.py#L8) |
| DTD | Cờ nói đè của khối | `process_block` |
| Độ trễ khối | Thời gian gọi `process_block` (có cả mạng khi chạy Cloud) | [_record_block](../aec_desktop_app/services/live_stream_service.py#L274) |
| Khối đã xử lý / bị bỏ | Đếm số khối | `LiveStreamMetrics` |

Chỉ số được gửi về giao diện mỗi 4 khối (khoảng 64 ms) qua `pyqtSignal`.

---

# TAB 4: Kiểm tra Micro & Loa

Giao diện: [device_test_view.py](../aec_desktop_app/views/device_test_view.py). Điều khiển: [device_test_controller.py](../aec_desktop_app/controllers/device_test_controller.py). Dịch vụ: [audio_device_test_service.py](../aec_desktop_app/services/audio_device_test_service.py).

## 4.1. "Làm mới thiết bị (vừa cắm micro/loa)"

- **Kỹ thuật:** khởi động lại thư viện **PortAudio** (`sd._terminate()` rồi `sd._initialize()`) để nhận thiết bị mới cắm mà không cần tắt app ([refresh_devices](../aec_desktop_app/services/audio_device_test_service.py#L103)).
- **An toàn:** nếu đang gọi (Tab 2) hoặc đang stream (Tab 3) thì **không cho làm mới**, vì làm mới sẽ cắt luồng âm thanh đang chạy ([handle_refresh](../aec_desktop_app/controllers/device_test_controller.py#L75)).
- Làm mới xong, danh sách micro và loa ở **Tab 1, 2, 3** được cập nhật theo ([app.py:103-104](../aec_desktop_app/app.py#L103-L104)).

## 4.2. "Thử Micro (nói trong 3 giây)"

- **Thuật toán:** đo mức năng lượng theo khối và dùng **thống kê phân vị** ([test_microphone](../aec_desktop_app/services/audio_device_test_service.py#L148)).
- **Các bước:**
  1. Thu 3 giây theo từng khối **50 ms** (800 mẫu). Mỗi khối cập nhật thanh mức âm trên giao diện.
  2. Tính 3 chỉ số:

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| **Đỉnh (peak)** | `20·log10(max|s|)` | Có bị rè do quá to (clipping) không |
| **Mức giọng** | **Phân vị 90** của RMS các khối | Mức của những khối to, tức lúc đang nói |
| **Nhiễu nền** | **Phân vị 10** của RMS các khối | Mức của những khối im |

  3. **Phân loại** ([classify_mic_level](../aec_desktop_app/services/audio_device_test_service.py#L49)):

| Điều kiện | Kết luận |
|---|---|
| Đỉnh < −55 dBFS | **LỖI:** mic không thu được gì |
| Đỉnh > −1 dBFS | **CẢNH BÁO:** quá to, bị rè |
| Mức giọng < −40 dBFS | **CẢNH BÁO:** quá nhỏ, cần tăng âm lượng mic |
| Còn lại | **TỐT** |

- **Vì sao dùng phân vị mà không dùng trung bình:** trong 3 giây có lúc nói, lúc ngừng. Lấy trung bình thì khoảng lặng kéo kết quả xuống thấp. Phân vị 90 phản ánh đúng mức **lúc đang nói**.
- **"Nghe lại bản thu":** chuẩn hóa đỉnh về 0.8 rồi phát ([play_clip](../aec_desktop_app/services/audio_device_test_service.py#L214)).

## 4.3. "Phát âm thử 1 kHz (1 giây)"

- Tạo sóng sin `0.25·sin(2π·1000·t)` trong 1 giây rồi phát ra loa đã chọn ([play_tone](../aec_desktop_app/services/audio_device_test_service.py#L206)).
- Dùng 1 kHz vì tai người nghe rõ tần số này và loa nào cũng phát được.

## 4.4. ★ "Đo đường tiếng vọng (bật loa ngoài)"

- **Dùng để làm gì:** trả lời câu hỏi "**mic có nghe thấy loa không?**". Nếu không có đường vọng thì AEC không có gì để khử. Đây là bước nên làm **trước khi demo AEC**.
- **Thuật toán:** **tín hiệu quét tần (chirp)** kết hợp **ước lượng trễ bằng tương quan chéo** và **hệ số tương quan chuẩn hóa**.
- **Các bước:**
  1. **Tạo chirp tuyến tính 300 → 3400 Hz** trong 1.2 giây ([build_echo_probe](../aec_desktop_app/services/audio_device_test_service.py#L77)):
     - Pha: `φ(t) = 2π·(f₀·t + (f₁−f₀)·t²/(2T))`, nên tần số tức thời tăng đều từ 300 lên 3400 Hz.
     - 300–3400 Hz là **dải thoại chuẩn** của điện thoại.
     - Có lớp tăng/giảm dần 20 ms ở hai đầu để tránh tiếng "tách".
     - Có **600 ms im lặng ở cuối** để kịp thu tiếng vọng đến trễ.
  2. `sd.playrec`: phát chirp và thu mic cùng lúc ([test_echo_path](../aec_desktop_app/services/audio_device_test_service.py#L220)).
  3. **Phân tích** ([analyze_echo_path](../aec_desktop_app/services/audio_device_test_service.py#L238)):
     - Đỉnh mic < −55 dBFS thì báo mic không thu được gì.
     - **Độ trễ** `τ̂`: dùng `DelayEstimator` **của lõi**, tức tương quan chéo FFT, tìm trong khoảng tối đa 600 ms.
     - **Hệ số tương quan chuẩn hóa** (đặt khớp tín hiệu theo `τ̂`):
       `ρ = |Σ x(n)·d(n+τ̂)| / √(Σx² · Σd²)`, giá trị từ 0 đến 1.
     - **Độ suy hao loa → mic** (coupling): `RMS_dB(d) − RMS_dB(x)`.
  4. **Kết luận:**
     - `ρ < 0.15`: "Micro KHÔNG nghe thấy loa". Thường do đang đeo tai nghe hoặc loa quá nhỏ. ERLE sẽ gần 0 dB, và đó là **đúng**.
     - Ngược lại: "Có đường tiếng vọng thật, đủ điều kiện demo AEC".
- **Vì sao dùng chirp chứ không dùng một tần số:** chirp quét cả dải thoại nên tương quan chéo cho **một đỉnh rất nhọn** ở đúng độ trễ. Một sóng sin đơn tuần hoàn sẽ cho nhiều đỉnh giống nhau, không biết chọn đỉnh nào.

---

# Chức năng dùng chung

## C.1. Trung tâm thông báo (toast, chuông 🔔, thông báo Windows)

- **Code:** [notification_controller.py](../aec_desktop_app/controllers/notification_controller.py).
- **Kỹ thuật:** **phát hiện thay đổi trạng thái**. Controller nhớ trạng thái cũ, so với trạng thái mới, và **chỉ báo khi thật sự thay đổi**. Ví dụ, chỉ số cuộc gọi đến mỗi 0.25 giây, nhưng chỉ khi `connected` đổi từ `False` sang `True` thì mới hiện "Mobile đã kết nối" ([on_lan_metrics](../aec_desktop_app/controllers/notification_controller.py#L134)).
- **Các nguồn sự kiện:**
  - Server online/offline.
  - Kết quả Tìm LAN.
  - Mở/đóng phòng, người vào/ra phòng.
  - Stream chuyển sang chạy tại máy.
  - Cắm/rút thiết bị: so **tập tên thiết bị** trước và sau khi làm mới, sau khi bỏ tiền tố `[n]` vì số thứ tự thiết bị đổi sau mỗi lần khởi động lại PortAudio.

## C.2. Đa luồng: giao diện luôn mượt

| Việc nặng | Chạy ở đâu | Đưa kết quả về giao diện |
|---|---|---|
| Gọi HTTP, AEC cả đoạn | `RemoteTaskWorker(QThread)` | `pyqtSignal`, bỏ kết quả cũ theo `seq_id` |
| Phát/thu Live, ghi âm giọng | `LiveCaptureWorker`, `VoiceRecordWorker` | `pyqtSignal` |
| Tìm Server / tìm phòng LAN | `DiscoveryWorker`, `LanRoomScanWorker` | `pyqtSignal` |
| Kiểm tra thiết bị | Worker của `DeviceTestController` | `pyqtSignal` |
| AEC trong cuộc gọi | Callback âm thanh PortAudio | Chỉ số được bảo vệ bằng `threading.Lock` |
| Stream 16 ms | `threading.Thread("LiveStream-DSP")` + hàng đợi | `pyqtSignal.emit` |
| Mạng TCP/WebSocket | Luồng nhận (RX) và luồng gửi (TX) riêng | callback → `pyqtSignal` |

**Nguyên tắc:** luồng nền **không bao giờ** chạm trực tiếp vào widget. Nó chỉ phát `pyqtSignal`, và Qt tự chuyển tín hiệu về luồng giao diện.

## C.3. Khởi động: nạp TFLite trước PyQt5

- [tflite_preload.py](../aec_desktop_app/tflite_preload.py) được gọi đầu tiên trong [app.py:24-26](../aec_desktop_app/app.py#L24-L26).
- Lý do: trên Windows, nếu PyQt5 nạp thư viện `msvcp140.dll` trước thì runtime LiteRT dễ bị crash khi chạy mô hình Neural.

---

# Bảng tổng hợp: chức năng → thuật toán → file

| Tab | Chức năng | Thuật toán / kỹ thuật chính | File code chính |
|---|---|---|---|
| 1 | Kết nối Server | HTTP `GET /health`, QThread, `seq_id` | [aec_controller.py](../aec_desktop_app/controllers/aec_controller.py), [dsp_api_client.py](../aec_desktop_app/services/dsp_api_client.py) |
| 1 | Tìm LAN | UDP broadcast cổng 8781 | [dsp_api_client.py](../aec_desktop_app/services/dsp_api_client.py) |
| 1 | Demo giả lập | Tổng hợp họa âm + tích chập với RIR + trễ + nói đè | [demo_service.py](../aec_dsp_core/services/demo_service.py) |
| 1 | Nạp WAV | Gộp mono, chuẩn hóa, resample FFT | [audio_io_service.py](../aec_desktop_app/services/audio_io_service.py) |
| 1 | Live / giọng của tôi | Bỏ DC, chuẩn hóa đỉnh, `playrec` song công | [live_probe.py](../aec_desktop_app/models/live_probe.py), [live_probe_controller.py](../aec_desktop_app/controllers/live_probe_controller.py) |
| 1 | Chạy AEC | High-pass → tương quan chéo → PBFDAF/NLMS + Geigel DTD → Neural/Wiener → ERLE | [aec_service.py](../aec_dsp_core/services/aec_service.py) |
| 1 | 4 biểu đồ | Dạng sóng + STFT Spectrogram cùng thang dB | [plot_canvas.py](../aec_desktop_app/views/plot_canvas.py) |
| 1 | Xuất WAV | float → PCM16 | [audio_io_service.py](../aec_desktop_app/services/audio_io_service.py) |
| 2 | Mở phòng LAN | TCP server 8765 + trả lời UDP 8766, `TCP_NODELAY`, từ chối 1–1 | [lan_call_transport.py](../aec_desktop_app/services/lan_call_transport.py), [lan_call_protocol.py](../aec_desktop_app/services/lan_call_protocol.py) |
| 2 | Vào phòng LAN | UDP tìm phòng + TCP client | [lan_join_transport.py](../aec_desktop_app/services/lan_join_transport.py) |
| 2 | Phòng Cloud | WebSocket relay, tối đa 8 người, mã lỗi phòng | [cloud_call_transport.py](../aec_desktop_app/services/cloud_call_transport.py) |
| 2 | Âm thanh 2 chiều + AEC | Jitter buffer, trộn `tanh`, **StreamingPBFDAFAEC** mỗi 16 ms | [lan_call_media.py](../aec_desktop_app/services/lan_call_media.py), [streaming_service.py](../aec_dsp_core/services/streaming_service.py) |
| 2 | Bật/tắt AEC, tham số | Cập nhật nóng có khóa | [lan_call_service.py](../aec_desktop_app/services/lan_call_service.py) |
| 2 | Video | OpenCV, JPEG 320×240 q55, bỏ khung khi nghẽn | [lan_call_media.py](../aec_desktop_app/services/lan_call_media.py), [remote_video_grid.py](../aec_desktop_app/views/remote_video_grid.py) |
| 2 | AEC bên kia + chẩn đoán | Telemetry JSON 0.25 s, cây quyết định, giữ chữ đứng yên 1.5 s | [call_diagnosis.py](../aec_desktop_app/models/call_diagnosis.py) |
| 2 | Chịu lag, tự vào lại | Ping 4 s / chờ 10 s, lịch lùi dần 1→15 s | [cloud_call_transport.py](../aec_desktop_app/services/cloud_call_transport.py), [call_rejoin.py](../aec_desktop_app/services/call_rejoin.py) |
| 3 | Stream 16 ms | Callback + hàng đợi + luồng DSP, khung nhị phân WebSocket, tự chuyển sang tại máy | [live_stream_service.py](../aec_desktop_app/services/live_stream_service.py), [pcm_audio_codec.py](../aec_desktop_app/services/pcm_audio_codec.py) |
| 4 | Làm mới thiết bị | Khởi động lại PortAudio | [audio_device_test_service.py](../aec_desktop_app/services/audio_device_test_service.py) |
| 4 | Thử micro | RMS khối 50 ms, phân vị 90/10, ngưỡng −55/−40/−1 dBFS | [audio_device_test_service.py](../aec_desktop_app/services/audio_device_test_service.py) |
| 4 | Âm thử 1 kHz | Sóng sin | [audio_device_test_service.py](../aec_desktop_app/services/audio_device_test_service.py) |
| 4 | Đo đường vọng | Chirp 300–3400 Hz + tương quan chéo + hệ số tương quan ρ | [audio_device_test_service.py](../aec_desktop_app/services/audio_device_test_service.py) |
| Chung | Thông báo | Phát hiện thay đổi trạng thái | [notification_controller.py](../aec_desktop_app/controllers/notification_controller.py) |

---

## Gợi ý thứ tự demo cho thầy (khoảng 8 phút)

1. **Tab 4:** "Đo đường tiếng vọng" để chứng minh mic nghe thấy loa (ρ cao, trễ khoảng vài chục đến vài trăm ms).
2. **Tab 1, Demo:** chạy, đọc 4 biểu đồ, rồi tắt lần lượt DTD và Căn trễ để thấy ERLE thay đổi.
3. **Tab 1, Giọng của tôi:** ghi âm 8 giây → Phát & Thu Live → xem ERLE và spectrogram trước/sau. Lần thứ hai thì nói đè để thấy vùng vàng.
4. **Tab 3:** stream 16 ms, bấm tắt/bật AEC để thấy mức Đầu ra và ERLE thay đổi ngay.
5. **Tab 2:** gọi với điện thoại. Tắt AEC thì bên điện thoại nghe vọng; bật lại thì hết. Chỉ cho thầy dòng "AEC bên kia".

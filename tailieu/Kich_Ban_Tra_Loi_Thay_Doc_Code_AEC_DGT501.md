# KỊCH BẢN TRẢ LỜI THẦY KHI MỞ CODE: THUẬT TOÁN GÌ, Ở ĐÂU, CODE ĐỌC THẾ NÀO

> Cách dùng file này:
> - Chữ trong khung **🗣️** là **câu nói mẫu**, có thể đọc gần như nguyên văn.
> - Mỗi câu hỏi có **đường đi của code** (bấm link để mở đúng dòng) và **đoạn code thật**, kèm giải thích từng dòng.
> - Trong VS Code: **Ctrl + bấm chuột** vào tên hàm để nhảy tới nơi định nghĩa. **Ctrl + G** rồi gõ số dòng để nhảy tới dòng đó.

---

## 0. Câu mở đầu (30 giây)

> 🗣️ "Đề tài của em là **khử tiếng vọng âm học (AEC)**.
> Khi gọi bằng loa ngoài, tiếng người bên kia phát ra loa rồi lọt lại vào micro, khiến họ nghe lại giọng mình. Đó là tiếng vọng.
> Em dùng bộ lọc thích nghi **PBFDAF**, tức bộ lọc thích nghi miền tần số chia đoạn. Nó học đường đi của âm thanh từ loa vào mic, tạo ra bản sao tiếng vọng, rồi trừ bản sao đó khỏi tín hiệu mic.
> Ngoài ra có thêm lọc thông cao, căn trễ GCC-PHAT, phát hiện nói đè (DTD) và hậu lọc Wiener.
> Toàn bộ thuật toán nằm trong gói `aec_dsp_core`. Ứng dụng Desktop chỉ gọi vào gói đó."

---

## 1. Thầy hỏi: "Em sử dụng thuật toán gì?"

> 🗣️ "Em dùng một chuỗi 6 khối, mỗi khối 16 ms:
> 1. **Lọc thông cao Butterworth 85 Hz** để bỏ tiếng ù.
> 2. **GCC-PHAT** để đo độ trễ từ loa vào mic.
> 3. **PBFDAF** là bộ lọc chính: ước lượng tiếng vọng `ŷ` rồi lấy `e = d − ŷ`.
> 4. **DTD**: khi hai người cùng nói thì bộ lọc dừng học.
> 5. **Chốt an toàn**: nếu kết quả to hơn tiếng mic gốc thì gửi tiếng mic gốc.
> 6. **Hậu lọc Wiener** trên miền STFT để dập phần vọng còn sót.
>
> Em chọn PBFDAF thay vì NLMS vì PBFDAF tính tích chập bằng FFT nên nhanh hơn nhiều. Nó cũng chuẩn hóa bước học theo từng tần số, nên hội tụ nhanh với giọng nói."

**Mở file cho thầy xem:** [streaming_service.py](../aec_dsp_core/services/streaming_service.py), hàm `process_block` ở [dòng 287](../aec_dsp_core/services/streaming_service.py#L287). Cả 6 khối nằm trong hàm này (chi tiết ở mục 4).

---

## 2. Thầy hỏi: "Thuật toán xử lý ở đâu? Ai gọi nó?"

> 🗣️ "Thuật toán chạy **trên chính máy tính**, trong **callback âm thanh**. Đây là hàm mà driver gọi đều đặn mỗi 16 ms.
> Trong callback, em lấy tiếng người bên kia đưa ra loa, gọi là `x`. Em cũng lấy tiếng mic vừa thu, gọi là `d`.
> Sau đó em gọi `process_block(x, d)`, được kết quả `e`, rồi gửi `e` lên Server để chuyển cho người bên kia."

**Mở file:** [lan_call_media.py:124-171](../aec_desktop_app/services/lan_call_media.py#L124-L171)

```python
def _callback(self, indata, outdata, frames, _time_info, _status):   # driver gọi mỗi 256 mẫu = 16 ms
    x_far = np.zeros(frames, dtype=np.float32)
    ...                                   # lấy tiếng từng người bên kia trong bộ đệm, cộng lại
    outdata[:, 0] = x_far                 # ① ĐƯA RA LOA
    d_mic = indata[:, 0].astype(np.float64, copy=True)          # ② MIC vừa thu
    e_out, erle_db, dtd_active = self._aec.process_block(       # ③ GỌI THUẬT TOÁN AEC
        x_far.astype(np.float64), d_mic
    )
    tx_signal = np.zeros_like(e_out) if self.mute_mic else e_out  # ④ tắt micro thì gửi im lặng
    self._on_tx_audio(tx_signal, ...)    # ⑤ gửi đi (PCM16 → Server → người bên kia)
```

> 🗣️ "Điểm quan trọng: tín hiệu tham chiếu `x` **chính là thứ vừa đưa ra loa trong cùng callback**. Vì vậy `x` và `d` khớp nhau theo từng mẫu. Chỉ còn độ trễ phần cứng, và GCC-PHAT đo được độ trễ đó."

Bộ AEC được tạo một lần khi vào phòng: [lan_call_service.py:111-122](../aec_desktop_app/services/lan_call_service.py#L111-L122). Tham số mặc định là L = 2048 mẫu (128 ms) và μ = 0.30.

---

## 3. ★ Thầy hỏi: "Khi bấm TẮT AEC thì chạy thuật toán gì, code ở đâu?"

### Câu trả lời ngắn

> 🗣️ "Khi tắt AEC, **không có thuật toán khử vang nào chạy**. Hàm `process_block` chỉ chạy lọc thông cao rồi **trả thẳng tín hiệu mic** (chế độ bỏ qua, gọi là **bypass**). Vì vậy tiếng vọng bị gửi nguyên sang người bên kia, và họ nghe thấy giọng mình.
> Bộ lọc **giữ nguyên những gì đã học**, nên khi bật lại nó khử được gần như ngay."

### Đường đi của lệnh, từ nút bấm tới thuật toán (6 chặng)

```text
[Nút "AEC ĐANG BẬT"] ─click─► ① View ─signal─► ② Controller ─► ③ Service ─► ④ Lõi AEC: update_params
                                                                       │
                                     ⑥ báo cho máy bên kia ◄───────────┤
                                                                       ▼
                                          ⑤ khối 16 ms kế tiếp: process_block thấy enable_aec = False → bypass
```

**① View: bắt cú click, đổi màu nút, phát tín hiệu.** Xem [lan_call_view.py:455-458](../aec_desktop_app/views/lan_call_view.py#L455-L458).
```python
def _on_aec_clicked(self, checked: bool) -> None:
    self._aec_enabled = checked
    self._apply_aec_button_style(checked)   # nút thành đỏ: "AEC ĐANG TẮT / Nghe tiếng vọng gốc"
    self.aec_toggled.emit(checked)          # phát tín hiệu Qt (pyqtSignal) báo cho Controller
```
> 🗣️ "View chỉ lo giao diện, không chứa thuật toán. Nó phát tín hiệu `aec_toggled(False)`."

**② Controller: nhận tín hiệu và chuyển xuống Service.** Xem [lan_call_controller.py:99](../aec_desktop_app/controllers/lan_call_controller.py#L99) và [L271-L272](../aec_desktop_app/controllers/lan_call_controller.py#L271-L272).
```python
self.view.aec_toggled.connect(self.handle_aec_toggled)     # nối tín hiệu với hàm xử lý

def handle_aec_toggled(self, enabled: bool) -> None:
    self.service.update_live_config(enable_aec=enabled)
```

**③ Service: ghi lại cấu hình, gọi lõi AEC, báo cho máy bên kia.** Xem [lan_call_service.py:307-361](../aec_desktop_app/services/lan_call_service.py#L307-L361).
```python
if enable_aec is not None:
    self._config.enable_aec = bool(enable_aec)
self._aec.update_params(enable_aec=enable_aec, ...)        # → ④
with self._state_lock:
    self._metrics.local_aec_enabled = self._config.enable_aec
self._send_telemetry_now()                                 # → ⑥ gửi ngay {"aec_enabled": false}
```

**④ Lõi AEC: đổi cờ, có khóa để an toàn.** Xem [streaming_service.py:138-154](../aec_dsp_core/services/streaming_service.py#L138-L154).
```python
def update_params(self, *, enable_aec=None, ...):
    with self._lock:                        # KHÓA: callback âm thanh đang chạy ở luồng khác
        if enable_aec is not None:
            self.enable_aec = bool(enable_aec)
            if not self.enable_aec:
                self._erle_db = 0.0         # tắt AEC thì ERLE hiển thị 0
```
> 🗣️ "Em dùng `threading.Lock`. Giao diện chạy ở một luồng, còn callback âm thanh chạy ở luồng khác. Có khóa thì callback không bao giờ đọc phải tham số đang sửa dở."

**⑤ Khối 16 ms kế tiếp: bypass.** Xem [streaming_service.py:310-320](../aec_dsp_core/services/streaming_service.py#L310-L320).
```python
if self.enable_highpass:                                       # lọc thông cao VẪN chạy
    x_hp, self._zi_x = signal.sosfilt(self._sos, x_blk, zi=self._zi_x)
    d_hp, self._zi_d = signal.sosfilt(self._sos, d_blk, zi=self._zi_d)
    ...
self._update_delay_buffers(x_blk, d_blk)                       # vẫn cập nhật bộ đệm trễ

if not self.enable_aec:                                        # ★ AEC TẮT
    self._erle_db = 0.0
    return d_blk[:n_in].copy(), 0.0, False                     # trả THẲNG tiếng mic: e = d
```
> 🗣️ "Khi tắt AEC, hàm **dừng ở đây**. Không ước lượng tiếng vọng, không trừ, không học, không hậu lọc. Đầu ra `e` chính là `d`, tức tiếng mic, nên tiếng vọng còn nguyên.
> Các trọng số `W` không bị xóa, vì đoạn code học nằm phía dưới dòng `return` nên không chạy tới."

**⑥ Máy bên kia biết mình đã tắt AEC.** Telemetry được gửi ngay, và sau đó cứ 0.25 giây gửi lại một lần ([lan_call_service.py:626-643](../aec_desktop_app/services/lan_call_service.py#L626-L643)):
```python
payload = json.dumps({"type": "telemetry", "aec_enabled": m.local_aec_enabled,
                      "aec_mode": "pbfdaf" if m.local_aec_enabled else "off",
                      "erle_db": round(m.local_erle_db, 2), ...})
```
Máy bên kia đọc gói này ([lan_call_service.py:550](../aec_desktop_app/services/lan_call_service.py#L550)) rồi hiện *"AEC của Desktop bên kia: TẮT. Bạn sẽ nghe giọng mình vọng lại"* ([call_diagnosis.py:119](../aec_desktop_app/models/call_diagnosis.py#L119)).

### Khi bấm BẬT lại
> 🗣️ "Đường đi giống hệt, chỉ khác `enable_aec = True`. Ở khối 16 ms kế tiếp, `process_block` không dừng ở dòng bypass nữa mà chạy tiếp toàn bộ thuật toán.
> Vì trọng số `W` vẫn còn từ trước, nên nếu phòng không đổi thì gần như khử được ngay. Nếu phòng đã đổi thì mất khoảng 1–2 giây để học lại."

---

## 4. ★ Thầy yêu cầu: "Đọc và giải thích hàm `process_block`"

File [streaming_service.py](../aec_dsp_core/services/streaming_service.py), dòng 287 → 500. Đọc theo 8 đoạn sau.

### Đoạn 1: Nhận khối và lọc thông cao (dòng 293-314)
```python
with self._lock:
    x_blk = np.asarray(x_far_block, dtype=np.float64).ravel()   # x = tiếng loa
    d_blk = np.asarray(d_mic_block, dtype=np.float64).ravel()   # d = tiếng mic
    ...                                                          # khối thiếu mẫu thì đệm 0 cho đủ 256
    if self.enable_highpass:
        x_hp, self._zi_x = signal.sosfilt(self._sos, x_blk, zi=self._zi_x)
```
> 🗣️ "`_sos` là bộ lọc Butterworth bậc 2, tần số cắt 85 Hz, thiết kế ở dòng 66. Biến `zi` là **trạng thái của bộ lọc được giữ từ khối trước sang khối sau**, nên ở chỗ nối giữa các khối không có tiếng 'tách'."

### Đoạn 2: Căn trễ bằng GCC-PHAT (dòng 316-326; thuật toán ở dòng 193-277)
```python
self._update_delay_buffers(x_blk, d_blk)     # lưu lịch sử x, d (giảm mẫu 4 lần để tính nhanh)
if raw_far_rms > 0.003:
    self._maybe_update_bulk_delay()          # định kỳ chạy GCC-PHAT
x_aligned = self._get_aligned_far_block()    # lấy x đã lùi đúng độ trễ
```
Lõi GCC-PHAT (dòng 212-218):
```python
x_spec = np.fft.rfft(x_win, n=self._corr_nfft)
d_spec = np.fft.rfft(d_win, n=self._corr_nfft)
cross = d_spec * np.conj(x_spec)                           # phổ tương quan chéo D·X*
phat_denom = np.abs(cross) + 0.12 * mean(|cross|) + 1e-12  # chuẩn hóa biên độ (PHAT)
corr = np.fft.irfft(cross / phat_denom, n=self._corr_nfft) # về miền thời gian
peak_idx = argmax(|corr|)                                  # đỉnh chính là độ trễ
```
> 🗣️ "Tiếng loa mất từ 20 đến vài trăm ms mới vào mic. Em tính tương quan chéo trong miền tần số, rồi chia cho biên độ (PHAT) để đỉnh nhọn hơn. Vị trí đỉnh chính là độ trễ.
> Độ trễ mới chỉ được nhận khi đo **2 lần liên tiếp giống nhau** hoặc đỉnh rất mạnh (dòng 265-271). Nếu không làm vậy, bộ lọc sẽ bị reset liên tục."

### Đoạn 3: PBFDAF ước lượng tiếng vọng và trừ (dòng 328-338)
```python
self._X_fdl[1:] = self._X_fdl[:-1]                    # đẩy các khối phổ cũ lùi 1 ngăn
x_win = np.concatenate([self._x_hist, x_aligned])     # ghép 2 khối: 512 mẫu (Overlap-Save)
self._X_fdl[0] = np.fft.rfft(x_win)                   # phổ khối loa mới nhất
y_fft = np.sum(self._W * self._X_fdl, axis=0)         # Ŷ = Σ_p W_p · X_p
y_blk = np.fft.irfft(y_fft, n=self.fft_size)[self.block_size:]  # lấy nửa sau = tiếng vọng ước lượng ŷ
e_blk = d_blk - y_blk                                 # ★ e = d − ŷ
```
> 🗣️ "Bộ lọc dài 2048 mẫu được chia thành 8 đoạn, mỗi đoạn 256 mẫu.
> - `_X_fdl` lưu phổ của 8 khối loa gần nhất.
> - `_W` là trọng số của 8 đoạn, tính trong miền tần số.
> - Nhân hai thứ đó theo từng tần số rồi cộng lại, ta được phổ tiếng vọng. Biến đổi ngược ra miền thời gian và lấy nửa sau (đúng theo phương pháp Overlap-Save) được `ŷ`.
> - Cuối cùng `e = d − ŷ`."

### Đoạn 4: Hai chốt an toàn (dòng 351-380)
```python
diverging = (far_active_for_adapt and d_rms > 0.015
             and y_rms > 1.25 * d_rms and e_rms > 1.45 * d_rms)
if diverging:                      # bộ lọc đang làm tiếng TO LÊN: dùng tiếng mic gốc
    e_blk = d_blk.copy()
    if self._diverge_blocks >= 5:  # sai 5 khối liền thì xóa trọng số, học lại
        self._W.fill(0.0)
...
e_send = e_blk
if e_rms > NEVER_LOUDER_RATIO * d_rms + 1e-6:   # NEVER_LOUDER_RATIO = 1.05
    e_send = d_blk                              # không bao giờ gửi tiếng to hơn mic gốc
```
> 🗣️ "Phần này em thêm sau khi test thật. Trên máy Windows có driver Realtek, driver đã tự khử vang trước khi đưa tín hiệu cho app. Khi đó mic không còn tiếng vọng, nhưng bộ lọc vẫn trừ `ŷ`, và lại **bơm thêm** tiếng vọng vào. Chốt này đảm bảo đầu ra không bao giờ to hơn mic gốc quá 5%."

### Đoạn 5: DTD, phát hiện nói đè (dòng 385-407)
```python
actively_canceling = d_rms > 1e-4 and e_rms < 0.72 * d_rms      # đang khử tốt thì không phải nói đè
expected_echo_rms = max(y_rms, self._echo_gain * far_window_rms) # tiếng vọng "dự kiến"
nearend_dominant = far_active_for_adapt and d_rms > 6.0 * far_window_rms
dtd_active = (self.enable_dtd and not actively_canceling and far_active_for_adapt and (
    nearend_dominant or (warmup_done and d_rms > 1.35 * expected_echo_rms
                         and mic_peak > self.dtd_threshold * ... * far_peak)))
```
> 🗣️ "Nếu mic to hơn hẳn mức tiếng vọng dự kiến (gấp 1.35 lần) thì nghĩa là có người bên mình đang nói. Khi đó **không cho bộ lọc học**, nếu không nó sẽ học cả giọng mình và xóa mất giọng mình.
> `_echo_gain` là độ lợi loa → mic mà máy tự học. Lý do: có máy bật Mic Boost làm tiếng vọng to gấp 3–5 lần."

### Đoạn 6: ★ BƯỚC HỌC, cập nhật trọng số (dòng 409-433)
```python
if not dtd_active and not diverging and far_active_for_adapt:   # chỉ học khi: không nói đè, không lỗi, loa có tiếng
    inst_pow = np.sum(np.abs(self._X_fdl) ** 2, axis=0)          # công suất loa ở từng tần số
    self._p_est = 0.80 * self._p_est + 0.20 * inst_pow + self.eps # làm mượt công suất
    e_fft = np.fft.rfft(np.concatenate([zeros(256), e_blk]))     # phổ sai số E
    norm_step = eff_step / (np.maximum(self._p_est, inst_pow) + reg_floor)  # μ(k) = μ / P(k)
    for p in range(self.n_parts):
        grad_freq = norm_step * np.conj(self._X_fdl[p]) * e_fft        # gradient = μ(k)·X*·E
        grad_time = np.fft.irfft(grad_freq, n=self.fft_size)[:256]     # ★ ràng buộc gradient:
        self._W[p] = leakage * self._W[p] + np.fft.rfft(                #   giữ 256 hệ số đầu,
            np.concatenate([grad_time, zeros(256)]))                     #   nửa sau đặt bằng 0
    if max|W| > 12: self._W *= 12 / max|W|                       # chặn bùng nổ số học
```
> 🗣️ "Đây là công thức NLMS viết trong miền tần số: `W ← W + μ·X*·E / P`.
> - Chia cho công suất `P(k)` của từng tần số giúp tần số nào cũng học với tốc độ như nhau. Đây là lý do PBFDAF hội tụ nhanh hơn NLMS khi xử lý giọng nói.
> - **Ràng buộc gradient**: biến đổi gradient ra miền thời gian, giữ 256 hệ số đầu, đặt nửa sau bằng 0, rồi biến đổi FFT lại. Làm vậy để phép nhân FFT tương đương tích chập **tuyến tính** chứ không phải tích chập vòng.
> - `leakage = 0.9998` cho trọng số tự giảm nhẹ để không bị kẹt. Giới hạn |W| ≤ 12 để chống tràn số."

### Đoạn 7: Hậu lọc Wiener (dòng 435-482)
```python
e_stft = np.fft.rfft(np.concatenate([self._e_prev, e_send]) * self._hann)   # cửa sổ Hann 512 điểm
y_stft = np.fft.rfft(np.concatenate([self._y_prev, y_blk]) * self._hann)
p_e = |E|²;  p_y = |Ŷ|²
gain = np.clip(1.0 - 1.45 * p_echo/(p_e + p_echo), 0.015, 1.0)   # khi chỉ có loa: dập mạnh
#     (khi nói đè: gain ≥ 0.40 để giữ giọng mình)
cleaned = np.fft.irfft(e_stft * self._prev_gain)
out_blk = self._ola_tail + cleaned[:256]                        # Overlap-Add với khối trước
```
> 🗣️ "Bộ lọc tuyến tính không khử được phần **méo** của loa. Hậu lọc tính độ lợi `G` cho từng tần số: tần số nào chủ yếu là tiếng vọng thì `G` gần 0, tần số nào chủ yếu là giọng thì `G` gần 1.
> Khi chỉ có tiếng loa thì dập mạnh. Khi có nói đè thì dập nhẹ để giữ giọng.
> Cuối cùng ghép các khung bằng phương pháp Overlap-Add."

### Đoạn 8: Tính ERLE và trả kết quả (dòng 486-500)
```python
if far_active_for_adapt and not dtd_active and d_rms > 0.002:
    self._erle_p_in  = 0.85 * self._erle_p_in  + 0.15 * mean(d²)
    self._erle_p_out = 0.85 * self._erle_p_out + 0.15 * mean(out²)
    self._erle_db = clip(10 * log10(p_in / p_out), -10, 45)
return np.clip(out_blk, -1.0, 1.0)[:n_in].copy(), self._erle_db, dtd_active
```
> 🗣️ "`ERLE = 10·log10(công suất mic / công suất đầu ra)`, lấy trung bình trượt. Em chỉ tính khi loa có tiếng và không nói đè, vì lúc đó tín hiệu mic chỉ gồm tiếng vọng.
> Hàm trả về 3 thứ: `e` để gửi đi, ERLE để hiển thị, và cờ DTD."

---

## 5. Thầy hỏi: "Mỗi ô tích / thanh trượt tác động vào dòng code nào?"

Tất cả đi cùng một đường: View → [handle_dsp_params_changed](../aec_desktop_app/controllers/lan_call_controller.py#L274) → `update_live_config` → [update_params](../aec_dsp_core/services/streaming_service.py#L138). Sau đó biến được đọc ở các dòng sau:

| Trên giao diện | Biến trong lõi | Dòng code dùng biến đó | Tắt/đổi thì sao |
|---|---|---|---|
| Nút **AEC** | `enable_aec` | [L318](../aec_dsp_core/services/streaming_service.py#L318) | Tắt thì `return d` (bypass, mục 3) |
| ☑ **High-pass** | `enable_highpass` | [L310](../aec_dsp_core/services/streaming_service.py#L310) | Bỏ bước lọc 85 Hz |
| ☑ **Chống nói đè (DTD)** | `enable_dtd` | [L393](../aec_dsp_core/services/streaming_service.py#L393) | `dtd_active` luôn sai, nên bộ lọc học cả lúc nói đè |
| ☑ **Hậu lọc Wiener** | `enable_postfilter` | [L440](../aec_dsp_core/services/streaming_service.py#L440) | Gửi thẳng `e`, không qua bước dập phần vọng còn sót |
| Thanh **Bước học μ** | `step_size` | [L420](../aec_dsp_core/services/streaming_service.py#L420) (`eff_step`) | μ lớn thì mỗi lần sửa `W` nhiều hơn |
| **Chiều dài bộ lọc L** | `filter_length` → `n_parts` | [L170-L173](../aec_dsp_core/services/streaming_service.py#L170-L173) | Đổi số đoạn và **khởi tạo lại** toàn bộ trạng thái |
| **Reset trọng số** | `reset()` | [L134-L136](../aec_dsp_core/services/streaming_service.py#L134-L136) → `_init_state` | `W = 0`, học lại từ đầu |
| **Micro: TẮT** | `mute_mic` (không thuộc lõi) | [lan_call_media.py:162](../aec_desktop_app/services/lan_call_media.py#L162) | AEC vẫn chạy và vẫn học, nhưng gửi đi toàn số 0 |

> 🗣️ "Mọi thay đổi có hiệu lực ngay ở khối 16 ms kế tiếp, không cần gọi lại, vì `update_params` chỉ đổi biến dưới khóa `_lock`."

---

## 6. ★ Tab 1: Ghi âm giọng nói → khử vang → hiển thị biểu đồ

### Câu trả lời ngắn khi thầy hỏi "Chức năng này dùng thuật toán gì?"

> 🗣️ "Ở Tab 1, em **ghi âm giọng của em**. Máy **phát giọng đó ra loa** để đóng vai người bên kia, và **cùng lúc thu bằng mic**.
> Như vậy em có hai tín hiệu: loa `x` và mic `d`, trong đó mic có tiếng vọng.
> Sau đó em chạy **cả đoạn** qua hàm `AECService.process`: lọc thông cao 85 Hz → tương quan chéo tìm độ trễ → bộ lọc thích nghi **PBFDAF** (hoặc NLMS) kèm DTD Geigel → hậu lọc Wiener hoặc Neural → tính ERLE.
> Cuối cùng em vẽ 4 biểu đồ: sóng loa, sóng mic trước và sau AEC, và hai spectrogram (STFT) trước và sau với cùng thang màu.
> Khác với Tab 2: Tab 2 xử lý **từng khối 16 ms trong lúc gọi**, còn Tab 1 xử lý **cả đoạn một lần** để phân tích và vẽ."

### Đường đi tổng thể (4 lần bấm/sự kiện, 9 chặng code)

```text
 [Ghi âm giọng tôi] → ① Panel phát signal → ② Controller mở luồng ghi âm → ③ Service sd.rec() → ④ lưu bản ghi
 [Phát & Thu Live]  → ⑤ chuẩn bị tín hiệu loa → ⑥ luồng phát+thu sd.playrec() → được x, d
 (tự động)          → ⑦ chạy AEC trên luồng nền: Server hoặc máy (AECService.process)
 (tự động)          → ⑧ nhận kết quả → ⑨ cập nhật ô chỉ số + vẽ 4 biểu đồ
```

---

### ① Bấm "Ghi âm giọng tôi": View phát tín hiệu
[live_source_panel.py:61-64](../aec_desktop_app/views/live_source_panel.py#L61-L64)
```python
self.btn_record_voice = QPushButton("Ghi âm giọng tôi")
self.btn_record_voice.clicked.connect(
    lambda: self.record_voice_requested.emit(self.duration_s())   # gửi kèm thời lượng đã chọn (4/8/12/20 s)
)
```
> 🗣️ "Panel chỉ là giao diện. Khi bấm, nó phát tín hiệu `record_voice_requested` kèm số giây cần ghi."

### ② Controller: mở luồng nền để ghi âm
[live_probe_controller.py:77-88](../aec_desktop_app/controllers/live_probe_controller.py#L77-L88)
```python
def handle_record_voice(self, duration_s: float) -> None:
    if not self.audio_service.is_audio_available: ...      # không có thư viện âm thanh thì báo lỗi
    if self.is_recording: return                            # đang ghi thì không ghi chồng
    self.panel.set_recording(True, duration_s)              # nút đổi thành "Đang ghi 4 giây... hãy nói"
    self._worker = VoiceRecordWorker(self.audio_service, duration_s, self.sample_rate, self._get_in_device())
    self._worker.finished_signal.connect(self._on_recorded)
    self._worker.start()                                    # chạy trên QThread
```
> 🗣️ "Ghi âm mất vài giây. Nếu chạy trên luồng giao diện thì cửa sổ sẽ đơ, nên em đưa việc ghi âm sang **QThread**. Ghi xong, luồng nền báo về bằng `finished_signal`."

### ③ Service: ghi âm micro
[audio_io_service.py:93-104](../aec_desktop_app/services/audio_io_service.py#L93-L104)
```python
frames = max(1, int(round(duration_s * sample_rate)))      # 4 giây × 16000 = 64 000 mẫu
recorded = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="float32", device=in_device)
sd.wait()                                                  # chờ ghi xong
return np.asarray(recorded[:, 0], dtype=np.float64)        # mảng số thực trong [-1, 1]
```

### ④ Kiểm tra im lặng và lưu bản ghi
[live_probe_controller.py:108-119](../aec_desktop_app/controllers/live_probe_controller.py#L108-L119) và [live_probe.py:38](../aec_desktop_app/models/live_probe.py#L38)
```python
if is_silent(audio):                   # RMS < -50 dB: mic gần như không thu được gì
    self.panel.set_probe_info("Không nghe thấy tiếng ... kiểm tra micro")
    return
self._probes[key] = (audio, name)      # lưu lại để dùng khi bấm "Phát & Thu Live"
self.panel.set_probe_info(f"Đã có {name} ({secs:.1f} giây). Bấm 'Phát & Thu Live' ...")
```
> 🗣️ "Bản ghi được giữ trong bộ nhớ. Muốn thử tham số khác thì không cần ghi lại."

---

### ⑤ Bấm "Phát & Thu Live": chuẩn bị tín hiệu loa
Nút ở [main_window.py:155-157](../aec_desktop_app/views/main_window.py#L155-L157) phát `live_capture_requested`. Controller nhận ở [aec_controller.py:349](../aec_desktop_app/controllers/aec_controller.py#L349):
```python
x_probe, probe_name, err = self.live_probe.probe_for_live()   # lấy bản ghi đã chuẩn bị
if err: self.view.show_warning(...); return                    # chưa ghi âm thì nhắc
```
Bản ghi được chuẩn bị ở [live_probe.py:23-35](../aec_desktop_app/models/live_probe.py#L23-L35):
```python
sig = sig - np.mean(sig)              # (a) bỏ DC: sóng dao động quanh 0
out = np.zeros(n); out[:take] = sig[:take]   # (b) cắt hoặc đệm 0 cho đúng N giây
out *= PROBE_PEAK / peak              # (c) chuẩn hóa đỉnh về 0.6
```
> 🗣️ "Em chuẩn hóa đỉnh về 0.6: nói to hay nhỏ thì tiếng phát ra loa cũng cùng mức, đủ để tạo tiếng vọng mà không làm loa bị rè. Vì vậy biểu đồ 1 luôn có biên độ khoảng ±0.6."

### ⑥ Phát ra loa và thu mic **cùng lúc**
[aec_controller.py:374-382](../aec_desktop_app/controllers/aec_controller.py#L374-L382) mở `LiveCaptureWorker` (QThread). Luồng này gọi [audio_io_service.py:106-129](../aec_desktop_app/services/audio_io_service.py#L106-L129):
```python
recorded = sd.playrec(probe_f32, samplerate=sample_rate, channels=1, dtype="float32", device=dev_arg)
sd.wait()
d_mic = recorded[:, 0].astype(np.float64)       # d = những gì mic nghe được
return probe_f32.astype(np.float64), d_mic      # x = những gì đã phát ra loa
```
> 🗣️ "`playrec` **phát và thu trên cùng một đồng hồ lấy mẫu**, nên mẫu thứ n của `x` và mẫu thứ n của `d` tương ứng đúng cùng một thời điểm. Chỉ còn độ trễ của loa, mic và driver, và bước căn trễ sẽ đo được độ trễ đó."

Thu xong, [_on_live_capture_done](../aec_desktop_app/controllers/aec_controller.py#L384) lưu `x`, `d` vào `self.state` rồi gọi `handle_run_aec()`.

---

### ⑦ Chạy AEC trên luồng nền: Server hoặc máy
[aec_controller.py:255-278](../aec_desktop_app/controllers/aec_controller.py#L255-L278) (`_schedule_pipeline`):
```python
self._task_seq += 1                                            # đánh số lần chạy
config = self.view.get_aec_config(sample_rate=...)             # đọc các ô tích và tham số trên UI
worker = RemoteTaskWorker(seq_id=seq_id, work_fn=job)          # chạy job trên QThread
worker.completed_signal.connect(self._on_remote_task_completed)
worker.start()
```
Nội dung `job` ở [aec_controller.py:182-241](../aec_desktop_app/controllers/aec_controller.py#L182-L241):
```python
if use_remote:                                           # chế độ Cloud
    result = self.remote_service.process(x_far, d_mic, config)   # POST /api/v1/aec/process
    ...                                                  # lỗi mạng thì rơi xuống chạy tại máy
result = AECRunResult.from_core(self.aec_service.process(x_far, d_mic, config), OFFLINE_LOCAL_ORIGIN)
```
> 🗣️ "Chạy trên Server hay tại máy thì đều gọi **cùng một hàm** `AECService.process` trong `aec_dsp_core`. Khi chạy Cloud, âm thanh được đổi sang PCM 16-bit, mã hóa Base64 rồi gửi lên. Nếu Server lỗi, app tự chạy tại máy."

**Bên trong `AECService.process`** ([aec_service.py:55-149](../aec_dsp_core/services/aec_service.py#L55-L149)), đọc theo 6 bước:

```python
# B1 – Lọc thông cao 85 Hz cho cả x và d                                     (dòng 71-74)
if config.enable_highpass:
    highpass = ButterworthHighPass(sample_rate=config.sample_rate)
    x_proc = highpass.filter(x_proc);  d_proc = highpass.filter(d_proc)

# B2 – Tìm độ trễ bằng tương quan chéo rồi dịch x                           (dòng 76-84)
if config.enable_delay_align and config.enable_aec:
    delay_samples = DelayEstimator(...).estimate(x_proc, d_proc)  # argmax tương quan chéo (FFT), tối đa 150 ms
    x_aligned = align_reference(x_proc, delay_samples)            # lùi x đi delay_samples mẫu

# B3 – Bỏ chọn ô "Bật AEC" thì bypass: e = d                                (dòng 86-101)
if not config.enable_aec:
    return AECResult(..., e_out=d_proc.copy(), erle_db=0.0, ...)

# B4 – Bộ lọc thích nghi PBFDAF / NLMS (+DTD Geigel)                          (dòng 103-109)
e_out, y_hat, dtd_mask, weights = adaptive_filter.update(x_aligned, d_proc, enable_dtd=..., dtd_threshold=...)

# B5 – Hậu lọc: Neural TFLite, hoặc Wiener khi thiếu runtime / khi người dùng chọn   (dòng 111-127)
e_out = neural.suppress(e_out, y_hat, x_aligned)          # hoặc
e_out = WienerResidualSuppressor(...).suppress(e_out, y_hat)

# B6 – ERLE: bỏ 0.3 s đầu, chỉ tính chỗ loa có tiếng và không nói đè        (dòng 129-132)
eval_mask[skip:] = (np.abs(x_aligned[skip:]) > 0.02) & (~dtd_mask[skip:])
erle_db = compute_erle_db(d_proc, e_out, eval_mask)      # 10·log10(E[d²]/E[e²])
```

**Mở tiếp B4 để giải thích PBFDAF:** [pbfdaf.py:52-116](../aec_dsp_core/filters/pbfdaf.py#L52-L116). Vòng `for` chạy qua từng khối 256 mẫu:
```python
for b in range(n_blocks):
    self.X_fdl[1:] = self.X_fdl[:-1]                       # đẩy các khối phổ loa cũ lùi lại
    self.X_fdl[0] = np.fft.rfft(np.concatenate([self.x_hist, x_blk]))   # phổ khối loa mới (512 điểm)
    y_fft = np.sum(self.W * self.X_fdl, axis=0)            # Ŷ = Σ W_p·X_p
    y_blk = np.fft.irfft(y_fft, n=self.fft_size)[self.block_size:]      # ŷ: tiếng vọng ước lượng
    e_blk = d_blk - y_blk                                  # ★ e = d − ŷ
    if enable_dtd and dtd.is_double_talk(mic_peak, far_peak):           # Geigel: |d| > 0.85·max|x|
        dtd_mask[s_idx:e_idx] = True; continue             # nói đè: đánh dấu vùng vàng, KHÔNG học
    norm_step = eff_step / (np.maximum(self.p_est, inst_pow) + reg_floor)   # μ chuẩn hóa theo từng tần số
    for p in range(self.n_parts):                          # cập nhật từng đoạn trọng số
        grad_time = np.fft.irfft(norm_step * np.conj(self.X_fdl[p]) * e_fft)[:self.block_size]
        self.W[p] += np.fft.rfft(np.concatenate([grad_time, zeros]))    # ràng buộc gradient
```
> 🗣️ "Code giống hệt phần Tab 2 nhưng chạy vòng qua toàn bộ đoạn. Mảng `dtd_mask` đánh dấu những khối bị coi là nói đè. Mảng này được dùng để tô **vùng vàng** ở biểu đồ 2 và tính ô **'Khung nói đè %'**."

---

### ⑧ Nhận kết quả về luồng giao diện
[aec_controller.py:284-293](../aec_desktop_app/controllers/aec_controller.py#L284-L293)
```python
def _on_remote_task_completed(self, seq_id, payload, err):
    if seq_id < self._task_seq: return        # kết quả CŨ (người dùng đã bấm chạy lần mới) thì bỏ
    if err: self.view.show_error("Lỗi xử lý AEC", err); return
    self._apply_outcome(payload)              # lưu state + gọi view.display_result(...)
```
> 🗣️ "Mỗi lần chạy có một số thứ tự. Nếu người dùng bấm liên tục, kết quả về sau của lần cũ sẽ không ghi đè lên kết quả mới."

### ⑨ Hiển thị các ô chỉ số và vẽ 4 biểu đồ

**Các ô chỉ số:** [main_window.py:408-422](../aec_desktop_app/views/main_window.py#L408-L422)
```python
self.lbl_erle.setText(f"{result.erle_db:+.2f} dB")                       # ERLE · MỨC GIẢM TIẾNG VANG
self.lbl_delay.setText(f"{result.delay_samples} mẫu ({delay_ms:.1f} ms)") # ĐỘ TRỄ ƯỚC LƯỢNG (từ bước B2)
self.lbl_dtd.setText(f"{result.dtd_ratio_pct:.1f} %")                    # KHUNG NÓI ĐÈ = % mẫu có dtd_mask
self.lbl_time.setText(f"{result.elapsed_ms:.1f} ms")                     # THỜI GIAN CHẠY
self.lbl_postfilter.setText(f"{result.postfilter_backend} · ...")        # HẬU LỌC (Wiener/Neural)
self.lbl_backend.setText(origin)                                         # NƠI THỰC THI DSP (Cloud/Local)
self.canvas.plot_result(result, sample_rate)                             # → vẽ biểu đồ
```

**Tính dữ liệu cho biểu đồ:** [plot_canvas.py:260-301](../aec_desktop_app/views/plot_canvas.py#L260-L301)
```python
t = np.arange(n) / sample_rate                                   # trục thời gian (giây)
nperseg = min(512, max(64, n // 8)); noverlap = nperseg // 2     # khung 512 mẫu = 32 ms, chồng 50%
f1, t1, s_before = signal.spectrogram(res.d_mic, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
f2, t2, s_after  = signal.spectrogram(res.e_out, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
db_before = 10.0 * np.log10(s_before + 1e-12)                    # công suất → dB
db_after  = 10.0 * np.log10(s_after + 1e-12)
vmax = float(np.max(db_before))                                  # THANG MÀU lấy theo phổ TRƯỚC
vmin = max(vmax - 70.0, float(np.percentile(db_before, 5)))      # dải 70 dB
```
> 🗣️ "Spectrogram là **STFT**: chia tín hiệu thành các khung 32 ms chồng nhau một nửa, nhân cửa sổ, lấy FFT từng khung, rồi đổi công suất sang dB.
> Hai spectrogram trước và sau dùng **chung `vmin` và `vmax`**, nên chỗ nào tối hơn ở biểu đồ 4 nghĩa là thật sự nhỏ hơn. Nếu mỗi hình tự co giãn thang màu thì không so sánh được."

**Vẽ 4 hình:** [plot_canvas.py:176-233](../aec_desktop_app/views/plot_canvas.py#L176-L233)
```python
self.ax_far.plot(cache.t, cache.x_far, color="#2563EB")                       # 1. sóng loa x(n)
self.ax_cmp.plot(cache.t, cache.d_mic, color="#EF4444", label="Trước AEC d(n)") # 2. đỏ = mic
self.ax_cmp.plot(cache.t, cache.e_out, color="#0D9488", label="Sau AEC e(n)")   #    xanh = sau AEC
self.ax_cmp.fill_between(cache.t, -y_lim, y_lim, where=cache.dtd_mask, color="#F59E0B", alpha=0.18)  # vùng vàng = nói đè
self.ax_spec_before.pcolormesh(cache.t1, cache.f1_khz, cache.db_before, cmap="magma", vmin=..., vmax=...)  # 3. phổ trước
self.ax_spec_after.pcolormesh(cache.t2, cache.f2_khz, cache.db_after, cmap="magma", vmin=..., vmax=...)    # 4. phổ sau
```

| Biểu đồ | Lấy từ biến | Do bước nào tạo ra |
|---|---|---|
| 1. Loa `x(n)` | `result.x_far` | ⑤ chuẩn bị tín hiệu + B1 lọc thông cao |
| 2. Đỏ `d(n)` / xanh `e(n)` / vùng vàng | `d_mic`, `e_out`, `dtd_mask` | ⑥ mic thu, B4 bộ lọc và DTD, B5 hậu lọc |
| 3. Spectrogram trước | `signal.spectrogram(d_mic)` | ⑨ STFT |
| 4. Spectrogram sau | `signal.spectrogram(e_out)` | ⑨ STFT, cùng thang màu với hình 3 |

### Các ô tích ở Tab 1 tác động vào dòng nào

Đọc thành `AECConfig` ở [main_window.py:357-370](../aec_desktop_app/views/main_window.py#L357-L370), rồi dùng trong `AECService.process`:

| Ô / tham số | Biến | Dùng ở |
|---|---|---|
| Thuật toán PBFDAF / NLMS | `engine` | [aec_service.py:42-53](../aec_dsp_core/services/aec_service.py#L42-L53) `create_filter` |
| Độ dài bộ lọc, Step size μ | `filter_length`, `step_size` | truyền vào `PBFDAFFilter` / `NLMSFilter` |
| Bật khử tiếng vang (AEC) | `enable_aec` | B3, [aec_service.py:86](../aec_dsp_core/services/aec_service.py#L86) |
| High-pass | `enable_highpass` | B1, [aec_service.py:71](../aec_dsp_core/services/aec_service.py#L71) |
| Tự căn trễ | `enable_delay_align` | B2, [aec_service.py:78](../aec_dsp_core/services/aec_service.py#L78) |
| Chống nói đè | `enable_dtd` | B4, [pbfdaf.py:93](../aec_dsp_core/filters/pbfdaf.py#L93) |
| Hậu xử lý + loại hậu lọc | `enable_postfilter`, `postfilter_mode` | B5, [aec_service.py:114](../aec_dsp_core/services/aec_service.py#L114) |

> 🗣️ "Đổi ô tích rồi bấm **'Chạy Xử Lý AEC Ngay'** thì chạy lại **trên cùng bản thu cũ** (`self.state.x_far`, `self.state.d_mic`), không cần thu lại. Nhờ vậy có thể so sánh công bằng: cùng dữ liệu, chỉ khác tham số."

### Thầy hỏi thêm về Tab 1

| Câu hỏi | 🗣️ Trả lời |
|---|---|
| Sao không xử lý thời gian thực như Tab 2? | "Tab 1 dùng để **phân tích**: cần có cả đoạn mới vẽ được spectrogram, tính được ERLE tổng và cho người dùng nghe lại hay xuất WAV. Tab 2 mới là thời gian thực." |
| Sao lại tự phát giọng mình ra loa? | "Để có **tiếng vọng thật** của phòng và thiết bị. Vì em biết chính xác tín hiệu đã phát `x`, nên đo được thuật toán khử tốt đến đâu." |
| ERLE âm nghĩa là gì? | "Đầu ra to hơn mic. Thường do mic nghe loa quá nhỏ (đeo tai nghe hoặc loa nhỏ), hoặc độ trễ thật lớn hơn 150 ms nên căn trễ sai. Em kiểm tra bằng Tab 4, 'Đo đường tiếng vọng'." |
| Spectrogram tính thế nào? | "STFT: khung 512 mẫu (32 ms), chồng 50%, cửa sổ Hann, FFT từng khung, đổi `10·log10(|X|²)` sang dB." |
| Vùng vàng là gì? | "Những khối mà DTD Geigel báo nói đè, tức `|d| > 0.85·max|x|`. Ở đó bộ lọc ngừng học để giữ giọng người nói." |

---

## 7. Câu hỏi khó: trả lời ngắn

| Thầy hỏi | 🗣️ Trả lời |
|---|---|
| Vì sao 16 ms / 256 mẫu? | "Ở 16 kHz, 256 mẫu là 16 ms. Khối đủ nhỏ để độ trễ không đáng kể khi gọi, và là lũy thừa của 2 nên FFT 512 điểm chạy nhanh." |
| Vì sao phải căn trễ? | "Bộ lọc dài 128 ms. Nếu tiếng vọng đến trễ 300 ms thì nó nằm ngoài cửa sổ của bộ lọc, bộ lọc không bao giờ thấy. Căn trễ đưa tiếng vọng vào trong cửa sổ." |
| PBFDAF khác NLMS thế nào? | "NLMS cập nhật từng mẫu trong miền thời gian, tốn `O(L)` phép nhân mỗi mẫu. PBFDAF cập nhật theo khối trong miền tần số bằng FFT, nhanh hơn nhiều, và chuẩn hóa bước học theo từng tần số nên hội tụ nhanh." |
| Tắt DTD thì sao? | "Khi nói đè, bộ lọc học nhầm giọng mình thành tiếng vọng, nên giọng mình bị méo hoặc nhỏ đi. Thầy có thể thử: tắt ô DTD rồi hai người cùng nói." |
| Tắt AEC mình có bị vọng không? | "Không. Tắt AEC ở máy em thì **người bên kia** bị vọng, vì tiếng của họ ra loa máy em, lọt vào mic em, rồi gửi ngược lại cho họ." |
| Vì sao ERLE lúc đầu thấp? | "Bộ lọc bắt đầu với `W = 0` nên cần 1–2 giây để học. Ngoài ra ERLE chỉ được tính khi bên kia nói, vì lúc đó mới có tiếng vọng." |
| Server có xử lý âm thanh không? | "Ở chế độ gọi Cloud Relay, Server chỉ chuyển tiếp gói tin. Mỗi máy tự khử vang trước khi gửi. Server chỉ chạy AEC ở Tab 1 và Tab 3 khi chọn chế độ Cloud." |
| Điện thoại dùng gì? | "Điện thoại dùng bộ khử vang có sẵn của hệ điều hành (iOS VoiceProcessingIO, Android AcousticEchoCanceler). Phần xử lý DSP bằng Python thì chạy trên Server." |
| Có kiểm thử không? | "Có. `pytest` cho lõi thuật toán, có cả test 'AEC không được bơm vang khi mic không có vang'. Desktop có 97 test chạy với giao diện ẩn (offscreen)." |

---

## 8. Mẹo khi mở code trước thầy

1. **Mở sẵn 3 tab:** [streaming_service.py](../aec_dsp_core/services/streaming_service.py) (thuật toán), [lan_call_media.py](../aec_desktop_app/services/lan_call_media.py) (nơi gọi thuật toán), [lan_call_view.py](../aec_desktop_app/views/lan_call_view.py) (nút bấm).
2. Khi thầy hỏi "bấm nút X chạy gì", đi theo thứ tự **View → Controller → Service → Lõi**, giống mục 3. Đây cũng là kiến trúc 4 tầng của app.
3. Dùng **Ctrl + bấm chuột** vào tên hàm để nhảy tới nơi định nghĩa, **Alt + ←** để quay lại.
4. Không cần đọc hết từng dòng. Chỉ vào **dòng chứa công thức**: `e_blk = d_blk - y_blk`, `grad_freq = norm_step * np.conj(X) * e_fft`, `return d_blk` khi tắt AEC. Rồi nói ý nghĩa của dòng đó.

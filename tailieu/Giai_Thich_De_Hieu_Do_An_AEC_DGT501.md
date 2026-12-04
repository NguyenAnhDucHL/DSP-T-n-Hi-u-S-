# Đồ án AEC — Giải thích dễ hiểu

Bản rút gọn bằng lời thường của đồ án khử tiếng vang. Ít công thức, nhiều ví dụ đời thường, đọc trong khoảng 10 phút.
Bản đầy đủ có công thức và số liệu: [Thuyet_Trinh_Tong_Quan_Do_An_AEC_DGT501.md](Thuyet_Trinh_Tong_Quan_Do_An_AEC_DGT501.md).

---

## 1. Chuyện gì xảy ra khi gọi bằng loa ngoài?

Bạn gọi cho Lan bằng loa ngoài của laptop.

1. Lan nói "Alo". Tiếng "Alo" phát ra **loa** máy bạn.
2. Tiếng đó dội vào tường, bàn, rồi **lọt vào micro** máy bạn.
3. Micro gửi mọi thứ nó nghe được về cho Lan, gồm cả tiếng "Alo" của chính Lan.
4. Lan nghe lại giọng mình **chậm nửa giây**: "…alo…alo".

Đó là **tiếng vọng (echo)**. Nó rất khó chịu, làm người ta nói vấp.

> **Khử tiếng vang (AEC)** là xóa tiếng của Lan ra khỏi micro của bạn **trước khi gửi đi**, nhưng vẫn giữ nguyên giọng bạn.

---

## 2. Ý tưởng: "biết trước để trừ đi"

Máy tính **biết chính xác** nó vừa phát gì ra loa: đó là tiếng của Lan. Việc còn lại là đoán xem tiếng đó **sau khi đi qua căn phòng** thì thành ra thế nào khi tới micro: nhỏ hơn bao nhiêu, trễ bao lâu, dội mấy lần.

**Ví dụ dễ hình dung:** bạn đứng trong hang và hét "A". Bạn biết mình vừa hét gì, nên nghe một lúc là đoán được tiếng vọng sẽ về sau bao lâu và nhỏ cỡ nào. Nếu có cái máy phát đúng tiếng vọng đó nhưng **ngược pha**, hai tiếng sẽ triệt tiêu nhau.

AEC làm đúng như vậy:

```
Tiếng micro thu được  −  Tiếng vọng đoán được  =  Tiếng sạch gửi đi
   (vọng + giọng bạn)       (bản sao tiếng vọng)        (chỉ còn giọng bạn)
```

Phần "đoán tiếng vọng" do một **bộ lọc thích nghi** làm. "Thích nghi" nghĩa là nó **tự học** và **tự sửa** liên tục. Đổi phòng, xoay laptop hay chỉnh âm lượng thì nó học lại.

---

## 3. Năm bước xử lý (giải thích bằng lời thường)

| Bước | Tên kỹ thuật | Làm gì | Ví dụ đời thường |
|---|---|---|---|
| 1 | Lọc thông cao 85 Hz | Bỏ tiếng ù rất trầm, vô ích | Lọc bớt tiếng quạt máy kêu "ùùù" trước khi nghe |
| 2 | Căn trễ | Đo xem tiếng từ loa mất bao lâu mới tới micro | Đếm "một, hai…" từ lúc thấy chớp đến lúc nghe sấm |
| 3 | Bộ lọc thích nghi (NLMS / PBFDAF) | Học cách căn phòng biến đổi tiếng loa, tạo bản sao tiếng vọng rồi trừ đi | Học thuộc tiếng vọng trong hang để "xóa" nó |
| 4 | Chống nói đè (DTD) | Khi **bạn đang nói**, tạm ngừng học | Đang có người khác nói thì đừng ghi chép, kẻo ghi nhầm |
| 5 | Hậu lọc (Wiener hoặc mạng nơ-ron) | Xóa nốt phần vọng còn sót do loa bị rè, méo | Dùng gôm tẩy nốt vết bút chì mờ còn sót |

Sau cùng, app đo **ERLE**: tiếng vọng đã giảm được bao nhiêu.

| ERLE | Cảm nhận |
|---|---|
| 0 dB | Không khử được gì |
| 10 dB | Tiếng vọng nhỏ đi rõ, còn nghe loáng thoáng |
| 20 dB | Gần như không nghe thấy |
| 30 dB trở lên | Không còn nghe thấy |

---

## 4. Hai thuật toán chính, so sánh đơn giản

| | NLMS | PBFDAF |
|---|---|---|
| Cách làm | Sửa từng mẫu âm thanh một | Chia thành từng khối 16 ms, xử lý bằng phép biến đổi Fourier (FFT) |
| Tốc độ | Chậm | Nhanh hơn khoảng **10 lần** |
| Dễ hiểu | Rất dễ, hay dùng để giảng dạy | Phức tạp hơn |
| Dùng ở đâu trong đồ án | Tab 1, để so sánh | Cuộc gọi thật (Tab 2, Tab 3) |

**Ví dụ:** NLMS như chép bài từng chữ một. PBFDAF như chụp ảnh cả đoạn rồi xử lý một lần.

---

## 5. Mạng nơ-ron nhỏ làm gì?

Bộ lọc thích nghi chỉ xóa tốt phần tiếng vọng "gọn gàng". Loa laptop thường **rè và méo**, nên vẫn còn sót một chút vọng.

Đồ án có một **mạng nơ-ron rất nhỏ** (khoảng 305 KB, nhỏ hơn một bức ảnh). Mạng này nhìn phổ âm thanh chia thành 32 dải tần, giống 32 phím đàn, rồi quyết định **mỗi dải nên vặn nhỏ bao nhiêu**. Dải nào toàn tiếng vọng thì vặn nhỏ; dải nào có giọng bạn thì giữ.

Nếu máy không chạy được mạng nơ-ron, app tự dùng cách cổ điển (**bộ lọc Wiener**) thay thế.

---

## 6. Hệ thống gồm những gì?

```
                    ┌──────────────────────────┐
                    │  MÁY CHỦ (Cloud Server)  │  ← chuyển tiếp cuộc gọi, xử lý AEC từ xa
                    └────────────┬─────────────┘
                                 │ Internet
          ┌──────────────────────┼──────────────────────┐
          │                      │                      │
   ┌──────┴──────┐        ┌──────┴──────┐        ┌──────┴──────┐
   │  DESKTOP    │        │  DESKTOP    │        │   MOBILE    │
   │ (Windows /  │ ◄────► │   khác      │        │ (Android /  │
   │   Mac)      │  LAN   │             │        │   iPhone)   │
   └─────────────┘        └─────────────┘        └─────────────┘
```

| Phần | Nói ngắn gọn |
|---|---|
| **Lõi thuật toán** (`aec_dsp_core`) | "Bộ não": chứa toàn bộ công thức khử vang. Dùng chung cho Desktop và Máy chủ |
| **Máy chủ** (`aec_dsp_backend`) | Cho các máy ở khác mạng gọi nhau (tối đa 8 người/phòng), và xử lý AEC cho điện thoại |
| **Ứng dụng Desktop** (`aec_desktop_app`) | Phần chính để demo: phòng thí nghiệm, gọi điện, đo đạc |
| **Ứng dụng Mobile** (`aec_mobile_app`) | Đầu bên kia của cuộc gọi; dùng bộ khử vang có sẵn trong chip điện thoại |

---

## 7. Ứng dụng Desktop có 4 tab

### Tab 1 — Phòng thí nghiệm
- Chọn âm thanh để thử:
  - **âm có sẵn**: giả lập một căn phòng có tiếng vọng;
  - **file WAV** của bạn;
  - **thu trực tiếp**: app phát ra loa rồi thu lại bằng micro.
- **Mới:** có thể **ghi âm giọng của chính bạn**. App phát lại giọng đó ra loa, thu tiếng vọng thật của căn phòng, rồi khử.
- Xem **4 biểu đồ**: dạng sóng, và "bức ảnh nhiệt" của âm thanh (spectrogram) **trước** và **sau** khi khử. Vùng tiếng vọng tối hẳn đi là thành công.
- Bấm nghe so sánh **trước** và **sau**; xuất ra file WAV.

### Tab 2 — Gọi điện
- Gọi Desktop với điện thoại hoặc Desktop khác: cùng Wi-Fi (**LAN**) hoặc khác mạng (**Cloud**, tối đa 8 người).
- **Công tắc AEC**: bật/tắt ngay trong lúc gọi để mọi người nghe rõ khác biệt.
- Hiện **AEC của mình** và **AEC của người bên kia**, kèm câu giải thích ai sẽ nghe tiếng vọng.
- Có video, lưới tối đa 8 ô, thông báo khi có người vào hoặc rời phòng.

### Tab 3 — Xử lý liên tục
- Nói vào micro và nghe ngay kết quả đã khử, mỗi 16 ms một lần.

### Tab 4 — Kiểm tra micro và loa
- Thử micro và loa có chạy không, đo xem tiếng từ loa tới micro mất bao lâu. Nên làm trước khi demo.

---

## 8. Bật / tắt AEC thì ai nghe thấy tiếng vọng?

> **Nhớ một câu:** máy nào **tắt** AEC thì **người khác** nghe thấy tiếng vọng, chứ không phải chủ máy đó.

Vì sao? Tiếng vọng sinh ra ở máy tắt AEC: micro của máy đó gửi trả tiếng của người khác về cho chính họ.

**Gọi 2 người (Bạn và Lan):**

| Bạn | Lan | Bạn nghe | Lan nghe |
|---|---|---|---|
| Bật | Bật | Sạch ✅ | Sạch ✅ |
| **Tắt** | Bật | Sạch ✅ | **Nghe lại giọng mình** ❌ |
| Bật | **Tắt** | **Nghe lại giọng mình** ❌ | Sạch ✅ |
| Tắt | Tắt | Vọng ❌ | Vọng ❌. Loa to có thể **rít, hú** |

**Gọi nhiều người:** chỉ cần **1 máy tắt** AEC là **cả phòng** bị ảnh hưởng. Mọi người khác nghe lại giọng mình, và nghe tiếng người khác bị **đúp** thành hai lần. Càng nhiều máy tắt thì càng nhiều lớp vọng.

**Mẹo:** đeo **tai nghe** thì gần như không có tiếng vọng, vì tiếng không lọt từ loa ra micro.

---

## 9. Những tình huống "đời thật" đã xử lý

| Tình huống | App làm gì |
|---|---|
| Mạng chập chờn vài giây | Chờ tới 10 giây, không đá bạn ra khỏi cuộc gọi |
| Mất mạng hẳn | Tự vào lại phòng khi có mạng (thử trong khoảng 1 phút) |
| Tắt AEC rồi bật lại | Khử lại ngay, không phải học lại từ đầu |
| Micro laptop có sẵn "tính năng khử vang" riêng làm AEC bị rối | App tự phát hiện: nếu khử mà tiếng **to hơn** thì gửi tiếng gốc, rồi học lại. **Bật AEC không bao giờ tệ hơn tắt** |
| Dòng chữ trạng thái nhảy liên tục | Giữ ổn định, chỉ đổi khi tình trạng thật sự thay đổi |

---

## 10. Kết quả (nói ngắn)

- Trên âm thanh mẫu khó (có cả nói đè): tiếng vọng giảm khoảng **14 dB**, tức nhỏ đi khoảng 5 lần.
- Trong phòng mô phỏng "sạch": giảm khoảng **40 dB**, không còn nghe thấy.
- Xử lý một khối 16 ms chỉ mất khoảng **0,2 ms**: còn dư rất nhiều sức, chạy thời gian thực thoải mái.
- PBFDAF nhanh hơn NLMS khoảng **10 lần**.
- Có hơn **120 bài kiểm thử tự động** chạy mỗi khi sửa code.

---

## 11. Demo 5 phút (bản ngắn)

1. **Tab 1** → âm có sẵn → chỉ 2 biểu đồ spectrogram: *"Sau khi khử, vùng tiếng vọng tối đi, giọng nói vẫn còn."*
2. **Tab 1** → *Giọng của tôi* → ghi âm → *Phát & Thu Live* → bấm **Nghe Mic** rồi **Nghe Sau AEC**: *"Đây là tiếng vọng thật trong phòng này, và đây là sau khi khử."*
3. **Tab 2** → gọi điện thoại, cả hai bật AEC: *"Nghe rất sạch."*
4. Desktop **tắt AEC** → người cầm điện thoại nghe lại giọng mình → **bật lại** → hết ngay: *"Máy nào tắt thì người bên kia chịu."*
5. Kết: *"Một lõi thuật toán dùng chung cho Desktop, máy chủ và điện thoại; kiểm thử tự động mỗi lần sửa."*

---

## 12. Từ điển nhanh

| Từ | Nghĩa dễ hiểu |
|---|---|
| **AEC** | Khử tiếng vang / tiếng vọng |
| **Tiếng vọng (echo)** | Nghe lại giọng mình bị trễ |
| **Bộ lọc thích nghi** | Bộ phận tự học cách căn phòng làm biến đổi âm thanh |
| **NLMS, PBFDAF** | Hai cách "tự học" đó; PBFDAF nhanh hơn |
| **DTD (chống nói đè)** | Phát hiện lúc hai người cùng nói để tạm ngừng học |
| **Hậu lọc (Wiener / Neural)** | Bước "tẩy nốt" phần vọng còn sót |
| **FFT** | Phép toán tách âm thanh thành các tần số (trầm, bổng) |
| **Spectrogram** | "Ảnh nhiệt" của âm thanh: trục ngang là thời gian, trục dọc là tần số, màu sáng là to |
| **ERLE (dB)** | Điểm số: tiếng vọng giảm được bao nhiêu; càng cao càng tốt |
| **16 ms** | Mỗi lần app xử lý một mẩu âm thanh dài 16 phần nghìn giây |
| **LAN / Cloud** | Gọi trong cùng mạng Wi-Fi / gọi qua máy chủ Internet |
| **Mobile thin client** | Điện thoại không tự chạy thuật toán, nhờ chip có sẵn và máy chủ |

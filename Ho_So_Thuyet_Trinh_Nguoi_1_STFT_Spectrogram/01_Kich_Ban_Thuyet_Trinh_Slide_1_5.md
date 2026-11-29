# KỊCH BẢN THUYẾT TRÌNH CHI TIẾT SLIDE 1 – 9

**Tài liệu thuyết trình:** `Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx` (phiên bản 17 slide)  
**Bài báo gốc:** *UAV Thrust Model Identification Using Spectrogram Analysis* (Pizetta, Brandão, Sarcinelli-Filho – MDPI Automation, 2021)  
**Phạm vi thuyết minh:** Slide 1 đến Slide 9 (Mở đầu, Bài toán, Mô hình vật lý, Xu hướng & Ứng dụng, Nền tảng STFT – Spectrogram – Quy đổi RPM)  
**Thời lượng gợi ý:** 11 – 13 phút  

---

## TỔNG QUAN MẠCH TRÌNH BÀY (SLIDE 1 – 9)

Từ Slide 1 đến Slide 9, bạn đảm nhiệm việc **dẫn dắt toàn bộ câu chuyện từ thực tế vật lý đến công cụ xử lý tín hiệu số (DSP)**:
1. **Slide 1 – 3 (Đặt bài toán):** Tại sao phải đo tốc độ cánh quạt UAV từ xa chỉ bằng 1 micro, khi máy bay khóa kín dữ liệu và gắn cảm biến trực tiếp lại tốn kém/nguy hiểm?
2. **Slide 4 – 5 (Mô hình vật lý):** Bài báo xử lý đúng **Khối 2** (từ tốc độ `ωᵢ` ra lực đẩy `fᵢ`), và khi bay lơ lửng đứng yên, bài toán quy về đo tốc độ chung `ω₀` để suy ra hệ số lực đẩy `Cf`.
3. **Slide 6 – 7 (Mở rộng công nghệ & ứng dụng):** Đặt bài báo 2021 vào bức tranh 2024–2026 (CNN-Conformer, mảng MEMS, Edge AI, hợp nhất đa cảm biến) và 3 ứng dụng thực tế (PHM, UAV nông nghiệp/giao hàng, Counter-UAS).
4. **Slide 8 – 9 (Cơ sở Xử lý tín hiệu số):** Giải thích rõ bản chất STFT (`N = 4096` là số mẫu mỗi cửa sổ chứ không phải tần số), Spectrogram `S[m, k]`, công thức đổi tần số âm thanh `ζ` sang tốc độ vòng quay `RPM` và lợi ích của việc dùng đa hài `H1, H2, H3` trước khi bàn giao sang phần dữ liệu thực nghiệm (Slide 10).

---

## PHÂN BỔ THỜI GIAN GỢI Ý (11 – 13 PHÚT)

| Slide | Tiêu đề chính trên slide | Thời lượng | Ý chốt phải nói rõ |
|---|---|---|---|
| **Slide 1** | Nhận dạng lực đẩy UAV bằng Spectrogram | **1 phút** | Tên đề tài, nhóm tác giả, mục tiêu đo từ xa không cần cảm biến lực, quy trình 5 bước. |
| **Slide 2** | Vì sao cần biết tốc độ rotor? | **1.5 phút** | `ωᵢ` là biến trung gian sống còn; AR.Drone 2.0 là hệ đóng; gắn cảm biến trực tiếp đắt, cản gió, nguy hiểm (~3.600–3.820 rpm). |
| **Slide 3** | Từ cảm biến tiếp xúc đến nhận dạng bằng âm học | **1.5 phút** | 4 hướng nghiên cứu `[1]–[22]`; khác biệt với Passow et al. (2012) `[17]`: bay lơ lửng tự do, 1 micro cố định, STFT cổ điển. |
| **Slide 4** | Mô hình UAV 4 cánh quạt: bài báo xử lý khối nào? | **1.5 phút** | Liên kết Hình trái (`gx, gy, gz`, `sx, sy, sz`, `bx, by, bz`, `f₁…f₄`) và Hình phải (4 khối nối tiếp) → chỉ xử lý **Khối 2**. |
| **Slide 5** | Mô hình lực đẩy và điều kiện bay treo | **1.5 phút** | `fᵢ = Cf · ωᵢ²`; bay lơ lửng `m·g ≈ 4 · Cf · ω₀²` suy ra `Cf`; kiểm chứng chéo `ω₀ ∝ √m`. |
| **Slide 6** | Công nghệ mới nhất: Từ STFT cổ điển đến AI âm học | **1.5 phút** | Xu hướng 2024–2026: CNN-Conformer (>98% SNR thấp), mảng MEMS + PCEN, Physical/Edge AI, ACINT & Sensor Fusion. |
| **Slide 7** | Ứng dụng thực tế và hướng nghiên cứu tiếp theo | **1 phút** | 3 ứng dụng: PHM (bảo trì dự đoán), điều khiển thích nghi tải trọng (TinyML), giám sát UAV thụ động (Counter-UAS). |
| **Slide 8** | STFT và spectrogram: `N = 4096` có nghĩa gì? | **1.5 phút** | `X[m, k]` & `S[m, k]`; `N = 4096` là số mẫu/cửa sổ; cửa sổ trượt chồng lấp; ví dụ `fₛ = 44,1 kHz` (`Δf ≈ 10,8 Hz`, `Δt ≈ 93 ms`). |
| **Slide 9** | Từ tần số âm thanh đến tốc độ rotor | **1.5 phút** | Công thức `RPM = 60ζ / (b·r)` (`b = 8`, `r = 8,625`); ví dụ `3610 rpm → 4152 Hz`; dùng `H1, H2, H3` tăng quan sát chống nhiễu. |
| **Chuyển giao** | Bàn giao sang Slide 10 | **15 giây** | Chuyển mượt sang phần thu thập dữ liệu thực nghiệm (3 mức tải, 15 lần bay, chia đoạn & lọc). |

---

## KỊCH BẢN CHI TIẾT TỪNG SLIDE (SLIDE 1 – 9)

---

### SLIDE 1: `Nhận dạng lực đẩy UAV bằng Spectrogram`

#### 1. Nội dung chính trên slide
* **Phụ đề:** Tính tốc độ cánh quạt (`ω`) và hệ số lực đẩy qua tiếng UAV bay lơ lửng — không cần gắn cảm biến.
* **Nhóm tác giả:** Pizetta · Brandão · Sarcinelli-Filho (Brazil), công bố trên *Automation* (MDPI), 2021, 2(3), 141–152.
* **Khung tóm tắt phạm vi Phần 1 (Slide 1–7):**
  * **Mục tiêu:** Tìm hệ số lực đẩy cánh quạt (mô hình mức thấp) cho UAV đóng kín mà không cần cảm biến lực.
  * **Quy trình:** Thu âm bằng 1 micro → STFT / Spectrogram → `ζ` → `ω₀` → Lực đẩy `fᵢ`.

#### 2. Lời thoại thuyết trình (~ 1 phút)
> *"Kính thưa Thầy và các bạn, hôm nay nhóm em xin báo cáo bài nghiên cứu môn Xử lý tín hiệu số có tiêu đề: **'Nhận dạng lực đẩy UAV bằng Spectrogram'** của nhóm tác giả Pizetta, Brandão và Sarcinelli-Filho (Brazil), đăng trên tạp chí Automation năm 2021.*
>
> *Ý tưởng cốt lõi của bài báo rất gần gũi: thay vì gắn các cảm biến đo lực hay cảm biến tốc độ lên máy bay, tác giả chỉ đặt một chiếc micro thu tiếng ồn khi UAV bay lơ lửng tại chỗ, đưa qua biến đổi STFT và biểu đồ Spectrogram để tính ra tốc độ quay cánh quạt (`ω`), từ đó suy ra hệ số lực đẩy.*
>
> *Em xin phép trình bày từ Slide 1 đến Slide 9, đi lần lượt từ bài toán thực tế, mô hình vật lý, các hướng công nghệ mở rộng cho tới phần nền tảng xử lý tín hiệu số STFT và Spectrogram."*

---

### SLIDE 2: `Vì sao cần biết tốc độ rotor?`

#### 1. Nội dung chính trên slide
* **1. Biến trung gian của mô hình:** Tốc độ góc `ωᵢ` (`i = 1…4`, ứng với 4 rotor của quadrotor) nối lệnh điều khiển (`PD nội, ESC`) với lực đẩy `fᵢ` và mô-men tải `τᵢ`.
* **2. UAV thương mại là hệ “đóng”:** AR.Drone 2.0 chỉ xuất dữ liệu `IMU` (cảm biến quán tính), siêu âm và camera qua bộ lọc Kalman để đo độ cao/tư thế — **không trả về tốc độ quay 4 rotor**.
* **3. Hạn chế khi gắn cảm biến đo trực tiếp:** Cảm biến lực thường dùng cho tay máy robot (ít phòng lab có); gắn `encoder`, `Hall` hay `tachometer quang` lại tốn kém, cản gió và **nguy hiểm gần cánh quay (`~3.600–3.820 rpm`)**.
* **Câu hỏi chân slide:** Chỉ dùng 1 micro thu tiếng cánh quạt khi UAV bay lơ lửng, có tính được tốc độ quay (`ω`) và lực đẩy (`f`) mà không cần gắn cảm biến? → **Được:** Âm thanh (STFT/Spectrogram) → tốc độ `ω₀` → cân bằng lực → hệ số lực đẩy.

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Sang Slide 2, câu hỏi đặt ra là: tại sao chúng ta lại phải tìm cách đo tốc độ quay của cánh quạt (`rotor`)?*
>
> *Có 3 lý do thực tế như trên slide:*
> * *Thứ nhất, tốc độ góc `ωᵢ` của 4 rotor là biến trung gian bắt buộc: nó nối giữa lệnh điều khiển điện tử với lực đẩy `fᵢ` nâng máy bay và mô-men tải `τᵢ` trên từng trục quay. Thiếu `ωᵢ`, ta không thể hoàn thiện mô hình điều khiển mức thấp.*
> * *Thứ hai, UAV thương mại như chiếc Parrot AR.Drone 2.0 là một hệ đóng kín. Máy bay chỉ gửi về dữ liệu từ cảm biến quán tính `IMU`, cảm biến siêu âm và camera để ước lượng tư thế, độ cao của thân máy bay — chứ hãng khóa kín, không trả về tốc độ quay của 4 cánh quạt.*
> * *Thứ ba, việc gắn cảm biến đo trực tiếp gặp nhiều rào cản: cảm biến đo lực chuyên dụng vốn thường dùng cho tay máy robot công nghiệp, nhiều phòng thí nghiệm không có sẵn. Còn nếu tự gắn bộ đếm vòng quay như encoder, cảm biến Hall hay chiếu tachometer quang lại làm tốn kém, cản luồng gió khí động và rất nguy hiểm khi phải thao tác sát cánh quạt quay ở tốc độ `3.600` đến hơn `3.800 vòng/phút` — tương đương hơn 60 vòng mỗi giây.*
>
> *Từ nút thắt đó, bài báo đặt ra câu hỏi ở khung xanh bên dưới: liệu có thể đứng từ xa thu tiếng cánh quạt chỉ bằng **1 chiếc micro** để suy ra tốc độ `ω` và lực đẩy hay không? Câu trả lời là **có**, thông qua STFT, Spectrogram và phương trình cân bằng lực."*

---

### SLIDE 3: `Từ cảm biến tiếp xúc đến nhận dạng bằng âm học`

#### 1. Nội dung chính trên slide
* **4 nhóm tài liệu tham khảo `[1]–[22]`:**
  * `[1],[2],[18]–[22]`: Mô hình hóa & điều khiển 4 khối; xấp xỉ `fᵢ` tỉ lệ với `ωᵢ²`; nhận dạng hộp xám.
  * `[6]–[8]`: Đo tốc độ motor bằng encoder quang, cảm biến Hall, hoặc rung động + order tracking (vẫn là đo tiếp xúc/gắn lên phần cứng).
  * `[9]–[12]`: Dùng âm học và hiệu ứng Doppler / micro-Doppler để phát hiện, phân loại UAV, ước lượng độ cao, vận tốc bay và RPM từ xa.
  * `[13]–[16]`: Mảng nhiều micro gắn trên UAV giúp định vị hướng âm để cứu nạn (`search & rescue`), tránh va chạm bầy đàn; kết hợp khử ồn motor & mạng nơ-ron (`DNN`).
* **Công trình gần nhất `[17]` (Passow et al., 2012):** Gắn cố định trực thăng Flyper lên bệ đỡ, dùng mảng nhiều micro, xử lý bằng giải thuật di truyền + mạng nơ-ron.
* **Khoảng trống của bài báo:** Cho UAV bay lơ lửng tự do ở độ cao `1 m`, chỉ dùng **1 micro cố định**, lọc thông dải + STFT + thống kê (không cần huấn luyện AI phức tạp).

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Trên Slide 3 là bức tranh 22 công trình liên quan mà tác giả tổng hợp thành 4 hướng chính:*
> * *Nhóm 1 xây dựng mô hình toán 4 khối và điều khiển quadrotor.*
> * *Nhóm 2 đo tốc độ motor trực tiếp bằng encoder, cảm biến Hall hoặc phân tích rung động.*
> * *Nhóm 3 dùng âm thanh và hiệu ứng Doppler — tức sự thay đổi cao độ âm thanh khi UAV bay lại gần hay ra xa — để phát hiện và ước lượng vận tốc, số vòng quay RPM từ xa.*
> * *Nhóm 4 gắn hẳn một mảng gồm nhiều micro lên UAV để định vị hướng âm thanh phục vụ tìm kiếm cứu nạn, tránh va chạm giữa bầy đàn UAV, kết hợp lọc ồn motor bằng mạng nơ-ron `DNN`.*
>
> *Nhìn sang cột xanh bên phải, công trình gần nhất là của **Passow et al. (2012)** — tài liệu `[17]` — nhưng họ phải gá cố định máy bay lên bệ đỡ, dùng nhiều micro và chạy mạng nơ-ron kết hợp giải thuật di truyền.*
>
> *Vì vậy, khoảng trống mà bài báo năm 2021 này giải quyết rất gọn nhẹ: để UAV **bay lơ lửng tự do** ở độ cao khoảng `1 mét`, chỉ đặt **1 chiếc micro cố định** thu âm, rồi dùng thuật toán kinh điển của môn mình là **lọc thông dải + STFT + thống kê**, hoàn toàn không cần huấn luyện AI."*

---

### SLIDE 4: `Mô hình UAV 4 cánh quạt: bài báo xử lý khối nào?`

#### 1. Nội dung chính trên slide
* **Dòng dẫn dưới tiêu đề:** Hình trái vẽ UAV trong không gian 3D (hệ trục & 4 lực `f₁…f₄`); hình phải là chuỗi 4 khối tính toán — **bài báo chỉ xử lý Khối 2**.
* **Hình trái (`Figure 1`):**
  * `x, y, z`: ký hiệu 3 trục tọa độ không gian (trước–sau, trái–phải, lên–xuống).
  * `ᵍx, ᵍy, ᵍz` (`ground`): hệ trục cố định dưới mặt đất (góc dưới trái).
  * `ˢx, ˢy, ˢz` (`spatial`): hệ trục đi theo UAV nhưng luôn giữ thẳng đứng.
  * `ᵇx, ᵇy, ᵇz` (`body`): hệ trục gắn vào thân UAV nên nghiêng theo máy bay.
  * `f₁…f₄`: 4 lực đẩy của 4 cánh quạt — chính là đầu ra của Khối 2 bên phải.
* **Hình phải (`Figure 2`):**
  * Mức thấp (`Low-level`): **1. Actuator Dynamics** (`u → ω₁…ω₄`) → **2. Rotary-wing Dynamics — Trọng tâm** (`ωᵢ → fᵢ & τᵢ`).
  * Mức cao (`High-level`): **3. Force & Torque Gen.** (`f₁…f₄ → lực f & mô-men τ 3D`) → **4. Rigid Body Dynamics** (Euler–Lagrange 6-DoF).

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Sang Slide 4 để xác định chính xác bài báo đang giải quyết phần nào trong mô hình UAV.*
>
> *Ở hình bên trái là mô hình 3D ngoài thực tế với 3 bộ trục tọa độ: bộ `ᵍx, ᵍy, ᵍz` đứng cố định dưới mặt đất, bộ `ˢx, ˢy, ˢz` trượt theo máy bay nhưng luôn thẳng đứng, và bộ `ᵇx, ᵇy, ᵇz` gắn chặt nên nghiêng theo thân máy bay; cùng 4 mũi tên đen `f₁` đến `f₄` là lực đẩy hướng vuông góc lên khỏi 4 cánh quạt.*
>
> *Toàn bộ quá trình từ lúc ta gửi lệnh điều khiển đến lúc chiếc UAV dịch chuyển ngoài không trung được biểu diễn thành **chuỗi 4 khối tính toán ở hình bên phải**:*
> * *Khối 1 biến lệnh điều khiển `u` thành tốc độ quay `ω₁…ω₄` của 4 motor.*
> * *Khối 2 biến tốc độ quay `ωᵢ` thành lực đẩy `fᵢ` và mô-men tải `τᵢ`.*
> * *Khối 3 và Khối 4 gộp 4 lực đó lại theo công thức vật lý 6 bậc tự do để ra quỹ đạo bay.*
>
> *Trong 4 khối này, Khối 3 và 4 là phương trình cơ học chuẩn đã biết, còn Khối 1 nằm sâu trong phần mềm khóa kín. Vì vậy, **bài báo chỉ tập trung xử lý đúng Khối số 2**: dùng Spectrogram đo tốc độ quay `ωᵢ` lúc UAV bay lơ lửng để suy ra hệ số lực đẩy nối sang `fᵢ`."*

---

### SLIDE 5: `Mô hình lực đẩy và điều kiện bay treo`

#### 1. Nội dung chính trên slide
* **Động học cánh quay (Eq. 1–2):**
  ```text
  fᵢ = Cf · ωᵢ²          τₗᵢ = Cτ · ωᵢ²
  ```
  * `fᵢ`: lực đẩy do rotor thứ `i` (`i = 1…4`) sinh ra.
  * `τₗᵢ`: mô-men tải cản trục quay của rotor thứ `i` (bài báo bỏ qua việc ước lượng `Cτ` vì thiếu cảm biến đo mô-men xoắn).
  * `Cf`: hệ số lực đẩy — hằng số khí động phụ thuộc số cánh, độ rộng và hình dạng cánh, bán kính trong/ngoài dòng khí và mật độ không khí (ổn định khi bay thấp).
* **Điều kiện cân bằng khi bay treo / bay lơ lửng (`hovering` ở độ cao `1 m`):**
  ```text
  m · g = Σ (Cf · ωᵢ²)  [i chạy từ 1 đến 4]  ≈  4 · Cf · ω₀²
  ⇒  Cf = (m · g) / (4 · ω₀²)
  ```
  * `m`: tổng khối lượng UAV (thử 3 mức tải: `413 g → 444 g → 462 g`).
  * `g`: gia tốc trọng trường.
  * `ω₀`: tốc độ quay xấp xỉ chung khi 4 rotor quay gần đồng tốc (`ω₁ ≈ … ≈ ω₄ ≈ ω₀`).
* **Hệ quả kiểm chứng:** `ω₀` tỉ lệ thuận với căn bậc hai của khối lượng (`ω₀ ∝ √m`, kiểm chứng chéo tại Slide 15).
* **Cầu nối:** Âm thanh (`ζ`) → Tốc độ (`ω₀`) → Lực đẩy (`fᵢ`).

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Slide 5 trình bày công thức vật lý nối từ tốc độ quay sang lực đẩy.*
>
> *Bên trái là định luật khí động cánh quay: lực đẩy `fᵢ` tỉ lệ với bình phương tốc độ quay `ωᵢ²` qua hằng số lực đẩy `Cf` (còn hệ số mô-men `Cτ` bài báo không ước lượng vì không có thiết bị đo mô-men xoắn). Hằng số `Cf` phụ thuộc vào hình dáng cánh quạt và mật độ không khí, nên khá ổn định khi bay thấp trong nhà.*
>
> *Vậy làm sao tìm được `Cf` mà không cần gắn cân lực? Tác giả lợi dụng **trạng thái bay lơ lửng đứng yên (`hovering`) ở độ cao khoảng `1 m`** ở khung xanh bên phải. Khi đứng yên lơ lửng, gia tốc thẳng đứng bằng 0, tức tổng lực đẩy của 4 cánh quạt hướng lên cân bằng đúng bằng trọng lực `m·g` kéo xuống. Lúc này 4 cánh quay gần đồng tốc xấp xỉ `ω₀`, nên ta rút gọn được thành `m·g ≈ 4 · Cf · ω₀²`, suy ra ngay `Cf = (m·g) / (4 · ω₀²)`.*
>
> *Khối lượng `m` cân trước dễ dàng (`413 g`, `444 g`, `462 g`), `g` đã biết — nên mọi việc quy về việc dùng âm thanh tìm `ω₀`. Đồng thời từ công thức này ta có phép kiểm tra chéo rất hay: khi tăng tải lên, tốc độ quay `ω₀` bắt buộc phải tăng tỉ lệ thuận với căn bậc hai của khối lượng `m`."*

---

### SLIDE 6: `Công nghệ mới nhất: Từ STFT cổ điển đến AI âm học`

#### 1. Nội dung chính trên slide *(Mở rộng xu hướng 2024–2026 ngoài bài báo gốc)*
1. **Ô 01 — Kiến trúc phổ 2024–2026 (`CNN → Transformer & Conformer`):**
   * **Thay thế cách dò đỉnh thủ công:** Dùng CNN tìm các vạch tần số trên spectrogram kết hợp theo dõi chuỗi thời gian (`Self-Attention`).
   * **Hiệu quả thực tế:** Mô hình `CNN-Conformer` đạt độ chính xác `>98%` ngay cả khi nhiễu nền lớn (`SNR` thấp).
2. **Ô 02 — Phần cứng & tiền xử lý âm học (`Mảng MEMS, Beamforming & PCEN`):**
   * Mảng micro `MEMS` xoắn ốc khắc phục giới hạn 1 micro — định hướng nguồn âm và tách riêng từng rotor.
   * Chuẩn hóa `PCEN` (*Per-Channel Energy Normalization*) tự động triệt nhiễu gió/động cơ không dừng tốt hơn log-mel.
3. **Ô 03 — Tối giản cảm biến (`Physical AI & Edge AI — Tesla / SpaceX`):**
   * **Hội tụ AI và vật lý:** Kết hợp mô hình động học chuẩn với mạng nơ-ron chạy tại biên (`Edge AI`, `SWaP-C` thấp).
   * **Suy luận gián tiếp:** Giảm phụ thuộc cảm biến cơ học/lực đắt tiền bằng phân tích tín hiệu sẵn có theo thời gian thực.
4. **Ô 04 — An ninh tự hành (`Hợp nhất đa cảm biến — Founders Fund / Anduril`):**
   * **Âm học thụ động (`ACINT`):** Không phát xạ sóng, hoạt động ổn định cả khi UAV bị gây nhiễu `RF/GPS` (*dark flights*).
   * **Sensor Fusion:** Gộp luồng `Spectrogram âm học + Radar + EO/IR + IMU` trong nền tảng điều hành hợp nhất (`Lattice OS`).

#### 2. Giải thích chi tiết từng khối & thuật ngữ cho người chưa biết

* **Transformer là gì? Vì sao không chỉ dùng cho chữ (text) như ChatGPT?**
  * Trong ChatGPT (xử lý văn bản), đầu vào là **chuỗi các từ**, Transformer dùng nhánh sinh chữ (*Decoder*) để **đoán ra token/từ tiếp theo**.
  * Còn bản chất cốt lõi của Transformer chỉ là **"cỗ máy đọc chuỗi"**: miễn dữ liệu cắt được thành các mảnh nối tiếp nhau là nó xử lý được. Với âm thanh UAV, bức ảnh **Spectrogram** được cắt dọc theo thời gian thành từng lát ngắn (`cửa sổ 1, 2, 3...`) — mỗi lát cắt chính là **1 "token âm thanh"**. Nhánh đọc hiểu (*Encoder*) của Transformer dùng cơ chế **Self-Attention (tự chú ý)** để đối chiếu xem vạch tần số ở giây đầu, giây giữa và giây cuối có liên tục ăn khớp nhau không, từ đó chốt nhãn/tốc độ UAV (chứ không sinh ra âm thanh mới).

* **CNN–Conformer là mô hình gì? (Ô 01)**
  * Chữ **`Conformer`** là tên ghép của ***Con***volution (`CNN`) + Trans***former***. Đây là kiến trúc AI lai ghép 2 thế mạnh:
    1. **Nửa CNN ("soi gần từng chi tiết"):** Nhìn cục bộ trên bức ảnh Spectrogram để phát hiện rõ các đường vạch tần số cánh quạt, không bị nhiễu lốm đốm đánh lừa như cách bắt 1 điểm đỉnh cao nhất thủ công.
    2. **Nửa Transformer / Self-Attention ("nhìn xa theo thời gian"):** Kết nối chuỗi lát cắt dài để bám theo diễn biến liên tục của tiếng cánh quạt (phân biệt với tiếng gió giật thoáng qua).
  * **`SNR` thấp là gì?** *Signal-to-Noise Ratio* (tỉ lệ tín hiệu trên nhiễu) thấp nghĩa là môi trường có tiếng ồn nền rất to so với tiếng UAV, nhưng `CNN-Conformer` vẫn đạt độ chính xác phân loại `>98%`.

* **Mảng MEMS, Beamforming & PCEN là gì? (Ô 02)**
  * **Mảng micro `MEMS` xoắn ốc:** `MEMS` là loại micro chip siêu nhỏ (giống trong điện thoại). Xếp nhiều cái thành vòng xoắn ốc tạo thành "nhiều đôi tai", khắc phục nhược điểm của 1 micro là không đoán được hướng.
  * **Beamforming (tạo chùm thu âm):** Gom tín hiệu từ các micro lệch nhau vài phần nghìn giây để "hướng tai nghe" về đúng phía máy bay đang bay và tách riêng tiếng từng cánh quạt.
  * **Chuẩn hóa `PCEN`:** Là bộ lọc tự động nén tiếng gió thổi ù ù hay tiếng động cơ nền biến thiên thất thường (*không dừng*), giúp vạch tần số cánh quạt nổi bật rõ hơn cách chuẩn hóa `log-mel` truyền thống.

* **Physical AI, Edge AI và SWaP-C thấp là gì? (Ô 03)**
  * **Physical AI:** Thay vì để AI tự mò từ đầu, người ta nhúng thẳng các quy luật vật lý (như mối liên hệ lực đẩy với tốc độ quay `ω²`) vào cùng mạng AI để dự đoán chính xác và ít tốn dữ liệu hơn.
  * **Edge AI & `SWaP-C` thấp:** Chạy AI trực tiếp trên mạch xử lý nhỏ gọn gắn tại biên (ngay trên drone hoặc trạm thu nhỏ) mà không cần gửi về máy chủ đám mây. `SWaP-C` viết tắt của **Size, Weight, Power, and Cost** (kích thước nhỏ, khối lượng nhẹ, tốn ít điện, giá rẻ).

* **ACINT, dark flights, EO/IR và Sensor Fusion là gì? (Ô 04)**
  * **Âm học thụ động (`ACINT`):** Chỉ "nghe lén" tiếng cánh quạt phát ra chứ không phát sóng radar đi dò, nên đối phương rất khó phát hiện vị trí trạm thu.
  * **`Dark flights` & gây nhiễu `RF/GPS`:** Chỉ những chuyến bay không phát sóng điều khiển vô tuyến (`RF`) hoặc bay trong vùng bị phá sóng định vị (`GPS`). Dù tắt sóng, cánh quạt vẫn quay và phát ra âm thanh nên vẫn bị micro bắt được.
  * **Sensor Fusion (`Radar + EO/IR + IMU + Spectrogram`):** Gộp dữ liệu từ nhiều mắt thần cùng lúc: Spectrogram âm thanh nghe phát hiện từ xa hoặc khuất tầm nhìn, Radar đo khoảng cách, camera quang học/hồng ngoại (`EO/IR`) nhìn hình ảnh ngày/đêm, và `IMU` ổn định góc quay — tất cả đổ về một nền tảng điều hành chung (như `Lattice OS`).

#### 3. Lời thoại thuyết trình mẫu (~ 1.5 phút)
> *"Trước khi đi sâu vào kỹ thuật STFT của bài báo gốc, Slide 6 và Slide 7 là phần nhóm em mở rộng để nhìn xem từ nền tảng năm 2021, xu hướng công nghệ âm học UAV giai đoạn 2024–2026 đang đi tới đâu.*
>
> *Slide 6 tóm tắt 4 bước tiến lớn:*
> * *Thứ nhất ở **Ô 01 về kiến trúc AI**: thay cho cách bắt đỉnh thủ công dễ nhầm khi gặp ồn, người ta dùng mô hình lai **CNN–Conformer**. Ở đây, **CNN** đóng vai trò soi từng vùng nhỏ trên bức ảnh Spectrogram để tìm các vạch tần số cánh quạt, còn nhánh **Transformer** biến từng lát cắt thời gian thành chuỗi dữ liệu để cơ chế **Self-Attention** theo dõi xuyên suốt đoạn âm thanh dài — giúp nhận dạng chính xác trên `98%` ngay cả khi tiếng ồn nền rất lớn.*
> * *Thứ hai ở **Ô 02 về phần cứng**: chuyển từ 1 micro sang **mảng micro MEMS hình xoắn ốc** kết hợp **beamforming** để định hướng và tách từng cánh quạt, đi kèm bộ chuẩn hóa **PCEN** giúp triệt nhiễu gió hiệu quả hơn.*
> * *Thứ ba ở **Ô 03 về tối giản cảm biến**: xu hướng **Physical AI & Edge AI** kết hợp mô hình động học vật lý chuẩn với mạng nơ-ron siêu gọn chạy ngay tại biên, suy luận gián tiếp lực đẩy mà không cần gắn thêm cảm biến nặng hay đắt tiền.*
> * *Và thứ tư ở **Ô 04 trong an ninh tự hành**: dùng âm học thụ động không phát sóng để bắt các chuyến bay tắt sóng điều khiển (`dark flights`), sau đó hợp nhất luồng Spectrogram âm thanh cùng Radar và camera hồng ngoại trong một hệ thống chung."*

---

### SLIDE 7: `Ứng dụng thực tế và hướng nghiên cứu tiếp theo`

#### 1. Nội dung chính trên slide
1. **Ứng dụng 1 — PHM (Chẩn đoán lỗi & Bảo trì dự đoán):** Cánh quạt nứt/mẻ hoặc bạc đạn motor mòn tạo ra các dải biên bất thường (*sidebands*) trên spectrogram trước khi gặp sự cố; kiểm tra nhanh ngay tại bãi bay không cần tháo rời motor (hỗ trợ bay đường dài BVLOS).
2. **Ứng dụng 2 — Adaptive Control (UAV giao hàng & Nông nghiệp):** Khi gắn thêm hàng hoặc lượng nước phun vơi dần (tương tự tăng/giảm tải `413 → 462 g`), nhúng STFT / TinyML gọn nhẹ lên vi xử lý bay để tự hiệu chỉnh hệ số lực đẩy, giúp UAV giữ độ cao ổn định.
3. **Ứng dụng 3 — Counter-UAS (Giám sát & Định vị UAV thụ động):** Phát hiện *dark flights* bằng mạng micro phân tán; kết hợp tách nguồn mù (`ICA / NMF`) và thuật toán độ phân giải cao (`MUSIC / ESPRIT`) để tách từng cánh quạt, theo dõi nhiều UAV cùng lúc mà không phát xạ tín hiệu radar.

#### 2. Lời thoại thuyết trình (~ 1 phút)
> *"Từ nền tảng phân tích phổ âm thanh đó, Slide 7 tóm tắt 3 hướng ứng dụng thực tế rất rõ ràng:*
> * *Thứ nhất là **bảo trì dự đoán (PHM)**: khi cánh quạt bị sứt mẻ nhẹ hoặc vòng bi motor bị mòn, âm thanh sẽ sinh ra các vạch tần số phụ bất thường trên Spectrogram. Kỹ thuật viên chỉ cần thu âm tại bãi bay là phát hiện được lỗi sớm trước khi máy bay rơi.*
> * *Thứ hai là **điều khiển thích nghi cho UAV nông nghiệp và giao hàng**: khi máy bay phun thuốc cạn dần bình hoặc mang gói hàng nặng nhẹ khác nhau — tương tự thí nghiệm đổi khối lượng từ `413` lên `462 g` — chip xử lý trên máy bay có thể phân tích âm thanh để tự hiệu chỉnh lại hệ số lực đẩy theo thời gian thực.*
> * *Thứ ba là **giám sát an ninh chống UAV trái phép (Counter-UAS)**: đặt mạng lưới micro thụ động để phát hiện các thiết bị bay không phát sóng điều khiển, dùng thuật toán tách nguồn để theo dõi nhiều UAV cùng lúc mà trạm quan sát không bị lộ vị trí vì không phát tia radar.*
>
> *Và tất cả những ứng dụng nâng cao ở Slide 6–7 đều xuất phát từ viên gạch nền tảng DSP là **STFT và Spectrogram** — mà em sẽ giải thích kỹ cách tính ở Slide 8 và Slide 9 ngay sau đây."*

---

### SLIDE 8: `STFT và spectrogram: N = 4096 có nghĩa gì?`

#### 1. Nội dung chính trên slide
* **Công thức STFT (Eq. 3):**
  ```text
  X[m, k] = Σ x[n] · w[n − mR] · e mũ (−j · 2π · k · n / N)
  Spectrogram: S[m, k] = |X[m, k]|²
  ```
* **Điểm cần nhớ:** `N = 4096` **là số mẫu trong một cửa sổ**, không phải một tần số. Tần số ứng với bin `k` là: `fₖ = k · fₛ / N`.
* **Minh họa cửa sổ trượt và chồng lấp:** Các `Cửa sổ 1 → 2 → 3 → 4` dịch chuyển nối tiếp nhau theo bước nhảy `R` và gối đầu lên nhau.
* **Ví dụ minh họa nếu `fₛ = 44,1 kHz`:**
  * Bước phân giải tần số: `Δf = fₛ / N ≈ 10,8 Hz`
  * Độ dài thời gian 1 cửa sổ: `Δt = N / fₛ ≈ 93 ms`
  * *(Ghi chú trung thực: bài báo gốc chưa nêu rõ `fₛ`, loại hàm cửa sổ và tỉ lệ chồng lấp cụ thể của STFT).*

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Bây giờ chúng ta vào phần kỹ thuật Xử lý tín hiệu số ở **Slide 8**: làm sao biến file âm thanh thu được thành biểu đồ Spectrogram?*
>
> *Nhìn vào ô trắng bên trái là hai công thức cốt lõi. Vì tiếng cánh quạt có thể thay đổi theo thời gian, ta không biến đổi Fourier một lần cho cả file dài mà phải dùng **STFT**: nhân tín hiệu rời rạc `x[n]` với một hàm cửa sổ `w` trượt dần theo bước nhảy `R`. Mỗi vị trí trượt `m` cho ta một lát cắt thời gian ngắn, tính biến đổi Fourier rời rạc độ dài `N` điểm sẽ được `X[m, k]`, trong đó `m` là chỉ số thời gian, `k` là chỉ số tần số. Khi lấy bình phương biên độ `|X[m, k]|²`, ta có bản đồ năng lượng **Spectrogram `S[m, k]`**.*
>
> *Nhìn sang khung xanh bên phải — đây là điểm dễ hiểu nhầm nhất nên cần nhớ kỹ: tham số **`N = 4096`** **không phải là tần số 4096 Hz**, mà là **số lượng mẫu âm thanh nằm trong mỗi cửa sổ cắt ra**. Để đổi chỉ số vạch `k` sang đơn vị Hertz thật, ta dùng công thức `fₖ = k · fₛ / N`, với `fₛ` là tần số lấy mẫu của file âm thanh.*
>
> *Ở hình bậc thang góc dưới bên trái: khi trượt sang cửa sổ 2, 3, 4, các cửa sổ này sẽ **chồng lấp lên nhau** một phần để không bị mất thông tin ở hai đầu mỗi đoạn cắt.*
>
> *Ở ô ví dụ góc dưới bên phải: lưu ý là bài báo gốc không công bố cụ thể tần số lấy mẫu `fₛ` và loại cửa sổ STFT đã dùng. Nhưng để dễ hình dung, nếu giả sử thu âm ở chuẩn `44,1 kHz` với `N = 4096`, thì khoảng cách giữa hai vạch tần số kề nhau là `Δf ≈ 10,8 Hz` — đủ mịn để nhìn rõ đỉnh phổ — và mỗi cửa sổ chỉ dài khoảng `93 mili-giây`, rất nhanh để bám sát biến thiên tốc độ rotor."*

---

### SLIDE 9: `Từ tần số âm thanh đến tốc độ rotor`

#### 1. Nội dung chính trên slide
* **Công thức quy đổi (Eq. 4):**
  ```text
  RPM = (60 · ζ) / (b · r)
  ```
  * `ζ`: tần số âm thanh cánh quạt đo từ Spectrogram (Hz).
  * `b = 8`: số lá cánh đóng góp vào âm thanh (4 cánh quạt × 2 lá/cánh = 8).
  * `r = 8,625`: tỉ số truyền bánh răng của AR.Drone 2.0.
* **Quy đổi đa hài về tần số cơ bản:**
  * Hài bậc `H`: `ζₕ ≈ H · ζ₁`
  * Quy về cơ bản: `ζ̂₁ = ζₕ / H`
* **Ví dụ từ Bảng 1 (ở tốc độ `3610 rpm`):**
  * **H1 (Cơ bản):** `≈ 4,15 kHz` (`3610 rpm → 4152 Hz`)
  * **H2:** `≈ 8,30 kHz` (chia `2` để quy về `H1`)
  * **H3:** `≈ 12,45 kHz` (chia `3` để quy về `H1`)
* **Thông điệp chốt:** Dùng đa hài = có nhiều quan sát độc lập hơn để lọc nhiễu và tăng độ chính xác.

#### 2. Lời thoại thuyết trình (~ 1.5 phút)
> *"Sau khi Slide 8 giúp ta đọc được vị trí vạch tần số mạnh nhất gọi là `ζ` trên Spectrogram, **Slide 9** trả lời câu hỏi cuối cùng trong phần lý thuyết DSP: làm sao đổi từ **tần số âm thanh `ζ` (Hz)** sang **tốc độ quay cánh quạt (RPM)**?*
>
> *Trên thanh trắng ở trên là công thức của bài báo: **`RPM = (60 · ζ) / (b · r)`**. Vì `ζ` đo theo đơn vị giây (Hz) còn RPM là vòng mỗi phút, ta nhân thêm `60`. Dưới mẫu số có hai thông số cơ khí cố định của chiếc AR.Drone 2.0: `b = 8` (tổng số lá cánh của 4 cánh quạt cộng hưởng âm thanh) và `r = 8,625` (tỉ số truyền hộp số bánh răng giữa motor và cánh quạt).*
>
> *Tuy nhiên trên phổ âm thanh, cánh quạt không chỉ kêu ở một tần số duy nhất mà còn phát ra các **hài bậc cao** nằm ở bội số 2 lần, 3 lần tần số gốc `ζ₁`. Nhìn vào 3 thẻ bên dưới từ số liệu Bảng 1: khi cánh quạt quay `3.610 vòng/phút`, tần số cơ bản **`H1`** rơi vào khoảng **`4,15 kHz`** (chính xác là `4.152 Hz`). Đồng thời ta thu được hài bậc hai **`H2`** ở khoảng **`8,30 kHz`** và hài bậc ba **`H3`** ở **`12,45 kHz`**. Với vạch ở `H2` ta chỉ cần chia 2, với `H3` ta chia 3 là quy hết được về đúng tần số `H1`.*
>
> *Tại sao lại phải cực nhọc bắt cả 3 dải `H1, H2, H3` thay vì chỉ nhìn mình `H1`? Câu trả lời nằm ở thanh chốt dưới cùng: trong phòng thí nghiệm có nhiều tiếng ồn nền, đôi khi dải `H1` bị nhiễu lấn át; việc sử dụng đồng thời cả 3 bậc hài giúp chúng ta có nhiều phép đo độc lập hơn để tính trung bình, giữ cho kết quả tốc độ rotor ổn định và ít sai số nhất."*

---

### LỜI CHUYỂN TIẾP SANG NGƯỜI TIẾP THEO (SLIDE 10) ~ 15 GIÂY

> *"Như vậy em đã trình bày xong toàn bộ phần bài toán vật lý, bức tranh ứng dụng và cơ sở STFT – Spectrogram quy đổi tốc độ từ Slide 1 đến Slide 9. Tiếp theo, để xem nhóm tác giả đã thực nghiệm trên 3 mức tải trọng với 15 lần bay, cắt đoạn và lọc 3 dải thông như thế nào để ra được 75 tập phổ dữ liệu, em xin mời bạn **[Tên bạn tiếp theo]** trình bày từ Slide 10 ạ!"*

---

## CÂU HỎI PHẢN BIỆN THƯỜNG GẶP (SLIDE 1 – 9)

### Câu 1: Tại sao bài báo chỉ đo khi UAV bay lơ lửng (`hovering`) mà không đo lúc bay tới lui?
* **Trả lời gợi ý:**  
  *"Dạ thưa Thầy/Cô, có 2 lý do:*
  1. *Khi bay lơ lửng đứng yên, gia tốc thẳng đứng bằng 0 nên tổng lực đẩy 4 cánh cân bằng đúng bằng trọng lực `m·g` — tránh được việc máy bay nghiêng theo các góc phức tạp và tránh hiệu ứng Doppler làm méo tần số âm thanh.*
  2. *Khi bay chuyển động, 4 motor phải quay tốc độ lệch nhau nhiều để bẻ hướng, làm phổ trên Spectrogram bị tách và trôi liên tục, 1 micro đơn lẻ rất khó tách rời từng cánh."*

### Câu 2: Giả thiết 4 rotor quay cùng tốc độ `ω₀` có đúng hoàn toàn ngoài thực tế không?
* **Trả lời gợi ý:**  
  *"Dạ thực tế 4 cánh quạt vẫn chênh nhau vài chục vòng/phút để giữ thăng bằng trước luồng gió nhẹ, nên trên Spectrogram vạch phổ sẽ hơi bè ra một chút chứ không mảnh như sợi chỉ. Chính vì vậy ở các slide sau (Slide 12–13), tác giả mới dùng thêm phương pháp **Xấp xỉ Gauss** trên ngưỡng 80% để lấy giá trị trung bình đại diện `ω₀` cho cả 4 rotor ạ."*

### Câu 3: Vì sao lực đẩy `fᵢ` tỉ lệ với bình phương tốc độ quay (`ωᵢ²`)?
* **Trả lời gợi ý:**  
  *"Dạ theo lý thuyết động lượng cánh quạt: lực đẩy bằng tích của **lưu lượng khối khí** hút qua mặt cánh và **vận tốc dòng khí** đẩy xuống dưới. Khi cánh quay nhanh gấp 2 lần thì cả lượng gió hút qua lẫn tốc độ gió thổi xuống đều tăng gấp 2 lần, nên tích lại làm lực đẩy tăng gấp 4 lần (`ωᵢ²`)."*

### Câu 4: Tại sao trên Slide 8 chọn `N = 4096`? Nếu tăng `N` lên 8192 hoặc giảm xuống 1024 thì sao?
* **Trả lời gợi ý:**  
  *"Dạ trong STFT luôn có sự đánh đổi giữa độ mịn tần số `Δf = fₛ / N` và độ mịn thời gian `Δt = N / fₛ`. Nếu tăng `N` lên 8192, vạch tần số mịn gấp đôi nhưng cửa sổ thời gian dài gấp đôi (bắt biến đổi chậm hơn). Nếu giảm xuống 1024 thì bắt thời gian rất nhạy nhưng khoảng cách giữa các vạch tần số lại quá thưa. `N = 4096` (với ví dụ `fₛ = 44,1 kHz`) cho `Δf ≈ 10,8 Hz` và `Δt ≈ 93 ms` — vừa đủ mịn về tần số lại vừa theo kịp tốc độ cánh quạt khi bay lơ lửng."*

### Câu 5: Tại sao bài báo gốc (Slide 3) không dùng mảng micro hay mạng AI như xu hướng ở Slide 6?
* **Trả lời gợi ý:**  
  *"Dạ vì mục tiêu của bài báo Pizetta et al. (2021) là chứng minh chỉ cần cấu hình tối giản nhất — **1 micro sẵn có + thuật toán STFT cổ điển không cần thu thập hàng nghìn giờ dữ liệu để huấn luyện AI** — vẫn đủ ước lượng chính xác hệ số lực đẩy `Cf` trong phòng thí nghiệm. Còn mảng micro MEMS và CNN-Conformer ở Slide 6 là bước phát triển mới của giai đoạn 2024–2026 cho môi trường thực địa ngoài trời nhiều nhiễu gió và nhiều UAV bay cùng lúc ạ."*

### Câu 6: Đơn vị hệ số lực đẩy ở Slide 5 có gì cần lưu ý?
* **Trả lời gợi ý:**  
  *"Dạ theo chuẩn SI cho từng cánh quạt (`fᵢ = Cf · ωᵢ²`, khối lượng tính bằng kg), hệ số lực đẩy có đơn vị `N·s²/rad²` (khoảng `7,1 × 10⁻⁶`). Tuy nhiên trong bảng kết quả của bài báo, tác giả tính khối lượng theo gam, lấy `g = 9,8 m/s²` và tính gộp cho cả 4 cánh nên ra khoảng `0,0285` (quy ước của bài). Phần kiểm chứng số học này sẽ được phân tích kỹ hơn ở Slide 15 ạ."*

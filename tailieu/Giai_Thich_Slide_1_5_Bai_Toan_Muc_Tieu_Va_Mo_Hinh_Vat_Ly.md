# GIẢI THÍCH CHI TIẾT SLIDE 1 – 5: BÀI TOÁN, MỤC TIÊU VÀ MÔ HÌNH VẬT LÝ
**Tài liệu thuyết trình:** `Nhan_dang_luc_day_UAV_Spectrogram_15_slides_final.pptx`  
**Bài báo gốc:** *UAV Thrust Model Identification Using Spectrogram Analysis* (Pizetta, Brandão, Sarcinelli-Filho – MDPI Automation, 2021)  
**Phân công:** Người 1 phụ trách Slide 1 đến Slide 5  
**Thời lượng quy định:** 7 – 8 phút  

---

## TỔNG QUAN VAI TRÒ CỦA NGƯỜI 1

Trong bài thuyết trình 15 slide của nhóm, bạn là **Người mở màn (Storyteller)**. Thành công của cả bài báo cáo phụ thuộc rất lớn vào 7–8 phút đầu tiên của bạn:
1. **Đặt vấn đề hấp dẫn:** Tại sao một bài toán điều khiển máy bay không người lái (UAV) lại cần đến công cụ của môn **Xử lý tín hiệu số (DSP)**?
2. **Chỉ ra nút thắt thực tế:** Tại sao các cách đo cơ học truyền thống lại bế tắc hoặc nguy hiểm?
3. **Xác lập ranh giới vật lý:** Định vị chính xác bài báo nhận dạng khối nào trong chuỗi 4 khối động học của drone, và công thức vật lý nào làm cầu nối giữa âm thanh và lực đẩy.
4. **Mở đường mượt mà cho Người 2:** Sau khi bạn chứng minh *"chỉ cần tìm được tốc độ quay ω₀ là giải quyết xong bài toán"*, Người 2 sẽ tiếp quản để trình bày cách dùng STFT và Spectrogram để trích xuất ω₀.

---

## PHÂN BỔ THỜI GIAN GỢI Ý (TỔNG: 7 – 8 PHÚT)

| Slide | Tiêu đề slide | Thời lượng | Trọng tâm cần truyền tải |
|---|---|---|---|
| **Slide 1** | Paper Review · Giới thiệu chung | **1 phút** | Bài báo, tác giả, ý tưởng cốt lõi: đo lực đẩy không tiếp xúc bằng âm thanh qua Spectrogram. |
| **Slide 2** | Problem & Motivation (Đặt vấn đề) | **1.5 – 2 phút** | Tốc độ rotor là biến trung gian sống còn; drone đóng không cho telemetry; đo tiếp xúc nguy hiểm/tốn kém. |
| **Slide 3** | Related Works (Công trình liên quan) | **1.5 phút** | 4 nhóm nghiên cứu; so sánh với Passow [17]; chỉ ra khoảng trống nghiên cứu của bài. |
| **Slide 4** | Chuỗi 4 khối động học Quadrotor | **1.5 phút** | Phân định Mức thấp vs Mức cao; phạm vi bài chỉ định vị đúng vào điểm nối: ω ⟶ f ⟶ Cf. |
| **Slide 5** | Mô hình lực đẩy & Điều kiện bay treo | **1.5 – 2 phút** | Định luật fᵢ = Cf · ωᵢ²; cân bằng tĩnh khi hover mg ≈ 4Cf · ω₀²; hệ quả kiểm chứng chéo ω₀ ∝ √m. |
| **Chuyển giao** | Chuyển lời sang Người 2 | **15 – 20 giây** | Kết nối mạch lạc từ mô hình vật lý sang thuật toán xử lý tín hiệu. |

---

## CHI TIẾT TỪNG SLIDE (NỘI DUNG, Ý NGHĨA VÀ LỜI THOẠI)

---

### SLIDE 1: XỬ LÝ TÍN HIỆU SỐ · PAPER REVIEW

#### 1. Nội dung hiển thị trên slide
* **Tiêu đề:** XỬ LÝ TÍN HIỆU SỐ · PAPER REVIEW
* **Tên đề tài:** Nhận dạng lực đẩy UAV bằng Spectrogram (Ước lượng tốc độ rotor và hệ số lực đẩy Cf từ âm thanh bay treo)
* **Tác giả:** Igor H. B. Pizetta, Alexandre S. Brandão, Mário Sarcinelli-Filho
* **Nơi công bố:** Tạp chí quốc tế *Automation* (MDPI), năm 2021. DOI: 10.3390/automation2030009
* **Từ khóa công nghệ:** STFT · SPECTROGRAM · AR.DRONE 2.0

#### 2. Ý nghĩa chuyên môn & Điểm cần hiểu sâu
* **Mối liên hệ với môn học:** Bài báo này là một ví dụ thực tế xuất sắc về việc ứng dụng **Biến đổi Fourier thời gian ngắn (STFT)** và **Phổ thời gian – tần số (Spectrogram)** để giải quyết bài toán kỹ thuật đo lường không tiếp xúc.
* **Tư tưởng cốt lõi:** Cánh quạt quay tạo ra sóng áp suất âm thanh có tính tuần hoàn trong không khí. Phổ âm thanh sẽ có vạch tần số cơ bản và các sóng hài tỉ lệ trực tiếp với tốc độ quay của động cơ. Thay vì đo bằng cảm biến cơ khí, ta đo bằng microphone.

#### 3. Kịch bản thuyết trình mẫu (Speaker Script ~ 1 phút)
> *"Kính thưa Thầy và toàn thể các bạn, hôm nay nhóm em xin phép trình bày báo cáo chuyên đề môn Xử lý tín hiệu số với bài báo khoa học mang tên: **'UAV Thrust Model Identification Using Spectrogram Analysis'** — Nhận dạng mô hình lực đẩy của UAV bằng phân tích Spectrogram.  
> 
> Bài báo do nhóm tác giả Pizetta, Brandão và Sarcinelli-Filho từ Brazil công bố trên tạp chí khoa học Automation của nhà xuất bản MDPI vào năm 2021.  
> 
> Ý tưởng chủ đạo của bài báo rất gần gũi với kiến thức môn học của chúng ta: Khi máy bay 4 cánh quạt (Quadrotor) bay treo, chuyển động quay của cánh quạt và motor tạo ra âm thanh tuần hoàn. Bằng cách thu âm từ một chiếc micro thông thường đặt tĩnh trong phòng, sử dụng biến đổi STFT để xây dựng biểu đồ Spectrogram, nhóm tác giả đã xác định chính xác tần số âm thanh, đổi ra tốc độ quay của rotor, và kết hợp với điều kiện cân bằng tĩnh khi bay treo để suy ra hệ số lực đẩy Cf của drone.  
> 
> Bài trình bày của nhóm gồm 15 slide được chia làm 3 phần do 3 thành viên đảm nhiệm. Em xin phép bắt đầu với Phần 1: Bài toán, mục tiêu nghiên cứu và cơ sở mô hình vật lý."*

---

### SLIDE 2: PROBLEM & MOTIVATION — VÌ SAO CẦN BIẾT TỐC ĐỘ ROTOR?

#### 1. Nội dung hiển thị trên slide
Gồm 3 khối luận điểm được đánh số 1, 2, 3:
* **Khối 1: Biến trung gian của mô hình:** Tốc độ rotor ωᵢ là mắt xích nối lệnh điều khiển với lực nâng và mô-men xoắn.
* **Khối 2: UAV thương mại là hệ 'đóng':** AR.Drone 2.0 không xuất trực tiếp dữ liệu đo tốc độ rotor ra bên ngoài (no telemetry).
* **Khối 3: Đo tiếp xúc có nhiều rào cản:** Dùng encoder, cảm biến Hall, tachometer quang hoặc load cell làm tăng chi phí, thay đổi tải trọng và tăng rủi ro mất an toàn.
* **Câu hỏi nghiên cứu đặt ra ở chân slide:** Có thể suy ra tốc độ rotor ω từ âm thanh hay không?

#### 2. Ý nghĩa chuyên môn & Điểm cần hiểu sâu
* **Tại sao cần mô hình lực đẩy?** Muốn drone bay tự động ổn định theo quỹ đạo mong muốn, bộ điều khiển (như PID, LQR hay Backstepping) phải tính toán chính xác cần cấp lực nâng bao nhiêu. Nhưng bộ điều khiển chỉ gửi tín hiệu điện áp/PWM đến động cơ. Muốn biết điện áp đó sinh ra bao nhiêu lực đẩy f, bắt buộc phải biết tốc độ góc ω của cánh quạt.
* **Nghịch lý của drone thương mại:** Các dòng drone bán sẵn như Parrot AR.Drone 2.0 được chế tạo khép kín. Người dùng chỉ đọc được góc nghiêng (Roll, Pitch, Yaw), độ cao qua sóng siêu âm, nhưng hãng sản xuất không cung cấp cảm biến đọc số vòng quay của từng motor.
* **Hiểm họa từ việc đo tiếp xúc:** Cánh quạt quay từ 3.000 đến gần 4.000 vòng/phút. Nếu dùng súng đo tốc độ quang cầm tay hoặc ghé sát cảm biến cơ học vào gần cánh quạt khi drone đang bay tự do, chỉ cần một dao động nhỏ cũng có thể gây va chạm cánh quạt, vỡ thiết bị và gây thương tích cho người làm thí nghiệm.

#### 3. Kịch bản thuyết trình mẫu (Speaker Script ~ 1.5 - 2 phút)
> *"Đi vào vấn đề đầu tiên ở Slide 2: **Vì sao việc biết tốc độ rotor lại quan trọng đến như vậy?**  
> 
> Nhìn vào sơ đồ điều khiển máy bay không người lái, chúng ta thấy 3 vấn đề lớn:  
> 
> **Thứ nhất, tốc độ rotor là biến trung gian sống còn:** Để điều khiển drone bay chuẩn xác, ta bắt buộc phải có mô hình động học ở mức thấp. Tốc độ góc ωᵢ của từng cánh quạt chính là chiếc cầu nối duy nhất biến tín hiệu lệnh điều khiển thành lực đẩy và mô-men nâng máy bay lên. Nếu không đo được ωᵢ, ta không thể nhận dạng chính xác cơ cấu chấp hành.  
> 
> **Thứ hai, drone thương mại là một hệ thống đóng kín:** Nền tảng thử nghiệm trong bài báo là Parrot AR.Drone 2.0 — một loại drone rất phổ biến trong các phòng lab. Tuy nhiên, hệ thống này đóng kín hoàn toàn, không cung cấp dữ liệu đo tốc độ cánh quạt qua cổng telemetry.  
> 
> **Thứ ba, việc đo đạc tiếp xúc truyền thống gặp rất nhiều rào cản:** Nếu chúng ta tìm cách gắn thêm cảm biến đo lực (load cell), gắn đĩa encoder quang học hay cảm biến từ trường Hall lên drone, chúng sẽ làm tăng trọng lượng và làm sai lệch đặc tính khí động học ban đầu. Còn nếu dùng súng đo tốc độ tachometer cầm tay, việc đứng gần cánh quạt đang quay với tốc độ gần 4.000 vòng/phút khi drone đang bay tự do là cực kỳ nguy hiểm cho người thực hiện.  
> 
> Từ 3 rào cản đó, tác giả đã đặt ra câu hỏi nghiên cứu mang tính quyết định: **Liệu ta có thể đứng cách xa vài mét, chỉ dùng một chiếc microphone thông thường để lắng nghe âm thanh và suy ra tốc độ quay ω hay không?** Nếu làm được, đây sẽ là một phương pháp đo không tiếp xúc, chi phí cực thấp, an toàn tuyệt đối và không can thiệp vào cấu trúc phần cứng của drone."*

---

### SLIDE 3: RELATED WORKS — TỔNG QUAN CÔNG TRÌNH LIÊN QUAN

#### 1. Nội dung hiển thị trên slide
* **4 nhóm công trình trước đây:**
  * Nhóm [1], [2], [18]–[22]: Mô hình hóa 4 khối và điều khiển quadrotor; định luật f = Cf · ω²; nhận dạng hộp xám.
  * Nhóm [6]–[8]: Đo tốc độ motor bằng cảm biến Hall/encoder, đo rung động và kỹ thuật order tracking.
  * Nhóm [9]–[12]: Khai thác âm học và hiệu ứng micro-Doppler để phát hiện, phân loại và ước lượng RPM của UAV.
  * Nhóm [13]–[16]: Mảng microphone gắn trên UAV, thuật toán beamforming và mạng nơ-ron khử nhiễu motor.
* **So sánh với công trình gần nhất [17] (Passow et al., 2017):**
  * *Passow et al.:* Drone Flyper bị gắn cố định trên bệ đỡ; dùng mảng nhiều micro; giải thuật di truyền (GA) kết hợp mạng nơ-ron nhân tạo (NN).
  * *Khoảng trống của bài báo này:* Drone bay tự do hoàn toàn trong không gian phòng; chỉ dùng duy nhất **1 micro máy quay cố định**; sử dụng **STFT và phân tích thống kê cổ điển** (không cần huấn luyện AI phức tạp).

#### 2. Ý nghĩa chuyên môn & Điểm cần hiểu sâu
* **Đặc tính micro-Doppler:** Khi cánh quạt quay, đầu mút cánh di chuyển tiến lại gần rồi lùi xa nguồn thu âm liên tục, tạo ra sự dịch chuyển tần số âm thanh cục bộ. Đây là cơ sở để phát hiện máy bay không người lái trong quân sự và an ninh.
* **Khoảng trống khoa học (Research Gap):** Đa phần các nghiên cứu trước hoặc là quá phức tạp (dùng mảng micro + Deep Learning), hoặc là bắt drone phải gắn chặt vào khung cố định (làm mất tính tự nhiên của luồng khí bay treo). Bài báo này tìm ra một giải pháp tối giản: bay tự do trong phòng, 1 micro rẻ tiền, thuật toán STFT chuẩn mực, chạy nhanh và minh bạch về mặt toán học.

#### 3. Kịch bản thuyết trình mẫu (Speaker Script ~ 1.5 phút)
> *"Để giải quyết bài toán đo tốc độ từ xa, các tác giả đã khảo sát 22 công trình liên quan trên thế giới và chia thành 4 nhóm chính như trên Slide 3:  
> * Nhóm 1 nghiên cứu lý thuyết mô hình 4 khối và định luật lực đẩy khí động học.  
> * Nhóm 2 tìm cách đo tốc độ motor bằng cảm biến cơ khí hoặc đo dao động rung.  
> * Nhóm 3 sử dụng tín hiệu âm thanh và hiệu ứng micro-Doppler để phát hiện drone từ xa.  
> * Nhóm 4 nghiên cứu các mảng micro gắn trên drone cùng kỹ thuật beamforming để lọc tiếng ồn cánh quạt.  
> 
> **Vậy đâu là điểm khác biệt lớn nhất giữa bài báo này với các công trình đi trước?**  
> Nghiên cứu gần nhất với hướng đi này là của tác giả Passow năm 2017 (tài liệu tham khảo số 17). Trong nghiên cứu của Passow, drone Flyper buộc phải gắn cố định trên giá đỡ, phải sử dụng cả một mảng nhiều microphone đắt tiền, và phải áp dụng giải thuật di truyền kết hợp mạng nơ-ron nhân tạo với chi phí tính toán rất lớn.  
> 
> **Khoảng trống nghiên cứu mà bài báo này lấp đầy chính là:**  
> Tác giả cho drone **bay tự do hoàn toàn trong phòng**, chỉ sử dụng **duy nhất một chiếc micro thông thường đặt cố định cách xa**, và xử lý bằng **công cụ phổ kinh điển là biến đổi Fourier thời gian ngắn (STFT) kết hợp thống kê**. Đây là giải pháp cực kỳ gọn nhẹ, không cần huấn luyện dữ liệu phức tạp mà vẫn đạt độ chính xác tương đương."*

---

### SLIDE 4: RELATED THEORY — MÔ HÌNH QUADROTOR & PHẠM VI BÀI BÁO

#### 1. Nội dung hiển thị trên slide
* **Tiêu đề:** Mô hình quadrotor: bài báo nhận dạng khối nào?
* **Chuỗi 4 khối động học nối tầng (Căn cứ Figure 2 của bài báo):**
  1. *Actuator Dynamics (Động học cơ cấu chấp hành):* Biến tín hiệu lệnh điều khiển `u` thành vận tốc góc quay của motor `ωᵢ`.
  2. *Rotary-wing Dynamics (Động học cánh quay):* Biến vận tốc góc `ωᵢ` thành lực nâng `fᵢ` và mô-men tải `τₗᵢ`.  
     👉 **Hai khối này tạo thành MÔ HÌNH MỨC THẤP (Low-level model).**
  3. *Force & Torque Generation (Sinh lực và mô-men):* Phân tích và tổng hợp 4 lực đẩy `f₁…f₄` thành lực tổng và mô-men tổng trong không gian 3 chiều.
  4. *Rigid Body Dynamics (Động học vật rắn 6 bậc tự do 6-DoF):* Mô tả chuyển động vị trí (x, y, z) và góc quay (Roll, Pitch, Yaw) của toàn bộ thân drone trong không gian Descartes.  
     👉 **Hai khối này tạo thành MÔ HÌNH MỨC CAO (High-level model).**
* **Phạm vi bài báo:** Tập trung nhận dạng đúng điểm nối giữa tốc độ rotor `ω` và lực đẩy `f`, nhằm xác định **hệ số lực đẩy Cf**.

#### 2. Ý nghĩa chuyên môn & Điểm cần hiểu sâu
* **Hệ quy chiếu (Figure 1):** Drone có 2 hệ quy chiếu chính:
  * Hệ quy chiếu quán tính cố định trên mặt đất ⟨e⟩: dùng để đo tọa độ vị trí của drone.
  * Hệ quy chiếu thân gắn chặt vào trọng tâm drone ⟨b⟩: các lực đẩy `f₁…f₄` luôn hướng vuông góc với mặt phẳng cánh quạt theo trục thân `z_b`.
* **Ranh giới nhận dạng:** Bài báo **không nhận dạng toàn bộ 4 khối** (vì khối mức cao tuân theo định luật Newton–Euler kinh điển của vật rắn, khối cơ cấu chấp hành do mạch điều tốc ESC quyết định). Trọng tâm của bài báo nằm ở mắt xích chuyển đổi khí động học: từ tốc độ góc `ω` sinh ra lực `f`.

#### 3. Kịch bản thuyết trình mẫu (Speaker Script ~ 1.5 phút)
> *"Mời Thầy và các bạn quan sát Slide 4 để thấy rõ bức tranh tổng thể về mặt lý thuyết: **Mô hình động học của một Quadrotor gồm 4 khối nối tiếp nhau**:  
> 
> * **Hai khối đầu tiên thuộc Mô hình mức thấp (Low-level model):**  
>   * Khối 1: Động học cơ cấu chấp hành — mạch điều khiển biến tín hiệu servo u thành vận tốc góc của từng motor.  
>   * Khối 2: Động học cánh quay — cánh quạt chém vào không khí biến vận tốc góc ωᵢ thành lực nâng fᵢ và mô-men cản.  
> * **Hai khối tiếp theo thuộc Mô hình mức cao (High-level model):**  
>   * Khối 3: Tổng hợp 4 lực riêng lẻ thành lực tổng F và mô-men xoay 3 chiều.  
>   * Khối 4: Động học vật rắn 6 bậc tự do (6-DoF) — xác định vị trí và tư thế bay của drone trong không gian theo định luật Newton–Euler.  
> 
> **Vậy bài báo này nhận dạng thành phần nào?**  
> Nhóm tác giả không ôm đồm toàn bộ hệ thống, mà khoanh vùng chính xác vào mắt xích quan trọng nhất của mô hình mức thấp: **Đó là quá trình biến đổi từ vận tốc góc rotor ω sang lực đẩy f, cụ thể là nhận dạng hệ số lực đẩy Cf.**  
> 
> Cần nhấn mạnh rằng: Kỹ thuật phân tích Spectrogram trong môn học của chúng ta chỉ đóng vai trò là một 'thước đo gián tiếp' để tìm ra tốc độ quay ω. Còn để từ tốc độ quay tính ra hệ số lực đẩy Cf, chúng ta bắt buộc phải dựa vào mô hình lực đẩy và phương trình cân bằng vật lý ở Slide 5 ngay sau đây."*

---

### SLIDE 5: RELATED THEORY — MÔ HÌNH LỰC ĐẨY VÀ ĐIỀU KIỆN BAY TREO

#### 1. Nội dung hiển thị trên slide
* **Công thức khí động cánh quạt:**
  $$f_i = C_f \cdot \omega_i^2$$
  $$\tau_{li} = C_\tau \cdot \omega_i^2$$
  *(Bài chỉ ước lượng Cf; không ước lượng Cτ vì muốn đo Cτ phải có thiết bị đo mô-men xoắn).*
* **Phương trình cân bằng khi bay treo (Hovering):**
  $$m \cdot g = \sum_{i=1}^4 C_f \cdot \omega_i^2 \approx 4 C_f \cdot \omega_0^2 \implies C_f = \frac{m \cdot g}{4 \cdot \omega_0^2}$$
* **Hệ quả kiểm chứng độc lập:**
  $$\omega_0 \propto \sqrt{m}$$
* **3 luận điểm then chốt:**
  1. Hệ số `Cf` phụ thuộc vào góc nghiêng lá cánh, mật độ không khí và bán kính dòng khí qua cánh quạt.
  2. Giả thiết khi bay treo (hovering): Cả 4 rotor quay với tốc độ xấp xỉ bằng nhau `ω₀`.
  3. Hệ quả kiểm chứng chéo độc lập: Tốc độ quay tỉ lệ thuận với căn bậc hai của khối lượng: `ω₀ ∝ √m`.
* **Cầu nối trung tâm:** ÂM THANH ⟶ TỐC ĐỘ GÓC `ω₀` ⟶ HỆ SỐ LỰC ĐẨY `Cf`.

#### 2. Ý nghĩa chuyên môn & Giải thích ký hiệu toán học

$$f_i = C_f \cdot \omega_i^2$$
* `fᵢ`: Lực đẩy (lực nâng) hướng lên của rotor thứ `i` (đơn vị Newton, N).
* `ωᵢ`: Vận tốc góc của cánh quạt thứ `i` (tính bằng radian/giây: rad/s).
* `ωᵢ²`: Vận tốc góc bình phương. Theo nguyên lý khí động học cánh quạt, khi tốc độ quay tăng gấp 2 lần thì lực nâng tăng gấp 4 lần.
* `Cf`: Hằng số lực đẩy (thrust coefficient) đặc trưng cho cánh quạt.

$$m \cdot g = \sum_{i=1}^4 (C_f \cdot \omega_i^2) \approx 4 \cdot C_f \cdot \omega_0^2$$
* `m`: Tổng khối lượng của drone (gồm thân máy, pin, vỏ bảo vệ).
* `g`: Gia tốc trọng trường Trái Đất (lấy bằng 9.81 m/s²).
* `m · g`: Trọng lực kéo drone rơi xuống đất.
* Khi drone bay lơ lửng ổn định ở một độ cao cố định (bay treo - hovering):
  * Drone không rơi xuống cũng không vọt lên, tức gia tốc thẳng đứng bằng 0.
  * Theo định luật I Newton: **Tổng lực nâng của 4 cánh quạt phải cân bằng hoàn hảo với trọng lực của drone**.
  * Ở trạng thái cân bằng này, 4 cánh quạt quay với tốc độ xấp xỉ nhau: `ω₁ ≈ ω₂ ≈ ω₃ ≈ ω₄ ≈ ω₀`.
  * Do đó, tổng 4 lực nâng được rút gọn thành: `4 · Cf · ω₀²`.

Rút `Cf` ra từ phương trình cân bằng:
$$C_f = \frac{m \cdot g}{4 \cdot \omega_0^2}$$
* **Tại sao công thức này lại có ý nghĩa quyết định?**  
  * `m` đã biết dễ dàng bằng cách đặt drone lên cân điện tử trước khi bay (413 g, 444 g, 462 g).
  * `g` là hằng số trọng trường (9.81 m/s²).
  * Như vậy, **chỉ cần trích xuất được tốc độ quay `ω₀` từ âm thanh là tính ra ngay hệ số lực đẩy `Cf`**!

* **Hệ quả kiểm chứng chéo (`ω₀ tỉ lệ với √m`):**
  * Vì `Cf` và `g` là hằng số cố định, từ phương trình trên ta suy ra: `ω₀ = √(m·g / (4·Cf))`, nghĩa là **tốc độ quay phải tỉ lệ thuận với căn bậc hai của khối lượng**.
  * Khi ta gắn thêm vỏ bảo vệ làm drone nặng hơn, cánh quạt buộc phải quay nhanh hơn theo đúng quy luật căn bậc hai. Nhóm tác giả dùng điều này để kiểm tra chéo độ chính xác của phép đo âm thanh.

#### 3. Kịch bản thuyết trình mẫu (Speaker Script ~ 1.5 - 2 phút)
> *"Tại Slide 5, chúng ta đi vào trọng tâm mô hình vật lý của bài báo:  
> 
> **Thứ nhất, định luật khí động học:**  
> Lực nâng fᵢ của rotor thứ i tỉ lệ thuận với bình phương vận tốc góc: `fᵢ = Cf · ωᵢ²`. Trong đó, Cf là hệ số lực đẩy, phụ thuộc vào hình dạng khí động học của cánh quạt và mật độ không khí xung quanh. Bài báo không ước lượng hệ số mô-men Cτ vì nó đòi hỏi phải đo phản lực xoay.  
> 
> **Thứ hai, phương trình cân bằng khi bay treo (Hovering):**  
> Khi drone bay lơ lửng ổn định ở một độ cao cố định, máy bay ở trạng thái cân bằng tĩnh: **Tổng lực nâng của cả 4 cánh quạt hướng lên phải cân bằng hoàn hảo với trọng lực kéo xuống của Trái Đất: m · g = f₁ + f₂ + f₃ + f₄.**  
> 
> Vì máy bay bay cân bằng, ta có giả thiết hợp lý là cả bốn động cơ đều quay với tốc độ xấp xỉ bằng nhau: `ω₁ ≈ ω₂ ≈ ω₃ ≈ ω₄ ≈ ω₀`. Khi đó, phương trình cân bằng trở thành:  
> `m · g ≈ 4 · Cf · ω₀²`  
> 
> Rút đại lượng cần tìm ra, ta có ngay công thức:  
> `Cf = (m · g) / (4 · ω₀²)`  
> 
> Ý nghĩa thực tiễn ở đây rất rõ ràng: Khối lượng m ta đã biết trước bằng cách cân drone; gia tốc trọng trường g đã biết. Như vậy, **bài toán tìm lực đẩy và hệ số Cf giờ đây quy về việc đo chính xác tốc độ quay ω₀**!  
> 
> **Đặc biệt, công thức này mang lại một phép kiểm tra chéo độc lập rất đắt giá:**  
> Vì Cf là hằng số, ta thấy tốc độ quay bắt buộc phải tỉ lệ thuận với căn bậc hai của khối lượng drone: `ω₀ tỉ lệ với √m`. Nếu ta thay các vỏ bảo vệ có khối lượng khác nhau, tốc độ đo được từ âm thanh phải tăng đúng theo tỉ lệ căn bậc hai. Đây là tiêu chí vàng để thẩm định độ tin cậy của thuật toán."*

---

### LỜI CHUYỂN TIẾP CHUYÊN NGHIỆP SANG NGƯỜI 2 (TRANSITION ~ 15 - 20 GIÂY)

> *"Như vậy, em đã trình bày xong phần mô hình vật lý: Bài toán cốt lõi đã được quy về việc **làm thế nào để xác định chính xác tốc độ góc ω₀ của cánh quạt từ xa** mà không cần chạm vào máy bay.  
> 
> Vậy từ một bản ghi âm thanh đầy tiếng ồn và tạp âm trong phòng thí nghiệm, làm thế nào để lọc nhiễu, biến đổi sang phổ Spectrogram và trích xuất ra tốc độ quay ω₀ bằng hai phương pháp Vết cực đại (Maximum Trace) và Xấp xỉ Gauss?  
> 
> Sau đây, em xin kính mời bạn **[Tên bạn Người 2]** sẽ tiếp tục trình bày Phần 2: **Xử lý tín hiệu số và Phương pháp trích xuất tần số** từ Slide 6 đến Slide 10. Xin cảm ơn Thầy và các bạn đã lắng nghe!"*

---

## BỘ CÂU HỎI PHẢN BIỆN DÀNH CHO NGƯỜI 1 (KÈM CÂU TRẢ LỜI MẪU)

Khi thuyết trình xong phần 1, Thầy Cô hoặc các bạn trong lớp rất hay đặt câu hỏi phản biện vào 3 vấn đề vật lý sau đây. Bạn hãy chuẩn bị sẵn câu trả lời để đạt điểm tuyệt đối:

### Câu hỏi 1: Tại sao bài báo chỉ nhận dạng khi drone đang bay treo (hovering) mà không nhận dạng lúc drone đang bay tiến, lùi hoặc lượn vòng?
* **Trả lời mẫu:**  
  *"Dạ thưa Thầy, có 2 lý do chính:  
  1. **Về mặt vật lý:** Khi bay treo (hovering), máy bay ở trạng thái cân bằng tĩnh học hoàn hảo theo phương thẳng đứng, lực nâng của 4 cánh quạt triệt tiêu hoàn toàn với trọng lực `m·g`. Nếu drone bay di động phức tạp, thân drone sẽ bị nghiêng theo các góc Euler (Roll, Pitch), xuất hiện thêm gia tốc tịnh tiến và các lực khí động học phi tuyến, khiến phương trình cân bằng không còn đơn giản nữa.  
  2. **Về mặt tốc độ motor:** Khi bay di động, 4 motor phải liên tục thay đổi tốc độ chênh lệch nhau để tạo mô-men bẻ hướng, khiến các vạch phổ trên Spectrogram bị xé lẻ và dịch chuyển liên tục, việc nhận dạng bằng 1 micro đơn lẻ sẽ phức tạp hơn rất nhiều ạ."*

### Câu hỏi 2: Giả thiết "4 rotor quay cùng tốc độ xấp xỉ bằng nhau ω₀" có thực tế không? Nếu 4 motor quay lệch nhau thì sao?
* **Trả lời mẫu:**  
  *"Dạ thưa Thầy:  
  * Trên thực tế, do phân bố trọng tâm không hoàn hảo tuyệt đối và do luồng gió cục bộ, 4 motor sẽ quay chênh lệch nhau một lượng nhỏ khoảng vài chục vòng/phút quanh tốc độ trung bình ω₀.  
  * Chính vì sự chênh lệch nhỏ này, trên biểu đồ phổ Spectrogram, vạch tần số không phải là một đường mảnh tuyệt đối mà bị 'nhòe' nhẹ thành một dải hẹp.  
  * Nhóm tác giả đã lường trước điều này và đề xuất phương pháp **Xấp xỉ Gauss (Gaussian Approximation)** ở Slide 8: Thay vì chỉ lấy 1 điểm đỉnh nhọn, tác giả lấy toàn bộ dải năng lượng cao rồi khớp đường cong hình chuông Gauss để tìm ra tâm phổ, chính là tốc độ quay trung bình đại diện cho cả 4 motor ạ."*

### Câu hỏi 3: Vì sao lực đẩy của cánh quạt lại tỉ lệ với bình phương tốc độ góc (ω²) mà không phải tỉ lệ bậc 1 với ω?
* **Trả lời mẫu:**  
  *"Dạ thưa Thầy, đây là định luật kinh điển của cơ học chất lưu và khí động học cánh quạt (theo lý thuyết động lượng Momentum Theory của Rankine–Froude):  
  * Lực đẩy f bằng tốc độ biến thiên động lượng của khối khí đi qua đĩa cánh quạt: `f = lưu lượng khối lượng (dm/dt) nhân với vận tốc dòng khí thổi xuống (v)`.  
  * Cả lưu lượng khối lượng không khí và vận tốc dòng khí thổi xuống đều tỉ lệ thuận với tốc độ quay của cánh quạt (ω).  
  * Tích của hai đại lượng này tạo ra quan hệ tỉ lệ thuận với bình phương vận tốc góc: `f tỉ lệ với ω²`. Nghĩa là khi cánh quạt quay nhanh gấp 2 lần, lực nâng sinh ra sẽ tăng gấp 4 lần ạ."*

### Câu hỏi 4: Trong công thức Slide 5, đơn vị của hệ số Cf trong bài báo có gì cần lưu ý không?
* **Trả lời mẫu:**  
  *"Dạ thưa Thầy, đây là một điểm phản biện rất thú vị mà nhóm em đã phát hiện khi kiểm tra lại số liệu của bài báo:  
  * Theo chuẩn đo lường quốc tế SI cho từng rotor: `fᵢ = Cf · ωᵢ²`, với khối lượng `m` tính bằng kilogram (kg) và `g = 9.81 m/s²`, thì đơn vị của `Cf` chuẩn là `N·s²/rad²` (với giá trị khoảng `7.09 · 10⁻⁶`).  
  * Tuy nhiên, trong các bảng kết quả của bài báo, tác giả lại tính `m` bằng đơn vị gram (g), lấy `g = 9.8 m/s²` và tính cho tổng lực của cả 4 cánh quạt nên ghi là `0.02852 · 10⁻² N·s²` (thực chất là `mN·s²`). Nhóm em sẽ phân tích và chứng minh chi tiết điểm này ở Slide số 13 ạ."*

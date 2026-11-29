# TÀI LIỆU TRA CỨU CÔNG THỨC GIÁO TRÌNH & BỘ CÂU HỎI BẢO VỆ BÁO CÁO BÀI 27
**Môn học:** DGT501 – Xử lý tín hiệu số (Digital Signal Processing)  
**Chủ đề:** Nhận dạng mô hình lực đẩy UAV bằng phân tích Spectrogram (Paper 27)  
**Tài liệu tham chiếu:** 
- Bài báo gốc: *27_UAV Thrust Model Identification Using Spectrogram Analysis.pdf* (Igor H. B. Pizetta et al., MDPI Automation 2021).
- Bài phân tích chi tiết: [tailieu/Bai27_UAV_Thrust_Model_Spectrogram.docx](file:///Users/macbookpro/Documents/Ho_So_Cong_Viec_Theo_Ngay/2026-11-08/06_Thu_Muc_Cong_Viec/montoan2026/tailieu/Bai27_UAV_Thrust_Model_Spectrogram.docx).
- Giáo trình chuẩn: *Digital Signal Processing (4th Edition)* – John G. Proakis & Dimitris G. Manolakis.
- Slide bài giảng môn học: Bộ slide bài giảng DGT501 của TS. Phan Duy Hùng.

---

## PHẦN I: ĐỐI CHIẾU CÁC CÔNG THỨC TOÁN TRONG BÀI BÁO VỚI SÁCH VÀ SLIDE DGT501

| STT | Công thức trong bài báo | Ý nghĩa vật lý / kỹ thuật | Vị trí trong Giáo trình Proakis (4th Ed.) | Vị trí trong Slide DGT501 của Thầy Hùng |
|---|---|---|---|---|
| **1** | **fᵢ = C_f · ωᵢ²**<br>và **τ_li = C_τ · ωᵢ²**<br>*(Công thức 1 & 2 trang 3)* | Mô hình lực đẩy và mô-men khí động học cánh quạt (Rotary Wing / Thrust Model). | **Chương 1 (Mục 1.1 - 1.2, Trang 1-14):** Khái niệm tín hiệu, hệ thống và mô hình hóa tham số hệ thống thực tế.<br>**Chương 2 (Mục 2.1 - 2.4):** Mô hình vào-ra của hệ thống động lực học. | **Bài 1:** `1_Introduction.pdf` (Mô hình hóa hệ thống vật lý và lấy mẫu). |
| **2** | **STFT & Spectrogram**<br>*(Công thức 3 trang 4)* | Biến đổi Fourier thời gian ngắn và phân bố mật độ năng lượng thời gian - tần số. | **Chương 7 (Mục 7.1 - 7.3, Trang 466-500):** Biến đổi Fourier rời rạc (DFT).<br>**Chương 8 (Mục 8.1 - 8.2, Trang 528-560):** Thuật toán FFT tính DFT nhanh trên từng đoạn tín hiệu.<br>**Chương 13 (Mục 13.1 - 13.2, Trang 904-925):** Phương pháp Welch ước lượng mật độ phổ công suất (chia đoạn, cửa sổ hóa và chồng lấp). | **Chuyên đề chính:** [ShortTimeFourierTransform.pdf](file:///Users/macbookpro/Documents/Ho_So_Cong_Viec_Theo_Ngay/2026-11-08/06_Thu_Muc_Cong_Viec/montoan2026/DGT501/ShortTimeFourierTransform.pdf) (Trang 18 - 30).<br>Slide Thầy trình bày từ khái niệm phân đoạn, định nghĩa STFT đến nguyên lý bất định Heisenberg/Gabor. |
| **3** | **Cửa sổ trượt w[n] & Độ chồng lấp 80%** | Khắc phục hiện tượng rò rỉ phổ (Spectral Leakage) và giữ liên tục thông tin biên. | **Chương 4 (Mục 4.4, Trang 260-280):** Phân tích tần số tín hiệu rời rạc.<br>**Chương 8 (Mục 8.2.2, Trang 540-548):** Cửa sổ hóa và rò rỉ phổ trong phân tích DFT.<br>**Chương 10 (Mục 10.2.2, Trang 680-695):** Bảng so sánh các cửa sổ (Rectangular, Hanning, Hamming, Blackman). | **Bài 5:** `5_Frequency Analysis of Signals.pdf`<br>**Bài STFT:** Trang 23 - 28 (Cách chọn hàm cửa sổ và kích thước cửa sổ). |
| **4** | **Lọc thông dải số (Band-pass Filter)** | 3 bộ lọc số tách riêng dải tần hài 1, 2, 3 để loại nhiễu và gom cụm tần số. | **Chương 5 (Mục 5.4, Trang 340-365):** Hệ thống LTI chọn lọc tần số (Frequency-Selective Filters).<br>**Chương 10 (Mục 10.1 - 10.4, Trang 674-740):** Thiết kế bộ lọc số FIR và IIR. | **Bài 8 & 9:** `8_Design of Digital Filters FIR.pdf` và `9_Design of Digital Filters IIR.pdf`. |
| **5** | **RPM = (60 · ζ) / (b · r)**<br>*(Công thức 4 trang 4)* | Chuyển đổi giữa tần số âm thanh ζ (Hz) và tốc độ quay cánh quạt RPM. | **Chương 1 (Mục 1.3, Trang 14-25):** Mối liên hệ giữa tần số tương tự F (Hz), chu kỳ T và tần số góc ω. | **Bài 1:** `1_Introduction.pdf` (Tần số, chu kỳ và tốc độ lấy mẫu).<br>**Bài 5:** `5_Frequency Analysis of Signals.pdf` (Chuỗi Fourier và các họa tần/hài - Harmonics: f_k = k · f₀). |
| **6** | **Maximum Trace & Ước lượng đỉnh phổ**<br>*(Công thức 5, 6, 7 trang 6)* | Tìm bin DFT có năng lượng cực đại, tính trung bình và độ lệch chuẩn của các hài. | **Chương 13 (Mục 13.1 - 13.2, Trang 904-920):** Ước lượng tần số tín hiệu hình sin trong nhiễu bằng cực đại của Periodogram (Periodogram peak estimation). | **Bài 6 & 7:** `6_Discrete Fourier Transform.pdf` & `7_Efficient Computation of DFT_Fast Fourier Transform.pdf`. |
| **7** | **Xấp xỉ Gauss (Gaussian Approximation)**<br>*(Công thức 8 trang 7)* | Nội suy đường cong Gauss quanh đỉnh phổ để xác định tâm tần số chính xác hơn lưới DFT. | **Chương 7 (Mục 7.3, Trang 480-495):** Hiện tượng "hàng rào lưới" (Picket-Fence Effect) của DFT và các kỹ thuật nội suy phổ liên tục. | **Bài STFT:** Trang 29 - 30 (Nguyên lý bất định: đánh đổi giữa độ phân giải thời gian và tần số). |

---

## PHẦN II: BỘ CÂU HỎI THI BẢO VỆ (KÈM HƯỚNG DẪN TRẢ LỜI CHI TIẾT)

### NHÓM 1: CÂU HỎI VỀ BẢN CHẤT XỬ LÝ TÍN HIỆU SỐ (DSP CORE)
*(Thầy chấm chuyên môn rất hay hỏi nhóm này để kiểm tra xem bạn có hiểu sâu bản chất môn học hay chỉ đọc lướt slide)*

---

#### Câu 1: Tại sao bài báo không dùng biến đổi Fourier thông thường (FFT toàn bộ file ghi âm) mà bắt buộc phải dùng biến đổi Fourier thời gian ngắn (STFT) và Spectrogram?
* **Mục đích của người hỏi:** Kiểm tra kiến thức về tín hiệu dừng (Stationary) và không dừng (Non-stationary) trong slide STFT.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy và các bạn, biến đổi Fourier thông thường (FT/FFT) giả định tín hiệu là **dừng (stationary)**, nghĩa là các thành phần tần số tồn tại đồng đều trong suốt chiều dài thời gian ghi âm. Khi lấy FFT toàn bộ file, ta chỉ biết tín hiệu *có những tần số nào*, nhưng hoàn toàn *mất thông tin về thời điểm xuất hiện* của các tần số đó.
  > 
  > Trong thực tế bay của drone:
  > 1. Tín hiệu âm thanh là **tín hiệu không dừng (non-stationary)**: Drone có các giai đoạn cất cánh, bay treo giữ độ cao và hạ cánh. Ngay cả khi bay treo, bộ điều khiển PID bên trong drone liên tục thay đổi ga nhỏ để giữ cân bằng chống lại luồng gió xoáy, khiến tốc độ động cơ dao động nhẹ theo thời gian.
  > 2. STFT chia tín hiệu thành các đoạn ngắn (ở đây chọn cửa sổ khoảng 93 ms) đủ nhỏ để coi tín hiệu là dừng cục bộ trên đoạn đó, sau đó lấy FFT cho từng đoạn.
  > 3. Spectrogram chính là bình phương độ lớn của STFT, cho phép ta nhìn thấy rõ vệt biến thiên của tần số rotor theo trục thời gian, từ đó tách riêng đoạn drone đã bay ổn định và loại bỏ đoạn cất/hạ cánh."

---

#### Câu 2: Trong Spectrogram, độ phân giải thời gian và tần số phụ thuộc vào yếu tố nào? Có thể chọn cửa sổ để cả thời gian và tần số đều nét tuyệt đối được không?
* **Mục đích của người hỏi:** Kiểm tra nguyên lý bất định Heisenberg / Gabor (Slide 29–30 bài STFT).
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, chúng ta **không thể** làm cho cả độ phân giải thời gian và tần số cùng nét tùy ý, vì phải tuân theo **Nguyên lý bất định Heisenberg / Gabor**:
  > 
  > ```
  > Δt · Δf ≥ 1 / (4 · π)
  > ```
  > Trong đó:
  > - `Δt` là độ phân giải thời gian (chiều rộng cửa sổ trượt).
  > - `Δf` là độ phân giải tần số (`Δf = fs / N`, với `fs` là tần số lấy mẫu, `N` là số điểm cửa sổ).
  > 
  > **Quy luật đánh đổi:**
  > - Nếu chọn cửa sổ `N` lớn (cửa sổ dài trong miền thời gian): Phân giải tần số `Δf` rất mịn, vạch phổ rất nét, nhưng phân giải thời gian `Δt` bị nhòe (không biết chính xác sự kiện xảy ra ở mili-giây nào).
  > - Nếu chọn cửa sổ `N` nhỏ (cửa sổ ngắn): Phân giải thời gian rất tốt, nhưng phân giải tần số bị thô (các vạch tần số gần nhau bị dính vào nhau).
  > 
  > **Lựa chọn trong bài báo:** Tác giả ưu tiên cửa sổ dài (`N = 4096` điểm tại `fs = 44.1 kHz`, tương đương `Δf ≈ 10.8 Hz`, `Δt ≈ 93 ms`). Lựa chọn này rất chuẩn xác vì khi drone bay treo giữ độ cao, tốc độ động cơ thay đổi rất chậm, nên cần ưu tiên độ phân giải tần số cao để đo chính xác RPM."

---

#### Câu 3: Hiện tượng "Rò rỉ phổ" (Spectral Leakage) là gì? Việc dùng cửa sổ (Window) như Hanning, Hamming có tác dụng gì trong bài báo?
* **Mục đích của người hỏi:** Kiểm tra kiến thức về cửa sổ hóa (Windowing) trong Chương 4 & 8 sách Proakis.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, khi ta cắt một đoạn tín hiệu hữu hạn mà không xử lý gì, tương đương ta đang nhân tín hiệu với một **cửa sổ chữ nhật (Rectangular Window)**.
  > - Trong miền tần số, việc nhân trong miền thời gian tương đương với tích chập phổ tín hiệu với hàm `sinc`. Hàm `sinc` của cửa sổ chữ nhật có các thùy phụ (side lobes) rất lớn (chỉ giảm khoảng -13 dB so với đỉnh chính).
  > - Năng lượng từ đỉnh tần số chính sẽ bị 'rò rỉ' lan sang các dải tần lân cận qua các thùy phụ này, làm nhòe phổ hoặc che lấp các tần số yếu xung quanh. Hiện tượng này gọi là **rò rỉ phổ (Spectral Leakage)**.
  > 
  > **Giải pháp:** Nhân đoạn tín hiệu với các hàm cửa sổ làm mượt (như Hanning, Hamming, Blackman). Các cửa sổ này giảm dần biên độ về 0 ở hai mép, giúp triệt tiêu bước nhảy đột ngột, làm giảm các thùy phụ xuống rất sâu (-31 dB đến -41 dB), ngăn năng lượng rò rỉ ra ngoài và giúp vạch phổ của rotor nổi rõ, dễ bắt đỉnh."

---

#### Câu 4: Tại sao tác giả phải dùng 3 bộ lọc thông dải (Band-pass Filter) trước khi tìm vết cực đại (Maximum Trace)?
* **Mục đích của người hỏi:** Kiểm tra vai trò của bộ lọc số trong việc tiền xử lý tín hiệu.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, việc lọc thông dải có 3 lý do cốt lõi:
  > 1. **Khử nhiễu môi trường:** File âm thanh thu bằng micro máy quay thông thường có rất nhiều tạp âm ngoài trường bay (tiếng người nói chuyện ở dải dưới 1 kHz, tiếng quạt gió của thiết bị phòng lab...). Lọc thông dải giúp loại bỏ hoàn toàn các dải nhiễu này.
  > 2. **Giới hạn không gian tìm kiếm cực đại:** Nếu tìm đỉnh lớn nhất trên toàn dải từ 0 đến 22 kHz, giải thuật có thể bắt nhầm vào tiếng ồn hoặc các tần số khác. Bộ lọc dải thông giới hạn thuật toán chỉ tìm đỉnh trong một 'chiếc hộp' hẹp quanh tần số quan tâm (hài 1 quanh 4.15 kHz, hài 2 quanh 8.3 kHz, hài 3 quanh 12.5 kHz).
  > 3. **Không đòi hỏi bộ lọc bậc cao:** Như tác giả nêu, không cần bộ lọc quá hẹp hay bậc cao phức tạp, chỉ cần dải thông chứa trọn vẹn dải di động của hài là đủ."

---

#### Câu 5: Giới hạn độ phân giải của DFT rời rạc là Δf = fs / N. Tại sao phương pháp Xấp xỉ Gauss (Gaussian Approximation) lại giải quyết được điểm yếu này?
* **Mục đích của người hỏi:** Kiểm tra kiến thức về Picket-fence effect và phương pháp ước lượng phổ liên tục.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, trong DFT rời rạc, phổ tần số chỉ được tính tại các vạch rời rạc cách nhau `Δf = fs / N` (ví dụ `10.8 Hz/bin`). Hiện tượng này gọi là **hiệu ứng hàng rào lưới (Picket-Fence Effect)**. Nếu tần số thực của động cơ rơi vào khoảng giữa hai bin DFT (ví dụ giữa bin 4148 Hz và bin 4158 Hz), giải thuật Maximum Trace chỉ có thể chọn 1 trong 2 bin, dẫn đến sai số lượng tử hóa tần số.
  > 
  > **Phương pháp Xấp xỉ Gauss:**
  > - Tác giả lấy tất cả các điểm có biên độ lớn hơn hoặc bằng 80% giá trị đỉnh xung quanh vạch phổ, sau đó khớp (fit) các điểm này vào một đường cong phân phối chuẩn Gauss:
  > 
  > ```
  > γ = (1 / (σ · √(2 · π))) · e^(- (ζ - ζ_trung_bình)² / (2 · σ²))
  > ```
  > Trong đó:
  > - `ζ` là biến tần số liên tục.
  > - `ζ_trung_bình` là tâm đối xứng của hàm Gauss (tần số trung bình).
  > - `σ` là độ lệch chuẩn của phổ.
  > 
  > - Tâm đỉnh Gauss `ζ_trung_bình` là một số thực liên tục, có thể nằm chính xác ở bất kỳ vị trí nào giữa hai bin rời rạc. Đây chính là kỹ thuật **nội suy phổ (Spectral Interpolation)** giúp vượt qua độ phân giải hữu hạn của DFT."

---

### NHÓM 2: CÂU HỎI VỀ MÔ HÌNH THỰC NGHIỆM VÀ KHÍ ĐỘNG HỌC DRONE

---

#### Câu 6: Trong công thức đổi sang RPM: `RPM = (60 · ζ) / (b · r)`, tại sao lại có hệ số b = 8? Giải thích của tác giả có hợp lý không?
* **Mục đích của người hỏi:** Đánh giá mức độ đọc kỹ và tư duy phản biện vật lý của nhóm.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy:
  > - Trong công thức: `RPM` là tốc độ quay cánh quạt (vòng/phút), `ζ` là tần số âm thanh (Hz), `r = 8.625` là tỉ số truyền giảm tốc của hộp số AR.Drone.
  > - Tác giả giải thích hệ số `b = 8` là do 'drone có 4 cánh quạt, mỗi cánh quạt có 2 lá (4 × 2 = 8)'.
  > 
  > **Nhóm xin phản biện điểm này:**
  > 1. Về mặt âm học khí động, tần số cánh quạt đi qua (Blade Pass Frequency - BPF) được tính riêng cho từng rotor: `BPF = (Số lá cánh) × RPM / 60 = 2 × 3610 / 60 ≈ 120 Hz`. Âm thanh của 4 rotor phát ra cùng tần số thì phổ chỉ có đỉnh ở 120 Hz, chứ không cộng dồn tần số thành `8 × 120 Hz` được!
  > 2. Vạch tần số mà bài báo đo được nằm ở khoảng **4152 Hz**. Nếu tính ngược lại: `4152 / 8.625 ≈ 481.4 Hz`, nhân với 60 ra **28 880 RPM**, đây chính là **tốc độ quay của trục motor điện** (khớp với thông số 28 500 RPM trong datasheet).
  > 3. Tần số `4152 Hz` thực chất là tần số ăn khớp răng của bánh răng (Gear Mesh Frequency) hoặc tần số chuyển mạch điện từ (Pole-passing frequency) của motor không chổi than, nhân với một số hài cơ khí.
  > → Do đó, hệ số `b = 8` nên được hiểu là **hệ số hiệu chỉnh thực nghiệm** của chữ ký âm thanh cụ thể trên drone Parrot AR.Drone, chứ cách giải thích '4 cánh × 2 lá' của tác giả là chưa chính xác về bản chất âm học."

---

#### Câu 7: Drone có 4 động cơ, tại sao bài báo lại coi như 4 động cơ quay cùng tốc độ ω? Trong thực tế bay treo chúng có quay giống hệt nhau không?
* **Mục đích của người hỏi:** Đánh giá hiểu biết về cơ chế điều khiển quadrotor thực tế.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, trong lý thuyết mô hình hóa lý tưởng khi bay treo tĩnh tuyệt đối trong không gian không trọng lực hoặc không có gió, tổng lực đẩy cân bằng trọng lực và 4 động cơ chia đều tải:
  > 
  > ```
  > Σ fᵢ = 4 · C_f · ω² = m · g
  > ```
  > Trong đó:
  > - `fᵢ` là lực đẩy của động cơ thứ i.
  > - `m` là khối lượng drone, `g = 9.8 m/s²` là gia tốc trọng trường.
  > - `C_f` là hằng số lực đẩy khí động học.
  > 
  > **Trong thực tế:**
  > - Drone Parrot AR.Drone chỉ có 1 micro gắn ngoài phòng bay thu âm thanh chung. Micro này thu nhận tổng hòa âm thanh của cả 4 động cơ.
  > - Để giữ cân bằng góc nghiêng (Roll, Pitch) và hướng mũi (Yaw), bộ điều khiển PID trên drone luôn điều chỉnh ga 4 động cơ chênh lệch nhau vài chục RPM (động cơ này quay nhanh hơn một chút, động cơ kia quay chậm hơn một chút).
  > - Vì vậy, vạch phổ trên Spectrogram thực chất bị bè rộng ra một chút. Tần số cực đại mà bài báo tìm được chính là **tốc độ quay trung bình của 4 động cơ**. Giả thiết 4 động cơ quay bằng nhau là một xấp xỉ hợp lý để ước lượng giá trị trung bình của `C_f` cho toàn bộ khung bay."

---

### NHÓM 3: CÂU HỎI PHẢN BIỆN & LỖI BÀI BÁO (PHẦN ĂN ĐIỂM XUẤT SẮC)

---

#### Câu 8: Nhóm đã kiểm chứng lại các số liệu và công thức trong bài báo như thế nào? Có phát hiện lỗi sai sót nào của tác giả không?
* **Mục đích của người hỏi:** Thể hiện tinh thần nghiên cứu độc lập, đọc sâu và làm chủ số liệu.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, trong quá trình phân tích bài báo, Nhóm 5 đã lập trình tính toán lại toàn bộ dữ liệu và phát hiện **3 điểm thiếu nhất quán / lỗi số học** đáng chú ý của bài báo:
  > 
  > **1. Phát hiện lỗi tính toán số học ở Bảng kết quả (Table 1 & Table 2):**
  > - Ở hàng 'Vỏ lớn' (khối lượng `m = 462 g`, tốc độ góc `ω = 400.05 rad/s`):
  >   Áp dụng công thức tác giả nêu:
  >   ```
  >   C_f = (m · g) / ω² = (462 · 9.8) / (400.05)² = 0.02829 N·s²
  >   ```
  >   Nhưng bài báo lại in kết quả là **0.02890 N·s²** (lệch khoảng 2.1%). Nguyên nhân có thể do tác giả lấy nhầm khối lượng vỏ 59g cộng vào thành 472g khi bấm máy tính.
  > - **Điều thú vị:** Nếu sửa lại lỗi tính toán này về đúng `0.02829 N·s²`, thì hằng số `C_f` của cả 3 cấu hình (Không vỏ: `0.02831`, Vỏ nhỏ: `0.02834`, Vỏ lớn: `0.02829`) gần như **bằng phẳng tuyệt đối**! Điều này càng củng cố mạnh mẽ kết luận `C_f` là hằng số khí động bất biến.
  > 
  > **2. Lỗi thiếu nhất quán về khối lượng vỏ lớn:**
  > - Trang 4 bài báo viết: 'vỏ lớn thêm 59 g (14.3%) vào 413 g'. Đúng ra `413 + 59 = 472 g`. Nhưng trong các bảng kết quả và hình vẽ, tác giả lại dùng con số `462 g` (tức chỉ tăng 49 g).
  > 
  > **3. Lỗi in ấn công thức toán:**
  > - Công thức (6) tính độ lệch chuẩn: tác giả đặt `|ζᵢ - ζ_trung_bình|` dưới căn bậc hai, trong khi đúng chuẩn phương sai phải là căn bậc hai của trung bình bình phương sai số `(ζᵢ - ζ_trung_bình)²`.
  > - Công thức (8) xấp xỉ Gauss: bị thiếu dấu bình phương ở số mũ `e^(-(ζ - ζ_trung_bình)² / (2σ²))`."

---

#### Câu 9: Bài báo so sánh 2 phương pháp (Maximum Trace và Xấp xỉ Gauss) và kết luận chúng sai lệch nhau chỉ 0.038%. Nhóm đánh giá thế nào về cách chứng minh này? Có phép kiểm chứng nào độc lập và thuyết phục hơn không?
* **Mục đích của người hỏi:** Đánh giá năng lực tư duy khoa học vượt ra ngoài bài báo.
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, việc hai phương pháp Maximum Trace và Gauss cho kết quả trùng nhau 99.96% là điều hiển nhiên, vì cả hai phương pháp đều chạy trên **cùng một tập dữ liệu âm thanh đã lọc**, và hàm Gauss cũng lấy đỉnh xung quanh điểm cực đại đó. Hai giải thuật cùng chạy trên một dữ liệu giống nhau thì không thể coi là kiểm chứng chéo độc lập hoàn toàn.
  > 
  > **Phép kiểm chứng độc lập thuyết phục nhất mà Nhóm 5 đã thực hiện:**
  > Chúng em dựa trên quy luật vật lý căn bậc hai: vì lực nâng `f = C_f · ω²` cân bằng với trọng lượng `m · g`, nên khi `C_f` là hằng số, tốc độ quay bắt buộc phải tỉ lệ với căn bậc hai của khối lượng:
  > 
  > ```
  > ω ∝ √m   hay   (ω₂ / ω₁) = √(m₂ / m₁)
  > ```
  > **Kiểm chứng với số liệu thực nghiệm:**
  > - Tỉ số giữa Cấu hình 2 (Vỏ nhỏ 444g) và Cấu hình 1 (Không vỏ 413g):
  >   * Thực nghiệm đo được: `3742 / 3610 = 1.0365`
  >   * Lý thuyết căn bậc hai: `√(444 / 413) = 1.0369`
  >   * **Sai lệch chỉ 0.038%!**
  > - Tỉ số giữa Cấu hình 3 (Vỏ lớn 462g) và Cấu hình 1 (Không vỏ 413g):
  >   * Thực nghiệm đo được: `3820 / 3610 = 1.0581`
  >   * Lý thuyết căn bậc hai: `√(462 / 413) = 1.0577`
  >   * **Sai lệch chỉ 0.040%!**
  > 
  > → Sự trùng khớp gần như tuyệt đối giữa tốc độ đo được từ Spectrogram và định luật vật lý căn bậc hai chính là bằng chứng đanh thép nhất chứng minh phương pháp phân tích Spectrogram của bài báo là hoàn toàn chính xác."

---

#### Câu 10: Phương pháp này có những hạn chế gì? Nếu nhóm tiếp tục làm đồ án hoặc bài báo phát triển tiếp, nhóm sẽ cải tiến điểm nào?
* **Mục đích của người hỏi:** Đánh giá tiềm năng nghiên cứu và hướng phát triển (Future work).
* **Hướng dẫn trả lời:**
  > "Thưa Thầy, bài báo có 3 hạn chế chính và Nhóm 5 xin đề xuất các hướng cải tiến kỹ thuật xử lý tín hiệu như sau:
  > 
  > 1. **Chưa đo được riêng từng motor:** Bài báo chỉ dùng 1 micro thu âm tổng, nên chỉ đo được tốc độ bình quân của cả 4 motor.
  >    * *Đề xuất cải tiến:* Sử dụng **mảng Micro (Microphone Array)** kết hợp kỹ thuật **Tạo búp sóng số (Digital Beamforming)** hoặc thuật toán **Tách nguồn mù (Blind Source Separation - ICA / NMF)** trên ma trận Spectrogram để bóc tách riêng tín hiệu âm thanh của từng motor 1, 2, 3, 4. Khi đó ta có thể phát hiện được motor nào bị chai bi, mòn cánh hoặc quay lệch.
  > 2. **Chưa xét hiệu ứng Doppler:** Bài báo chỉ đo khi drone bay treo giữ độ cao 1 m (đứng yên tương đối so với micro). Nếu drone bay di chuyển tốc độ cao, tần số âm thanh sẽ bị dịch chuyển Doppler (`f_thu = f_phat · v / (v ± v_drone)`).
  >    * *Đề xuất cải tiến:* Bổ sung khối giải thuật bù trừ hiệu ứng Doppler dựa trên vận tốc ước lượng từ IMU hoặc camera quang học.
  > 3. **Dải kiểm thử khối lượng hẹp:** Tác giả mới chỉ thử từ 413g đến 462g (tốc độ quay chỉ từ 3600 đến 3820 RPM), chưa kiểm tra ở tốc độ tối đa (28 500 RPM của motor).
  >    * *Đề xuất cải tiến:* Mở rộng thí nghiệm với các mức tải trọng lớn hơn để kiểm chứng xem hằng số `C_f` có bị phi tuyến hóa khi cánh quạt quay ở tốc độ cực đại hay không."

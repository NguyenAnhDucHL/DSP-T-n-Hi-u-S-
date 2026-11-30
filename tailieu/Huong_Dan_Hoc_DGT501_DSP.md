# TỔNG QUAN VÀ HƯỚNG DẪN HỌC MÔN XỬ LÝ TÍN HIỆU SỐ (DGT501 - DSP)

---

## I. TỔNG QUAN VỀ THƯ MỤC VÀ MÔN HỌC

Toàn bộ tài liệu trong thư mục này thuộc môn học **DGT501 - Digital Signal Processing (Xử lý tín hiệu số - DSP)** do TS. Phan Duy Hùng biên soạn và giảng dạy. Môn học trang bị kiến thức từ nền tảng toán học thời gian rời rạc, thiết kế bộ lọc số kinh điển cho đến các kỹ thuật phân tích hiện đại (STFT, Wavelet) và ứng dụng thực tiễn trong Trí tuệ nhân tạo (AI/ML), Âm thanh, Y sinh và Điều khiển.

---

## II. CHI TIẾT NỘI DUNG TỪNG FILE PDF

### 1. Giáo trình chuẩn quốc tế (Textbook)
* **File:** `Digital Signal Processing International Edition_Textbook.pdf`
* **Tác giả:** John G. Proakis & Dimitris K. Manolakis (Ấn bản thứ 4, hơn 1000 trang).
* **Nội dung:** Cuốn "kinh thánh" của ngành Xử lý tín hiệu số thế giới. Cung cấp đầy đủ toàn bộ chứng minh toán học, giải thích lý thuyết chi tiết, ví dụ minh họa và bài tập của tất cả các bài học trong slide.

---

### 2. Chuỗi slide bài giảng lý thuyết nền tảng

#### Slide 1: `1_Introduction.pdf` (Giới thiệu chung về DSP)
* **Nội dung chính:**
  * Khái niệm tín hiệu, hệ thống và xử lý tín hiệu; vì sao nên chuyển từ xử lý tương tự (Analog) sang xử lý số (Digital).
  * Phân loại tín hiệu: Liên tục vs Rời rạc, Ngẫu nhiên vs Xác định, Tín hiệu đa kênh, Tín hiệu đa chiều.
  * Quá trình chuyển đổi Tương tự - Số (A/D Conversion):
    * **Lấy mẫu (Sampling):** Định lý lấy mẫu Nyquist-Shannon quy định tần số lấy mẫu phải thỏa mãn: `Fs >= 2 * Fmax` (với Fmax là tần số cao nhất của tín hiệu) để không bị hiện tượng chồng phổ (Aliasing).
    * **Lượng tử hóa (Quantization):** Rời rạc hóa biên độ tín hiệu thành các mức số cố định.
    * **Mã hóa (Coding):** Biểu diễn các mức lượng tử thành các chuỗi bit nhị phân (0 và 1).

#### Slide 2: `2_Discrete-Time Signals and Systems.pdf` (Tín hiệu và Hệ thống thời gian rời rạc)
* **Nội dung chính:**
  * Các dãy tín hiệu cơ bản: Xung đơn vị `delta[n]`, bước nhảy đơn vị `u[n]`, hàm dốc, hàm mũ và hàm sin rời rạc.
  * Các phép toán cơ bản: Dịch thời gian `x[n - k]`, đảo thời gian, cộng, nhân và tỉ lệ tín hiệu.
  * Phân loại hệ thống: Tuyến tính (Linear), Bất biến thời gian (Time-Invariant) -> Hệ LTI (Linear Time-Invariant).
  * Phép tính tích chập rời rạc (Convolution): `y[n] = x[n] * h[n] = tổng theo k của (x[k] * h[n - k])`.
  * Khảo sát tính chất hệ thống: Tính nhân quả (Causality: `h[n] = 0` khi `n < 0`), tính ổn định BIBO (ngõ vào bị chặn thì ngõ ra bị chặn: tổng độ lớn của `|h[n]|` phải hữu hạn).
  * Biểu diễn hệ thống bằng phương trình sai phân tuyến tính hệ số hằng (LCCDE).

#### Slide 3: `4_The Z Transform and its application to the analysis of LTI Systems.pdf` (Biến đổi Z và ứng dụng phân tích hệ LTI)
* **Nội dung chính:**
  * Định nghĩa biến đổi Z: Chuyển tín hiệu từ miền thời gian rời rạc sang mặt phẳng phức z.
  * Miền hội tụ (ROC - Region of Convergence) và các tính chất hình học của ROC.
  * Biến đổi Z ngược (Inverse Z-transform): Phương pháp khai triển phân thức hữu tỉ (Partial Fraction Expansion).
  * Hàm truyền đạt của hệ thống: `H(z) = Y(z) / X(z)`.
  * Sơ đồ Cực và Không (Poles and Zeros): Vị trí các nghiệm cực (Poles) quyết định tính ổn định của hệ thống:
    * Hệ thống nhân quả sẽ ổn định khi và chỉ khi **tất cả các cực đều nằm hoàn toàn bên trong vòng tròn đơn vị** (`|z| < 1`).

#### Slide 4: `5_Frequency Analysis of Signals.pdf` (Phân tích tín hiệu trong miền tần số)
* **Nội dung chính:**
  * Biến đổi Fourier thời gian rời rạc (DTFT - Discrete-Time Fourier Transform).
  * Phổ tần số rời rạc có tính chất tuần hoàn với chu kỳ `2 * pi`.
  * Mối liên hệ giữa DTFT và biến đổi Z: DTFT là trường hợp đặc biệt của biến đổi Z khi biến số z nằm trên vòng tròn đơn vị (thay `z = e^(j * omega)`).
  * Đáp ứng tần số của hệ thống LTI gồm hai thành phần: Đáp ứng biên độ `|H(omega)|` (độ phóng đại hoặc suy hao) và Đáp ứng pha `goc(H(omega))` (độ trễ tín hiệu).

#### Slide 5: `6_Discrete Fourier Transform.pdf` (Biến đổi Fourier rời rạc - DFT)
* **Nội dung chính:**
  * DTFT có phổ tần số liên tục nên máy tính không xử lý trực tiếp được -> cần rời rạc hóa phổ bằng phép biến đổi DFT N-điểm.
  * Công thức tính thuận DFT và tính ngược IDFT.
  * Sự khác biệt cốt lõi: Tích chập vòng (Circular Convolution) vs Tích chập tuyến tính (Linear Convolution). Cách bù số 0 (Zero-padding) để tính tích chập tuyến tính bằng DFT.
  * Các thuật toán lọc tín hiệu độ dài lớn: Phương pháp Overlap-Add và Overlap-Save.

#### Slide 6: `7_Efficient Computation of DFT_Fast Fourier Transform.pdf` (Thuật toán biến đổi Fourier nhanh - FFT)
* **Nội dung chính:**
  * Giới hạn của DFT: Tính toán trực tiếp cần độ phức tạp bậc `O(N^2)`, rất chậm khi N lớn.
  * Nguyên lý thuật toán FFT: Chia bài toán lớn thành các bài toán nhỏ hơn (Divide-and-Conquer).
  * Thuật toán Radix-2:
    * Phân chia theo thời gian (DIT-FFT: Decimation-in-Time).
    * Phân chia theo tần số (DIF-FFT: Decimation-in-Frequency).
  * Sơ đồ đồ hình cánh bướm (Butterfly diagram) và kỹ thuật đảo bit vị trí (Bit-reversal).
  * Kết quả: Giảm độ phức tạp tính toán xuống mức `O(N * log2(N))`.

#### Slide 7: `8_Design of Digital Filters FIR.pdf` (Thiết kế bộ lọc số FIR)
* **Nội dung chính:**
  * Bộ lọc số có đáp ứng xung hữu hạn (FIR - Finite Impulse Response).
  * Ưu điểm vượt trội: Dễ dàng đạt được pha tuyến tính hoàn hảo (Linear Phase - không làm méo dạng tín hiệu) và luôn luôn ổn định (do không có nghiệm cực ngoài gốc tọa độ).
  * Các phương pháp thiết kế:
    * Phương pháp cửa sổ (Windowing Method): Dùng các hàm cửa sổ như Rectangular, Hamming, Hanning, Blackman, Kaiser để cắt xén đáp ứng xung lý tưởng.
    * Phương pháp lấy mẫu tần số (Frequency Sampling).
    * Phương pháp tối ưu hóa cực tiểu sai số (Parks-McClellan / Chebyshev).

#### Slide 8: `9_Design of Digital Filters IIR.pdf` (Thiết kế bộ lọc số IIR)
* **Nội dung chính:**
  * Bộ lọc số có đáp ứng xung vô hạn (IIR - Infinite Impulse Response).
  * Ưu điểm: Bậc của bộ lọc nhỏ hơn rất nhiều so với FIR để đạt được cùng độ dốc suy hao (tiết kiệm bộ nhớ và tính toán). Nhược điểm: Pha phi tuyến và có nguy cơ mất ổn định nếu nghiệm cực rơi ra ngoài vòng tròn đơn vị.
  * Thiết kế từ các bộ lọc tương tự mẫu: Butterworth (đáp ứng bằng phẳng nhất), Chebyshev (đáp ứng dốc hơn nhưng có gợn sóng).
  * Kỹ thuật biến đổi sang miền số:
    * Phương pháp bất biến xung (Impulse Invariance).
    * Phương pháp biến đổi song tuyến tính (Bilinear Transformation) và kỹ thuật tiền uốn tần số (Pre-warping) để khắc phục hiện tượng méo tần số phi tuyến.

---

### 3. Chuyên đề phân tích tín hiệu thời gian thực & hiện đại

#### Slide 9: `ShortTimeFourierTransform.pdf` (Biến đổi Fourier thời gian ngắn - STFT)
* **Nội dung chính:**
  * Nhược điểm của biến đổi Fourier tiêu chuẩn: Chỉ cho biết tín hiệu chứa những tần số nào, nhưng **hoàn toàn không cho biết các tần số đó xuất hiện vào thời điểm nào** (thất bại với các tín hiệu phi dừng như tiếng nói, âm nhạc, sóng não, điện tim).
  * Nguyên lý STFT: Chia tín hiệu thành các đoạn ngắn bằng một cửa sổ thời gian trượt dần, sau đó tính Fourier cho từng đoạn.
  * Biểu đồ phổ (Spectrogram): Trực quan hóa tín hiệu trên mặt phẳng 2 chiều gồm trục Thời gian và trục Tần số.
  * Giới hạn: Nguyên lý bất định Heisenberg-Gabor: Cửa sổ rộng thì phân giải tần số tốt nhưng phân giải thời gian kém; cửa sổ hẹp thì ngược lại.

#### Slide 10: `Wavelets.pdf` (Biến đổi Wavelet)
* **Nội dung chính:**
  * Khắc phục triệt để nhược điểm cửa sổ cố định của STFT bằng phân tích đa độ phân giải (Multiresolution Analysis):
    * Tần số cao: Dùng cửa sổ thời gian hẹp (độ phân giải thời gian cao để bắt các biến động nhanh).
    * Tần số thấp: Dùng cửa sổ thời gian rộng (độ phân giải tần số cao để phân tách các âm trầm).
  * Biến đổi Wavelet liên tục (CWT) và rời rạc (DWT).
  * Các họ hàm Wavelet thông dụng: Haar, Daubechies (db), Symlets, Coiflets.
  * Cấu trúc ngân hàng bộ lọc (Filter Banks) chia tín hiệu thành 2 phần: Thành phần xấp xỉ (Approximation) và Thành phần chi tiết (Detail).
  * Ứng dụng: Khử nhiễu tín hiệu (Denoising), nén dữ liệu và trích xuất đặc trưng cho các mô hình AI/Machine Learning.

---

### 4. Thư mục bài báo nghiên cứu ứng dụng (`Papers4Reading/` - 50 bài báo)
Đây là tập hợp 50 bài báo khoa học thực tế áp dụng DSP vào các bài toán hiện đại:
* **Tín hiệu Y sinh (Biomedical):**
  * Paper 4: Mô hình STFT kết hợp mạng CNN để phân loại nhịp tim ECG và phát hiện rối loạn nhịp tim.
  * Paper 10: Nhận dạng âm thanh tim bằng biến đổi Wavelet Scattering kết hợp Twin-SVM.
  * Paper 15: Dự đoán huyết áp không xâm lấn từ tín hiệu quang thể tích PPG bằng LSTM và phân tích thời gian - tần số.
  * Paper 33, 34: Nhận biết cảm xúc và phát hiện cơn động kinh qua sóng não EEG bằng Wavelet.
* **Âm thanh và Tiếng nói (Audio & Speech):**
  * Paper 2, 44: Khử nhiễu giọng nói bằng Wavelet và Differentiable Signal Processing.
  * Paper 14: Nhận dạng nhạc cụ bằng thuật toán XGBoost kết hợp trích xuất đặc trưng phổ.
  * Paper 31: Tách nguồn âm thanh bằng ảnh phân bố áp suất âm thanh và Machine Learning.
* **Điều khiển, Robot và Drone (UAV / Robotics):**
  * Paper 11, 21, 22: Ứng dụng bộ lọc Kalman (EKF, UKF) trong ước lượng dung lượng pin Lithium-ion, phát hiện lỗi cảm biến mạng IoT, định vị robot ngầm AUV.
  * Paper 27: Nhận dạng mô hình lực đẩy UAV bằng phân tích Spectrogram.
* **Xu hướng tiên tiến mới:**
  * Paper 16, 19, 20, 37: Xử lý tín hiệu trên đồ thị (Graph Signal Processing - GSP).
  * Paper 50: Wavelet-GPT (Tích hợp biến đổi Wavelet vào mô hình ngôn ngữ lớn LLM).

---

## III. HƯỚNG DẪN LỘ TRÌNH VÀ PHƯƠNG PHÁP HỌC HIỆU QUẢ

### Giai đoạn 1: Xây dựng nền tảng (Tuần 1 - 3)
* **Mục tiêu:** Nắm vững tín hiệu rời rạc, tính tích chập và biến đổi Z.
* **Học các file:** `1_Introduction.pdf`, `2_Discrete-Time Signals and Systems.pdf`, `4_The Z Transform...pdf`.
* **Kỹ năng cần đạt:**
  1. Biết cách kiểm tra điều kiện lấy mẫu `Fs >= 2 * Fmax`.
  2. Tính được tích chập bằng tay bằng phương pháp lập bảng hoặc phương pháp trượt tín hiệu.
  3. Tìm được hàm truyền đạt `H(z)`, vẽ được sơ đồ cực - không và kết luận hệ thống có ổn định hay không (xem các cực có nằm trong vòng tròn bán kính 1 hay không).

### Giai đoạn 2: Công cụ phân tích phổ và thiết kế bộ lọc (Tuần 4 - 7)
* **Mục tiêu:** Hiểu rõ DFT, FFT và cách tạo ra bộ lọc số FIR, IIR.
* **Học các file:** `5_Frequency Analysis...pdf`, `6_Discrete Fourier...pdf`, `7_Efficient Computation...pdf`, `8_Design...FIR.pdf`, `9_Design...IIR.pdf`.
* **Kỹ năng cần đạt:**
  1. Phân biệt được sự khác nhau giữa tích chập tuyến tính và tích chập vòng; biết cách chèn số 0 (Zero-padding).
  2. Vẽ và giải thích được sơ đồ cánh bướm của thuật toán Radix-2 FFT.
  3. Nắm được bảng so sánh ưu/nhược điểm của FIR vs IIR và biết cách chọn loại cửa sổ (Hamming, Hanning, Kaiser) khi thiết kế FIR.

### Giai đoạn 3: Kỹ thuật hiện đại & Thực hành lập trình (Tuần 8 - 10)
* **Mục tiêu:** Phân tích tín hiệu âm thanh / y sinh thực tế và trực quan hóa dữ liệu.
* **Học các file:** `ShortTimeFourierTransform.pdf`, `Wavelets.pdf`.
* **Thực hành với Python:**
  * Dùng thư viện `numpy`, `scipy.signal` và `matplotlib`:
    * Đọc 1 file âm thanh `.wav`.
    * Dùng hàm `scipy.signal.stft` để tạo biểu đồ phổ Spectrogram.
    * Dùng thư viện `pywt` (PyWavelets) thực hiện biến đổi DWT để lọc nhiễu tín hiệu.
    * Thiết kế bộ lọc Butterworth bằng `scipy.signal.butter` và áp dụng lọc bằng `scipy.signal.lfilter`.

### Giai đoạn 4: Đọc Paper và hoàn thành đồ án / Báo cáo (Tuần 11+)
* **Mục tiêu:** Chọn 1 bài báo trong thư mục `Papers4Reading` để làm tiểu luận hoặc đề tài môn học.
* **Phương pháp đọc paper hiệu quả:**
  1. **Bước 1 (Đọc lướt Abstract & Conclusion):** Nắm rõ bài báo giải quyết bài toán gì (ví dụ: phát hiện bệnh tim ECG, nhận dạng nhạc cụ hay ước lượng pin).
  2. **Bước 2 (Đọc Methodology):** Tìm xem tác giả dùng công cụ DSP nào ở khâu tiền xử lý (Dùng STFT tạo ảnh phổ, dùng Wavelet lọc nhiễu, hay dùng bộ lọc Kalman).
  3. **Bước 3 (Đọc Feature Extraction & Model):** Xem cách tác giả đưa các đặc trưng sau khi xử lý DSP vào các thuật toán AI (CNN, SVM, XGBoost, LSTM).
  4. **Bước 4 (Thực hành mô phỏng):** Tải tập dữ liệu mẫu tương tự trên mạng (như PhysioNet, Kaggle) để chạy thử nghiệm các bước xử lý tín hiệu.

---

## IV. BẢNG TỔNG KẾT SO SÁNH CÁC KHÁI NIỆM QUAN TRỌNG

| Tiêu chí | Bộ lọc FIR | Bộ lọc IIR |
| :--- | :--- | :--- |
| **Đáp ứng xung** | Chiều dài hữu hạn | Chiều dài vô hạn (có hồi tiếp) |
| **Độ ổn định** | Luôn luôn ổn định | Có thể mất ổn định nếu cực nằm ngoài vòng tròn đơn vị |
| **Tính chất pha** | Tuyến tính hoàn hảo (không méo dạng sóng) | Phi tuyến (gây méo pha giữa các tần số) |
| **Bậc bộ lọc** | Bậc cao (cần nhiều phép tính và bộ nhớ hơn) | Bậc thấp (tính toán nhanh, gọn nhẹ) |
| **Phương pháp thiết kế** | Phương pháp hàm cửa sổ, lấy mẫu tần số | Biến đổi song tuyến tính từ bộ lọc tương tự (Butterworth, Chebyshev) |

| Công cụ | Phạm vi ứng dụng tối ưu | Hạn chế |
| :--- | :--- | :--- |
| **Fourier tiêu chuẩn (FT/DFT/FFT)** | Tín hiệu dừng (tần số không đổi theo thời gian) | Mất hoàn toàn thông tin thời gian xuất hiện tần số |
| **STFT (Spectrogram)** | Tín hiệu phi dừng (âm thanh, tiếng nói ngắn) | Độ phân giải thời gian và tần số bị cố định bởi kích thước cửa sổ |
| **Wavelet (CWT/DWT)** | Tín hiệu y sinh (ECG, EEG), tín hiệu xung đột biến, khử nhiễu | Tính toán phức tạp hơn, cần chọn hàm wavelet mẹ phù hợp |

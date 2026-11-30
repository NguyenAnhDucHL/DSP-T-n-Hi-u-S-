# GIẢI THÍCH CHI TIẾT TỪNG TRANG VÀ TỪNG BIỂU ĐỒ BÀI 2 (DGT501)
## Chuyên đề: Tín hiệu và Hệ thống thời gian rời rạc (Discrete-Time Signals and Systems)
* **Tài liệu nguồn:** Slide bài giảng `2_Discrete-Time Signals and Systems.pdf` (gồm 31 trang).
* **Biên soạn:** TS. Phan Duy Hùng (Đại học FPT), dựa theo giáo trình quốc tế của John G. Proakis & Dimitris K. Manolakis.
* **Quy ước cách viết trong tài liệu này:** Toàn bộ công thức được diễn giải bằng chữ và ký hiệu thuần túy, dễ đọc, không dùng mã công thức toán phức tạp.

---

# PHẦN 1: BÀI 2 NÓI VỀ CÁI GÌ? (TỔNG QUAN CỐT LÕI)

Trong đời sống thực tế, các tín hiệu như tiếng nói, âm nhạc, sóng điện tim, nhiệt độ đều là tín hiệu liên tục (chạy êm dịu theo thời gian). Nhưng máy tính và vi xử lý thì chỉ hiểu được các con số riêng rạc.

**Bài 2 trang bị 4 khối kiến thức nền tảng nhất của môn Xử lý tín hiệu số (DSP):**
1. **Tín hiệu rời rạc là gì?** Máy tính ghi lại tín hiệu ra sao (các que rời rạc), các tín hiệu mẫu kinh điển và các phép biến đổi (dịch trễ, lật ngược, nén mẫu).
2. **Hệ thống rời rạc là gì?** Các linh kiện cơ bản của mạch số (bộ nhân, bộ cộng, ô nhớ trễ) và 5 tiêu chuẩn phân loại hệ thống (tuyến tính, bất biến, nhân quả, ổn định, động/tĩnh).
3. **Phép tính tích chập (Convolution):** Cách xác định phản ứng đầu ra của một hệ thống bằng cách lấy tín hiệu đầu vào nhân - trượt qua "đáp ứng xung" của mạch. Phân biệt hai loại bộ lọc kinh điển là FIR và IIR.
4. **Cấu trúc phần cứng và Hàm tự tương quan:** Cách ghép nối các thanh ghi để tiết kiệm bộ nhớ trên chip, và cách dùng phép tự tương quan để dò tìm chu kỳ ẩn hoặc vớt tín hiệu bị chìm sâu trong nhiễu trắng.

---

# PHẦN 2: GIẢI THÍCH CHI TIẾT TỪ TRANG 1 ĐẾN TRANG 31

---

### TRANG 1: TRANG TIÊU ĐỀ
* **Nội dung:** Tên bài học: *Discrete-Time Signals and Systems* (Tín hiệu và Hệ thống thời gian rời rạc). Giảng viên: Phan Duy Hùng.

---

### TRANG 2: TÍN HIỆU RỜI RẠC VÀ 4 CÁCH BIỂU DIỄN
* **Nội dung lý thuyết:** Tín hiệu thời gian rời rạc được ký hiệu là `x(n)`, trong đó `n` là một số nguyên (chỉ số thứ tự mẫu: -2, -1, 0, 1, 2...). Có 4 cách biểu diễn:
  1. Vẽ đồ thị que (Graphical).
  2. Viết dạng hàm công thức (Functional).
  3. Lập bảng tra cứu số liệu (Tabular).
  4. Viết thành dãy số đặt trong ngoặc nhọn (Sequence).
* **Giải thích Biểu đồ (Figure 2.1.1 - Đồ thị tín hiệu rời rạc):**
  * **Trục ngang (ký hiệu n):** Trục thời gian rời rạc, chỉ nhận các số nguyên cách đều nhau: ... -3, -2, -1, 0, 1, 2, 3 ... Tuyệt đối không có các mốc thời gian lẻ như 0.5 hay 1.7.
  * **Trục đứng (ký hiệu x(n)):** Độ lớn (biên độ) thực tế của tín hiệu đo được tại mẫu thứ `n`.
  * **Các que thẳng đứng có đầu tròn:** Thể hiện việc rời rạc hóa tín hiệu.
    * Tại mẫu n = -2: que tụt xuống mức âm 0.8.
    * Tại mẫu n = -1: que nhô lên mức dương 0.5.
    * Tại mẫu n = 0: que đạt mức cao nhất bằng 1.0.
    * Tại mẫu n = 1: que có độ cao 0.8.
    * Tại mẫu n = 2: que có độ cao 0.5.

---

### TRANG 3: HAI TÍN HIỆU CƠ BẢN NHẤT (XUNG ĐƠN VỊ VÀ BƯỚC NHẢY)

* **Biểu đồ 1 (Figure 2.1.2 - Tín hiệu xung đơn vị, ký hiệu delta(n)):**
  * **Hình dáng:** Chỉ có duy nhất đúng một chiếc que cao bằng 1 tại vị trí gốc thời gian n = 0. Tại tất cả các vị trí khác trước và sau điểm 0, tín hiệu đều nằm bẹp dưới đất (bằng 0).
  * **Công thức bằng lời:**
    * delta(n) = 1 khi n = 0.
    * delta(n) = 0 khi n khác 0.
  * **Ý nghĩa:** Đây là tín hiệu "nguyên tử" quan trọng nhất của toàn môn học. Nó giống như một phát súng ngắn đúng một tích tắc để xem tiếng vọng của căn phòng ra sao (đo đáp ứng của hệ thống).

* **Biểu đồ 2 (Figure 2.1.3 - Tín hiệu bước nhảy đơn vị, ký hiệu u(n)):**
  * **Hình dáng:** Trước thời điểm 0 (các điểm n âm) thì tín hiệu bằng 0. Kể từ thời điểm n = 0 trở đi (n = 0, 1, 2, 3...), tất cả các que đều có chiều cao bằng 1 kéo dài mãi mãi.
  * **Công thức bằng lời:**
    * u(n) = 1 khi n lớn hơn hoặc bằng 0.
    * u(n) = 0 khi n nhỏ hơn 0.
  * **Ý nghĩa thực tế:** Mô phỏng thao tác bật công tắc cấp nguồn vào thời điểm 0, sau đó điện áp duy trì liên tục ở mức 1.

---

### TRANG 4: TÍN HIỆU HÀM DỐC VÀ TÍN HIỆU HÀM MŨ

* **Biểu đồ 1 (Figure 2.1.4 - Tín hiệu dốc đơn vị, ký hiệu u_r(n)):**
  * **Hình dáng:** Trước điểm 0 thì bằng 0. Từ điểm 0 trở đi, biên độ tăng đều theo từng bậc thang: tại n = 0 thì bằng 0; n = 1 thì bằng 1; n = 2 thì bằng 2; n = 3 thì bằng 3...
  * **Công thức:** `u_r(n) = n nhân với u(n)`.
  * **Ý nghĩa:** Dùng để kiểm tra khả năng bám đuổi của các hệ thống tự động (ví dụ radar bám máy bay đang tăng tốc).

* **Biểu đồ 2 (Figure 2.1.5 - Tín hiệu hàm số mũ: x(n) = a lũy thừa n):**
  * **Hình bên trái (khi hệ số a dương nhưng nhỏ hơn 1, ví dụ a = 0.8):**
    * Khi n tăng dần: 0.8 lũy thừa 0 = 1; 0.8 lũy thừa 1 = 0.8; 0.8 lũy thừa 2 = 0.64; 0.8 lũy thừa 3 = 0.512...
    * Các que thấp dần và thoai thoải tắt dần về 0. Đại diện cho các quá trình tiêu tán tự nhiên ổn định: tiếng chuông ngân nhỏ dần rồi tắt, dòng điện trong mạch RC phóng xả.
  * **Hình bên phải (khi hệ số a lớn hơn 1, ví dụ a = 1.5):**
    * Khi n tăng dần: 1.5 lũy thừa 0 = 1; 1.5 lũy thừa 1 = 1.5; 1.5 lũy thừa 2 = 2.25; 1.5 lũy thừa 3 = 3.375...
    * Các que vươn cao vút lên vô tận. Đại diện cho hệ thống bị mất kiểm soát, cháy nổ, quá tải.

---

### TRANG 5: PHÂN LOẠI TÍN HIỆU RỜI RẠC
Trang này nêu 3 tiêu chuẩn phân loại tín hiệu:
1. **Tín hiệu Năng lượng và Tín hiệu Công suất:**
   * Năng lượng toàn phần: là tổng bình phương độ lớn của tất cả các mẫu từ quá khứ đến tương lai. Nếu tổng này là một con số hữu hạn thì đó là tín hiệu năng lượng (ví dụ một tiếng vỗ tay).
   * Công suất trung bình: nếu tín hiệu kéo dài vô tận (như sóng sin của lưới điện), năng lượng của nó sẽ là vô hạn, nhưng công suất trung bình tính trên một chu kỳ là số hữu hạn. Đó là tín hiệu công suất.
2. **Tín hiệu Tuần hoàn và Không tuần hoàn:** Tín hiệu tuần hoàn chu kỳ N mẫu nếu sau mỗi khoảng cách N mẫu, đồ thị lại lặp lại y chang như cũ.
3. **Tín hiệu Chẵn và Lẻ:**
   * Tín hiệu chẵn: Lật qua trục giữa (trục tung) thì hai bên đối xứng như soi gương.
   * Tín hiệu lẻ: Lật qua trục giữa thì bên phải dương bao nhiêu bên trái sẽ âm bấy nhiêu.

---

### TRANG 6: PHÉP DỊCH THỜI GIAN (LÀM TRỄ HOẶC LÀM SỚM)
* **Giải thích Biểu đồ (Figure 2.1.9):**
  * **Hình (a) - Tín hiệu gốc x(n):** Có các que nhô cao ở quanh vị trí n = 0 và n = 1.
  * **Hình (b) - Tín hiệu x(n + 2):** Toàn bộ đồ thị que bị dịch tịnh tiến sang **bên trái 2 bước**. Nghĩa là sự việc xảy ra **sớm hơn** bình thường 2 nhịp.
  * **Hình (c) - Tín hiệu x(n - 3):** Toàn bộ đồ thị que bị dịch tịnh tiến sang **bên phải 3 bước**. Nghĩa là sự việc bị **chậm trễ** mất 3 nhịp.
  * **Mẹo nhớ:** Trong ngoặc là dấu trừ nghĩa là bị trễ (dịch sang phải); dấu cộng nghĩa là sớm (dịch sang trái).

---

### TRANG 7: PHÉP LẬT THỜI GIAN VÀ DỊCH CHUYỂN
* **Giải thích Biểu đồ (Figure 2.1.10):**
  * **Hình (a) - Tín hiệu gốc x(n):** Các que tín hiệu nằm ở phía bên phải (vùng n từ 0 đến 3).
  * **Hình (b) - Tín hiệu đảo x(-n):** Toàn bộ hình vẽ bị **lật ngược 180 độ qua trục tung**. Que ở số 1 lộn sang số -1, que ở số 3 lộn sang số -3. Giống như việc bạn đảo ngược chiều băng cassette.
  * **Hình (c) - Tín hiệu y(n) = x(-n + 2):** Sau khi đã lật ngược ở hình (b), ta dịch đồ thị sang bên phải 2 đơn vị. Thao tác lật ngược rồi dịch trượt này chính là bước cơ bản của phép tính tích chập!

---

### TRANG 8: PHÉP GIẢM TẦN SỐ LẤY MẪU (DOWN-SAMPLING)
* **Giải thích Biểu đồ (Figure 2.1.11):**
  * **Hình (a):** Tín hiệu ban đầu đầy đủ các mẫu tại mọi điểm n: -2, -1, 0, 1, 2, 3, 4, 5...
  * **Hình (b) - Tín hiệu y(n) = x(2n):**
    * Hệ thống thực hiện luật: **Chỉ giữ lại các mẫu ở chỉ số chẵn** (0, 2, 4, 6...) và **vứt bỏ toàn bộ các mẫu ở chỉ số lẻ** (1, 3, 5...).
    * Đồ thị nhìn co lại một nửa và thưa hơn.
  * **Ứng dụng:** Giảm kích thước file âm thanh, nén dữ liệu trong xử lý đa tốc độ.

---

### TRANG 9: ĐỊNH NGHĨA HỆ THỐNG THỜI GIAN RỜI RẠC
* **Khái niệm:** Hệ thống là một bộ xử lý nhận chuỗi tín hiệu vào `x(n)` và tính toán để cho ra chuỗi tín hiệu mới `y(n)`.
* **Giải thích Biểu đồ (Figure 2.1.11):**
  * Một khối hộp chữ nhật ghi chữ "Discrete-time System".
  * Mũi tên đi vào hộp là tín hiệu vào `x(n)` (còn gọi là kích thích - excitation).
  * Mũi tên đi ra khỏi hộp là tín hiệu ra `y(n)` (còn gọi là đáp ứng - response).

---

### TRANG 10: SƠ ĐỒ KHỐI PHẦN CỨNG THỰC HIỆN BỘ LỌC
* **Phương trình cần chế tạo:**
  `y(n) = 0.25 nhân y(n-1) + 0.5 nhân x(n) + 0.5 nhân x(n-1)`
  (Nghĩa là: Đầu ra bây giờ = 0.25 lần đầu ra lúc nãy + 0.5 lần đầu vào bây giờ + 0.5 lần đầu vào lúc nãy).
* **Giải thích Biểu đồ (Figure 2.2.7):**
  * **Hộp z^(-1):** Là một ô nhớ trễ 1 nhịp. Tín hiệu đi qua hộp này sẽ bị giữ lại chậm 1 chu kỳ thời gian.
  * **Mũi tên ghi số 0.5 hoặc 0.25:** Là bộ nhân hệ số (khuếch đại hoặc giảm bớt biên độ).
  * **Vòng tròn có dấu cộng (+):** Là bộ cộng các luồng tín hiệu lại với nhau.
  * **Hình (b):** Nhánh bên trái lưu giữ đầu vào cũ để nhân 0.5; nhánh bên phải lấy đầu ra vừa tính xong đưa qua ô nhớ trễ, nhân 0.25 rồi vòng ngược lại (hồi tiếp) đưa vào bộ cộng.

---

### TRANG 11: 5 TIÊU CHUẨN PHÂN LOẠI HỆ THỐNG
1. **Tĩnh (không nhớ) hay Động (có nhớ):**
   * Tĩnh: Đầu ra lúc này chỉ phụ thuộc đúng đầu vào lúc này (ví dụ: khuếch đại gấp 3 lần: `y(n) = 3 nhân x(n)`).
   * Động: Đầu ra phải nhớ thêm các mẫu trong quá khứ hoặc tương lai.
2. **Bất biến hay Biến đổi theo thời gian:**
   * Bất biến: Hôm nay bạn thử nghiệm hệ thống ra kết quả thế nào thì ngày mai làm lại vẫn ra đúng y như vậy, đặc tính của mạch không bị thay đổi theo thời gian trôi qua.
3. **Tuyến tính hay Phi tuyến:** Có tuân theo nguyên tắc xếp chồng (cộng và tỉ lệ) hay không.
4. **Nhân quả hay Phi nhân quả:**
   * Nhân quả: Đầu ra chỉ phụ thuộc vào hiện tại và quá khứ, không phụ thuộc vào tương lai (vì máy móc thực tế không thể biết trước tương lai).
5. **Ổn định hay Mất ổn định (Chuẩn BIBO):** Nếu đầu vào là một tín hiệu vừa phải có giới hạn, thì đầu ra cũng phải nằm trong giới hạn an toàn, không được tự động bùng nổ vô tận làm cháy thiết bị.

---

### TRANG 12: NGUYÊN LÝ TUYẾN TÍNH (NGUYÊN LÝ XẾP CHỒNG)
* **Giải thích Biểu đồ (Figure 2.2.9):**
  * **Nhánh phía trên:** Lấy hai tín hiệu đầu vào nhân tỉ lệ rồi cộng lại trước thành một tín hiệu tổng hợp, sau đó mới tống vào hệ thống để xử lý, thu được kết quả `y(n)`.
  * **Nhánh phía dưới:** Cho từng tín hiệu chạy qua hệ thống riêng rẽ, thu được 2 kết quả đầu ra độc lập, rồi mới nhân tỉ lệ và cộng hai kết quả đó lại với nhau.
  * **Kết luận:** Nếu kết quả của nhánh trên và nhánh dưới **hoàn toàn giống hệt nhau**, thì hệ thống đó là **Hệ thống tuyến tính**.

---

### TRANG 13: CÁCH GHÉP NỐI CÁC BỘ LỌC
* **Giải thích Biểu đồ (Figure 2.2.10):**
  * **Hình (a) Ghép nối tiếp (Cascade):** Đầu ra của bộ xử lý thứ nhất được nối thẳng làm đầu vào của bộ xử lý thứ hai (như tín hiệu từ Micro đi qua Bộ khử tạp âm rồi mới đưa vào Bộ tăng âm lượng).
  * **Hình (b) Ghép song song (Parallel):** Tín hiệu đầu vào được rẽ làm hai ngả, đi cùng lúc qua cả bộ xử lý 1 và bộ xử lý 2, sau đó hai đầu ra được cộng gộp lại thành một (như bộ chỉnh âm phân chia dải bass và dải treble xử lý riêng rồi gộp lại ra loa).

---

### TRANG 14: PHƯƠNG PHÁP PHÂN TÍCH HỆ TUYẾN TÍNH BẤT BIẾN (LTI)
* **Ý tưởng cốt lõi:** Một tín hiệu đầu vào bất kỳ (như một đoạn bài hát) rất phức tạp và khó tính toán trực tiếp. Do đó, người ta dùng một mẹo thông minh:
  * Bước 1: Chia nhỏ bài hát đó thành vô số các xung đơn vị cực kỳ đơn giản.
  * Bước 2: Chỉ cần đo xem hệ thống phản ứng với một xung đơn vị đó ra sao (gọi là đáp ứng xung).
  * Bước 3: Do hệ thống tuyến tính và bất biến, ta chỉ việc cộng dồn tất cả các phản ứng nhỏ đó lại là ra ngay đáp ứng của cả bài hát!

---

### TRANG 15: TÁCH TÍN HIỆU THÀNH TỔNG CÁC XUNG ĐƠN VỊ
* **Giải thích Biểu đồ (Figure 2.3.1):**
  * **Hình (a):** Một dãy tín hiệu bất kỳ `x(n)` có nhiều que cao thấp khác nhau.
  * **Hình (b):** Một que xung đơn vị trễ `delta(n - k)` đứng trơ trọi tại đúng vị trí mẫu số `k`.
  * **Hình (c):** Khi lấy tín hiệu hình (a) nhân với xung ở hình (b), vì xung bằng 0 ở khắp mọi nơi và chỉ bằng 1 tại đúng điểm `k`, nên nó giống như một chiếc kẹp gắp: **gắp đúng duy nhất mẫu x(k) tại điểm k ra ngoài!**
  * **Kết luận:** Mọi tín hiệu đều được biểu diễn bằng tổng của các mẫu `x(k)` nhân với các xung trễ `delta(n - k)`.

---

### TRANG 16: PHÉP TÍNH TÍCH CHẬP (CONVOLUTION SUM)
* **Đáp ứng xung h(n) là gì?** Là tín hiệu đầu ra của mạch khi ta đưa vào đầu vào đúng một xung đơn vị `delta(n)`. Đáp ứng xung chính là "chữ ký" đặc trưng của mạch.
* **Công thức bằng lời:** Đầu ra `y(n)` bằng tích chập của đầu vào `x(n)` với đáp ứng xung `h(n)`.
* **Giải thích Biểu đồ (Figure 2.3.2) - 4 bước tính tích chập bằng hình học:**
  1. **Đổi biến:** Vẽ hai tín hiệu theo biến vị trí `k`: thành `x(k)` và `h(k)`.
  2. **Lật ngược (Folding - Hình a):** Lật ngược tín hiệu `h(k)` qua trục giữa thành `h(-k)`.
  3. **Trượt đi (Shifting - Hình b, c, d):** Cho hình đã lật `h(-k)` trượt dần dần từ trái sang phải qua tín hiệu `x(k)`.
  4. **Nhân và Cộng dồn:** Tại mỗi vị trí dừng chân, hai hình đè lên nhau ở những mẫu nào thì nhân giá trị của nhau tại mẫu đó, rồi cộng tất cả các tích lại -> thu được giá trị đầu ra `y(n)` tại nhịp đó.

---

### TRANG 17: VÍ DỤ TÍNH TÍCH CHẬP THỰC TẾ
* **Giải thích Biểu đồ (Figure 2.3.3):**
  * Minh họa cụ thể khi hai khối tín hiệu hình chữ nhật trượt qua nhau.
  * Khi hai hình còn ở xa nhau chưa chạm mép: Đầu ra bằng 0.
  * Khi mép bắt đầu giao nhau: Tích nhân xuất hiện, đầu ra tăng dần đều lên như một hình tam giác.
  * Khi hai hình trượt đè lên nhau trọn vẹn: Đầu ra đạt đỉnh cực đại.
  * Khi trượt dần ra xa nhau: Đầu ra giảm dần đều rồi về lại 0.

---

### TRANG 18: TÍNH CHẤT GIAO HOÁN CỦA TÍCH CHẬP
* **Nội dung:** `Tín hiệu A làm tích chập với B` cũng bằng `B làm tích chập với A`.
* **Giải thích Biểu đồ (Figure 2.3.4):** Đưa tín hiệu `x(n)` qua bộ lọc có đáp ứng `h(n)` thì âm thanh đầu ra hoàn toàn giống hệt việc bạn coi `h(n)` là tín hiệu đưa qua bộ lọc có đáp ứng `x(n)`. Vai trò của tín hiệu và bộ lọc là bình đẳng và hoán vị được cho nhau.

---

### TRANG 19: Ý NGHĨA KHI GHÉP NỐI TIẾP HAI HỆ THỐNG
* **Giải thích Biểu đồ (Figure 2.3.5):**
  * **Hình (a):** Hai bộ lọc `h1(n)` và `h2(n)` mắc nối tiếp với nhau có thể được thay thế tương đương bằng một bộ lọc duy nhất, với đáp ứng xung bằng `h1(n) làm tích chập với h2(n)`.
  * **Hình (b):** Nhờ tính giao hoán, bạn đảo vị trí bộ lọc `h2` lên trước, bộ lọc `h1` ra sau thì kết quả đầu ra cuối cùng vẫn không hề thay đổi.

---

### TRANG 20: Ý NGHĨA KHI GHÉP SONG SONG HAI HỆ THỐNG
* **Giải thích Biểu đồ (Figure 2.3.6):**
  * Hai bộ lọc `h1(n)` và `h2(n)` mắc song song (chung đầu vào, đầu ra cộng lại) có thể thay thế bằng một bộ lọc tương đương duy nhất có đáp ứng xung bằng **tổng trực tiếp**: `h(n) = h1(n) + h2(n)`.

---

### TRANG 21: ĐIỀU KIỆN ĐỂ HỆ THỐNG LÀ NHÂN QUẢ (CAUSAL)
* **Quy tắc vàng:** Đáp ứng xung `h(n) bắt buộc phải bằng 0 với mọi thời điểm n nhỏ hơn 0`.
* **Giải thích bằng lời:** 
  Thời điểm n = 0 là lúc ta gõ xung kích thích vào hệ thống. Một mạch điện thực tế không thể rung lên trước khi ta gõ vào nó (không thể có đáp ứng ở thời gian âm n < 0). Khi đó, công thức tích chập chỉ cần tính từ 0 đến vô cùng.

---

### TRANG 22: ĐIỀU KIỆN ĐỂ HỆ THỐNG ỔN ĐỊNH (STABILITY)
* **Quy tắc vàng:** Hệ thống ổn định khi và chỉ khi: **Tổng độ lớn (trị tuyệt đối) của tất cả các mẫu đáp ứng xung h(k) cộng lại phải là một con số hữu hạn** (nhỏ hơn vô cùng).
* **Giải thích bằng lời:** Nếu bạn cộng dồn chiều cao của tất cả các que trong đáp ứng xung mà nó ra một số xác định (ví dụ bằng 15.6) thì mạch điện đó an toàn, không bao giờ bị nổ hay méo tiếng vô hạn.

---

### TRANG 23: HAI HỌ BỘ LỌC CỐT LÕI: FIR VÀ IIR
1. **Bộ lọc FIR (Đáp ứng xung hữu hạn - Finite Impulse Response):**
   * Đáp ứng xung `h(n)` chỉ tồn tại trong một đoạn ngắn gồm M mẫu (từ mẫu 0 đến mẫu M-1), sau đó tắt hẳn bằng 0.
   * **Ưu điểm lớn nhất:** Vì chỉ có M mẫu nên tổng độ lớn của nó luôn luôn là số hữu hạn. Do đó **bộ lọc FIR luôn luôn ổn định 100%**, không bao giờ lo mất kiểm soát.
2. **Bộ lọc IIR (Đáp ứng xung vô hạn - Infinite Impulse Response):**
   * Đáp ứng xung `h(n)` kéo dài vô tận về phía sau (thường do có đường vòng lặp hồi tiếp).
   * **Đặc điểm:** Cần ít phần cứng hơn nhưng phải kiểm tra cẩn thận điều kiện ở Trang 22 để tránh mạch bị mất ổn định.

---

### TRANG 24: HỆ THỐNG KHÔNG ĐỆ QUY VÀ ĐỆ QUY
* **Giải thích Biểu đồ (Figure 2.4.3):**
  * **Hình (a) Hệ không đệ quy (Nonrecursive):** Đầu ra `y(n)` chỉ được tính từ các mẫu đầu vào hiện tại và quá khứ: `x(n), x(n-1), x(n-2)...` Không có mũi tên nào từ đầu ra quay ngược trở lại. Đây chính là cấu trúc của bộ lọc **FIR**.
  * **Hình (b) Hệ đệ quy (Recursive):** Đầu ra `y(n)` được tính từ cả đầu vào VÀ các mẫu đầu ra của quá khứ: `y(n-1), y(n-2)...` Có các đường dây hồi tiếp quay ngược về đầu vào. Đây là cấu trúc đặc trưng của bộ lọc **IIR**.

---

### TRANG 25: NÂNG CẤP TỪ DIRECT FORM I SANG DIRECT FORM II
* **Mục tiêu:** Cùng thực hiện một phương trình lọc nhưng làm sao để tốn ít chip nhớ nhất.
* **Giải thích Biểu đồ (Figure 2.5.1):**
  * **Hình (a) - Direct Form I:** Tách mạch làm 2 khối: Khối đầu vào đi trước, khối hồi tiếp đầu ra đi sau. Mỗi bên cần một hàng cột các ô nhớ trễ riêng, tốn gấp đôi bộ nhớ.
  * **Hình (b):** Nhờ tính chất giao hoán chứng minh ở Trang 19, ta đảo khối hồi tiếp lên trước, khối đầu vào ra sau.
  * **Hình (c) - Direct Form II:** Lúc này, cả hai nhánh đều dùng chung các tín hiệu trễ của một biến trung gian ở giữa. Do đó, người ta **gộp hai cột ô nhớ trễ thành đúng MỘT cột duy nhất**!
  * **Kết quả:** Tiết kiệm được một nửa số lượng thanh ghi bộ nhớ trên chip (gọi là cấu trúc chuẩn tắc).

---

### TRANG 26: SƠ ĐỒ CHI TIẾT DIRECT FORM I
* **Giải thích Biểu đồ (Figure 2.5.2):**
  * Mô tả chi tiết phần cứng của cấu trúc Direct Form I bậc cao:
  * Cột bên trái gồm các ô nhớ trễ lưu các mẫu vào cũ: `x(n-1), x(n-2)...` để nhân với các hệ số `b1, b2...`
  * Cột bên phải gồm các ô nhớ trễ lưu các mẫu ra cũ: `y(n-1), y(n-2)...` để nhân với các hệ số phản hồi `-a1, -a2...`
  * Nhược điểm: Tốn rất nhiều ô nhớ (bằng tổng số bậc M cộng N).

---

### TRANG 27: SƠ ĐỒ CHI TIẾT DIRECT FORM II (CHUẨN TẮC)
* **Giải thích Biểu đồ (Figure 2.5.3):**
  * Chỉ dùng **duy nhất một cột ô nhớ trễ ở chính giữa**.
  * Phía bên trái nhận tín hiệu từ cột giữa để nhân các hệ số `-a` rồi hồi tiếp về.
  * Phía bên phải nhận tín hiệu từ cột giữa để nhân các hệ số `b` rồi chuyển tiếp ra đầu ra.
  * Số lượng ô nhớ giảm xuống mức tối thiểu (chỉ bằng số bậc lớn nhất giữa M và N).

---

### TRANG 28: CẤU TRÚC PHÂN ĐOẠN BẬC 2 (BIQUAD)
* **Ý nghĩa thực tế:** Khi thiết kế bộ lọc bậc cao (ví dụ bậc 8 hay bậc 10), nếu làm một mạch dài ngoằng thì các lỗi làm tròn số nhị phân của chip sẽ tích tụ làm hỏng tín hiệu. Vì vậy, người ta bẻ nhỏ bộ lọc thành các mắt xích bậc 2 ghép nối tiếp với nhau.
* **Giải thích Biểu đồ (Figure 2.5.4):**
  * **Hình (a) Khối bậc 2 tổng quát:** Chỉ gồm đúng 2 ô nhớ trễ ở giữa, 3 hệ số đầu vào (b0, b1, b2) và 2 hệ số phản hồi (-a1, -a2).
  * **Hình (b) Khối FIR bậc 2:** Bỏ hoàn toàn nhánh phản hồi, chỉ còn nhánh tiến phía trước.
  * **Hình (c) Khối thuần đệ quy bậc 2:** Bỏ các hệ số phía trước (chỉ giữ b0 = 1), chỉ duy trì vòng hồi tiếp.

---

### TRANG 29: HÀM TƯƠNG QUAN CỦA TÍN HIỆU (CORRELATION)
* **Nội dung:** Tương quan là công cụ toán học để đo **độ giống nhau** giữa hai tín hiệu:
  1. **Tương quan chéo (Crosscorrelation):** So sánh tín hiệu x và tín hiệu y lệch nhau một khoảng thời gian trễ.
  2. **Tự tương quan (Autocorrelation):** So sánh tín hiệu x với **chính bản thân nó** sau khi bị trễ đi một khoảng thời gian.
* **Giải thích Biểu đồ (Figure 2.6.2):**
  * Biểu đồ tự tương quan của tín hiệu hàm mũ giảm dần.
  * **Đỉnh cao nhất nằm ở vị trí trễ bằng 0:** Vì tín hiệu giống chính nó nhất khi không bị trễ chút nào (giá trị đỉnh này chính là tổng năng lượng của tín hiệu).
  * Khi độ trễ tăng dần sang hai bên trái và phải, độ tương đồng giảm dần đối xứng nhau qua trục giữa.

---

### TRANG 30: ỨNG DỤNG TỰ TƯƠNG QUAN TÌM CHU KỲ VẾT ĐEN MẶT TRỜI
* **Giải thích Biểu đồ (Figure 2.6.3):**
  * **Hình (a) - Dữ liệu thực tế:** Đồ thị ghi lại số lượng vết đen Mặt Trời hàng năm từ năm 1770 đến 1870 (suốt 100 năm). Nhìn bằng mắt thường, các đỉnh sóng trồi sụt thất thường và hỗn loạn, rất khó để khẳng định chắc chắn Mặt Trời có chu kỳ hoạt động hay không và chu kỳ là bao nhiêu năm.
  * **Hình (b) - Kết quả sau khi chạy qua hàm Tự tương quan:**
    * Các dao động ngẫu nhiên bị triệt tiêu.
    * Đồ thị tự tương quan nhô lên các đỉnh cực kỳ đều đặn: cứ cách đúng **11 năm** lại có một đỉnh sóng lớn xuất hiện!
    * **Kết luận khoa học:** Nhờ công cụ tự tương quan trong DSP, các nhà khoa học đã chứng minh chính xác chu kỳ hoạt động của vết đen Mặt Trời là đúng 11 năm.

---

### TRANG 31: ỨNG DỤNG BẮT TÍN HIỆU BỊ CHÌM SÂU TRONG NHIỄU TRẮNG
* **Giải thích Biểu đồ (Figure 2.6.4):**
  * **Hình (a):** Một tín hiệu sóng sin tuần hoàn sạch sẽ ban đầu.
  * **Hình (b):** Tín hiệu sau khi bị một lượng nhiễu trắng cực mạnh đè bẹp (tỉ số tín hiệu trên nhiễu chỉ còn 1 dB). Mắt người và máy đo thông thường nhìn vào chỉ thấy các gai nhọn nhảy múa hỗn loạn, hoàn toàn không thể nhận ra có sóng sin tồn tại trong đó.
  * **Hình (c) - Điều kỳ diệu của hàm Tự tương quan:**
    * Bản chất của nhiễu trắng là hoàn toàn ngẫu nhiên: các mẫu nhiễu ở thời điểm khác nhau không liên quan gì đến nhau, nên khi tính tự tương quan thì nhiễu tự triệt tiêu về sát 0.
    * Ngược lại, tín hiệu sóng sin có tính tuần hoàn lặp lại, nên các mẫu của nó sẽ cộng hưởng khuếch đại lẫn nhau.
    * Kết quả ở Hình (c): Sóng sin tuần hoàn hiện lên rõ mồn một như ban đầu!
  * **Ứng dụng thực tế đời sống:** Đây chính là nguyên lý hoạt động của máy định vị vệ tinh GPS (thu tín hiệu cực yếu từ vũ trụ xuyên qua tầng khí quyển), radar quân sự phát hiện máy bay tàng hình, và máy quét sonar dò tìm tàu ngầm dưới đáy biển sâu.

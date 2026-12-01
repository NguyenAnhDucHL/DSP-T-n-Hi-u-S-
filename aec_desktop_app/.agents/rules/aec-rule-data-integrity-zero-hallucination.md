---
trigger: always_on
description: "Absolute zero-hallucination policy for aec_desktop_app: never invent ERLE, latency, or benchmark metrics."
---

# AEC-RULE-DATA-INTEGRITY-ZERO-HALLUCINATION

1. **Mọi Số Liệu Phải Thực Đo:** Chỉ số ERLE (dB), Double-Talk SDR (dB), độ trễ (mẫu/ms), tỷ lệ DTD (%) và thời gian chạy (ms) đưa ra trong báo cáo hoặc giao diện phải lấy từ output chạy thực tế.
2. **Minh Bạch Trạng Thái Backend:** Nếu TFLite runtime không tải được và hệ thống chạy dự phòng Wiener STFT, phải báo đúng nhãn dự phòng — tuyệt đối không hiển thị giả là đang chạy Neural TFLite.
3. **Khi Chưa Có Dữ Liệu:** Ghi rõ `[Chờ đo thực tế]` hoặc chạy kiểm thử để lấy số thật trước khi báo cáo.

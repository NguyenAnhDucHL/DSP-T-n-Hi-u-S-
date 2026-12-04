"""Tầng View — Nội dung hướng dẫn hiển thị cho người dùng (một nơi duy nhất để sửa câu chữ).

Viết cho người xem không chuyên: tên nút in đậm đúng như trên giao diện, thuật ngữ kỹ thuật
để ở dòng ghi chú cuối. Mã phòng do người dùng nhập luôn được `html.escape` trước khi hiển thị.
"""

from __future__ import annotations

import html

from PyQt5.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

_GREEN = "#047857"
_RED = "#B91C1C"
_MUTED = "#64748B"


def _section(title: str) -> str:
    return f"<p style='margin:8px 0 2px 0;'><b>{title}</b></p>"


def _steps(items: list[str], start: int = 1) -> str:
    # Đánh số thủ công: bộ hiển thị chữ của Qt bỏ qua thuộc tính <ol start>, nên mỗi phần sẽ
    # bị đếm lại từ 1 nếu dùng thẻ <ol>.
    return "".join(
        f"<p style='margin:0 0 4px 14px;'><b>{start + i}.</b>&nbsp; {item}</p>"
        for i, item in enumerate(items)
    )


_TRY_AEC = _section("Thử khử tiếng vọng — người cầm điện thoại nói vài câu") + _steps(
    [
        f"Bấm nút AEC trên máy tính sang <b style='color:{_RED}'>AEC ĐANG TẮT</b>: "
        "người nói sẽ nghe lại giọng mình vọng về từ loa máy tính.",
        f"Bấm lại sang <b style='color:{_GREEN}'>AEC ĐANG BẬT</b>: sau khoảng 1–2 giây tiếng vọng "
        "giảm hẳn và chỉ số <b>ERLE Desktop</b> tăng dần.",
        "Trên điện thoại có thể bật/tắt thêm bộ khử vang có sẵn của Android/iOS để so sánh.",
    ],
    start=5,
)

_TECH_NOTE = (
    f"<p style='color:{_MUTED}; margin-top:6px;'>Ghi chú kỹ thuật: phía máy tính dùng bộ lọc thích nghi "
    "PBFDAF, căn trễ GCC-PHAT và hậu lọc Wiener, xử lý từng khối 16 ms.</p>"
)


def lan_demo_guide_html() -> str:
    """Kịch bản demo khi gọi trong cùng mạng Wi-Fi LAN."""
    return (
        _section("Chuẩn bị")
        + _steps(
            [
                "Máy tính và điện thoại <b>dùng chung mạng Wi-Fi LAN</b>.",
                "Máy tính bật <b>loa ngoài</b> (không đeo tai nghe), hai máy đặt cách nhau 1–2 m. "
                "Nên thử micro và loa ở tab <b>4 · Kiểm tra Micro &amp; Loa</b> trước.",
            ]
        )
        + _section("Kết nối")
        + _steps(
            [
                "Trên máy tính: bấm <b>Mở Phòng Gọi LAN</b>.",
                "Trên điện thoại: mở ứng dụng <b>AEC Mobile Studio</b> → tab <b>Gọi LAN</b> → chọn "
                "<b>Wi-Fi LAN</b> → bấm <b>Tìm máy tính LAN</b> (hoặc nhập địa chỉ IP hiển thị bên trái) "
                "→ bấm <b>Kết nối &amp; Gọi Video / Thoại LAN</b>.",
            ],
            start=3,
        )
        + f"<p style='color:{_MUTED}; margin:2px 0 4px 14px;'>Gọi giữa <b>hai máy tính</b>: máy thứ hai "
        "dùng mục <b>Hoặc vào phòng LAN của máy khác</b> → <b>Tìm phòng LAN</b> (hoặc nhập IP) → "
        "<b>Vào Phòng LAN</b>.</p>"
        + _TRY_AEC
        + _TECH_NOTE
    )


def cloud_demo_guide_html(room_code: str) -> str:
    """Kịch bản demo khi hai máy ở khác mạng, gọi qua máy chủ Cloud Relay."""
    code = html.escape(room_code)
    return (
        _section("Chuẩn bị")
        + _steps(
            [
                "Nhiều máy tính (Windows/Mac) và điện thoại (Android/iOS) có thể ở <b>KHÁC MẠNG</b> "
                "(4G/5G ↔ Wi-Fi), cùng vào chung 1 mã phòng (tối đa <b>8 thiết bị</b>).",
                "Máy tính bật <b>loa ngoài</b> (không đeo tai nghe). Nên thử micro và loa ở tab "
                "<b>4 · Kiểm tra Micro &amp; Loa</b> trước.",
            ]
        )
        + _section("Kết nối")
        + _steps(
            [
                f"Trên máy tính: nhập mã phòng (hiện tại: <b>{code}</b>) rồi bấm "
                "<b>Mở Phòng Cloud Relay</b>.",
                "Trên điện thoại: mở ứng dụng <b>AEC Mobile Studio</b> → tab <b>Gọi LAN</b> → chọn "
                f"<b>Cloud (Khác mạng)</b> → nhập đúng mã <b>{code}</b> → bấm "
                "<b>Vào phòng &amp; Gọi qua Cloud</b>.",
            ],
            start=3,
        )
        + _TRY_AEC
        + f"<p style='color:{_RED}; margin-top:6px;'>Lưu ý: ai nhập trùng mã phòng đều có thể vào phòng. "
        "Khi demo nơi công cộng hãy đặt mã riêng, khó đoán (không dùng mã mẫu).</p>"
        + _TECH_NOTE
    )


METRIC_TOOLTIPS = {
    "erle": (
        "ERLE (dB) = 10·log10(công suất micro trước AEC / công suất sau AEC).\n"
        "Chỉ tính ở đoạn loa đang phát và không có nói đè, bỏ 0,3 s đầu để bộ lọc kịp học.\n"
        "Càng cao càng khử được nhiều tiếng vọng (mỗi +10 dB ≈ tiếng vọng nhỏ đi 10 lần về công suất)."
    ),
    "delay": "Thời gian tiếng từ loa đi tới micro, tìm bằng tương quan chéo FFT giữa x(n) và d(n).",
    "dtd": "Tỷ lệ thời gian phát hiện hai bên cùng nói; khi đó bộ lọc ngừng học để không xóa nhầm giọng người nói gần.",
    "elapsed": "Tổng thời gian xử lý toàn bộ đoạn âm thanh (gồm cả hậu lọc).",
    "postfilter": "Bộ hậu lọc khử phần vang còn sót sau bộ lọc thích nghi, kèm thời gian chạy riêng của nó.",
    "origin": "Nơi chuỗi xử lý thực sự chạy: máy chủ DSP (Cloud/LAN) hoặc ngay trên máy tính này (Offline).",
}


CHART_GUIDE_HTML = """
<h3 style='margin:0 0 6px 0;'>Tab này dùng để làm gì?</h3>
<p>Chạy chuỗi khử tiếng vang trên <b>một đoạn âm thanh</b> (tín hiệu mô phỏng, cặp file WAV, hoặc thu
trực tiếp 4–20 giây: phát ra loa âm mẫu, <b>giọng bạn tự ghi âm</b> hoặc một file WAV), rồi so
sánh <b>trước</b> và <b>sau</b> khi xử lý. Đây là nơi thử nghiệm thuật toán
và tham số; cuộc gọi thật nằm ở tab 2, xử lý liên tục từng khối 16 ms nằm ở tab 3.</p>

<h3 style='margin:12px 0 6px 0;'>Bốn biểu đồ</h3>
<table cellspacing='0' cellpadding='4' border='1' style='border-collapse:collapse; border-color:#CBD5E1;'>
<tr style='background:#EEF2FF;'><th align='left'>Biểu đồ</th><th align='left'>Cho thấy</th><th align='left'>Kết quả tốt khi</th></tr>
<tr><td><b>1. Loa tham chiếu x(n)</b></td><td>Âm thanh phát ra loa (giọng người ở đầu bên kia). Đây là “nguồn” gây ra tiếng vọng.</td><td>Chỉ để tham chiếu.</td></tr>
<tr><td><b>2. d(n) và e(n)</b></td><td>Đỏ: micro thu được (tiếng vọng + giọng người nói gần).<br>Xanh: tín hiệu sau khử vang.<br>Vùng vàng: đoạn phát hiện nói đè (DTD).</td><td>Ngoài vùng vàng, đường xanh gần như phẳng; trong vùng vàng, giọng người nói gần vẫn còn nguyên.</td></tr>
<tr><td><b>3. Phổ STFT trước AEC</b></td><td>Năng lượng theo thời gian (ngang) và tần số (dọc) của d(n); càng sáng càng mạnh. Các dải sáng lặp lại là tiếng vọng.</td><td>—</td></tr>
<tr><td><b>4. Phổ STFT sau AEC</b></td><td>Phổ của e(n) sau xử lý.</td><td>Các dải sáng của tiếng vọng tối đi; chỉ còn sáng ở đoạn nói đè (giọng thật).</td></tr>
</table>

<h3 style='margin:12px 0 6px 0;'>Các chỉ số phía trên</h3>
<ul style='margin-left:-18px;'>
<li><b>ERLE</b>: mức giảm tiếng vọng (dB). Chỉ tính ở đoạn loa đang phát và không có nói đè, bỏ 0,3 s đầu. Càng cao càng tốt.</li>
<li><b>Độ trễ ước lượng</b>: thời gian tiếng từ loa tới micro (tín hiệu demo được tạo với trễ 25 ms).</li>
<li><b>Khung nói đè (DTD)</b>: phần trăm thời gian hai bên cùng nói.</li>
<li><b>Thời gian chạy</b>, <b>Hậu lọc</b>, <b>Nơi thực thi</b>: tốc độ, bộ hậu lọc đã dùng, và xử lý ở máy chủ hay trên máy.</li>
</ul>

<h3 style='margin:12px 0 6px 0;'>Đổi tham số thì kết quả thay đổi thế nào?</h3>
<p>Số đo dưới đây là với <b>tín hiệu demo</b> (4 s, trễ 25 ms, phòng vang ngắn), mặc định PBFDAF · L = 1024 · μ = 0,30 · hậu lọc Neural:
<b>ERLE ≈ +15,5 dB</b>. Ghi âm thật trong phòng sẽ cho số khác.</p>
<table cellspacing='0' cellpadding='4' border='1' style='border-collapse:collapse; border-color:#CBD5E1;'>
<tr style='background:#EEF2FF;'><th align='left'>Thay đổi</th><th align='left'>Đo được trên demo</th><th align='left'>Ý nghĩa</th></tr>
<tr><td>Tắt <b>Chống nói đè (DTD)</b></td><td>ERLE ≈ +3,2 dB</td><td>Ảnh hưởng lớn nhất: bộ lọc học nhầm cả giọng người nói gần nên khử kém, giọng ở đoạn 1,8–3,0 s bị méo.</td></tr>
<tr><td>Hậu lọc tầng 2: Neural / Wiener / Tắt</td><td>+15,5 / +11,9 / +7,2 dB</td><td>Phần ERLE do bộ lọc thích nghi là khoảng +7 dB; hậu lọc khử thêm phần vang còn sót. Neural tốt nhất nhưng chạy lâu hơn (≈ 380 ms so với ≈ 70 ms).</td></tr>
<tr><td>Thuật toán lõi: NLMS thay PBFDAF</td><td>ERLE ≈ +17,2 dB, thời gian ≈ 650 ms (PBFDAF ≈ 380 ms)</td><td>NLMS lọc từng mẫu trong miền thời gian nên chậm hơn khoảng 1,7 lần; PBFDAF lọc theo khối trong miền tần số, phù hợp chạy thời gian thực.</td></tr>
<tr><td>Độ dài bộ lọc L = 256 / 1024 / 2048</td><td>+19,7 / +15,5 / +14,7 dB</td><td>Phòng mô phỏng có vang ngắn nên L ngắn đã đủ. Phòng thật vang dài hơn thì cần L đủ dài để bao phủ đuôi vang (theo lý thuyết lọc thích nghi).</td></tr>
<tr><td>Bước học μ = 0,05 / 0,80</td><td>+15,3 / +15,3 dB</td><td>Với demo gần như không đổi. Theo lý thuyết, μ lớn học nhanh hơn nhưng dễ dao động; thấy rõ hơn khi stream trực tiếp ở tab 3.</td></tr>
<tr><td>Tắt <b>Tự căn trễ</b></td><td>≈ +15,9 dB (không giảm)</td><td>Trễ 25 ms của demo vẫn nằm trong độ dài bộ lọc. Căn trễ cần thiết khi trễ loa–micro thật lớn (thu trực tiếp thường 100–250 ms).</td></tr>
<tr><td>Tắt <b>AEC</b></td><td>0 dB</td><td>Mốc so sánh: không khử gì.</td></tr>
</table>
<p style='color:#64748B;'>Lưu ý khi so sánh: ERLE chỉ tính trên các khung không có nói đè, nên khi tỷ lệ nói đè (DTD) thay đổi thì ERLE được tính trên tập khung khác nhau.
Mỗi lần chỉ đổi một tham số rồi bấm <b>Chạy Xử Lý AEC Ngay</b>; bấm <b>Nghe Mic</b> rồi <b>Nghe Sau AEC</b> để nghe khác biệt.</p>
"""


def show_help_dialog(parent: QWidget, title: str, body_html: str) -> None:
    """Hộp thoại hướng dẫn cuộn được (dùng cho nội dung dài như cách đọc biểu đồ)."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.resize(760, 640)
    layout = QVBoxLayout(dialog)
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)
    browser.setStyleSheet("font-size: 10.5pt;")
    browser.setHtml(body_html)
    layout.addWidget(browser)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.exec_()

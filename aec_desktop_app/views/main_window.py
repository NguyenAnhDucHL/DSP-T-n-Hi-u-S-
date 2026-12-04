"""Tầng View — Giao diện cửa sổ chính PyQt5 (thuần hiển thị, không chứa thuật toán DSP).

Giao tiếp với tầng Controller thông qua các PyQt Signal (tương tự cơ chế Event trong C# WinForms).
Hỗ trợ kết nối trực tiếp tới `aec_dsp_backend` + `aec_dsp_core` trên máy chủ Cloud/LAN (`DSP_API_URL`).
"""

from __future__ import annotations

import os

from models.aec_models import AECConfig, AECResult, AECRunResult, AudioDeviceInfo
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from views.backend_server_panel import BackendServerPanel
from views.device_test_view import DeviceTestView
from views.help_texts import CHART_GUIDE_HTML, show_help_dialog
from views.lan_call_view import LanCallView
from views.live_source_panel import LiveSourcePanel
from views.live_stream_view import LiveStreamView
from views.metric_cards import build_result_strip
from views.plot_canvas import AECCanvas
from views.responsive_helpers import (
    compute_initial_window_size,
    configure_responsive_combo,
    configure_responsive_form,
    configure_wrapping_label,
    make_horizontal_splitter,
    make_scrollable_panel,
)
from views.theme import make_page_header, set_role, set_variant

DEFAULT_UI_SERVER_URL = (
    os.environ.get("DSP_API_URL", "http://127.0.0.1:8780").strip()
    or "http://127.0.0.1:8780"
)


class MainWindowView(QMainWindow):
    """Cửa sổ giao diện chính của ứng dụng Desktop AEC (Tầng View)."""

    # Khai báo các sự kiện (Signals) gửi lên tầng Controller xử lý
    server_check_requested = pyqtSignal()
    backend_mode_changed = pyqtSignal(int)
    mode_changed = pyqtSignal(int)
    browse_wav_requested = pyqtSignal(str)
    live_capture_requested = pyqtSignal()
    run_aec_requested = pyqtSignal()
    play_requested = pyqtSignal(str)
    stop_requested = pyqtSignal()
    export_requested = pyqtSignal()
    window_closing = pyqtSignal()

    def __init__(self, default_server_url: str = DEFAULT_UI_SERVER_URL) -> None:
        super().__init__()
        self._default_server_url = default_server_url
        self.setWindowTitle(
            "DGT501 · Khử tiếng vang âm học (AEC) · Ứng dụng Desktop"
        )
        self.setMinimumSize(860, 580)
        init_w, init_h = compute_initial_window_size(1400, 880, min_w=860, min_h=580)
        self.resize(init_w, init_h)
        self._build_ui()

    def _build_ui(self) -> None:
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Tab 1: Phòng thí nghiệm DSP & 4 đồ thị sóng âm / Spectrogram
        dsp_tab = QWidget()
        main_layout = QHBoxLayout(dsp_tab)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(0)

        # Thanh điều khiển bên trái (Sidebar) bọc trong QScrollArea + QSplitter để không bao giờ bị ép chữ
        sidebar = QWidget()
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 8, 6)
        side_layout.setSpacing(8)

        header = make_page_header(
            "Phân tích khử tiếng vang",
            "Thử thuật toán AEC trên một đoạn âm thanh và so sánh trước / sau",
        )
        side_layout.addWidget(header)

        # 0. Nhóm kết nối máy chủ Python DSP Backend (Cloud / LAN) — tách ra BackendServerPanel
        self.server_panel = BackendServerPanel(self._default_server_url)
        self.server_panel.server_check_requested.connect(self.server_check_requested.emit)
        self.server_panel.backend_mode_changed.connect(self.backend_mode_changed.emit)
        # Bí danh giữ tương thích với Controller & kiểm thử hiện có
        self.backend_mode_combo = self.server_panel.backend_mode_combo
        self.server_url_edit = self.server_panel.server_url_edit
        self.btn_check_server = self.server_panel.btn_check_server
        self.lbl_server_status = self.server_panel.lbl_server_status
        side_layout.addWidget(self.server_panel)

        # 1. Nhóm nguồn âm thanh đầu vào
        src_group = QGroupBox("1. Nguồn âm thanh đầu vào")
        src_layout = QVBoxLayout(src_group)
        self.mode_combo = QComboBox()
        configure_responsive_combo(self.mode_combo, min_chars=12)
        self.mode_combo.addItems(
            [
                "Demo giả lập phòng vang (+ Nói đè)",
                "Nạp cặp file WAV (Loa & Micro)",
                "Thu & Khử vang Live (Loa → Phòng → Mic)",
            ]
        )
        self.mode_combo.currentIndexChanged.connect(self.mode_changed.emit)
        src_layout.addWidget(self.mode_combo)

        self.wav_row = QWidget()
        wav_layout = QHBoxLayout(self.wav_row)
        wav_layout.setContentsMargins(0, 0, 0, 0)
        self.btn_load_far = QPushButton("Chọn Loa (.wav)")
        self.btn_load_mic = QPushButton("Chọn Mic (.wav)")
        self.btn_load_far.clicked.connect(lambda: self.browse_wav_requested.emit("far"))
        self.btn_load_mic.clicked.connect(lambda: self.browse_wav_requested.emit("mic"))
        wav_layout.addWidget(self.btn_load_far)
        wav_layout.addWidget(self.btn_load_mic)
        self.wav_row.setVisible(False)
        src_layout.addWidget(self.wav_row)

        self.live_panel = QWidget()
        live_form = QFormLayout(self.live_panel)
        configure_responsive_form(live_form)
        live_form.setContentsMargins(0, 4, 0, 0)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        configure_responsive_combo(self.in_dev_combo, min_chars=10)
        configure_responsive_combo(self.out_dev_combo, min_chars=10)
        live_form.addRow("Micro vào:", self.in_dev_combo)
        live_form.addRow("Loa phát:", self.out_dev_combo)
        # Tiếng phát ra loa: âm mẫu, giọng người dùng tự ghi âm, hoặc file WAV
        self.live_source_panel = LiveSourcePanel()
        live_form.addRow(self.live_source_panel)
        self.btn_live_rec = QPushButton("Phát && Thu Live")
        set_variant(self.btn_live_rec, "accent")
        self.btn_live_rec.clicked.connect(self.live_capture_requested.emit)
        live_form.addRow(self.btn_live_rec)
        self.live_panel.setVisible(False)
        src_layout.addWidget(self.live_panel)

        self.src_status_lbl = QLabel("Đang khởi tạo dữ liệu...")
        configure_wrapping_label(self.src_status_lbl)
        set_role(self.src_status_lbl, "hint")
        src_layout.addWidget(self.src_status_lbl)
        side_layout.addWidget(src_group)

        # 2. Nhóm tham số thuật toán DSP
        dsp_group = QGroupBox("2. Thuật toán && Tham số DSP")
        dsp_form = QFormLayout(dsp_group)
        configure_responsive_form(dsp_form)

        self.engine_combo = QComboBox()
        configure_responsive_combo(self.engine_combo, min_chars=8)
        self.engine_combo.addItems(["PBFDAF", "NLMS"])
        dsp_form.addRow("Thuật toán lõi:", self.engine_combo)

        self.len_combo = QComboBox()
        configure_responsive_combo(self.len_combo, min_chars=6)
        self.len_combo.addItems(["256", "512", "1024", "2048"])
        self.len_combo.setCurrentText("1024")
        dsp_form.addRow("Độ dài bộ lọc (L):", self.len_combo)

        mu_wrap = QWidget()
        mu_row = QHBoxLayout(mu_wrap)
        mu_row.setContentsMargins(0, 0, 0, 0)
        self.mu_slider = QSlider(Qt.Orientation.Horizontal)
        self.mu_slider.setRange(5, 80)
        self.mu_slider.setValue(30)
        self.mu_val_lbl = QLabel("0.30")
        self.mu_val_lbl.setMinimumWidth(34)
        self.mu_val_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.mu_slider.valueChanged.connect(lambda v: self.mu_val_lbl.setText(f"{v / 100.0:.2f}"))
        mu_row.addWidget(self.mu_slider, stretch=1)
        mu_row.addWidget(self.mu_val_lbl)
        dsp_form.addRow("Bước học (μ):", mu_wrap)

        self.chk_aec = QCheckBox("Bật khử tiếng vang (AEC)")
        self.chk_aec.setChecked(True)
        self.chk_hp = QCheckBox("Tiền lọc High-pass (< 85 Hz)")
        self.chk_hp.setChecked(True)
        self.chk_delay = QCheckBox("Tự căn trễ (Cross-Correlation + FFT)")
        self.chk_delay.setChecked(True)
        self.chk_dtd = QCheckBox("Chống nói đè (Geigel DTD)")
        self.chk_dtd.setChecked(True)
        self.chk_wiener = QCheckBox("Bật hậu xử lý vang dư (Tầng 2)")
        self.chk_wiener.setChecked(True)

        for chk in (self.chk_aec, self.chk_hp, self.chk_delay, self.chk_dtd, self.chk_wiener):
            dsp_form.addRow(chk)

        self.postfilter_combo = QComboBox()
        configure_responsive_combo(self.postfilter_combo, min_chars=10)
        self.postfilter_combo.addItem("Neural RES (TFLite)", "neural_tflite")
        self.postfilter_combo.addItem("Wiener STFT (Cổ điển)", "wiener_stft")
        self.postfilter_combo.addItem("Tắt hậu lọc", "off")
        dsp_form.addRow("Hậu lọc Tầng 2:", self.postfilter_combo)

        side_layout.addWidget(dsp_group)

        # 3. Nhóm thực thi và nghe kiểm chứng
        act_group = QGroupBox("3. Thực thi && Kiểm chứng")
        act_layout = QVBoxLayout(act_group)

        self.btn_run = QPushButton("Chạy Xử Lý AEC Ngay")
        set_variant(self.btn_run, "primary", size="lg")
        self.btn_run.clicked.connect(self.run_aec_requested.emit)
        act_layout.addWidget(self.btn_run)

        play_row = QHBoxLayout()
        btn_play_far = QPushButton("Nghe Loa")
        btn_play_mic = QPushButton("Nghe Mic")
        btn_play_out = QPushButton("Nghe Sau AEC")
        btn_play_far.clicked.connect(lambda: self.play_requested.emit("far"))
        btn_play_mic.clicked.connect(lambda: self.play_requested.emit("mic"))
        btn_play_out.clicked.connect(lambda: self.play_requested.emit("out"))
        play_row.addWidget(btn_play_far)
        play_row.addWidget(btn_play_mic)
        play_row.addWidget(btn_play_out)
        act_layout.addLayout(play_row)

        io_btn_row = QHBoxLayout()
        btn_stop = QPushButton("Dừng phát")
        btn_export = QPushButton("Xuất WAV Trước && Sau")
        btn_stop.clicked.connect(self.stop_requested.emit)
        btn_export.clicked.connect(self.export_requested.emit)
        io_btn_row.addWidget(btn_stop)
        io_btn_row.addWidget(btn_export)
        act_layout.addLayout(io_btn_row)


        # Nhãn chỉ số chất lượng: hiển thị thành dải thẻ phía trên đồ thị (xem plot_area)
        self.lbl_erle = QLabel("—")
        self.lbl_delay = QLabel("—")
        self.lbl_dtd = QLabel("—")
        self.lbl_time = QLabel("—")
        self.lbl_postfilter = QLabel("—")
        self.lbl_backend = QLabel("—")
        configure_wrapping_label(self.lbl_backend, selectable=True)

        side_layout.addStretch()

        self.sidebar_scroll = make_scrollable_panel(sidebar, min_width=320, max_width=560)
        # Cột trái: phần tham số cuộn được + nhóm Thực thi cố định ở đáy (nút Chạy luôn hiện)
        left_column = QWidget()
        left_column.setMinimumWidth(320)
        left_column.setMaximumWidth(560)
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(4)
        left_layout.addWidget(self.sidebar_scroll, stretch=1)
        left_layout.addWidget(act_group)

        # Khu vực hiển thị 4 đồ thị bên phải (bọc QScrollArea để chuyển mượt 2×2 ↔ 4×1 khi thu hẹp)
        plot_area = QWidget()
        plot_area.setMinimumWidth(360)
        plot_area_layout = QVBoxLayout(plot_area)
        plot_area_layout.setContentsMargins(8, 0, 0, 0)
        plot_area_layout.setSpacing(8)
        plot_area_layout.addWidget(
            build_result_strip(
                erle=self.lbl_erle,
                delay=self.lbl_delay,
                dtd=self.lbl_dtd,
                elapsed=self.lbl_time,
                postfilter=self.lbl_postfilter,
                origin=self.lbl_backend,
            )
        )
        plot_head = QHBoxLayout()
        plot_title = QLabel("<b>Biểu đồ tín hiệu trước và sau khử tiếng vang</b>")
        self.btn_chart_help = QPushButton("Cách đọc biểu đồ và chỉ số")
        self.btn_chart_help.clicked.connect(
            lambda: show_help_dialog(self, "Cách đọc phần Phân tích AEC", CHART_GUIDE_HTML)
        )
        plot_head.addWidget(plot_title, stretch=1)
        plot_head.addWidget(self.btn_chart_help)
        plot_area_layout.addLayout(plot_head)
        plot_frame = QFrame()
        plot_frame.setObjectName("Card")
        plot_frame.setMinimumWidth(360)
        plot_layout = QVBoxLayout(plot_frame)
        plot_layout.setContentsMargins(6, 6, 6, 6)
        plot_area_layout.addWidget(plot_frame, stretch=1)
        self.canvas = AECCanvas()
        self.plot_scroll = make_scrollable_panel(self.canvas)
        plot_layout.addWidget(self.plot_scroll)

        self.main_splitter = make_horizontal_splitter(
            left_column,
            plot_area,
            initial_sizes=(400, 960),
        )
        main_layout.addWidget(self.main_splitter)

        # Tab 2: Gọi Video & Thoại LAN 2 chiều (Desktop Python <-> Mobile Flutter)
        self.lan_call_view = LanCallView()

        self.tabs.addTab(dsp_tab, "1 · Phân tích AEC && Biểu đồ")
        self.tabs.addTab(self.lan_call_view, "2 · Gọi Desktop ↔ Mobile")

        # Tab 3: Live Streaming AEC 16 ms (Cloud WebSocket / Local) — tương đương Mobile "Live Hardware"
        self.live_stream_view = LiveStreamView()
        self.tabs.addTab(self.live_stream_view, "3 · Stream thời gian thực 16 ms")

        # Tab 4: Kiểm tra Micro, Loa và đường tiếng vọng Loa -> Micro trước khi demo AEC
        self.device_test_view = DeviceTestView()
        self.tabs.addTab(self.device_test_view, "4 · Kiểm tra Micro && Loa")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Phát tín hiệu trước khi đóng cửa sổ để Controller dừng sạch socket/camera/audio."""
        self.window_closing.emit()
        super().closeEvent(event)

    # -----------------------------------------------------------------
    # Các hàm công khai để tầng Controller đọc cấu hình & cập nhật UI
    # -----------------------------------------------------------------

    def get_server_url(self) -> str:
        """Lấy địa chỉ máy chủ Python DSP Backend đang nhập trên giao diện."""
        return self.server_panel.get_server_url()

    def is_remote_backend_selected(self) -> bool:
        """Trả về `True` nếu đang chọn thực thi trên Server Cloud / Remote."""
        return self.server_panel.is_remote_backend_selected()

    def set_backend_mode(self, use_remote: bool) -> None:
        """Đồng bộ combobox chế độ thực thi mà không phát lặp sự kiện."""
        self.server_panel.set_backend_mode(use_remote)

    def set_server_status(self, online: bool, message: str) -> None:
        """Cập nhật huy hiệu trạng thái kết nối máy chủ DSP Backend."""
        self.server_panel.set_server_status(online, message)

    def get_aec_config(self, sample_rate: int = 16000) -> AECConfig:
        """Đọc toàn bộ tham số người dùng chọn trên giao diện thành đối tượng `AECConfig`."""
        return AECConfig(
            sample_rate=sample_rate,
            engine=self.engine_combo.currentText(),
            filter_length=int(self.len_combo.currentText()),
            step_size=self.mu_slider.value() / 100.0,
            enable_aec=self.chk_aec.isChecked(),
            enable_highpass=self.chk_hp.isChecked(),
            enable_delay_align=self.chk_delay.isChecked(),
            enable_dtd=self.chk_dtd.isChecked(),
            enable_postfilter=self.chk_wiener.isChecked(),
            postfilter_mode=str(self.postfilter_combo.currentData() or "neural_tflite"),
        )

    def get_selected_devices(self) -> tuple[int | None, int | None]:
        """Trả về cặp ID `(in_device, out_device)` đang chọn trong Combobox."""
        return self.in_dev_combo.currentData(), self.out_dev_combo.currentData()

    def set_audio_devices(
        self, inputs: list[AudioDeviceInfo], outputs: list[AudioDeviceInfo]
    ) -> None:
        """Đổ danh sách thiết bị Micro/Loa vào giao diện."""
        self.in_dev_combo.clear()
        self.out_dev_combo.clear()
        for dev in inputs:
            self.in_dev_combo.addItem(dev.label, dev.index)
        for dev in outputs:
            self.out_dev_combo.addItem(dev.label, dev.index)

    def set_mode_panels(self, mode_idx: int) -> None:
        """Ẩn/hiện panel tương ứng theo chế độ nguồn âm thanh đang chọn."""
        self.wav_row.setVisible(mode_idx == 1)
        self.live_panel.setVisible(mode_idx == 2)

    def set_status(self, message: str) -> None:
        """Cập nhật dòng trạng thái nguồn dữ liệu."""
        self.src_status_lbl.setText(message)

    def set_live_busy(self, busy: bool) -> None:
        """Khóa hoặc mở lại nút thu Live trong lúc đang ghi âm."""
        self.btn_live_rec.setEnabled(not busy)

    def set_processing_busy(self, busy: bool) -> None:
        """Hiển thị trạng thái đang xử lý bất đồng bộ trên nút Chạy AEC mà không làm đơ cửa sổ."""
        self.btn_run.setEnabled(not busy)
        self.btn_check_server.setEnabled(not busy and self.is_remote_backend_selected())
        self.btn_run.setText(
            "Đang xử lý trên Server DSP..." if busy else "Chạy Xử Lý AEC Ngay"
        )

    def display_result(self, result: AECResult, sample_rate: int) -> None:
        """Cập nhật các nhãn chỉ số ERLE, độ trễ, DTD, nơi thực thi và vẽ lại 4 biểu đồ."""
        delay_ms = 1000.0 * result.delay_samples / sample_rate
        self.lbl_erle.setText(f"{result.erle_db:+.2f} dB")
        self.lbl_delay.setText(f"{result.delay_samples} mẫu ({delay_ms:.1f} ms)")
        self.lbl_dtd.setText(f"{result.dtd_ratio_pct:.1f} %")
        self.lbl_time.setText(f"{result.elapsed_ms:.1f} ms")
        postfilter_text = f"{result.postfilter_backend} · {result.postfilter_ms:.1f} ms"
        self.lbl_postfilter.setText(postfilter_text)
        self.lbl_postfilter.setToolTip(postfilter_text)
        origin = result.execution_origin if isinstance(result, AECRunResult) else "—"
        self.lbl_backend.setText(origin)
        self.lbl_backend.setToolTip(origin)
        self.canvas.plot_result(result, sample_rate)

    def ask_open_wav_path(self) -> str:
        """Mở hộp thoại chọn file `.wav`."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn file WAV", os.getcwd(), "WAV Audio (*.wav)"
        )
        return path

    def ask_export_directory(self) -> str:
        """Mở hộp thoại chọn thư mục lưu 2 file WAV."""
        return QFileDialog.getExistingDirectory(
            self, "Chọn thư mục lưu 2 file WAV", os.getcwd()
        )

    def show_warning(self, title: str, message: str) -> None:
        """Hiển thị hộp thoại cảnh báo."""
        QMessageBox.warning(self, title, message)

    def show_error(self, title: str, message: str) -> None:
        """Hiển thị hộp thoại báo lỗi."""
        QMessageBox.critical(self, title, message)

    def show_info(self, title: str, message: str) -> None:
        """Hiển thị hộp thoại thông báo hoàn tất."""
        QMessageBox.information(self, title, message)

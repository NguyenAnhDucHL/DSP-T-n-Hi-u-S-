"""Tầng View — Giao diện cửa sổ chính PyQt5 (thuần hiển thị, không chứa thuật toán DSP).

Giao tiếp với tầng Controller thông qua các PyQt Signal (tương tự cơ chế Event trong C# WinForms).
Hỗ trợ kết nối trực tiếp tới `aec_dsp_backend` + `aec_dsp_core` trên máy chủ Cloud/LAN (`DSP_API_URL`).
"""

from __future__ import annotations

import os

from models.aec_models import AECConfig, AECResult, AudioDeviceInfo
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
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from views.lan_call_view import LanCallView
from views.plot_canvas import AECCanvas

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
            "DGT501 · Acoustic Echo Cancellation Desktop Client (Remote DSP + MVC)"
        )
        self.resize(1400, 880)
        self._build_ui()

    def _build_ui(self) -> None:
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Tab 1: Phòng thí nghiệm DSP & 4 đồ thị sóng âm / Spectrogram
        dsp_tab = QWidget()
        main_layout = QHBoxLayout(dsp_tab)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        # Thanh điều khiển bên trái (Sidebar)
        sidebar = QWidget()
        sidebar.setFixedWidth(375)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(8)

        header = QLabel("Acoustic Echo Cancellation\nDGT501 · Desktop Thin Client (MVC)")
        header.setStyleSheet(
            "font-size: 15px; font-weight: 700; color: #FFFFFF; background: #3D1247;"
            "padding: 10px 12px; border-radius: 8px;"
        )
        side_layout.addWidget(header)

        # 0. Nhóm kết nối máy chủ Python DSP Backend (Cloud / LAN)
        srv_group = QGroupBox("0. Máy chủ DSP Backend (Cloud / LAN)")
        srv_layout = QVBoxLayout(srv_group)
        srv_layout.setSpacing(6)

        self.backend_mode_combo = QComboBox()
        self.backend_mode_combo.addItem(
            "Server Cloud / Remote (Mặc định)", "remote"
        )
        self.backend_mode_combo.addItem(
            "Offline Dự phòng (Local aec_dsp_core)", "local"
        )
        self.backend_mode_combo.currentIndexChanged.connect(
            self.backend_mode_changed.emit
        )
        srv_layout.addWidget(self.backend_mode_combo)

        url_row = QHBoxLayout()
        self.server_url_edit = QLineEdit(self._default_server_url)
        self.server_url_edit.setPlaceholderText("https://dsp.example.com hoặc 127.0.0.1:8780")
        self.server_url_edit.returnPressed.connect(self.server_check_requested.emit)
        self.btn_check_server = QPushButton("Kết nối")
        self.btn_check_server.setStyleSheet(
            "background: #0284C7; color: white; font-weight: 600; padding: 4px 10px; border-radius: 4px;"
        )
        self.btn_check_server.clicked.connect(self.server_check_requested.emit)
        url_row.addWidget(self.server_url_edit, stretch=1)
        url_row.addWidget(self.btn_check_server)
        srv_layout.addLayout(url_row)

        self.lbl_server_status = QLabel("Đang kiểm tra máy chủ Python DSP Backend...")
        self.lbl_server_status.setWordWrap(True)
        self.lbl_server_status.setStyleSheet("color: #0369A1; font-size: 11px; font-weight: 600;")
        srv_layout.addWidget(self.lbl_server_status)
        side_layout.addWidget(srv_group)

        # 1. Nhóm nguồn âm thanh đầu vào
        src_group = QGroupBox("1. Nguồn âm thanh đầu vào")
        src_layout = QVBoxLayout(src_group)
        self.mode_combo = QComboBox()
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
        live_form.setContentsMargins(0, 4, 0, 0)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        live_form.addRow("Micro vào:", self.in_dev_combo)
        live_form.addRow("Loa phát:", self.out_dev_combo)
        self.btn_live_rec = QPushButton("Phát & Thu Live (4 giây)")
        self.btn_live_rec.setStyleSheet(
            "background: #0F766E; color: white; font-weight: 600; padding: 6px;"
        )
        self.btn_live_rec.clicked.connect(self.live_capture_requested.emit)
        live_form.addRow(self.btn_live_rec)
        self.live_panel.setVisible(False)
        src_layout.addWidget(self.live_panel)

        self.src_status_lbl = QLabel("Đang khởi tạo dữ liệu...")
        self.src_status_lbl.setWordWrap(True)
        self.src_status_lbl.setStyleSheet("color: #334155; font-size: 11px;")
        src_layout.addWidget(self.src_status_lbl)
        side_layout.addWidget(src_group)

        # 2. Nhóm tham số thuật toán DSP
        dsp_group = QGroupBox("2. Thuật toán && Tham số DSP")
        dsp_form = QFormLayout(dsp_group)

        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["PBFDAF", "NLMS"])
        dsp_form.addRow("Thuật toán lõi:", self.engine_combo)

        self.len_combo = QComboBox()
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
        self.mu_slider.valueChanged.connect(lambda v: self.mu_val_lbl.setText(f"{v / 100.0:.2f}"))
        mu_row.addWidget(self.mu_slider)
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
        self.postfilter_combo.addItem("Neural RES (TFLite)", "neural_tflite")
        self.postfilter_combo.addItem("Wiener STFT (Cổ điển)", "wiener_stft")
        self.postfilter_combo.addItem("Tắt hậu lọc", "off")
        dsp_form.addRow("Hậu lọc Tầng 2:", self.postfilter_combo)

        side_layout.addWidget(dsp_group)

        # 3. Nhóm thực thi và nghe kiểm chứng
        act_group = QGroupBox("3. Thực thi && Kiểm chứng")
        act_layout = QVBoxLayout(act_group)

        self.btn_run = QPushButton("Chạy Xử Lý AEC Ngay")
        self.btn_run.setStyleSheet(
            "background: #5B21B6; color: white; font-size: 13px; font-weight: 700;"
            "padding: 8px; border-radius: 6px;"
        )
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

        side_layout.addWidget(act_group)

        # 4. Nhóm chỉ số đánh giá chất lượng
        met_group = QGroupBox("4. Chỉ số đánh giá chất lượng")
        met_form = QFormLayout(met_group)
        self.lbl_erle = QLabel("—")
        self.lbl_erle.setStyleSheet("font-weight: 700; color: #0F766E; font-size: 14px;")
        self.lbl_delay = QLabel("—")
        self.lbl_dtd = QLabel("—")
        self.lbl_time = QLabel("—")
        self.lbl_backend = QLabel("—")
        self.lbl_backend.setWordWrap(True)
        self.lbl_backend.setStyleSheet("font-size: 11px; color: #475569;")
        met_form.addRow("ERLE (giảm vang):", self.lbl_erle)
        met_form.addRow("Độ trễ ước lượng:", self.lbl_delay)
        met_form.addRow("Khung nói đè (DTD):", self.lbl_dtd)
        met_form.addRow("Thời gian chạy:", self.lbl_time)
        met_form.addRow("Nơi thực thi DSP:", self.lbl_backend)
        side_layout.addWidget(met_group)

        side_layout.addStretch()

        # Khu vực hiển thị 4 đồ thị bên phải
        plot_frame = QFrame()
        plot_frame.setFrameShape(QFrame.Shape.StyledPanel)
        plot_layout = QVBoxLayout(plot_frame)
        plot_layout.setContentsMargins(4, 4, 4, 4)
        self.canvas = AECCanvas()
        plot_layout.addWidget(self.canvas)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(plot_frame, stretch=1)

        # Tab 2: Gọi Video & Thoại LAN 2 chiều (Desktop Python <-> Mobile Flutter)
        self.lan_call_view = LanCallView()

        self.tabs.addTab(dsp_tab, "1. Phòng thí nghiệm DSP & Biểu đồ")
        self.tabs.addTab(self.lan_call_view, "2. Gọi Video / Thoại LAN (Desktop ↔ Mobile Flutter)")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Phát tín hiệu trước khi đóng cửa sổ để Controller dừng sạch socket/camera/audio."""
        self.window_closing.emit()
        super().closeEvent(event)

    # -----------------------------------------------------------------
    # Các hàm công khai để tầng Controller đọc cấu hình & cập nhật UI
    # -----------------------------------------------------------------

    def get_server_url(self) -> str:
        """Lấy địa chỉ máy chủ Python DSP Backend đang nhập trên giao diện."""
        return self.server_url_edit.text().strip()

    def is_remote_backend_selected(self) -> bool:
        """Trả về `True` nếu đang chọn thực thi trên Server Cloud / Remote."""
        return str(self.backend_mode_combo.currentData() or "remote") == "remote"

    def set_backend_mode(self, use_remote: bool) -> None:
        """Đồng bộ combobox chế độ thực thi mà không phát lặp sự kiện."""
        target_idx = 0 if use_remote else 1
        self.backend_mode_combo.blockSignals(True)
        self.backend_mode_combo.setCurrentIndex(target_idx)
        self.backend_mode_combo.blockSignals(False)
        self.server_url_edit.setEnabled(use_remote)
        self.btn_check_server.setEnabled(use_remote)

    def set_server_status(self, online: bool, message: str) -> None:
        """Cập nhật huy hiệu trạng thái kết nối máy chủ DSP Backend."""
        self.lbl_server_status.setText(message)
        color = "#0F766E" if online else "#B45309"
        self.lbl_server_status.setStyleSheet(
            f"color: {color}; font-size: 11px; font-weight: 600;"
        )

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
        self.lbl_backend.setText(result.postfilter_backend)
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

"""PyQt5 Desktop Application for Real-Time & Offline Acoustic Echo Cancellation (AEC).

Supports:
1. Synthetic room-echo + double-talk demo (runs immediately with zero setup).
2. Loading any pair of far-end x(n) and microphone d(n) WAV files.
3. Live synchronized full-duplex capture (speaker playback -> room -> mic) via sounddevice.
4. Interactive DSP engine selection (NLMS + DTD vs PBFDAF Overlap-Save + Wiener post-filter).
5. Side-by-side Waveform & STFT Spectrogram visualization + ERLE (dB) measurement + WAV export.
"""

from __future__ import annotations

import os
import sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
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
    QVBoxLayout,
    QWidget,
)

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

try:
    import sounddevice as sd
except Exception:
    sd = None

from dsp_aec import AECConfig, AECResult, generate_demo_signals, process_aec


def _load_wav_mono(path: str, target_sr: int = 16000) -> tuple[np.ndarray, int]:
    """Load a WAV file as normalized float64 mono audio, resampling to target_sr if needed."""
    sr, data = wavfile.read(path)
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if np.issubdtype(data.dtype, np.integer):
        max_val = float(np.iinfo(data.dtype).max)
        audio = data.astype(np.float64) / max_val
    else:
        audio = data.astype(np.float64)
    if sr != target_sr and len(audio) > 8:
        num = int(round(len(audio) * target_sr / sr))
        audio = signal.resample(audio, num)
        sr = target_sr
    return audio, sr


def _save_wav_int16(path: str, audio: np.ndarray, sample_rate: int) -> None:
    """Save normalized float64 mono audio as 16-bit PCM WAV."""
    clipped = np.clip(audio, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    wavfile.write(path, sample_rate, pcm)


class LiveCaptureWorker(QThread):
    """Background worker for synchronized playback + microphone capture using sounddevice.playrec."""

    finished_signal = pyqtSignal(object, object, str)

    def __init__(
        self,
        probe_signal: np.ndarray,
        sample_rate: int,
        in_device: int | None,
        out_device: int | None,
    ) -> None:
        super().__init__()
        self.probe_signal = probe_signal.astype(np.float32)
        self.sample_rate = sample_rate
        self.in_device = in_device
        self.out_device = out_device

    def run(self) -> None:
        if sd is None:
            self.finished_signal.emit(None, None, "Thư viện sounddevice chưa sẵn sàng.")
            return
        try:
            dev_arg = (self.in_device, self.out_device) if (self.in_device is not None or self.out_device is not None) else None
            recorded = sd.playrec(
                self.probe_signal,
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                device=dev_arg,
            )
            sd.wait()
            d_mic = recorded[:, 0].astype(np.float64)
            self.finished_signal.emit(self.probe_signal.astype(np.float64), d_mic, "")
        except Exception as exc:
            self.finished_signal.emit(None, None, str(exc))


class AECCanvas(FigureCanvas):
    """Matplotlib multi-panel figure comparing waveforms and STFT spectrograms."""

    def __init__(self) -> None:
        self.fig = Figure(figsize=(9.5, 6.8), dpi=100, facecolor="#F8FAFC")
        super().__init__(self.fig)
        self.ax_far = self.fig.add_subplot(2, 2, 1)
        self.ax_cmp = self.fig.add_subplot(2, 2, 2)
        self.ax_spec_before = self.fig.add_subplot(2, 2, 3)
        self.ax_spec_after = self.fig.add_subplot(2, 2, 4)
        self.fig.subplots_adjust(left=0.07, right=0.97, top=0.93, bottom=0.09, wspace=0.22, hspace=0.34)

    def plot_result(self, res: AECResult, sample_rate: int) -> None:
        for ax in (self.ax_far, self.ax_cmp, self.ax_spec_before, self.ax_spec_after):
            ax.clear()

        n = len(res.d_mic)
        t = np.arange(n, dtype=np.float64) / sample_rate

        # 1. Far-end reference x(n)
        self.ax_far.plot(t, res.x_far, color="#2563EB", linewidth=0.8)
        self.ax_far.set_title("1. Tín hiệu Loa tham chiếu x(n)", fontsize=10.5, fontweight="bold")
        self.ax_far.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_far.set_ylabel("Biên độ", fontsize=9)
        self.ax_far.grid(True, alpha=0.25)

        # 2. Before d(n) vs After e(n) + Double-Talk shading
        self.ax_cmp.plot(t, res.d_mic, color="#EF4444", alpha=0.55, linewidth=0.8, label="Trước AEC d(n)")
        self.ax_cmp.plot(t, res.e_out, color="#0D9488", alpha=0.92, linewidth=0.8, label="Sau AEC e(n)")
        if np.any(res.dtd_mask):
            y_lim = max(0.3, float(np.max(np.abs(res.d_mic))) * 1.05)
            self.ax_cmp.fill_between(
                t, -y_lim, y_lim, where=res.dtd_mask, color="#F59E0B", alpha=0.18, label="Nói đè (DTD)"
            )
        self.ax_cmp.set_title("2. So sánh Micro có vang d(n) vs Sau AEC e(n)", fontsize=10.5, fontweight="bold")
        self.ax_cmp.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_cmp.legend(loc="upper right", fontsize=8)
        self.ax_cmp.grid(True, alpha=0.25)

        # 3 & 4. STFT Spectrograms with shared dB scale for fair visual comparison
        nperseg = min(512, max(64, n // 8))
        noverlap = nperseg // 2
        f1, t1, s_before = signal.spectrogram(res.d_mic, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
        f2, t2, s_after = signal.spectrogram(res.e_out, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)

        db_before = 10.0 * np.log10(s_before + 1e-12)
        db_after = 10.0 * np.log10(s_after + 1e-12)
        vmax = float(np.max(db_before))
        vmin = max(vmax - 70.0, float(np.percentile(db_before, 5)))

        self.ax_spec_before.pcolormesh(t1, f1 / 1000.0, db_before, shading="gouraud", cmap="magma", vmin=vmin, vmax=vmax)
        self.ax_spec_before.set_title("3. Spectrogram TRƯỚC AEC (Còn tiếng vang)", fontsize=10.5, fontweight="bold")
        self.ax_spec_before.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_spec_before.set_ylabel("Tần số (kHz)", fontsize=9)

        self.ax_spec_after.pcolormesh(t2, f2 / 1000.0, db_after, shading="gouraud", cmap="magma", vmin=vmin, vmax=vmax)
        self.ax_spec_after.set_title("4. Spectrogram SAU AEC (Đã triệt vang)", fontsize=10.5, fontweight="bold")
        self.ax_spec_after.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_spec_after.set_ylabel("Tần số (kHz)", fontsize=9)

        self.draw_idle()


class AECMainWindow(QMainWindow):
    """Main Desktop Application Window for Acoustic Echo Cancellation."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("DGT501 · Acoustic Echo Cancellation Desktop App (Python DSP)")
        self.resize(1360, 820)

        self.sample_rate = 16000
        self.x_far: np.ndarray | None = None
        self.d_mic: np.ndarray | None = None
        self.last_result: AECResult | None = None
        self.live_worker: LiveCaptureWorker | None = None

        self._build_ui()
        self._load_demo_data()
        self.run_aec_processing()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        # Left sidebar
        sidebar = QWidget()
        sidebar.setFixedWidth(360)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(10)

        header = QLabel("Acoustic Echo Cancellation\nDGT501 · Desktop App (Python)")
        header.setStyleSheet(
            "font-size: 16px; font-weight: 700; color: #FFFFFF; background: #3D1247;"
            "padding: 12px; border-radius: 8px;"
        )
        side_layout.addWidget(header)

        # 1. Data source group
        src_group = QGroupBox("1. Nguồn âm thanh đầu vào")
        src_layout = QVBoxLayout(src_group)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "Demo giả lập phòng vang (+ Nói đè)",
            "Nạp cặp file WAV (Loa & Micro)",
            "Thu & Khử vang Live (Loa → Phòng → Mic)",
        ])
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        src_layout.addWidget(self.mode_combo)

        self.wav_row = QWidget()
        wav_layout = QHBoxLayout(self.wav_row)
        wav_layout.setContentsMargins(0, 0, 0, 0)
        self.btn_load_far = QPushButton("Chọn Loa (.wav)")
        self.btn_load_mic = QPushButton("Chọn Mic (.wav)")
        self.btn_load_far.clicked.connect(lambda: self._browse_wav("far"))
        self.btn_load_mic.clicked.connect(lambda: self._browse_wav("mic"))
        wav_layout.addWidget(self.btn_load_far)
        wav_layout.addWidget(self.btn_load_mic)
        self.wav_row.setVisible(False)
        src_layout.addWidget(self.wav_row)

        self.live_panel = QWidget()
        live_form = QFormLayout(self.live_panel)
        live_form.setContentsMargins(0, 4, 0, 0)
        self.in_dev_combo = QComboBox()
        self.out_dev_combo = QComboBox()
        self._populate_audio_devices()
        live_form.addRow("Micro vào:", self.in_dev_combo)
        live_form.addRow("Loa phát:", self.out_dev_combo)
        self.btn_live_rec = QPushButton("Phát & Thu Live (4 giây)")
        self.btn_live_rec.setStyleSheet("background: #0F766E; color: white; font-weight: 600; padding: 6px;")
        self.btn_live_rec.clicked.connect(self._start_live_capture)
        live_form.addRow(self.btn_live_rec)
        self.live_panel.setVisible(False)
        src_layout.addWidget(self.live_panel)

        self.src_status_lbl = QLabel("Đang dùng dữ liệu Demo 16 kHz (có trễ 25 ms + nói đè)")
        self.src_status_lbl.setWordWrap(True)
        self.src_status_lbl.setStyleSheet("color: #334155; font-size: 11px;")
        src_layout.addWidget(self.src_status_lbl)
        side_layout.addWidget(src_group)

        # 2. DSP algorithm & parameter group
        dsp_group = QGroupBox("2. Thuật toán && Tham số DSP")
        dsp_form = QFormLayout(dsp_group)

        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["NLMS", "PBFDAF"])
        dsp_form.addRow("Thuật toán lõi:", self.engine_combo)

        self.len_combo = QComboBox()
        self.len_combo.addItems(["256", "512", "1024", "2048"])
        self.len_combo.setCurrentText("1024")
        dsp_form.addRow("Độ dài bộ lọc (L):", self.len_combo)

        mu_wrap = QWidget()
        mu_row = QHBoxLayout(mu_wrap)
        mu_row.setContentsMargins(0, 0, 0, 0)
        self.mu_slider = QSlider(Qt.Horizontal)
        self.mu_slider.setRange(5, 80)
        self.mu_slider.setValue(25)
        self.mu_val_lbl = QLabel("0.25")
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
        self.chk_wiener = QCheckBox("Hậu xử lý vang dư (STFT + Wiener)")
        self.chk_wiener.setChecked(True)

        for chk in (self.chk_aec, self.chk_hp, self.chk_delay, self.chk_dtd, self.chk_wiener):
            dsp_form.addRow(chk)

        side_layout.addWidget(dsp_group)

        # 3. Action & playback buttons
        act_group = QGroupBox("3. Thực thi && Kiểm chứng")
        act_layout = QVBoxLayout(act_group)

        self.btn_run = QPushButton("Chạy Xử Lý AEC Ngay")
        self.btn_run.setStyleSheet(
            "background: #5B21B6; color: white; font-size: 13px; font-weight: 700; padding: 9px; border-radius: 6px;"
        )
        self.btn_run.clicked.connect(self.run_aec_processing)
        act_layout.addWidget(self.btn_run)

        play_row = QHBoxLayout()
        btn_play_far = QPushButton("Nghe Loa")
        btn_play_mic = QPushButton("Nghe Mic")
        btn_play_out = QPushButton("Nghe Sau AEC")
        btn_play_far.clicked.connect(lambda: self._play_signal("far"))
        btn_play_mic.clicked.connect(lambda: self._play_signal("mic"))
        btn_play_out.clicked.connect(lambda: self._play_signal("out"))
        play_row.addWidget(btn_play_far)
        play_row.addWidget(btn_play_mic)
        play_row.addWidget(btn_play_out)
        act_layout.addLayout(play_row)

        io_btn_row = QHBoxLayout()
        btn_stop = QPushButton("Dừng phát")
        btn_export = QPushButton("Xuất WAV Trước && Sau")
        btn_stop.clicked.connect(self._stop_audio)
        btn_export.clicked.connect(self._export_wavs)
        io_btn_row.addWidget(btn_stop)
        io_btn_row.addWidget(btn_export)
        act_layout.addLayout(io_btn_row)

        side_layout.addWidget(act_group)

        # 4. Metrics card
        met_group = QGroupBox("4. Chỉ số đánh giá chất lượng")
        met_form = QFormLayout(met_group)
        self.lbl_erle = QLabel("—")
        self.lbl_erle.setStyleSheet("font-weight: 700; color: #0F766E; font-size: 14px;")
        self.lbl_delay = QLabel("—")
        self.lbl_dtd = QLabel("—")
        self.lbl_time = QLabel("—")
        met_form.addRow("ERLE (giảm vang):", self.lbl_erle)
        met_form.addRow("Độ trễ ước lượng:", self.lbl_delay)
        met_form.addRow("Khung nói đè (DTD):", self.lbl_dtd)
        met_form.addRow("Thời gian chạy:", self.lbl_time)
        side_layout.addWidget(met_group)

        side_layout.addStretch()

        # Right plot area
        plot_frame = QFrame()
        plot_frame.setFrameShape(QFrame.StyledPanel)
        plot_layout = QVBoxLayout(plot_frame)
        plot_layout.setContentsMargins(4, 4, 4, 4)
        self.canvas = AECCanvas()
        plot_layout.addWidget(self.canvas)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(plot_frame, stretch=1)

    def _populate_audio_devices(self) -> None:
        self.in_dev_combo.addItem("Mặc định hệ thống", None)
        self.out_dev_combo.addItem("Mặc định hệ thống", None)
        if sd is None:
            return
        try:
            for idx, dev in enumerate(sd.query_devices()):
                if dev["max_input_channels"] > 0:
                    self.in_dev_combo.addItem(f"[{idx}] {dev['name']}", idx)
                if dev["max_output_channels"] > 0:
                    self.out_dev_combo.addItem(f"[{idx}] {dev['name']}", idx)
        except Exception:
            pass

    def _load_demo_data(self) -> None:
        x_far, d_mic, _ = generate_demo_signals(sample_rate=self.sample_rate, duration_s=4.0, delay_ms=25.0)
        self.x_far = x_far
        self.d_mic = d_mic
        self.src_status_lbl.setText("Demo 16 kHz (4s): có tiếng vang phòng (trễ 25 ms) + nói đè đoạn 1.8s–3.0s.")

    def _on_mode_changed(self, idx: int) -> None:
        self.wav_row.setVisible(idx == 1)
        self.live_panel.setVisible(idx == 2)
        if idx == 0:
            self._load_demo_data()
            self.run_aec_processing()

    def _browse_wav(self, which: str) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file WAV", os.getcwd(), "WAV Audio (*.wav)")
        if not path:
            return
        try:
            audio, sr = _load_wav_mono(path, target_sr=self.sample_rate)
            if which == "far":
                self.x_far = audio
                self.src_status_lbl.setText(f"Đã nạp Loa x(n): {os.path.basename(path)} ({len(audio)/sr:.2f}s)")
            else:
                self.d_mic = audio
                self.src_status_lbl.setText(f"Đã nạp Micro d(n): {os.path.basename(path)} ({len(audio)/sr:.2f}s)")
            if self.x_far is not None and self.d_mic is not None:
                self.run_aec_processing()
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi đọc file WAV", str(exc))

    def _start_live_capture(self) -> None:
        if sd is None:
            QMessageBox.warning(self, "Thiếu sounddevice", "Không thể truy cập thiết bị âm thanh.")
            return
        if self.live_worker is not None and self.live_worker.isRunning():
            return
        x_probe, _, _ = generate_demo_signals(sample_rate=self.sample_rate, duration_s=4.0, delay_ms=0.0)
        self.btn_live_rec.setEnabled(False)
        self.src_status_lbl.setText("Đang phát loa & thu microphone 4 giây... Hãy thử nói đè vào mic!")
        self.live_worker = LiveCaptureWorker(
            x_probe,
            self.sample_rate,
            self.in_dev_combo.currentData(),
            self.out_dev_combo.currentData(),
        )
        self.live_worker.finished_signal.connect(self._on_live_done)
        self.live_worker.start()

    def _on_live_done(self, x_far: object, d_mic: object, err: str) -> None:
        self.btn_live_rec.setEnabled(True)
        if err:
            QMessageBox.critical(self, "Lỗi thu–phát Live", err)
            self.src_status_lbl.setText("Thu Live thất bại — kiểm tra quyền Micro trên macOS.")
            return
        self.x_far = x_far  # type: ignore[assignment]
        self.d_mic = d_mic  # type: ignore[assignment]
        self.src_status_lbl.setText("Đã thu Live xong (4s)! Đang chạy bộ lọc AEC...")
        self.run_aec_processing()

    def run_aec_processing(self) -> None:
        if self.x_far is None or self.d_mic is None:
            return
        cfg = AECConfig(
            sample_rate=self.sample_rate,
            engine=self.engine_combo.currentText(),
            filter_length=int(self.len_combo.currentText()),
            step_size=self.mu_slider.value() / 100.0,
            enable_aec=self.chk_aec.isChecked(),
            enable_highpass=self.chk_hp.isChecked(),
            enable_delay_align=self.chk_delay.isChecked(),
            enable_dtd=self.chk_dtd.isChecked(),
            enable_postfilter=self.chk_wiener.isChecked(),
        )
        res = process_aec(self.x_far, self.d_mic, cfg)
        self.last_result = res

        delay_ms = 1000.0 * res.delay_samples / self.sample_rate
        self.lbl_erle.setText(f"{res.erle_db:+.2f} dB")
        self.lbl_delay.setText(f"{res.delay_samples} mẫu ({delay_ms:.1f} ms)")
        self.lbl_dtd.setText(f"{res.dtd_ratio_pct:.1f} %")
        self.lbl_time.setText(f"{res.elapsed_ms:.1f} ms")
        self.canvas.plot_result(res, self.sample_rate)

    def _play_signal(self, key: str) -> None:
        if sd is None or self.last_result is None:
            return
        sig_map = {
            "far": self.last_result.x_far,
            "mic": self.last_result.d_mic,
            "out": self.last_result.e_out,
        }
        sig = sig_map[key]
        sd.stop()
        out_dev = self.out_dev_combo.currentData()
        sd.play(sig.astype(np.float32), samplerate=self.sample_rate, device=out_dev)

    def _stop_audio(self) -> None:
        if sd is not None:
            sd.stop()

    def _export_wavs(self) -> None:
        if self.last_result is None:
            return
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu 2 file WAV", os.getcwd())
        if not folder:
            return
        p_before = os.path.join(folder, "before_aec_mic.wav")
        p_after = os.path.join(folder, "after_aec_clean.wav")
        _save_wav_int16(p_before, self.last_result.d_mic, self.sample_rate)
        _save_wav_int16(p_after, self.last_result.e_out, self.sample_rate)
        QMessageBox.information(self, "Đã xuất WAV", f"Đã lưu:\n• {p_before}\n• {p_after}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = AECMainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

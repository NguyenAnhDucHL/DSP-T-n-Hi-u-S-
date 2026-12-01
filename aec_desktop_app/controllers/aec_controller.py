"""Tầng Controller: Điều phối toàn bộ tương tác giữa View, Model và Service.

Mặc định ưu tiên gọi `RemoteDspBackendService` tới `aec_dsp_backend` + `aec_dsp_core`
triển khai trên máy chủ từ xa (`DSP_API_URL` qua env hoặc file `.env` cục bộ), đồng thời hỗ trợ
chuyển đổi hoặc tự động dự phòng sang `aec_dsp_core` cục bộ khi không có mạng Internet.
"""

from __future__ import annotations

import os
import numpy as np
from PyQt5.QtCore import QObject, QThread, pyqtSignal

from models.aec_models import AudioSessionState
from services.aec_service import AECService
from services.audio_io_service import AudioIOService
from services.demo_service import DemoGeneratorService
from services.remote_dsp_service import RemoteDspBackendService
from views.main_window import MainWindowView


class LiveCaptureWorker(QThread):
    """Luồng chạy nền (Worker Thread) gọi `AudioIOService` thu-phát Live mà không làm đơ UI."""

    finished_signal = pyqtSignal(object, object, str)

    def __init__(
        self,
        audio_service: AudioIOService,
        probe_signal: np.ndarray,
        sample_rate: int,
        in_device: int | None,
        out_device: int | None,
    ) -> None:
        super().__init__()
        self.audio_service = audio_service
        self.probe_signal = probe_signal
        self.sample_rate = sample_rate
        self.in_device = in_device
        self.out_device = out_device

    def run(self) -> None:
        try:
            x_far, d_mic = self.audio_service.play_and_record_loopback(
                self.probe_signal,
                sample_rate=self.sample_rate,
                in_device=self.in_device,
                out_device=self.out_device,
            )
            self.finished_signal.emit(x_far, d_mic, "")
        except Exception as exc:
            self.finished_signal.emit(None, None, str(exc))


class AECController(QObject):
    """Bộ điều khiển trung tâm kết nối `MainWindowView` với Remote Cloud DSP & Local Services."""

    def __init__(
        self,
        view: MainWindowView,
        aec_service: AECService | None = None,
        audio_service: AudioIOService | None = None,
        demo_service: DemoGeneratorService | None = None,
        remote_service: RemoteDspBackendService | None = None,
        *,
        prefer_remote: bool = True,
        sample_rate: int = 16000,
    ) -> None:
        super().__init__()
        self.view = view
        self.aec_service = aec_service or AECService()
        self.audio_service = audio_service or AudioIOService()
        self.demo_service = demo_service or DemoGeneratorService()
        self.remote_service = remote_service or RemoteDspBackendService()
        self.use_remote_backend: bool = prefer_remote
        self.remote_online: bool = False
        self.state = AudioSessionState(sample_rate=sample_rate)
        self._live_worker: LiveCaptureWorker | None = None
        self.lan_call_controller: object | None = None

        self._connect_signals()

    def _connect_signals(self) -> None:
        """Gắn các sự kiện phát ra từ View vào các hàm xử lý tương ứng của Controller."""
        self.view.server_check_requested.connect(self.handle_check_server)
        self.view.backend_mode_changed.connect(self.handle_backend_mode_changed)
        self.view.mode_changed.connect(self.handle_mode_changed)
        self.view.browse_wav_requested.connect(self.handle_browse_wav)
        self.view.live_capture_requested.connect(self.handle_start_live_capture)
        self.view.run_aec_requested.connect(self.handle_run_aec)
        self.view.play_requested.connect(self.handle_play_signal)
        self.view.stop_requested.connect(self.handle_stop_audio)
        self.view.export_requested.connect(self.handle_export_wavs)

    def initialize(self) -> None:
        """Khởi tạo thiết bị âm thanh, kiểm tra kết nối Server DSP, nạp Demo và chạy lọc."""
        inputs, outputs = self.audio_service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        self.view.set_backend_mode(self.use_remote_backend)

        if self.use_remote_backend:
            self._probe_remote_server()
        else:
            self.remote_online = False
            self.view.set_server_status(
                False, "Chế độ Offline: đang dùng trực tiếp gói cục bộ aec_dsp_core."
            )

        self.load_demo_data()
        self.handle_run_aec()

    def _probe_remote_server(self) -> bool:
        """Thăm dò `/api/v1/health` của máy chủ DSP Backend và cập nhật trạng thái giao diện."""
        raw_url = self.view.get_server_url()
        try:
            if raw_url:
                self.remote_service.set_endpoint(raw_url)
            health = self.remote_service.check_health()
            self.remote_online = True
            kb = max(1, round(health.neural_model_bytes / 1024))
            self.view.set_server_status(
                True,
                f"Trực tuyến · {health.hostname} · {health.neural_backend} ({kb} KB)",
            )
            return True
        except Exception as exc:
            self.remote_online = False
            self.view.set_server_status(
                False,
                f"Không kết nối được Server ({exc}) — tự động dự phòng Local aec_dsp_core.",
            )
            return False

    def handle_check_server(self) -> None:
        """Người dùng bấm nút 'Kết nối' sau khi nhập URL máy chủ Cloud / LAN."""
        self.use_remote_backend = True
        self.view.set_backend_mode(True)
        if self._probe_remote_server():
            if self.view.mode_combo.currentIndex() == 0:
                self.load_demo_data()
            self.handle_run_aec()

    def handle_backend_mode_changed(self, _idx: int) -> None:
        """Chuyển đổi giữa thực thi trên Remote Server và Local `aec_dsp_core`."""
        self.use_remote_backend = self.view.is_remote_backend_selected()
        self.view.set_backend_mode(self.use_remote_backend)
        if self.use_remote_backend:
            self._probe_remote_server()
        else:
            self.remote_online = False
            self.view.set_server_status(
                False, "Chế độ Offline: đang dùng trực tiếp gói cục bộ aec_dsp_core."
            )
        self.handle_run_aec()

    def load_demo_data(self) -> None:
        """Tạo cặp tín hiệu mô phỏng phòng vang từ Remote Server (hoặc Local dự phòng)."""
        if self.use_remote_backend and self.remote_online:
            try:
                x_far, d_mic, _ = self.remote_service.generate_demo(
                    sample_rate=self.state.sample_rate,
                    duration_s=4.0,
                    delay_ms=25.0,
                )
                self.state.x_far = x_far
                self.state.d_mic = d_mic
                self.view.set_status(
                    f"Demo 16 kHz (4s) sinh từ Server ({self.remote_service.base_url}): "
                    "trễ 25 ms + nói đè 1.8s–3.0s."
                )
                return
            except Exception as exc:
                self.remote_online = False
                self.view.set_server_status(
                    False,
                    f"Mất kết nối Server khi sinh Demo ({exc}) — dự phòng Local aec_dsp_core.",
                )

        x_far, d_mic, _ = self.demo_service.generate(
            sample_rate=self.state.sample_rate, duration_s=4.0, delay_ms=25.0
        )
        self.state.x_far = x_far
        self.state.d_mic = d_mic
        self.view.set_status(
            "Demo 16 kHz (4s · Local aec_dsp_core): có tiếng vang phòng (trễ 25 ms) + nói đè 1.8s–3.0s."
        )

    def handle_mode_changed(self, idx: int) -> None:
        """Xử lý khi người dùng chuyển chế độ nguồn âm thanh."""
        self.view.set_mode_panels(idx)
        if idx == 0:
            self.load_demo_data()
            self.handle_run_aec()

    def handle_browse_wav(self, which: str) -> None:
        """Xử lý chọn và nạp file WAV cho kênh Loa (`far`) hoặc Micro (`mic`)."""
        path = self.view.ask_open_wav_path()
        if not path:
            return
        try:
            audio, sr = self.audio_service.load_wav_mono(path, target_sr=self.state.sample_rate)
            duration_s = len(audio) / sr
            if which == "far":
                self.state.x_far = audio
                self.view.set_status(
                    f"Đã nạp Loa x(n): {os.path.basename(path)} ({duration_s:.2f}s)"
                )
            else:
                self.state.d_mic = audio
                self.view.set_status(
                    f"Đã nạp Micro d(n): {os.path.basename(path)} ({duration_s:.2f}s)"
                )

            if self.state.x_far is not None and self.state.d_mic is not None:
                self.handle_run_aec()
        except Exception as exc:
            self.view.show_error("Lỗi đọc file WAV", str(exc))

    def handle_start_live_capture(self) -> None:
        """Khởi chạy luồng thu-phát trực tiếp qua loa và micro thật rồi gửi lên Server khử vang."""
        if not self.audio_service.is_audio_available:
            self.view.show_warning("Thiếu sounddevice", "Không thể truy cập thiết bị âm thanh.")
            return
        if self._live_worker is not None and self._live_worker.isRunning():
            return

        if self.use_remote_backend and self.remote_online:
            try:
                x_probe, _, _ = self.remote_service.generate_demo(
                    sample_rate=self.state.sample_rate, duration_s=4.0, delay_ms=0.0
                )
            except Exception:
                x_probe, _, _ = self.demo_service.generate(
                    sample_rate=self.state.sample_rate, duration_s=4.0, delay_ms=0.0
                )
        else:
            x_probe, _, _ = self.demo_service.generate(
                sample_rate=self.state.sample_rate, duration_s=4.0, delay_ms=0.0
            )

        in_dev, out_dev = self.view.get_selected_devices()
        self.view.set_live_busy(True)
        self.view.set_status("Đang phát loa & thu microphone 4 giây... Hãy thử nói đè vào mic!")

        self._live_worker = LiveCaptureWorker(
            audio_service=self.audio_service,
            probe_signal=x_probe,
            sample_rate=self.state.sample_rate,
            in_device=in_dev,
            out_device=out_dev,
        )
        self._live_worker.finished_signal.connect(self._on_live_capture_done)
        self._live_worker.start()

    def _on_live_capture_done(self, x_far: object, d_mic: object, err: str) -> None:
        """Nhận dữ liệu sau khi ghi âm Live kết thúc và tự động gửi chạy bộ lọc AEC."""
        self.view.set_live_busy(False)
        if err:
            self.view.show_error("Lỗi thu–phát Live", err)
            self.view.set_status("Thu Live thất bại — kiểm tra quyền Micro trên macOS.")
            return
        if isinstance(x_far, np.ndarray) and isinstance(d_mic, np.ndarray):
            self.state.x_far = x_far
            self.state.d_mic = d_mic
            self.view.set_status("Đã thu Live xong (4s)! Đang chạy bộ lọc AEC...")
            self.handle_run_aec()

    def handle_run_aec(self) -> None:
        """Đọc tham số từ View -> gọi `RemoteDspBackendService` trên Server (hoặc Local) -> vẽ biểu đồ."""
        if self.state.x_far is None or self.state.d_mic is None:
            return
        config = self.view.get_aec_config(sample_rate=self.state.sample_rate)

        if self.use_remote_backend:
            if not self.remote_online:
                self._probe_remote_server()
            if self.remote_online:
                try:
                    result = self.remote_service.process(
                        self.state.x_far, self.state.d_mic, config
                    )
                    self.state.last_result = result
                    self.view.display_result(result, self.state.sample_rate)
                    return
                except Exception as exc:
                    self.remote_online = False
                    self.view.set_server_status(
                        False,
                        f"Lỗi gọi /api/v1/aec/process ({exc}) — dự phòng Local aec_dsp_core.",
                    )

        result = self.aec_service.process(self.state.x_far, self.state.d_mic, config)
        self.state.last_result = result
        self.view.display_result(result, self.state.sample_rate)

    def handle_play_signal(self, key: str) -> None:
        """Phát lại âm thanh Loa / Micro / Sau AEC để người dùng nghe kiểm chứng."""
        res = self.state.last_result
        if res is None:
            return
        sig_map = {
            "far": res.x_far,
            "mic": res.d_mic,
            "out": res.e_out,
        }
        sig = sig_map.get(key)
        if sig is None:
            return
        _, out_dev = self.view.get_selected_devices()
        self.audio_service.play(sig, sample_rate=self.state.sample_rate, out_device=out_dev)

    def handle_stop_audio(self) -> None:
        """Dừng phát âm thanh."""
        self.audio_service.stop()

    def handle_export_wavs(self) -> None:
        """Xuất cặp file WAV trước và sau khi khử tiếng vang ra thư mục người dùng chọn."""
        res = self.state.last_result
        if res is None:
            return
        folder = self.view.ask_export_directory()
        if not folder:
            return
        p_before, p_after = self.audio_service.export_before_after(
            folder, res.d_mic, res.e_out, self.state.sample_rate
        )
        self.view.show_info("Đã xuất WAV", f"Đã lưu:\n• {p_before}\n• {p_after}")

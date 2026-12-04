"""Tầng Controller: Điều phối bất đồng bộ giữa View, Model và Service (`QThread` non-blocking).

Mọi lời gọi mạng `DspApiClient` (tới `aec_dsp_backend` + `aec_dsp_core` trên Cloud/LAN) đều chạy
trên luồng nền `RemoteTaskWorker(QThread)` kèm bộ đếm thứ tự chống ghi đè kết quả cũ, giúp giao diện
PyQt5 luôn mượt ở 60 FPS ngay cả khi mạng chậm hoặc chạy bộ lọc NLMS dài.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PyQt5.QtCore import QCoreApplication, QObject, QThread, pyqtSignal

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from models.aec_models import (  # noqa: E402
    OFFLINE_LOCAL_ORIGIN,
    AECConfig,
    AECResult,
    AECRunResult,
    AudioSessionState,
)
from services.audio_io_service import AudioIOService  # noqa: E402
from services.dsp_api_client import DspApiClient  # noqa: E402
from views.main_window import MainWindowView  # noqa: E402

from aec_dsp_core import AECService, DemoGeneratorService  # noqa: E402
from controllers.live_probe_controller import LiveProbeController  # noqa: E402


@dataclass(frozen=True)
class _PipelineTaskOutcome:
    """Kết quả trọn gói trả về từ luồng nền `RemoteTaskWorker` về Qt Main Thread."""

    remote_online: bool
    server_badge: str
    source_status: str | None
    x_far: np.ndarray
    d_mic: np.ndarray
    result: AECResult


class LiveCaptureWorker(QThread):
    """Luồng chạy nền gọi `AudioIOService` thu-phát Live mà không làm đơ UI."""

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


class RemoteTaskWorker(QThread):
    """Luồng nền thực thi tác vụ HTTP/DSP (`check_health`, `generate_demo`, `process`) ngoài Main Thread."""

    completed_signal = pyqtSignal(int, object, str)

    def __init__(
        self,
        seq_id: int,
        work_fn: Callable[[], _PipelineTaskOutcome],
    ) -> None:
        super().__init__()
        self.seq_id = seq_id
        self._work_fn = work_fn

    def run(self) -> None:
        try:
            outcome = self._work_fn()
            self.completed_signal.emit(self.seq_id, outcome, "")
        except Exception as exc:
            self.completed_signal.emit(self.seq_id, None, str(exc))


class AECController(QObject):
    """Bộ điều khiển trung tâm kết nối `MainWindowView` với Remote Cloud DSP (`QThread`) & Local Services."""

    def __init__(
        self,
        view: MainWindowView,
        aec_service: AECService | None = None,
        audio_service: AudioIOService | None = None,
        demo_service: DemoGeneratorService | None = None,
        remote_service: DspApiClient | None = None,
        *,
        prefer_remote: bool = True,
        async_remote: bool = True,
        sample_rate: int = 16000,
    ) -> None:
        super().__init__()
        self.view = view
        self.aec_service = aec_service or AECService()
        self.audio_service = audio_service or AudioIOService()
        self.demo_service = demo_service or DemoGeneratorService()
        self.remote_service = remote_service or DspApiClient()
        self.use_remote_backend: bool = prefer_remote
        self.async_remote: bool = async_remote
        self.remote_online: bool = False
        self.state = AudioSessionState(sample_rate=sample_rate)

        self._live_worker: LiveCaptureWorker | None = None
        self._api_workers: list[RemoteTaskWorker] = []
        self._task_seq: int = 0
        self.lan_call_controller: object | None = None
        self.discovery_controller: object | None = None
        self.live_stream_controller: object | None = None
        self.device_test_controller: object | None = None
        self.notification_controller: object | None = None

        self.live_probe = LiveProbeController(
            self.view.live_source_panel,
            self.audio_service,
            sample_rate=self.state.sample_rate,
            get_in_device=lambda: self.view.get_selected_devices()[0],
            ask_wav_path=self.view.ask_open_wav_path,
            show_error=self.view.show_error,
        )

        self._connect_signals()

    def _connect_signals(self) -> None:
        self.view.server_check_requested.connect(self.handle_check_server)
        self.view.backend_mode_changed.connect(self.handle_backend_mode_changed)
        self.view.mode_changed.connect(self.handle_mode_changed)
        self.view.browse_wav_requested.connect(self.handle_browse_wav)
        self.view.live_capture_requested.connect(self.handle_start_live_capture)
        self.view.run_aec_requested.connect(self.handle_run_aec)
        self.view.play_requested.connect(self.handle_play_signal)
        self.view.stop_requested.connect(self.handle_stop_audio)
        self.view.export_requested.connect(self.handle_export_wavs)
        self.view.window_closing.connect(self.shutdown)

    def initialize(self) -> None:
        """Khởi tạo thiết bị âm thanh và kích hoạt luồng tải Demo + chạy AEC."""
        inputs, outputs = self.audio_service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        self.view.set_backend_mode(self.use_remote_backend)
        self._schedule_pipeline(regenerate_demo=True)

    def _build_pipeline_job(
        self,
        *,
        use_remote: bool,
        server_url: str,
        regenerate_demo: bool,
        existing_far: np.ndarray | None,
        existing_mic: np.ndarray | None,
        config: AECConfig,
    ) -> Callable[[], _PipelineTaskOutcome]:
        sr = self.state.sample_rate

        def _job() -> _PipelineTaskOutcome:
            if use_remote:
                try:
                    if server_url:
                        self.remote_service.set_endpoint(server_url)
                    badge = self.remote_service.check_health().summary_label()

                    if regenerate_demo or existing_far is None or existing_mic is None:
                        x_far, d_mic, _ = self.remote_service.generate_demo(
                            sample_rate=sr, duration_s=4.0, delay_ms=25.0
                        )
                        src_msg: str | None = (
                            f"Demo 16 kHz (4s) sinh từ Server ({self.remote_service.base_url}): "
                            "trễ 25 ms + nói đè 1.8s–3.0s."
                        )
                    else:
                        x_far, d_mic = existing_far, existing_mic
                        src_msg = None

                    result = self.remote_service.process(x_far, d_mic, config)
                    return _PipelineTaskOutcome(
                        remote_online=True,
                        server_badge=badge,
                        source_status=src_msg,
                        x_far=x_far,
                        d_mic=d_mic,
                        result=result,
                    )
                except Exception as exc:
                    fallback_badge = (
                        f"Không kết nối được Server ({exc}) — tự động dự phòng Local aec_dsp_core."
                    )
                else:
                    fallback_badge = ""
            else:
                fallback_badge = "Chế độ Offline: đang dùng trực tiếp gói cục bộ aec_dsp_core."

            if regenerate_demo or existing_far is None or existing_mic is None:
                x_far, d_mic, _ = self.demo_service.generate(
                    sample_rate=sr, duration_s=4.0, delay_ms=25.0
                )
                src_msg = (
                    "Demo 16 kHz (4s · Local aec_dsp_core): "
                    "có tiếng vang phòng (trễ 25 ms) + nói đè 1.8s–3.0s."
                )
            else:
                x_far, d_mic = existing_far, existing_mic
                src_msg = None

            result = AECRunResult.from_core(
                self.aec_service.process(x_far, d_mic, config), OFFLINE_LOCAL_ORIGIN
            )
            return _PipelineTaskOutcome(
                remote_online=False,
                server_badge=fallback_badge,
                source_status=src_msg,
                x_far=x_far,
                d_mic=d_mic,
                result=result,
            )

        return _job

    def _apply_outcome(self, outcome: _PipelineTaskOutcome) -> None:
        self.remote_online = outcome.remote_online
        self.view.set_server_status(outcome.remote_online, outcome.server_badge)
        if outcome.source_status is not None:
            self.view.set_status(outcome.source_status)
        self.state.x_far = outcome.x_far
        self.state.d_mic = outcome.d_mic
        self.state.last_result = outcome.result
        self.view.display_result(outcome.result, self.state.sample_rate)

    def _schedule_pipeline(self, *, regenerate_demo: bool) -> None:
        self._task_seq += 1
        seq_id = self._task_seq
        config = self.view.get_aec_config(sample_rate=self.state.sample_rate)
        job = self._build_pipeline_job(
            use_remote=self.use_remote_backend,
            server_url=self.view.get_server_url(),
            regenerate_demo=regenerate_demo,
            existing_far=self.state.x_far,
            existing_mic=self.state.d_mic,
            config=config,
        )

        # Offline local hoặc chế độ đồng bộ phục vụ test nhanh
        if not self.async_remote or not self.use_remote_backend:
            self._apply_outcome(job())
            return

        self.view.set_processing_busy(True)
        worker = RemoteTaskWorker(seq_id=seq_id, work_fn=job)
        self._api_workers.append(worker)
        worker.completed_signal.connect(self._on_remote_task_completed)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _cleanup_worker(self, worker: RemoteTaskWorker) -> None:
        if worker in self._api_workers:
            self._api_workers.remove(worker)

    def _on_remote_task_completed(self, seq_id: int, payload: object, err: str) -> None:
        if seq_id == self._task_seq:
            self.view.set_processing_busy(False)
        if seq_id < self._task_seq:
            return
        if err:
            self.view.show_error("Lỗi xử lý AEC", err)
            return
        if isinstance(payload, _PipelineTaskOutcome):
            self._apply_outcome(payload)

    def wait_for_pending_tasks(self, timeout_ms: int = 15000) -> None:
        """Đợi toàn bộ `RemoteTaskWorker` hoàn tất và bơm hàng đợi sự kiện Qt (dùng trong kiểm thử)."""
        for worker in list(self._api_workers):
            worker.wait(timeout_ms)
        QCoreApplication.processEvents()

    def shutdown(self) -> None:
        """Đợi luồng nền kết thúc sạch trước khi đóng cửa sổ."""
        for worker in list(self._api_workers):
            worker.wait(3000)

    def handle_check_server(self) -> None:
        """Người dùng bấm nút 'Kết nối' sau khi nhập URL máy chủ Cloud / LAN."""
        self.use_remote_backend = True
        self.view.set_backend_mode(True)
        self._schedule_pipeline(regenerate_demo=(self.view.mode_combo.currentIndex() == 0))

    def handle_backend_mode_changed(self, _idx: int) -> None:
        """Chuyển đổi giữa thực thi trên Remote Server và Local `aec_dsp_core`."""
        self.use_remote_backend = self.view.is_remote_backend_selected()
        self.view.set_backend_mode(self.use_remote_backend)
        self._schedule_pipeline(regenerate_demo=False)

    def load_demo_data(self) -> None:
        """Sinh lại dữ liệu Demo và tự động chạy lọc AEC."""
        self._schedule_pipeline(regenerate_demo=True)

    def handle_mode_changed(self, idx: int) -> None:
        self.view.set_mode_panels(idx)
        if idx == 0:
            self._schedule_pipeline(regenerate_demo=True)

    def handle_browse_wav(self, which: str) -> None:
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
        if not self.audio_service.is_audio_available:
            self.view.show_warning("Thiếu sounddevice", "Không thể truy cập thiết bị âm thanh.")
            return
        if self._live_worker is not None and self._live_worker.isRunning():
            return

        x_probe, probe_name, err = self.live_probe.probe_for_live()
        if err:
            self.view.show_warning("Chưa có tiếng phát ra loa", err)
            return
        if x_probe is None:
            x_probe, _, _ = self.demo_service.generate(
                sample_rate=self.state.sample_rate,
                duration_s=self.view.live_source_panel.duration_s(),
                delay_ms=0.0,
            )
        secs = len(x_probe) / self.state.sample_rate
        in_dev, out_dev = self.view.get_selected_devices()
        self.view.set_live_busy(True)
        self.view.set_status(
            f"Đang phát {probe_name} ra loa & thu micro {secs:.0f} giây... "
            "Muốn thử nói đè thì nói vào mic ngay lúc này."
        )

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
        self.view.set_live_busy(False)
        if err:
            self.view.show_error("Lỗi thu–phát Live", err)
            self.view.set_status("Thu Live thất bại — kiểm tra quyền Micro trên macOS.")
            return
        if isinstance(x_far, np.ndarray) and isinstance(d_mic, np.ndarray):
            self.state.x_far = x_far
            self.state.d_mic = d_mic
            self.view.set_status(
                f"Đã thu Live xong ({len(d_mic) / self.state.sample_rate:.0f}s)! "
                "Đang chạy bộ lọc AEC..."
            )
            self.handle_run_aec()

    def handle_run_aec(self) -> None:
        """Chạy xử lý AEC trên luồng nền `QThread` (Remote Server) hoặc cục bộ."""
        if self.state.x_far is None and self.view.mode_combo.currentIndex() != 0:
            return
        self._schedule_pipeline(regenerate_demo=False)

    def handle_play_signal(self, key: str) -> None:
        res = self.state.last_result
        if res is None:
            return
        sig_map = {"far": res.x_far, "mic": res.d_mic, "out": res.e_out}
        sig = sig_map.get(key)
        if sig is None:
            return
        _, out_dev = self.view.get_selected_devices()
        self.audio_service.play(sig, sample_rate=self.state.sample_rate, out_device=out_dev)

    def handle_stop_audio(self) -> None:
        self.audio_service.stop()

    def handle_export_wavs(self) -> None:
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

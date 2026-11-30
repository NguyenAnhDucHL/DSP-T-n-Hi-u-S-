"""Tầng Controller — Điều phối kết nối an toàn luồng giữa `LanCallView` và `LanCallService`."""

from __future__ import annotations

from PyQt5.QtCore import QObject, pyqtSignal

from models.lan_call_models import LanCallMetrics
from services.audio_io_service import AudioIOService
from services.lan_call_service import LanCallService, get_local_lan_ips
from views.lan_call_view import LanCallView


class LanCallController(QObject):
    """Controller cho tab Gọi Video & Thoại LAN 2 chiều."""

    # Cầu nối Signal từ luồng nền (Socket/Audio/Webcam) về Main UI Thread của PyQt5
    _metrics_signal = pyqtSignal(object)
    _local_video_signal = pyqtSignal(bytes)
    _remote_video_signal = pyqtSignal(bytes)
    _status_signal = pyqtSignal(str)

    def __init__(
        self,
        view: LanCallView,
        audio_service: AudioIOService | None = None,
        lan_service: LanCallService | None = None,
        enable_hardware_io: bool = True,
    ) -> None:
        super().__init__()
        self.view = view
        self.audio_service = audio_service or AudioIOService()
        self.service = lan_service or LanCallService(
            on_metrics=self._metrics_signal.emit,
            on_local_video=self._local_video_signal.emit,
            on_remote_video=self._remote_video_signal.emit,
            on_status=self._status_signal.emit,
            enable_hardware_io=enable_hardware_io,
        )

        self._connect_signals()

    def _connect_signals(self) -> None:
        self._metrics_signal.connect(self.view.update_metrics)
        self._local_video_signal.connect(self.view.update_local_video)
        self._remote_video_signal.connect(self.view.update_remote_video)
        self._status_signal.connect(self.view.set_status)

        self.view.toggle_server_requested.connect(self.handle_toggle_server)
        self.view.aec_toggled.connect(self.handle_aec_toggled)
        self.view.dsp_params_changed.connect(self.handle_dsp_params_changed)
        self.view.reset_filter_requested.connect(self.handle_reset_filter)
        self.view.video_toggled.connect(self.handle_video_toggled)
        self.view.mute_toggled.connect(self.handle_mute_toggled)

    def initialize(self) -> None:
        """Hiển thị IP LAN hiện tại và danh sách thiết bị âm thanh."""
        inputs, outputs = self.audio_service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        cfg = self.view.get_lan_call_config()
        self.view.set_lan_addresses(get_local_lan_ips(), cfg.port)

    def handle_toggle_server(self) -> None:
        if self.service.is_running:
            self.service.stop()
            self.view.set_server_running(False)
            self.view.set_status("Đã đóng phòng gọi LAN.")
            return

        cfg = self.view.get_lan_call_config()
        try:
            ips, bound_port = self.service.start(cfg)
            self.view.set_lan_addresses(ips, bound_port)
            self.view.set_server_running(True)
        except OSError as exc:
            self.view.set_server_running(False)
            self.view.set_status(f"Không mở được cổng {cfg.port}: {exc}")

    def handle_aec_toggled(self, enabled: bool) -> None:
        self.service.update_live_config(enable_aec=enabled)

    def handle_dsp_params_changed(self) -> None:
        cfg = self.view.get_lan_call_config()
        self.service.update_live_config(
            enable_highpass=cfg.enable_highpass,
            enable_dtd=cfg.enable_dtd,
            enable_postfilter=cfg.enable_postfilter,
            step_size=cfg.step_size,
            filter_length=cfg.filter_length,
        )

    def handle_reset_filter(self) -> None:
        self.service.reset_aec_filter()

    def handle_video_toggled(self, enabled: bool) -> None:
        self.service.update_live_config(enable_video=enabled)

    def handle_mute_toggled(self, muted: bool) -> None:
        self.service.update_live_config(mute_mic=muted)

    def shutdown(self) -> None:
        """Dừng sạch dịch vụ gọi LAN khi người dùng đóng cửa sổ ứng dụng."""
        if self.service.is_running:
            self.service.stop()
        self.view.set_server_running(False)

    def get_metrics(self) -> LanCallMetrics:
        return self.service.get_metrics()

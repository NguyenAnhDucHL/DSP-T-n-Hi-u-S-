"""Tầng Controller — Tab 3 Live Streaming 16 ms (cầu nối an toàn luồng `LiveStreamView` <-> `LiveStreamService`).

Chế độ Cloud/Offline và địa chỉ máy chủ dùng chung với Tab 1 (`BackendServerPanel`), giống Mobile
dùng chung trạng thái Python Backend cho cả Studio lẫn WS streaming.
"""

from __future__ import annotations

from collections.abc import Callable

from models.live_stream_models import LiveStreamConfig, LiveStreamMetrics
from PyQt5.QtCore import QObject, pyqtSignal
from services.audio_io_service import AudioIOService
from services.dsp_api_client import build_stream_ws_url
from services.live_stream_service import LiveStreamService
from views.backend_server_panel import BackendServerPanel
from views.live_stream_view import LiveStreamView


class LiveStreamController(QObject):
    """Điều phối bắt đầu/dừng stream, công tắc nóng và hiển thị chỉ số từ luồng nền."""

    # Cầu nối từ luồng `LiveStream-DSP` về Qt Main Thread
    _metrics_signal = pyqtSignal(object)
    _status_signal = pyqtSignal(str)

    def __init__(
        self,
        view: LiveStreamView,
        server_panel: BackendServerPanel,
        audio_service: AudioIOService | None = None,
        stream_service: LiveStreamService | None = None,
    ) -> None:
        super().__init__()
        self.view = view
        self.server_panel = server_panel
        self.audio_service = audio_service or AudioIOService()
        self.service = stream_service or LiveStreamService()
        self.service.set_callbacks(
            on_metrics=self._metrics_signal.emit,
            on_status=self._status_signal.emit,
        )

        self._metrics_signal.connect(self._on_metrics)
        self._status_signal.connect(self.view.set_status)
        self.view.start_stop_requested.connect(self.handle_start_stop)
        self.view.aec_toggled.connect(lambda enabled: self.service.update_params(enable_aec=enabled))
        self.view.params_changed.connect(self.handle_params_changed)
        self.view.reset_requested.connect(self.handle_reset)
        self.server_panel.backend_mode_changed.connect(lambda _i: self.refresh_endpoint_label())
        self.server_panel.server_url_edit.textChanged.connect(
            lambda _t: self.refresh_endpoint_label()
        )

    def initialize(self) -> None:
        inputs, outputs = self.audio_service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        self.refresh_endpoint_label()

    def _resolve_ws_url(self) -> str:
        """URL WebSocket từ địa chỉ Tab 1; rỗng nếu đang ở chế độ Offline hoặc URL không hợp lệ."""
        if not self.server_panel.is_remote_backend_selected():
            return ""
        try:
            return build_stream_ws_url(self.server_panel.get_server_url())
        except ValueError:
            return ""

    def refresh_endpoint_label(self) -> None:
        ws_url = self._resolve_ws_url()
        self.view.set_endpoint_label(
            f"Cloud DSP WebSocket · {ws_url}" if ws_url else "Offline · Local StreamingPBFDAFAEC"
        )

    def handle_start_stop(self) -> None:
        if self.service.is_running:
            self.service.stop()
            self.view.set_running(False)
            self.view.set_status("Đã dừng stream.")
            return
        ws_url = self._resolve_ws_url()
        in_dev, out_dev = self.view.get_selected_devices()
        params = self.view.get_params()
        config = LiveStreamConfig(
            use_remote=bool(ws_url),
            ws_url=ws_url,
            in_device=in_dev,
            out_device=out_dev,
            enable_aec=bool(params["enable_aec"]),
            enable_highpass=bool(params["enable_highpass"]),
            enable_dtd=bool(params["enable_dtd"]),
            enable_postfilter=bool(params["enable_postfilter"]),
            step_size=float(params["step_size"]),
        )
        self.view.set_running(True)
        self.view.set_status("Đang mở phiên stream...")
        self.service.start(config)

    def handle_params_changed(self) -> None:
        self.service.update_params(**self.view.get_params())

    def handle_reset(self) -> None:
        self.service.reset_filter()
        self.view.set_status("Đã yêu cầu reset trọng số bộ lọc (áp dụng ở khối kế tiếp).")

    def _on_metrics(self, metrics: object) -> None:
        if isinstance(metrics, LiveStreamMetrics):
            self.view.update_metrics(metrics)

    def add_metrics_listener(self, callback: Callable[[object], None]) -> None:
        """Nhận chỉ số trên Qt Main Thread (dùng cho trung tâm thông báo kết nối)."""
        self._metrics_signal.connect(callback)

    def shutdown(self) -> None:
        """Dừng sạch luồng DSP, WebSocket và thiết bị âm thanh khi đóng cửa sổ."""
        self.service.stop()

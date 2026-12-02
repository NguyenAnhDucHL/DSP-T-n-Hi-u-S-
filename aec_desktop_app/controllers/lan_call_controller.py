"""Tầng Controller — Điều phối kết nối an toàn luồng giữa `LanCallView` và `LanCallService`."""

from __future__ import annotations

from collections.abc import Callable

from models.lan_call_models import LanCallConfig, LanCallMetrics
from PyQt5.QtCore import QObject, QThread, pyqtSignal
from services.audio_io_service import AudioIOService
from services.cloud_call_transport import CloudRoomJoinError
from services.http_api_client import DEFAULT_CLOUD_DSP_URL
from services.lan_call_service import LanCallService, get_local_lan_ips
from services.lan_join_transport import discover_lan_rooms
from views.backend_server_panel import BackendServerPanel
from views.lan_call_view import LanCallView

from controllers.call_rejoin_controller import CloudRejoinCoordinator, room_label


class LanRoomScanWorker(QThread):
    """Tìm phòng LAN đang mở (UDP, ~1,2 s) ở luồng nền để giao diện không bị đứng."""

    found = pyqtSignal(object)

    def run(self) -> None:
        try:
            self.found.emit(discover_lan_rooms())
        except OSError:
            self.found.emit([])


class LanCallController(QObject):
    """Controller cho tab Gọi Video & Thoại LAN 2 chiều."""

    # Cầu nối Signal từ luồng nền (Socket/Audio/Webcam) về Main UI Thread của PyQt5
    _metrics_signal = pyqtSignal(object)
    _local_video_signal = pyqtSignal(bytes)
    _remote_video_signal = pyqtSignal(bytes)
    _peer_video_signal = pyqtSignal(str, bytes)
    _status_signal = pyqtSignal(str)
    _connection_lost_signal = pyqtSignal(str)
    # Sự kiện kết nối quan trọng (mức, tiêu đề, nội dung) cho trung tâm thông báo
    call_event = pyqtSignal(str, str, str)

    def __init__(
        self,
        view: LanCallView,
        audio_service: AudioIOService | None = None,
        lan_service: LanCallService | None = None,
        server_panel: BackendServerPanel | None = None,
        enable_hardware_io: bool = True,
    ) -> None:
        super().__init__()
        self.view = view
        self.server_panel = server_panel
        self.audio_service = audio_service or AudioIOService()
        self.service = lan_service or LanCallService(
            on_metrics=self._metrics_signal.emit,
            on_local_video=self._local_video_signal.emit,
            on_remote_video=self._remote_video_signal.emit,
            on_peer_video=self._peer_video_signal.emit,
            on_status=self._status_signal.emit,
            on_connection_lost=self._connection_lost_signal.emit,
            enable_hardware_io=enable_hardware_io,
        )
        if lan_service is not None and lan_service._on_connection_lost is None:
            lan_service._on_connection_lost = self._connection_lost_signal.emit

        # Tự vào lại phòng Cloud khi chính máy này mất mạng
        self.rejoin = CloudRejoinCoordinator(self.service.start)
        self.rejoin.notice.connect(self.call_event.emit)
        self.rejoin.progress.connect(self.view.set_status)
        self.rejoin.rejoined.connect(self._on_rejoined)
        self.rejoin.gave_up.connect(self._on_rejoin_gave_up)

        self._last_cfg: LanCallConfig | None = None
        self._scan_worker: LanRoomScanWorker | None = None
        self._connect_signals()

    def _resolve_cloud_url(self) -> str:
        if self.server_panel is not None:
            url = self.server_panel.get_server_url()
            if url:
                return url
        return DEFAULT_CLOUD_DSP_URL

    def _connect_signals(self) -> None:
        self._metrics_signal.connect(self.view.update_metrics)
        self._local_video_signal.connect(self.view.update_local_video)
        self._remote_video_signal.connect(self.view.update_remote_video)
        self._peer_video_signal.connect(self.view.update_peer_video)
        self._status_signal.connect(self.view.set_status)
        self._connection_lost_signal.connect(self._on_connection_lost)

        self.view.toggle_server_requested.connect(self.handle_toggle_server)
        self.view.join_cloud_requested.connect(self.handle_join_cloud_room)
        self.view.lan_join_panel.join_requested.connect(self.handle_join_lan_room)
        self.view.lan_join_panel.scan_requested.connect(self.handle_scan_lan_rooms)
        self.view.aec_toggled.connect(self.handle_aec_toggled)
        self.view.dsp_params_changed.connect(self.handle_dsp_params_changed)
        self.view.reset_filter_requested.connect(self.handle_reset_filter)
        self.view.video_toggled.connect(self.handle_video_toggled)
        self.view.mute_toggled.connect(self.handle_mute_toggled)
        if self.server_panel is not None:
            self.server_panel.server_url_edit.textChanged.connect(
                lambda _txt: self.view.set_cloud_server_url(self._resolve_cloud_url())
            )

    def initialize(self) -> None:
        """Hiển thị IP LAN hiện tại, địa chỉ Cloud Relay và danh sách thiết bị âm thanh."""
        inputs, outputs = self.audio_service.list_devices()
        self.view.set_audio_devices(inputs, outputs)
        self.view.set_cloud_server_url(self._resolve_cloud_url())
        cfg = self.view.get_lan_call_config(cloud_server_url=self._resolve_cloud_url())
        self.view.set_lan_addresses(get_local_lan_ips(), cfg.port)

    def _start_call_session(self, *, cloud_room_action: str) -> None:
        cloud_url = self._resolve_cloud_url()
        self.view.set_cloud_server_url(cloud_url)
        cfg = self.view.get_lan_call_config(cloud_server_url=cloud_url)
        if cfg.transport_mode == "cloud_relay":
            cfg.cloud_room_action = cloud_room_action
        try:
            ips, bound_port = self.service.start(cfg)
            self._last_cfg = cfg
            self.view.lan_join_panel.set_available(False)
            if cfg.transport_mode != "cloud_relay":
                self.view.set_lan_addresses(ips, bound_port)
            self.view.set_server_running(True)
        except CloudRoomJoinError as exc:
            self.view.set_server_running(False)
            self.view.set_status(str(exc))
            title_map = {
                "room_full": "Phòng gọi Cloud đã đầy",
                "room_not_found": "Chưa có phòng gọi Cloud",
                "room_already_exists": "Phòng gọi Cloud đã tồn tại",
            }
            self.view.show_warning(title_map.get(exc.code, "Không thể kết nối phòng Cloud"), str(exc))
        except Exception as exc:
            self.view.set_server_running(False)
            target = (
                f"Cloud Relay #{cfg.cloud_room_id} ({cloud_url})"
                if cfg.transport_mode == "cloud_relay"
                else f"cổng {cfg.port}"
            )
            self.view.set_status(f"Không mở được phòng tại {target}: {exc}")

    def _on_connection_lost(self, reason: str) -> None:
        """Mất kết nối tới Cloud Relay: báo ngay (không chặn màn hình) và tự thử vào lại phòng."""
        cfg = self._last_cfg or self.view.get_lan_call_config(
            cloud_server_url=self._resolve_cloud_url()
        )
        if cfg.transport_mode == "lan_join":
            self.view.set_lan_joined(False)
        else:
            self.view.set_server_running(False)
        self.view.lan_join_panel.set_available(True)
        if not self.service.last_end_allows_rejoin:
            self.view.set_status(reason)
            title = "Phòng LAN đang bận" if "đang có cuộc gọi" in reason else "Cuộc gọi LAN đã kết thúc"
            self.view.show_warning(title, reason)
            return
        self.view.set_status(reason)
        self.view.show_warning(
            "Mất kết nối mạng",
            f"{reason}\n\nĐang tự vào lại phòng {room_label(cfg)}... Hộp này sẽ tự đóng khi vào lại được.",
        )
        if cfg.transport_mode in ("cloud_relay", "lan_join"):
            self.rejoin.begin(cfg, reason)

    def _on_rejoined(self, room: str) -> None:
        if self._last_cfg is not None and self._last_cfg.transport_mode == "lan_join":
            self.view.set_lan_joined(True)
        else:
            self.view.set_server_running(True)
        self.view.lan_join_panel.set_available(False)
        self.view.close_warning()
        self.view.set_status(f"Đã vào lại phòng {room} sau khi mất mạng.")

    def _on_rejoin_gave_up(self, reason: str) -> None:
        self.view.set_server_running(False)
        self.view.set_status(reason)
        self.view.show_warning(
            "Không vào lại được phòng",
            f"{reason}\n\nKiểm tra mạng rồi bấm 'Vào Phòng Cloud' để thử lại.",
        )

    def handle_toggle_server(self) -> None:
        self.rejoin.cancel()
        if self.service.is_running:
            self.service.stop()
            self.view.set_server_running(False)
            self.view.lan_join_panel.set_available(True)
            self.view.set_status("Đã đóng phòng gọi.")
            return
        self._start_call_session(cloud_room_action="create")

    def handle_join_lan_room(self) -> None:
        """Vào (hoặc rời) phòng LAN do một Desktop khác mở, như điện thoại vẫn làm."""
        self.rejoin.cancel()
        if self.service.is_running:
            self.service.stop()
            self.view.set_lan_joined(False)
            self.view.lan_join_panel.set_available(True)
            self.view.set_status("Đã rời phòng LAN.")
            return
        cfg = self.view.get_lan_call_config()
        cfg.transport_mode = "lan_join"
        if not cfg.lan_join_host:
            self.view.show_warning(
                "Chưa chọn phòng LAN",
                "Bấm 'Tìm phòng LAN' hoặc nhập IP máy đã mở phòng.",
            )
            return
        target = f"{cfg.lan_join_host}:{cfg.lan_join_port}"
        try:
            self.service.start(cfg)
        except OSError as exc:
            self.view.set_lan_joined(False)
            msg = (
                f"Không vào được phòng LAN tại {target}: {exc}. Kiểm tra máy kia đã bấm "
                "'Mở Phòng Gọi LAN', cùng mạng Wi-Fi và tường lửa cho phép cổng TCP."
            )
            self.view.set_status(msg)
            self.view.show_warning("Không vào được phòng LAN", msg)
            return
        self._last_cfg = cfg
        self.view.set_lan_joined(True)
        self.view.lan_join_panel.set_available(False)
        self.call_event.emit(
            "success", "Đã vào phòng LAN", f"Đang gọi với máy chủ phòng {target}."
        )

    def handle_scan_lan_rooms(self) -> None:
        if self._scan_worker is not None:
            return
        self.view.lan_join_panel.set_scanning(True)
        worker = LanRoomScanWorker()
        worker.found.connect(self._on_lan_rooms_found)
        worker.finished.connect(self._on_scan_finished)
        self._scan_worker = worker
        worker.start()

    def _on_lan_rooms_found(self, rooms: object) -> None:
        found = list(rooms) if isinstance(rooms, list) else []
        self.view.lan_join_panel.set_rooms(found)
        self.view.set_status(
            f"Tìm thấy {len(found)} phòng LAN đang mở."
            if found
            else "Không tìm thấy phòng LAN nào. Máy kia đã bấm 'Mở Phòng Gọi LAN' chưa? "
            "Có thể nhập IP trực tiếp."
        )

    def _on_scan_finished(self) -> None:
        worker = self._scan_worker
        self._scan_worker = None
        self.view.lan_join_panel.set_scanning(False)
        if worker is not None:
            worker.deleteLater()

    def handle_join_cloud_room(self) -> None:
        self.rejoin.cancel()
        if self.service.is_running:
            self.service.stop()
            self.view.set_server_running(False)
            self.view.lan_join_panel.set_available(True)
            self.view.set_status("Đã rời phòng gọi.")
            return
        self._start_call_session(cloud_room_action="join")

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
        self.rejoin.shutdown()
        if self._scan_worker is not None:
            self._scan_worker.wait(3000)
        if self.service.is_running:
            self.service.stop()
        self.view.set_server_running(False)

    def add_metrics_listener(self, callback: Callable[[object], None]) -> None:
        """Nhận chỉ số trên Qt Main Thread (dùng cho trung tâm thông báo kết nối)."""
        self._metrics_signal.connect(callback)

    def get_metrics(self) -> LanCallMetrics:
        return self.service.get_metrics()

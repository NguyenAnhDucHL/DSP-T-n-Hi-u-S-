"""Tầng Controller — Dò máy chủ `aec_dsp_backend` trong mạng LAN (UDP 8781) trên luồng nền.

Luồng hoạt động (đồng bộ với Mobile `AecStudioController.scanPythonBackends`):
    Nút "Tìm LAN" -> `DiscoveryWorker(QThread)` gọi `DspLanDiscoveryService.discover()`
    -> đổ danh sách vào `BackendServerPanel` -> tự kết nối máy chủ đầu tiên
    (điền URL rồi phát `server_check_requested`, để `AECController` kiểm tra health và chạy AEC).
"""

from __future__ import annotations

from PyQt5.QtCore import QCoreApplication, QObject, QThread, pyqtSignal
from services.dsp_api_client import DspLanDiscoveryService
from views.main_window import MainWindowView


class DiscoveryWorker(QThread):
    """Luồng nền chạy `discover()` (chặn ~1.1 s) để không làm đơ giao diện."""

    finished_signal = pyqtSignal(object, str)

    def __init__(self, discovery: DspLanDiscoveryService) -> None:
        super().__init__()
        self._discovery = discovery

    def run(self) -> None:
        try:
            self.finished_signal.emit(self._discovery.discover(), "")
        except Exception as exc:
            self.finished_signal.emit([], str(exc))


class BackendDiscoveryController(QObject):
    """Điều phối nút "Tìm LAN" và danh sách máy chủ DSP tìm được trên `BackendServerPanel`."""

    scan_finished = pyqtSignal(object, str)  # (danh sách máy chủ, lỗi) cho trung tâm thông báo

    def __init__(
        self,
        view: MainWindowView,
        discovery_service: DspLanDiscoveryService | None = None,
        *,
        auto_connect_first: bool = True,
    ) -> None:
        super().__init__()
        self.view = view
        self.panel = view.server_panel
        self.discovery_service = discovery_service or DspLanDiscoveryService()
        self.auto_connect_first = auto_connect_first
        self._worker: DiscoveryWorker | None = None

        self.panel.scan_requested.connect(self.handle_scan)
        self.panel.discovered_server_chosen.connect(self.handle_server_chosen)

    def handle_scan(self) -> None:
        """Bắt đầu 1 lượt dò LAN (bỏ qua nếu lượt trước chưa xong)."""
        if self._worker is not None and self._worker.isRunning():
            return
        self.panel.set_scanning(True)
        worker = DiscoveryWorker(self.discovery_service)
        worker.finished_signal.connect(self._on_scan_done)
        self._worker = worker
        worker.start()

    def _on_scan_done(self, servers: object, err: str) -> None:
        self.panel.set_scanning(False)
        found = list(servers) if isinstance(servers, list) else []
        self.panel.set_discovered_servers(found)
        self.scan_finished.emit(found, err)
        if err:
            self.panel.discovered_combo.setPlaceholderText(f"Dò LAN lỗi: {err}")
            return
        if not found:
            self.panel.discovered_combo.setPlaceholderText(
                "Không tìm thấy máy chủ DSP nào trong LAN (UDP 8781)"
            )
            return
        if self.auto_connect_first:
            self.handle_server_chosen(0)

    def handle_server_chosen(self, index: int) -> None:
        """Điền URL máy chủ đã chọn rồi yêu cầu `AECController` kết nối và chạy lại AEC."""
        server = self.panel.discovered_server_at(index)
        if server is None:
            return
        self.panel.set_server_url(server.base_url)
        self.view.server_check_requested.emit()

    def wait_for_pending_scan(self, timeout_ms: int = 5000) -> None:
        """Đợi lượt dò hiện tại kết thúc (dùng trong kiểm thử và khi đóng cửa sổ)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)
        QCoreApplication.processEvents()  # nhận tín hiệu `finished_signal` đang xếp hàng

    def shutdown(self) -> None:
        self.wait_for_pending_scan(3000)

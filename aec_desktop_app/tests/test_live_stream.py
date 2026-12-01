"""Kiểm thử tab Live Streaming 16 ms: Service Local/Cloud (WebSocket thật qua uvicorn) + View offscreen."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import numpy as np

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.live_stream_models import LiveStreamConfig  # noqa: E402
from services.dsp_api_client import build_stream_ws_url  # noqa: E402
from services.live_stream_service import (  # noqa: E402
    LOCAL_STREAM_ORIGIN,
    LiveStreamService,
    ReferenceLoop,
)

from aec_dsp_core import DemoGeneratorService  # noqa: E402

BLOCK = 256


def _echo_blocks(n_blocks: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Cặp khối (loa, micro có tiếng vang phòng) sinh bởi `aec_dsp_core` — không có giọng nói đè."""
    x_far, d_mic, s_near = DemoGeneratorService().generate(duration_s=4.0, delay_ms=20.0)
    echo_only = d_mic - s_near
    blocks: list[tuple[np.ndarray, np.ndarray]] = []
    for b in range(n_blocks):
        s = (b * BLOCK) % (len(x_far) - BLOCK)
        blocks.append((x_far[s : s + BLOCK], echo_only[s : s + BLOCK]))
    return blocks


def _free_tcp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextmanager
def _running_backend() -> Iterator[str]:
    """Chạy `aec_dsp_backend` thật trên cổng ngẫu nhiên (uvicorn) và trả về base URL."""
    import uvicorn

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    port = _free_tcp_port()
    app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "Backend uvicorn không khởi động được"
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


def _run_blocks(service: LiveStreamService, blocks: list[tuple[np.ndarray, np.ndarray]]) -> None:
    for x_blk, d_blk in blocks:
        service.push_block(x_blk, d_blk)
        time.sleep(0.001)  # nhường luồng DSP như nhịp callback thật
    assert service.wait_until_processed(len(blocks), timeout_s=20.0)


def test_reference_loop_wraps_around() -> None:
    loop = ReferenceLoop(np.arange(5, dtype=np.float64))
    assert loop.next_block(3).tolist() == [0.0, 1.0, 2.0]
    assert loop.next_block(4).tolist() == [3.0, 4.0, 0.0, 1.0]


def test_local_stream_cancels_echo_block_by_block() -> None:
    statuses: list[str] = []
    service = LiveStreamService(enable_hardware_io=False, on_status=statuses.append)
    service.start(LiveStreamConfig(use_remote=False))
    try:
        _run_blocks(service, _echo_blocks(150))
        metrics = service.get_metrics()
    finally:
        service.stop()

    assert metrics.execution_origin == LOCAL_STREAM_ORIGIN
    assert metrics.frames_processed == 150
    assert metrics.erle_db > 6.0, f"ERLE Local quá thấp: {metrics.erle_db:.2f} dB"
    assert any("Offline" in s for s in statuses)
    assert service.get_metrics().running is False


def test_remote_stream_over_real_websocket_and_hot_params() -> None:
    with _running_backend() as base_url:
        ws_url = build_stream_ws_url(base_url)
        assert ws_url.startswith("ws://127.0.0.1:") and ws_url.endswith("/api/v1/ws/stream-aec")

        service = LiveStreamService(enable_hardware_io=False)
        service.start(LiveStreamConfig(use_remote=True, ws_url=ws_url))
        try:
            blocks = _echo_blocks(150)
            _run_blocks(service, blocks)
            on = service.get_metrics()

            # Tắt AEC nóng giữa phiên: Server trả ERLE = 0 dB (bypass)
            service.update_params(enable_aec=False)
            _run_blocks(service, blocks[:20])
            off = service.get_metrics()
        finally:
            service.stop()

    assert on.execution_origin == f"Cloud DSP WebSocket ({ws_url})"
    assert on.erle_db > 6.0, f"ERLE Cloud quá thấp: {on.erle_db:.2f} dB"
    assert on.block_latency_ms > 0.0
    assert off.erle_db == 0.0
    assert off.frames_processed == 170


def test_unreachable_server_falls_back_to_local_with_honest_label() -> None:
    statuses: list[str] = []
    service = LiveStreamService(enable_hardware_io=False, on_status=statuses.append)
    dead_url = f"ws://127.0.0.1:{_free_tcp_port()}/api/v1/ws/stream-aec"
    service.start(LiveStreamConfig(use_remote=True, ws_url=dead_url))
    try:
        _run_blocks(service, _echo_blocks(10))
        metrics = service.get_metrics()
    finally:
        service.stop()

    assert metrics.execution_origin == LOCAL_STREAM_ORIGIN
    assert any("dự phòng Local" in s for s in statuses)


def test_full_queue_drops_oldest_blocks_and_counts_them() -> None:
    service = LiveStreamService(enable_hardware_io=False, max_queue_blocks=4)
    # Chưa start: không có luồng tiêu thụ nên hàng đợi đầy ngay
    for x_blk, d_blk in _echo_blocks(10):
        service.push_block(x_blk, d_blk)
    assert service.get_metrics().frames_dropped == 6


def test_live_stream_tab_offscreen_start_hot_toggle_and_stop() -> None:
    """Tab 3 qua giao diện thật: bắt đầu stream -> chỉ số cập nhật -> tắt AEC nóng -> dừng."""
    from app import create_application
    from PyQt5.QtCore import QCoreApplication
    from PyQt5.QtWidgets import QApplication

    _qapp = QApplication.instance() or QApplication(sys.argv)
    service = LiveStreamService(enable_hardware_io=False)
    view, controller = create_application(prefer_remote=False, live_stream_service=service)
    tab = view.live_stream_view
    assert controller.live_stream_controller is not None
    assert tab.lbl_endpoint.text().startswith("Offline")

    # Đổi Tab 1 sang Cloud -> nhãn Tab 3 hiển thị URL WebSocket tương ứng
    view.set_backend_mode(True)
    view.server_panel.backend_mode_changed.emit(0)
    view.server_panel.set_server_url("http://10.0.0.7:8780")
    assert tab.lbl_endpoint.text() == "Cloud DSP WebSocket · ws://10.0.0.7:8780/api/v1/ws/stream-aec"
    view.set_backend_mode(False)
    view.server_panel.backend_mode_changed.emit(1)
    controller.wait_for_pending_tasks()

    tab.start_stop_requested.emit()
    assert service.is_running
    assert tab.btn_start.text() == "Dừng stream"
    blocks = _echo_blocks(120)
    _run_blocks(service, blocks)
    QCoreApplication.processEvents()
    assert tab.lbl_origin.text() == LOCAL_STREAM_ORIGIN
    assert tab.lbl_frames.text().startswith("120 khối")
    assert float(tab.lbl_erle.text().split()[0]) > 6.0

    tab.btn_aec.setChecked(False)  # công tắc nóng
    _run_blocks(service, blocks[:8])
    QCoreApplication.processEvents()
    assert service.get_metrics().erle_db == 0.0
    assert "TẮT" in tab.btn_aec.text()

    tab.start_stop_requested.emit()
    QCoreApplication.processEvents()
    assert not service.is_running
    assert tab.btn_start.text() == "Bắt đầu stream"
    controller.wait_for_pending_tasks()
    view.close()

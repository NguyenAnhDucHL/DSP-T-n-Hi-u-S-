"""Kiểm thử tính năng Gọi Video & Thoại LAN 2 chiều và Streaming Real-Time AEC."""

from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time

import numpy as np

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.lan_call_models import LanCallConfig, LanCallMetrics  # noqa: E402
from services.lan_call_service import (  # noqa: E402
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_VIDEO_JPEG,
    LanCallService,
    encode_packet,
    read_packet,
)

from aec_dsp_core import DemoGeneratorService, StreamingPBFDAFAEC, compute_erle_db  # noqa: E402


def test_streaming_pbfdaf_aec_on_vs_off() -> None:
    """Kiểm chứng StreamingPBFDAFAEC: Bật AEC đạt ERLE cao, Tắt AEC giữ nguyên tiếng vọng."""
    sr = 16000
    block_size = 256
    x_far, d_mic, s_near = DemoGeneratorService().generate(
        sample_rate=sr, duration_s=4.0, delay_ms=25.0
    )

    # 1. Chế độ BẬT AEC: chạy từng khối 256 mẫu như luồng thu-phát thật
    aec_on = StreamingPBFDAFAEC(
        sample_rate=sr,
        block_size=block_size,
        filter_length=2048,
        step_size=0.30,
        enable_aec=True,
        enable_highpass=True,
        enable_dtd=True,
        enable_postfilter=True,
    )
    out_on = np.zeros_like(d_mic)
    live_erle = 0.0
    for idx in range(0, len(d_mic), block_size):
        xb = x_far[idx : idx + block_size]
        db = d_mic[idx : idx + block_size]
        eb, live_erle, _ = aec_on.process_block(xb, db)
        out_on[idx : idx + len(eb)] = eb

    # Đo ERLE đoạn chỉ có đầu xa (0.8s..1.7s, sau hội tụ và trước khi có nói đè)
    st_slice = slice(int(0.8 * sr), int(1.7 * sr))
    erle_on = compute_erle_db(d_mic[st_slice], out_on[st_slice])
    assert erle_on > 10.0, f"Streaming PBFDAF ERLE quá thấp: {erle_on:.2f} dB"
    assert live_erle > 5.0, f"ERLE báo cáo thời gian thực quá thấp: {live_erle:.2f} dB"

    # Bảo toàn giọng người nói gần đoạn nói đè (2.0s..2.8s)
    dt_slice = slice(int(2.0 * sr), int(2.8 * sr))
    near_pow = float(np.mean(s_near[dt_slice] ** 2))
    out_pow = float(np.mean(out_on[dt_slice] ** 2))
    assert out_pow > 0.20 * near_pow, "Streaming AEC làm suy hao quá mức giọng nói đè!"

    # 2. Chế độ TẮT AEC: tiếng vọng đi thẳng qua (ERLE ~ 0 dB)
    aec_off = StreamingPBFDAFAEC(
        sample_rate=sr,
        block_size=block_size,
        enable_aec=False,
        enable_highpass=False,
    )
    out_off = np.zeros_like(d_mic)
    for idx in range(0, len(d_mic), block_size):
        xb = x_far[idx : idx + block_size]
        db = d_mic[idx : idx + block_size]
        eb, erle_off, dtd_off = aec_off.process_block(xb, db)
        assert erle_off == 0.0 and not dtd_off
        out_off[idx : idx + len(eb)] = eb

    assert np.allclose(out_off, d_mic, atol=1e-6)


def test_lan_call_service_tcp_roundtrip() -> None:
    """Kiểm thử giao thức TCP truyền nhận Audio PCM + Video JPEG + Control JSON 2 chiều."""
    received_video: list[bytes] = []
    video_event = threading.Event()

    def on_remote_video(data: bytes) -> None:
        received_video.append(data)
        video_event.set()

    service = LanCallService(
        on_remote_video=on_remote_video,
        enable_hardware_io=False,
    )
    cfg = LanCallConfig(port=0, discovery_port=0, enable_video=False)
    _, bound_port = service.start(cfg)
    assert bound_port > 0

    try:
        client = socket.create_connection(("127.0.0.1", bound_port), timeout=3.0)
        client.settimeout(3.0)
        try:
            # Mobile Flutter -> Desktop: gửi Control JSON, Audio PCM (320 mẫu), và Video JPEG giả lập
            ctrl = json.dumps(
                {
                    "type": "telemetry",
                    "platform": "Flutter (Android)",
                    "aec_enabled": True,
                    "aec_mode": "hardware",
                    "erle_db": 0.0,
                }
            ).encode("utf-8")
            pcm_in = (np.ones(320, dtype=np.int16) * 1000).tobytes()
            fake_jpeg = b"\xff\xd8\xff\xe0TEST_JPEG_FRAME\xff\xd9"

            client.sendall(encode_packet(MSG_CONTROL_JSON, ctrl))
            client.sendall(encode_packet(MSG_AUDIO_PCM, pcm_in))
            client.sendall(encode_packet(MSG_VIDEO_JPEG, fake_jpeg))

            assert video_event.wait(timeout=2.5), "Desktop không nhận được khung Video JPEG!"
            assert received_video[0] == fake_jpeg

            # Chờ metrics cập nhật xong
            deadline = time.time() + 2.0
            while time.time() < deadline:
                m = service.get_metrics()
                if m.connected and m.peer_platform == "Flutter (Android)" and m.rx_audio_frames >= 1:
                    break
                time.sleep(0.05)

            metrics = service.get_metrics()
            assert metrics.connected is True
            assert metrics.peer_platform == "Flutter (Android)"
            assert metrics.peer_aec_enabled is True
            assert metrics.rx_audio_frames >= 1
            assert metrics.rx_video_frames >= 1

            # Desktop -> Mobile Flutter: gửi ngược 1 khung âm thanh và 1 khung video JPEG
            service.send_audio_pcm_frame(np.full(256, 0.25, dtype=np.float32))
            desktop_jpeg = b"\xff\xd8\xff\xe0DESKTOP_CAM\xff\xd9"
            service.send_video_jpeg_frame(desktop_jpeg)

            got_audio = False
            got_video = False
            for _ in range(10):
                pkt = read_packet(client)
                assert pkt is not None
                mtype, payload = pkt
                if mtype == MSG_AUDIO_PCM:
                    assert len(payload) == 256 * 2
                    got_audio = True
                elif mtype == MSG_VIDEO_JPEG:
                    assert payload == desktop_jpeg
                    got_video = True
                if got_audio and got_video:
                    break

            assert got_audio and got_video

            # Mobile gửi gói bye kết thúc cuộc gọi -> Desktop xóa video remote & reset connected ngay lập tức
            clear_event = threading.Event()
            orig_cb = service._on_remote_video

            def _watch_clear(data: bytes) -> None:
                if orig_cb is not None:
                    orig_cb(data)
                if data == b"":
                    clear_event.set()

            service._on_remote_video = _watch_clear
            bye_payload = json.dumps({"type": "bye", "reason": "user_hangup"}).encode("utf-8")
            client.sendall(encode_packet(MSG_CONTROL_JSON, bye_payload))

            assert clear_event.wait(timeout=2.0), "Desktop không xóa khung video khi Mobile kết thúc cuộc gọi!"
            after = service.get_metrics()
            assert after.connected is False
            assert after.far_rms_db == -60.0
            assert after.local_erle_db == 0.0
        finally:
            client.close()
    finally:
        service.stop()


def test_lan_call_view_and_controller_offscreen() -> None:
    """Kiểm thử Tab 2 (LanCallView + LanCallController) và trạng thái Kết thúc cuộc gọi."""
    from app import create_application
    from PyQt5.QtWidgets import QApplication

    _qapp = QApplication.instance() or QApplication(sys.argv)
    view, controller = create_application()

    # Tab 1 Studio · Tab 2 Gọi LAN · Tab 3 Live Streaming 16 ms
    assert view.tabs.count() == 3
    assert view.tabs.widget(1) is view.lan_call_view
    assert controller.lan_call_controller is not None

    # Kiểm tra công tắc AEC nóng trên LanCallView đổi trạng thái nút rõ ràng
    lan_view = view.lan_call_view
    lan_view.btn_aec_toggle.click()
    assert "TẮT" in lan_view.btn_aec_toggle.text()
    lan_view.btn_aec_toggle.click()
    assert "BẬT" in lan_view.btn_aec_toggle.text()

    # Mô phỏng Mobile kết nối rồi kết thúc cuộc gọi -> màn hình video tối xóa sạch và báo kết thúc
    lan_view.set_server_running(True)
    lan_view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_address="192.168.1.22:50000",
            peer_platform="Flutter (iOS)",
            local_aec_enabled=True,
        )
    )
    assert "ĐANG GỌI TRỰC TIẾP" in lan_view.lbl_call_banner.text()

    lan_view.update_metrics(
        LanCallMetrics(server_running=True, connected=False, local_aec_enabled=True)
    )
    assert "CUỘC GỌI ĐÃ KẾT THÚC" in lan_view.lbl_call_banner.text()
    assert "Cuộc gọi LAN đã kết thúc" in lan_view.remote_video_lbl.text()
    pix = lan_view.remote_video_lbl.pixmap()
    assert pix is None or pix.isNull()

    # Frame video trễ sau khi kết thúc cuộc gọi không được vẽ đè lại màn hình
    lan_view.update_remote_video(b"\xff\xd8\xff\xe0LATE_FRAME\xff\xd9")
    assert "Cuộc gọi LAN đã kết thúc" in lan_view.remote_video_lbl.text()

    view.close()

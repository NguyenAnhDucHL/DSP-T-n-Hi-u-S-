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
    view, controller = create_application(prefer_remote=False, async_remote=False)

    # Tab 1 Studio · Tab 2 Gọi LAN · Tab 3 Live Streaming 16 ms
    assert view.tabs.count() == 4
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


def test_lan_call_survives_temporary_wifi_stall_over_half_second() -> None:
    """Cuộc gọi LAN không bị ngắt oan khi đầu nhận tạm khựng > 0.5s (lỗi sendall timeout cũ)."""
    service = LanCallService(enable_hardware_io=False)
    _, port = service.start(LanCallConfig(port=0, discovery_port=0, enable_video=False))
    try:
        client = socket.create_connection(("127.0.0.1", port), timeout=3.0)
        try:
            # Thu nhỏ bộ đệm nhận TCP phía client để ép tạo backpressure thật khi Desktop đẩy khung lớn
            client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192)
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not service.get_metrics().connected:
                time.sleep(0.02)
            assert service.get_metrics().connected is True

            # Đẩy liên tục khung lớn trong khi client tạm dừng đọc 0.8s (vượt mốc timeout 0.5s cũ)
            big_frame = b"\xff\xd8\xff\xe0" + (b"\x42" * 65536) + b"\xff\xd9"
            for _ in range(10):
                service._transport.send_frame(MSG_VIDEO_JPEG, big_frame)
            time.sleep(0.8)

            # Desktop vẫn giữ kết nối sống để tiếp tục truyền khi mạng thông trở lại
            assert service.get_metrics().connected is True

            # Client đọc gói ra bình thường mà không bị vỡ framing
            pkt = read_packet(client)
            assert pkt is not None
            mtype, _payload = pkt
            assert mtype in (MSG_AUDIO_PCM, MSG_VIDEO_JPEG, MSG_CONTROL_JSON)
        finally:
            client.close()
    finally:
        service.stop()


def test_desktop_cloud_relay_call_end_to_end_over_real_backend() -> None:
    """Kiểm thử end-to-end Desktop `LanCallService` gọi qua Cloud Relay WebSocket trên `aec_dsp_backend` thật."""
    import uvicorn
    from services.cloud_call_transport import build_call_relay_ws_url
    from websockets.sync.client import connect as ws_connect

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        http_port = int(s.getsockname()[1])

    backend_app = create_backend_app(
        BackendSettings(enable_udp_discovery=False, api_key="cloud-call-key")
    )
    server = uvicorn.Server(
        uvicorn.Config(backend_app, host="127.0.0.1", port=http_port, log_level="error")
    )
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()
    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started

    base_url = f"http://127.0.0.1:{http_port}"
    received_video: list[bytes] = []
    video_event = threading.Event()
    clear_event = threading.Event()

    def on_remote_video(data: bytes) -> None:
        if data:
            received_video.append(data)
            video_event.set()
        else:
            clear_event.set()

    service = LanCallService(on_remote_video=on_remote_video, enable_hardware_io=False)
    try:
        labels, bound_port = service.start(
            LanCallConfig(
                transport_mode="cloud_relay",
                cloud_server_url=base_url,
                cloud_room_id="dgt501",
                cloud_api_key="cloud-call-key",
                enable_video=False,
            )
        )
        assert bound_port == 0
        assert labels == ["Cloud #DGT501"]

        mobile_ws_url = build_call_relay_ws_url(
            base_url, "DGT501", role="mobile", multi_peer=False
        )
        with ws_connect(
            mobile_ws_url,
            additional_headers={"Token": "cloud-call-key"},
            open_timeout=4.0,
        ) as mobile_ws:
            # Mobile nhận relay_peer_joined và gửi telemetry + video JPEG lên Desktop
            first = mobile_ws.recv(timeout=2.0)
            assert isinstance(first, bytes) and first[0] == MSG_CONTROL_JSON

            mobile_tel = json.dumps(
                {
                    "type": "telemetry",
                    "platform": "iOS (VoiceProcessingIO)",
                    "aec_enabled": True,
                    "aec_mode": "hardware",
                    "erle_db": 0.0,
                }
            ).encode("utf-8")
            mobile_ws.send(encode_packet(MSG_CONTROL_JSON, mobile_tel))

            fake_jpeg = b"\xff\xd8\xff\xe0CLOUD_FRAME\xff\xd9"
            mobile_ws.send(encode_packet(MSG_VIDEO_JPEG, fake_jpeg))
            assert video_event.wait(timeout=2.0)
            assert received_video[-1] == fake_jpeg

            # Chờ Desktop cập nhật connected & platform
            t_end = time.monotonic() + 2.0
            while time.monotonic() < t_end and service.get_metrics().peer_platform == "":
                time.sleep(0.02)
            m = service.get_metrics()
            assert m.connected is True
            assert m.peer_platform == "iOS (VoiceProcessingIO)"
            assert m.peer_address == "Cloud #DGT501"

            # Desktop gửi 1 khung audio về Mobile qua Cloud Relay
            service.send_audio_pcm_frame(np.zeros(256, dtype=np.float64))
            got_audio = False
            for _ in range(10):
                pkt = mobile_ws.recv(timeout=2.0)
                if isinstance(pkt, bytes) and pkt and pkt[0] == MSG_AUDIO_PCM:
                    got_audio = True
                    break
            assert got_audio

        # Khi Mobile rời phòng Cloud -> Desktop xóa khung video & reset connected ngay
        assert clear_event.wait(timeout=2.0)
        after = service.get_metrics()
        assert after.connected is False
    finally:
        service.stop()
        server.should_exit = True
        srv_thread.join(timeout=3.0)


def test_peer_camera_off_clears_remote_video_and_syncs_both_ways() -> None:
    """Khi Mobile tắt camera (video_enabled=false), Desktop phải xóa khung cũ và bỏ khung đến muộn."""
    received_video: list[bytes] = []
    got_frame_event = threading.Event()
    got_clear_event = threading.Event()
    got_resumed_event = threading.Event()
    resumed_jpeg = b"\xff\xd8\xff\xe0RESUMED_CAM\xff\xd9"

    def _on_remote_video(data: bytes) -> None:
        received_video.append(data)
        if data == b"":
            got_clear_event.set()
        elif data == resumed_jpeg:
            got_resumed_event.set()
        elif data:
            got_frame_event.set()

    service = LanCallService(on_remote_video=_on_remote_video, enable_hardware_io=False)
    _, bound_port = service.start(LanCallConfig(port=0, discovery_port=0, enable_video=True))
    try:
        with socket.create_connection(("127.0.0.1", bound_port), timeout=3.0) as client:
            client.settimeout(3.0)
            # 1. Mobile bật cam & gửi khung JPEG ban đầu
            client.sendall(
                encode_packet(
                    MSG_CONTROL_JSON,
                    json.dumps({"platform": "iOS", "video_enabled": True}).encode("utf-8"),
                )
            )
            client.sendall(encode_packet(MSG_VIDEO_JPEG, b"\xff\xd8\xff\xe0LIVE_1\xff\xd9"))
            assert got_frame_event.wait(timeout=2.0)
            assert service.get_metrics().peer_video_enabled is True

            # 2. Mobile tắt cam -> Desktop xóa ngay khung video & bỏ qua khung đến muộn
            client.sendall(
                encode_packet(
                    MSG_CONTROL_JSON,
                    json.dumps({"platform": "iOS", "video_enabled": False}).encode("utf-8"),
                )
            )
            assert got_clear_event.wait(timeout=2.0)
            assert service.get_metrics().peer_video_enabled is False

            count_after_off = len(received_video)
            client.sendall(encode_packet(MSG_VIDEO_JPEG, b"\xff\xd8\xff\xe0STALE\xff\xd9"))
            time.sleep(0.15)
            assert len(received_video) == count_after_off

            # 3. Mobile bật cam trở lại -> Desktop nhận & hiển thị lại khung mới
            client.sendall(
                encode_packet(
                    MSG_CONTROL_JSON,
                    json.dumps({"platform": "iOS", "video_enabled": True}).encode("utf-8"),
                )
            )
            t_end = time.monotonic() + 2.0
            while time.monotonic() < t_end and not service.get_metrics().peer_video_enabled:
                time.sleep(0.02)
            assert service.get_metrics().peer_video_enabled is True
            client.sendall(encode_packet(MSG_VIDEO_JPEG, resumed_jpeg))
            assert got_resumed_event.wait(timeout=2.0)

            # 4. Chiều ngược lại: Desktop tắt camera -> gửi video_enabled=false sang Mobile
            service.update_live_config(enable_video=False)
            got_desktop_cam_off = False
            for _ in range(15):
                pkt = read_packet(client)
                assert pkt is not None
                if pkt[0] == MSG_CONTROL_JSON:
                    ctrl = json.loads(pkt[1].decode("utf-8"))
                    if ctrl.get("video_enabled") is False:
                        got_desktop_cam_off = True
                        break
            assert got_desktop_cam_off
    finally:
        service.stop()


def test_lan_call_view_clears_frozen_pixmap_when_peer_video_off() -> None:
    """LanCallView xóa pixmap đóng băng và hiển thị thông báo khi peer_video_enabled=False."""
    from PyQt5.QtCore import QBuffer, QIODevice
    from PyQt5.QtGui import QImage
    from PyQt5.QtWidgets import QApplication
    from views.lan_call_view import LanCallView

    app = QApplication.instance() or QApplication([])
    assert app is not None

    img = QImage(32, 24, QImage.Format.Format_RGB32)
    img.fill(0xFF2563EB)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG")
    valid_jpeg = bytes(buf.data())

    view = LanCallView()
    view.set_server_running(True)
    view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_platform="iOS (VoiceProcessingIO)",
            peer_address="Cloud #DGT501",
            peer_video_enabled=True,
        )
    )
    view.update_remote_video(valid_jpeg)
    assert view.remote_video_lbl.pixmap() is not None
    assert not view.remote_video_lbl.pixmap().isNull()

    # Khi Mobile tắt camera -> xóa pixmap cũ và chặn khung đến muộn
    view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_platform="iOS (VoiceProcessingIO)",
            peer_address="Cloud #DGT501",
            peer_video_enabled=False,
        )
    )
    assert view.remote_video_lbl.pixmap() is None or view.remote_video_lbl.pixmap().isNull()
    assert "Camera đầu Mobile đang TẮT" in view.remote_video_lbl.text()

    view.update_remote_video(valid_jpeg)
    assert view.remote_video_lbl.pixmap() is None or view.remote_video_lbl.pixmap().isNull()

    # Khi Mobile bật lại camera -> hiển thị lại khung mới bình thường
    view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_platform="iOS (VoiceProcessingIO)",
            peer_address="Cloud #DGT501",
            peer_video_enabled=True,
        )
    )
    view.update_remote_video(valid_jpeg)
    assert view.remote_video_lbl.pixmap() is not None
    assert not view.remote_video_lbl.pixmap().isNull()

    # Kiểm tra nút Tắt/Bật ngay trong khung Camera Desktop đồng bộ 1-1 với nút cột trái
    emitted_states: list[bool] = []
    view.video_toggled.connect(emitted_states.append)
    view.update_local_video(valid_jpeg)
    assert view.local_video_lbl.pixmap() is not None
    assert not view.local_video_lbl.pixmap().isNull()

    view.btn_local_cam_toggle.click()
    assert emitted_states == [False]
    assert view.btn_video_toggle.isChecked() is False
    assert view.btn_local_cam_toggle.isChecked() is False
    assert "Bật lại Camera Desktop" in view.btn_local_cam_toggle.text()
    assert view.local_video_lbl.pixmap() is None or view.local_video_lbl.pixmap().isNull()
    assert "Camera Desktop đang TẮT" in view.local_video_lbl.text()

    view.btn_local_cam_toggle.click()
    assert emitted_states == [False, True]
    assert view.btn_video_toggle.isChecked() is True
    assert view.btn_local_cam_toggle.isChecked() is True
    assert "Tắt Camera Desktop" in view.btn_local_cam_toggle.text()

    # Kiểm tra Kịch bản Demo tự đổi giữa chế độ LAN nội bộ và Cloud Relay khác mạng
    view.set_server_running(False)
    assert "Mạng LAN nội bộ" in view.guide_box.title()
    assert "dùng chung mạng Wi-Fi LAN" in view.guide_lbl.text()

    view.transport_mode_combo.setCurrentIndex(1)
    assert "Cloud Relay khác mạng" in view.guide_box.title()
    assert "KHÁC MẠNG" in view.guide_lbl.text()
    assert "DGT501" in view.guide_lbl.text()

    view.room_id_edit.setText("NHOM9")
    assert "NHOM9" in view.guide_lbl.text()
    assert "Phòng gọi Cloud Relay đang đóng" in view.lbl_call_banner.text()

    view.transport_mode_combo.setCurrentIndex(0)
    assert "Mạng LAN nội bộ" in view.guide_box.title()
    assert "Phòng gọi LAN đang đóng" in view.lbl_call_banner.text()


def test_full_duplex_audio_driver_mixes_multiple_peers() -> None:
    """Bộ trộn âm FullDuplexAudioDriver cộng dồn luồng từ nhiều peer_id và giải phóng khi peer rời đi."""
    from services.lan_call_media import FullDuplexAudioDriver

    aec = StreamingPBFDAFAEC(sample_rate=16000, block_size=256, enable_aec=False, enable_highpass=False)
    far_levels: list[float] = []

    def _on_tx(
        _e_out: np.ndarray,
        _mic_db: float,
        far_db: float,
        _out_db: float,
        _erle_db: float,
        _dtd: bool,
    ) -> None:
        far_levels.append(far_db)

    driver = FullDuplexAudioDriver(
        aec=aec,
        on_tx_audio=_on_tx,
        on_status=lambda _msg: None,
    )
    pcm_a = (np.full(256, 8000, dtype=np.int16)).tobytes()
    pcm_b = (np.full(256, 8000, dtype=np.int16)).tobytes()
    driver.push_remote_pcm_bytes(pcm_a, peer_id="peer_a")
    driver.push_remote_pcm_bytes(pcm_b, peer_id="peer_b")

    outdata = np.zeros((256, 1), dtype=np.float32)
    indata = np.zeros((256, 1), dtype=np.float32)
    driver._callback(indata, outdata, 256, None, None)

    assert len(far_levels) == 1
    expected_single = 8000.0 / 32768.0
    expected_mixed = float(np.tanh(2.0 * expected_single))
    assert np.allclose(outdata[:, 0], expected_mixed, atol=1e-4)

    # Xóa peer_b -> chỉ còn peer_a phát nguyên bản không nén tanh
    driver.remove_peer_buffer("peer_b")
    driver.push_remote_pcm_bytes(pcm_a, peer_id="peer_a")
    driver._callback(indata, outdata, 256, None, None)
    assert np.allclose(outdata[:, 0], expected_single, atol=1e-4)


def test_desktop_cloud_relay_multi_peer_three_devices_and_video_grid() -> None:
    """Kiểm thử 3 máy (Desktop host + Desktop 2 + Mobile) trong 1 phòng Cloud & lưới video nhiều ô."""
    import uvicorn
    from models.lan_call_models import RemotePeerInfo
    from PyQt5.QtCore import QBuffer, QIODevice
    from PyQt5.QtGui import QImage
    from PyQt5.QtWidgets import QApplication
    from services.cloud_call_transport import build_call_relay_ws_url
    from views.lan_call_view import LanCallView
    from websockets.sync.client import connect as ws_connect

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        http_port = int(s.getsockname()[1])

    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    server = uvicorn.Server(
        uvicorn.Config(backend_app, host="127.0.0.1", port=http_port, log_level="error")
    )
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()
    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started

    base_url = f"http://127.0.0.1:{http_port}"
    peer_videos: dict[str, bytes] = {}
    both_videos_ready = threading.Event()

    def _on_peer_video(peer_id: str, jpeg_bytes: bytes) -> None:
        if jpeg_bytes:
            peer_videos[peer_id] = jpeg_bytes
            if len(peer_videos) >= 2:
                both_videos_ready.set()

    service = LanCallService(on_peer_video=_on_peer_video, enable_hardware_io=False)
    try:
        service.start(
            LanCallConfig(
                transport_mode="cloud_relay",
                cloud_server_url=base_url,
                cloud_room_id="NHOM8",
                enable_video=False,
            )
        )
        ws_url_d2 = build_call_relay_ws_url(base_url, "NHOM8", role="desktop", multi_peer=True)
        ws_url_m1 = build_call_relay_ws_url(base_url, "NHOM8", role="mobile", multi_peer=True)

        with ws_connect(ws_url_d2, open_timeout=4.0) as ws_d2:
            _ = ws_d2.recv(timeout=2.0)
            ws_d2.send(
                encode_packet(
                    MSG_CONTROL_JSON,
                    json.dumps({"type": "telemetry", "platform": "Windows Laptop", "aec_enabled": True}).encode("utf-8"),
                )
            )
            ws_d2.send(encode_packet(MSG_VIDEO_JPEG, b"\xff\xd8\xff\xe0WIN_FRAME\xff\xd9"))
            ws_d2.send(encode_packet(MSG_AUDIO_PCM, (np.ones(256, dtype=np.int16) * 500).tobytes()))

            with ws_connect(ws_url_m1, open_timeout=4.0) as ws_m1:
                _ = ws_m1.recv(timeout=2.0)
                ws_m1.send(
                    encode_packet(
                        MSG_CONTROL_JSON,
                        json.dumps({"type": "telemetry", "platform": "iPhone (iOS)", "aec_enabled": True}).encode("utf-8"),
                    )
                )
                ws_m1.send(encode_packet(MSG_VIDEO_JPEG, b"\xff\xd8\xff\xe0IOS_FRAME\xff\xd9"))
                ws_m1.send(encode_packet(MSG_AUDIO_PCM, (np.ones(256, dtype=np.int16) * 600).tobytes()))

                assert both_videos_ready.wait(timeout=3.0), "Desktop không nhận đủ video từ 2 máy đồng thời!"
                t_end = time.monotonic() + 2.0
                while time.monotonic() < t_end:
                    m = service.get_metrics()
                    platforms = {p.platform for p in m.remote_peers}
                    if (
                        m.peer_count == 2
                        and m.rx_audio_frames >= 2
                        and "Windows Laptop" in platforms
                        and "iPhone (iOS)" in platforms
                    ):
                        break
                    time.sleep(0.02)

                m = service.get_metrics()
                assert m.connected is True
                assert m.peer_count == 2
                assert len(m.remote_peers) == 2
                assert m.rx_audio_frames >= 2

            # Mobile rời phòng -> Desktop vẫn giữ kết nối với Desktop 2 (peer_count == 1)
            t_end = time.monotonic() + 2.0
            while time.monotonic() < t_end and service.get_metrics().peer_count != 1:
                time.sleep(0.02)
            m_after = service.get_metrics()
            assert m_after.connected is True
            assert m_after.peer_count == 1
    finally:
        service.stop()
        server.should_exit = True
        srv_thread.join(timeout=3.0)

    # Kiểm thử RemoteVideoGridWidget chuyển sang chế độ lưới 2 ô khi có >= 2 máy đối phương
    _qapp = QApplication.instance() or QApplication([])
    img = QImage(32, 24, QImage.Format.Format_RGB32)
    img.fill(0xFF0D9488)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG")
    jpeg_data = bytes(buf.data())

    view = LanCallView()
    view.set_server_running(True)
    p1 = RemotePeerInfo(peer_id="p1", role="desktop", platform="Windows PC", aec_enabled=True, video_enabled=True)
    p2 = RemotePeerInfo(peer_id="p2", role="mobile", platform="iPhone 15", aec_enabled=False, video_enabled=False)
    view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_address="Cloud #NHOM8",
            peer_count=2,
            remote_peers=(p1, p2),
        )
    )
    assert view.remote_video_grid.is_grid_mode is True
    assert view.remote_video_grid.tile_count == 2
    assert "3 thiết bị" in view.lbl_call_banner.text()

    view.update_peer_video("p1", jpeg_data)
    view.update_peer_video("p2", jpeg_data)  # p2 video_enabled=False -> giữ trạng thái tắt cam

    # Hạ về 1 đối phương -> tự quay về khung đơn toàn màn hình
    view.update_metrics(
        LanCallMetrics(
            server_running=True,
            connected=True,
            peer_address="Cloud #NHOM8",
            peer_count=1,
            remote_peers=(p1,),
            peer_platform="Windows PC",
            peer_video_enabled=True,
        )
    )
    assert view.remote_video_grid.is_grid_mode is False
    view.close()


def test_desktop_cloud_relay_rejects_and_warns_when_room_full() -> None:
    """Khi phòng Cloud đã đủ số thiết bị tối đa, Desktop thứ N+1 bị chặn ngay và hiện cảnh báo đầy phòng."""
    import uvicorn
    from controllers.lan_call_controller import LanCallController
    from PyQt5.QtWidgets import QApplication
    from services.cloud_call_transport import (
        CloudRoomFullError,
        build_call_relay_ws_url,
    )
    from views.lan_call_view import LanCallView
    from websockets.sync.client import connect as ws_connect

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app
    from aec_dsp_backend.streaming.call_relay import CallRelayHub

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        http_port = int(s.getsockname()[1])

    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    backend_app.state.call_relay_hub = CallRelayHub(max_peers_per_room=2)
    server = uvicorn.Server(
        uvicorn.Config(backend_app, host="127.0.0.1", port=http_port, log_level="error")
    )
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()
    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started

    base_url = f"http://127.0.0.1:{http_port}"
    ws_url = build_call_relay_ws_url(base_url, "FULL2", role="desktop", multi_peer=True)
    _qapp = QApplication.instance() or QApplication([])
    view = LanCallView()
    service = LanCallService(enable_hardware_io=False)
    ctrl = LanCallController(view=view, lan_service=service, enable_hardware_io=False)
    try:
        # Lấp đầy 2/2 thiết bị trong phòng FULL2
        with ws_connect(ws_url, open_timeout=4.0) as ws1, ws_connect(ws_url, open_timeout=4.0) as ws2:
            _ = ws1.recv(timeout=2.0)
            _ = ws2.recv(timeout=2.0)

            # 1. Service ném CloudRoomFullError ngay lập tức và không ở trạng thái running
            try:
                service.start(
                    LanCallConfig(
                        transport_mode="cloud_relay",
                        cloud_server_url=base_url,
                        cloud_room_id="FULL2",
                        enable_video=False,
                    )
                )
                raise AssertionError("Phải ném CloudRoomFullError khi phòng đã đầy!")
            except CloudRoomFullError as exc:
                assert "đã đủ 2 thiết bị" in str(exc)
            assert service.is_running is False

            # 2. Qua Controller -> View giữ trạng thái đóng phòng và kích hoạt show_warning rõ ràng
            view.transport_mode_combo.setCurrentIndex(1)
            view.room_id_edit.setText("FULL2")
            ctrl._resolve_cloud_url = lambda: base_url  # type: ignore[method-assign]
            ctrl.handle_toggle_server()

            assert service.is_running is False
            assert view.last_warning is not None
            assert "đầy" in view.last_warning[0].lower()
            assert "đã đủ 2 thiết bị" in view.last_warning[1]

            # 3. Bấm "Vào Phòng Cloud" với mã chưa ai tạo -> cảnh báo room_not_found
            view.last_warning = None
            view.room_id_edit.setText("NOHOST9")
            ctrl.handle_join_cloud_room()
            assert service.is_running is False
            assert view.last_warning is not None
            assert "chưa được tạo" in view.last_warning[1].lower()

        # 4. Mobile tạo phòng MOBHOST -> Desktop bấm "Vào Phòng Cloud" ghép nối thành công
        mob_create_url = build_call_relay_ws_url(
            base_url, "MOBHOST", role="mobile", multi_peer=True, action="create"
        )
        with ws_connect(mob_create_url, open_timeout=4.0) as ws_mob:
            st = json.loads(ws_mob.recv(timeout=2.0)[5:].decode("utf-8"))
            assert st["type"] == "relay_status" and st["room_created"] is True

            # Bấm "Tạo Phòng Cloud" trùng mã đang có -> cảnh báo room_already_exists
            view.last_warning = None
            view.room_id_edit.setText("MOBHOST")
            ctrl.handle_toggle_server()
            assert service.is_running is False
            assert view.last_warning is not None
            assert "đã có người mở" in view.last_warning[1].lower()

            # Bấm "Vào Phòng Cloud" -> vào phòng của Mobile tạo thành công!
            ctrl.handle_join_cloud_room()
            assert service.is_running is True
            t_end = time.monotonic() + 2.0
            while time.monotonic() < t_end and not service.get_metrics().connected:
                time.sleep(0.02)
            assert service.get_metrics().connected is True
            ctrl.handle_toggle_server()
            assert service.is_running is False
    finally:
        ctrl.shutdown()
        view.close()
        server.should_exit = True
        srv_thread.join(timeout=3.0)


def test_desktop_handles_own_network_loss_and_peer_network_loss() -> None:
    """Mô phỏng 2 kịch bản mất mạng trên Desktop: (1) máy khác rớt mạng im lặng; (2) chính máy tính mất mạng."""
    import uvicorn
    from controllers.lan_call_controller import LanCallController
    from PyQt5.QtCore import QCoreApplication
    from PyQt5.QtWidgets import QApplication
    from services.cloud_call_transport import build_call_relay_ws_url
    from views.lan_call_view import LanCallView
    from websockets.sync.client import connect as ws_connect

    from aec_dsp_backend.config import BackendSettings
    from aec_dsp_backend.config import create_application as create_backend_app
    from aec_dsp_backend.streaming.call_relay import CallRelayHub

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        http_port = int(s.getsockname()[1])

    backend_app = create_backend_app(BackendSettings(enable_udp_discovery=False))
    backend_app.state.call_relay_hub = CallRelayHub(
        max_peers_per_room=4,
        peer_idle_timeout_s=0.45,
    )
    server = uvicorn.Server(
        uvicorn.Config(backend_app, host="127.0.0.1", port=http_port, log_level="error")
    )
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()
    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started

    base_url = f"http://127.0.0.1:{http_port}"
    _qapp = QApplication.instance() or QApplication([])
    statuses: list[str] = []
    lost_reasons: list[str] = []
    view = LanCallView()
    service = LanCallService(
        on_status=statuses.append,
        on_connection_lost=lost_reasons.append,
        enable_hardware_io=False,
    )
    # Tăng tốc nhịp tim để kiểm thử nhanh trong < 1s
    service._cloud_transport._heartbeat_interval_s = 0.10
    service._cloud_transport._liveness_timeout_s = 0.60
    ctrl = LanCallController(view=view, lan_service=service, enable_hardware_io=False)
    service._on_connection_lost = lambda r: (
        lost_reasons.append(r),
        ctrl._connection_lost_signal.emit(r),
    )

    try:
        # 1. Desktop mở phòng NETTEST; Peer 2 khỏe mạnh (gửi ping), Peer 3 treo im lặng (mất mạng)
        view.transport_mode_combo.setCurrentIndex(1)
        view.room_id_edit.setText("NETTEST")
        ctrl._resolve_cloud_url = lambda: base_url  # type: ignore[method-assign]
        ctrl.handle_toggle_server()
        assert service.is_running is True

        join_m2 = build_call_relay_ws_url(base_url, "NETTEST", role="mobile", multi_peer=True, action="join")
        join_m3 = build_call_relay_ws_url(base_url, "NETTEST", role="mobile", multi_peer=True, action="join")
        ping_frame = encode_packet(MSG_CONTROL_JSON, b'{"type":"ping"}')

        with ws_connect(join_m2, open_timeout=4.0) as ws_healthy, ws_connect(
            join_m3, open_timeout=4.0
        ) as ws_frozen:
            _ = ws_healthy.recv(timeout=2.0)
            _ = ws_frozen.recv(timeout=2.0)

            # Đợi Desktop thấy đủ 2 đối phương
            t_wait = time.monotonic() + 2.0
            while time.monotonic() < t_wait and service.get_metrics().peer_count < 2:
                ws_healthy.send(ping_frame)
                time.sleep(0.05)
            assert service.get_metrics().peer_count == 2

            # Chỉ ws_healthy gửi ping; ws_frozen im lặng giả lập mất mạng -> Server loại ws_frozen sau ~0.45s
            t_drop = time.monotonic() + 2.5
            while time.monotonic() < t_drop and service.get_metrics().peer_count == 2:
                ws_healthy.send(ping_frame)
                time.sleep(0.08)

            assert service.get_metrics().connected is True
            assert service.get_metrics().peer_count == 1
            assert any("mất kết nối mạng" in s.lower() for s in statuses)

            # 2. Giả lập chính máy tính mất mạng (server ngắt đột ngột) -> Desktop tự dừng & cảnh báo
            server.should_exit = True
            srv_thread.join(timeout=3.0)

            t_lost = time.monotonic() + 3.0
            while time.monotonic() < t_lost and service.is_running:
                QCoreApplication.processEvents()
                time.sleep(0.03)
            QCoreApplication.processEvents()

            assert service.is_running is False
            assert service.get_metrics().connected is False
            assert lost_reasons, "Desktop không gọi on_connection_lost khi mất mạng!"
            assert view.last_warning is not None
            assert "mất kết nối mạng" in view.last_warning[0].lower()
    finally:
        ctrl.shutdown()
        view.close()
        server.should_exit = True
        if srv_thread.is_alive():
            srv_thread.join(timeout=2.0)

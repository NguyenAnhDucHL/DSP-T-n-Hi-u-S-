# AEC DESKTOP STUDIO (`aec_desktop_app` — PYTHON PyQt5) — QUY TẮC LẬP TRÌNH BẮT BUỘC (AGENTS.md)

Tài liệu này là **bộ quy tắc bắt buộc** dành cho mọi lập trình viên và AI Coding Agent khi chỉnh sửa thư mục `aec_desktop_app/`. Ứng dụng được tổ chức theo kiến trúc **4 Tầng MVC nghiêm ngặt**, tái sử dụng trực tiếp thuật toán từ `../aec_dsp_core/` và giao tiếp bất đồng bộ với `../aec_dsp_backend/`.

---

## 1. Cấu Trúc 4 Tầng MVC & Sơ Đồ Tệp Tin Hiện Hành

```text
aec_desktop_app/
├── app.py                              # Điểm vào khởi chạy QApplication & lắp ghép 4 tầng
├── tflite_preload.py                   # Nạp LiteRT TRƯỚC PyQt5 (tránh crash msvcp140.dll cũ của Qt trên Windows)
├── dsp_aec.py                          # Facade tương thích ngược cho script kiểm thử CLI (test_dsp_aec.py)
├── pyproject.toml                      # Cấu hình phụ thuộc & pytest
├── views/                              # [TẦNG 1: VIEW] Thuần PyQt5 + Matplotlib — 0% DSP, 0% Network/Audio I/O
│   ├── main_window.py                  # MainWindowView (Tab 1 Studio + set_processing_busy + Tab 2 LAN + Tab 3 Live + Tab 4 Thiết bị)
│   ├── backend_server_panel.py         # BackendServerPanel (Remote/Offline, URL, nút "Tìm LAN", trạng thái)
│   ├── lan_call_view.py                # LanCallView (Video 2 chiều, công tắc AEC nóng & Telemetry)
│   ├── lan_join_panel.py               # LanJoinPanel: tìm phòng LAN / nhập IP, Vào–Rời phòng LAN của máy khác
│   ├── remote_video_grid.py            # Lưới video phòng họp tối đa 8 người (ô "Bạn" + 7 thiết bị, 4×2)
│   ├── live_stream_view.py             # LiveStreamView (Tab 3: stream 16 ms, công tắc nóng, ERLE/DTD/mức âm)
│   ├── device_test_view.py             # DeviceTestView (Tab 4: thử Micro/Loa, đo đường tiếng vọng Loa→Micro)
│   ├── notification_widgets.py         # Toast nổi + nút 🔔 lịch sử + thông báo khay hệ thống Windows
│   ├── theme.py                        # Hệ thiết kế chung: màu, font, QSS; set_variant / set_role / make_page_header
│   ├── metric_cards.py                 # MetricCard + dải thẻ kết quả (ERLE, trễ, DTD...) phía trên đồ thị Tab 1
│   ├── help_texts.py                   # Nội dung hướng dẫn người dùng: kịch bản demo Tab 2, cách đọc biểu đồ, tooltip chỉ số
│   └── plot_canvas.py                  # AECCanvas (4 đồ thị sóng âm & phổ STFT Spectrogram)
├── controllers/                        # [TẦNG 2: CONTROLLER] Điều phối qua QThread & pyqtSignal
│   ├── aec_controller.py               # AECController + LiveCaptureWorker(QThread) + RemoteTaskWorker(QThread)
│   ├── backend_discovery_controller.py # BackendDiscoveryController + DiscoveryWorker(QThread) dò UDP 8781
│   ├── lan_call_controller.py          # LanCallController (cầu nối thread-safe tới LanCallService)
│   ├── live_stream_controller.py       # LiveStreamController (cầu nối thread-safe tới LiveStreamService)
│   ├── device_test_controller.py       # DeviceTestController + DeviceTestWorker(QThread) cho Tab 4
│   ├── call_rejoin_controller.py       # CloudRejoinCoordinator + RejoinAttemptWorker(QThread): tự vào lại phòng sau mất mạng
│   └── notification_controller.py      # NotificationController: báo khi máy chủ/Mobile/stream/thiết bị âm thanh đổi trạng thái
├── services/                           # [TẦNG 3: SERVICE] Mạng, Audio I/O & Gọi LAN — CẤM import PyQt5
│   ├── http_api_client.py              # HttpApiClient: HTTP/HTTPS JSON wrapper, chuẩn hóa URL & header Token
│   ├── pcm_audio_codec.py              # PcmAudioCodec: PCM16 LE Base64, Float32 Base64 & DTD bit-pack
│   ├── dsp_api_client.py               # DspApiClient + DspLanDiscoveryService + DspWebSocketStreamSession
│   ├── audio_io_service.py             # AudioIOService: Đọc/ghi WAV PCM16 & sounddevice
│   ├── lan_call_protocol.py            # Đóng/tách khung nhị phân (>BI) & UDP Discovery LAN Call
│   ├── lan_call_media.py               # FullDuplexAudioDriver (sounddevice) & vòng lặp Webcam JPEG
│   ├── lan_call_transport.py           # LanTcpPeerTransport (TCP Server Accept / RX / TX Queue)
│   ├── lan_join_transport.py           # LanTcpJoinTransport (Desktop vào phòng LAN, TCP client) + discover_lan_rooms (UDP)
│   ├── lan_call_service.py             # LanCallService: Nhạc trưởng điều phối phòng gọi LAN 2 chiều
│   ├── live_stream_service.py          # LiveStreamService: khối 16 ms qua WebSocket Cloud / Local StreamingPBFDAFAEC
│   ├── cloud_call_transport.py         # CloudRelayPeerTransport: phòng Cloud nhiều người (WS), heartbeat phát hiện mất mạng
│   ├── call_rejoin.py                  # CloudRejoinPolicy: thử join trước, phòng trống thì create, dừng sau ~58 s
│   └── audio_device_test_service.py    # AudioDeviceTestService: thử Micro/Loa, đo trễ Loa→Micro bằng DelayEstimator (core)
├── models/                             # [TẦNG 4: MODEL] Dataclass trạng thái phiên & cấu hình UI (0% PyQt5)
│   ├── aec_models.py                   # AudioDeviceInfo, AudioSessionState, DiscoveredDspServer, AECRunResult (+ AECConfig/AECResult từ core)
│   ├── lan_call_models.py              # LanCallConfig, LanCallMetrics
│   ├── live_stream_models.py           # LiveStreamConfig, LiveStreamMetrics
│   ├── device_test_models.py           # AudioDeviceStatus, MicTestResult, EchoPathResult
│   ├── call_diagnosis.py               # diagnose_call_aec(): giải thích trạng thái AEC trong cuộc gọi
│   └── notification_models.py          # AppNotification, NotificationLog (lịch sử + số chưa đọc)
└── tests/                              # test_aec_architecture.py, test_lan_call.py, test_backend_discovery.py, test_backend_health.py, test_live_stream.py, test_device_test.py, test_notifications.py, test_call_grid.py, test_call_aec.py, test_call_rejoin.py, test_lan_join.py & test_tflite_qt_preload.py (+ conftest.py)
```

---

## 2. Các Quy Tắc Kiến Trúc CẤM VI PHẠM

1. **Tách cứng 4 tầng MVC:**
   - **`views/`**: Chỉ xây dựng giao diện PyQt5, phát `pyqtSignal` và hiển thị `AECResult` / `LanCallMetrics`. **CẤM** gọi trực tiếp `HttpApiClient`, `DspApiClient`, `AECService`, `socket`, `sounddevice`, `cv2`, hay đọc/ghi file WAV trong `views/`.
   - **`services/` & `models/`**: **CẤM TUYỆT ĐỐI** `import PyQt5`. Toàn bộ `services/` phải chạy và kiểm thử độc lập ở môi trường CLI không có màn hình.
2. **Bất đồng bộ trên Luồng Giao Diện Chính (Non-Blocking Qt Main Thread):**
   - **CẤM TUYỆT ĐỐI** gọi mạng HTTP (`probe_health`, `generate_demo`, `process_aec`) hoặc thu âm dài trực tiếp trên luồng chính của PyQt5.
   - Mọi tác vụ gọi `DspApiClient` từ `AECController` **BẮT BUỘC** chạy bên trong `RemoteTaskWorker(QThread)`, kiểm tra số thứ tự `_task_seq` để loại bỏ phản hồi cũ (stale response), bật/tắt trạng thái bận qua `view.set_processing_busy(...)`, và hỗ trợ `wait_for_pending_tasks()` cho kiểm thử tự động.
3. **Tách lớp HTTP Client chuẩn mực (`HttpApiClient` -> `DspApiClient`):**
   - Mọi giao tiếp HTTP/HTTPS tới `aec_dsp_backend` phải đi qua `services/http_api_client.py` (quản lý base URL, timeout, header `Token`, giải mã lỗi HTTP) -> `services/dsp_api_client.py` (endpoint nghiệp vụ) -> `services/pcm_audio_codec.py`. **CẤM** gọi `urllib.request.urlopen` rải rác ở Controller hay View.
4. **Dùng trực tiếp `aec_dsp_core` — CẤM tái tạo file shim trùng lặp:**
   - Khi chạy chế độ dự phòng Offline (`local_fallback`), import trực tiếp từ `aec_dsp_core` (`AECService`, `DemoGeneratorService`, `StreamingPBFDAFAEC`, `rms_db`...).
   - **CẤM** tạo lại các file shim đã xóa trong `services/` (`adaptive_filters.py`, `dsp_modules.py`, `aec_service.py`, `demo_service.py`, `realtime_aec_service.py`, `remote_dsp_service.py`) hoặc copy lại file `.tflite` vào `models/assets/`.
5. **Giới hạn độ dài module:**
   - Giữ từng file gọn dưới ~350–400 dòng. Khi bổ sung tính năng cho gọi LAN, đặt đúng tầng con (`lan_call_protocol.py` cho đóng gói byte, `lan_call_transport.py` cho socket TCP/UDP, `lan_call_media.py` cho loa/mic/camera, `lan_call_service.py` cho điều phối).

---

## 3. Đồng Bộ Giao Thức Mạng & Bảo Toàn Dữ Liệu Thật

1. **Đồng bộ LAN Call với Flutter Mobile:**
   - Nếu sửa cấu trúc khung nhị phân `HEADER_STRUCT = struct.Struct(">BI")` (`0x01` PCM16 LE, `0x02` JPEG, `0x03` JSON UTF-8) hoặc `DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"` trong `services/lan_call_protocol.py`, **BẮT BUỘC** sửa đồng thời `../aec_mobile_app/lib/data/services/lan_call_socket_service.dart`.
2. **Đồng bộ REST / WebSocket Codec với Backend:**
   - Nếu sửa `services/pcm_audio_codec.py` hoặc `DspWebSocketStreamSession` trong `services/dsp_api_client.py`, **BẮT BUỘC** đối chiếu khớp bit-for-bit với `../aec_dsp_backend/common/codecs.py`.
3. **Zero-Hallucination & Bảo mật cấu hình:**
   - Chỉ số ERLE, độ trễ mẫu, tỷ lệ DTD và nhãn `execution_origin` phải phản ánh trung thực nguồn thực thi (`Cloud DSP (...)` hoặc `Offline Python Local`).
   - Cấu hình endpoint máy chủ thật đọc từ biến môi trường `DSP_API_URL` / `DSP_API_KEY` hoặc file `.env` ở gốc repo (đã gitignore). **CẤM** hardcode địa chỉ IP máy chủ riêng tư hoặc khóa bí mật vào mã nguồn.

---

## 4. Cổng Kiểm Chứng Bắt Buộc Trước Khi Commit (Verification Gate)

```bash
# Chạy từ thư mục gốc monorepo:
ruff check aec_desktop_app --config aec_dsp_core/ruff.toml
pyrefly check aec_desktop_app/models/ aec_desktop_app/services/ aec_desktop_app/controllers/ aec_desktop_app/views/

# Chạy bộ kiểm thử PyQt5 headless offscreen từ aec_desktop_app/:
cd aec_desktop_app
QT_QPA_PLATFORM=offscreen python3 -m pytest -v
QT_QPA_PLATFORM=offscreen python3 test_dsp_aec.py
```

Tất cả phải đạt **0 lỗi `ruff`, 0 lỗi `pyrefly` và 100% PASS trên `pytest` + `test_dsp_aec.py`**.

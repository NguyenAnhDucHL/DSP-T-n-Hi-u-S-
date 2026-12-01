---
trigger: model_decision
description: "Apply when editing LanCallService, lan_call_protocol, lan_call_transport, lan_call_media, or StreamingPBFDAFAEC."
---

# AEC-RULE-LAN-PROTOCOL-REALTIME

## 1. Giao Thức Khung Nhị Phân LAN (`services/lan_call_protocol.py`)
- Header cố định `struct.Struct(">BI")`: `[msg_type:u8][length:u32be][payload]` (`MAX_PACKET_SIZE = 2 MB`).
  - `0x01` (`MSG_AUDIO_PCM`): 16 kHz, Mono, Int16 little-endian (`<i2`).
  - `0x02` (`MSG_VIDEO_JPEG`): Khung ảnh JPEG (~320x240, ~10 fps).
  - `0x03` (`MSG_CONTROL_JSON`): UTF-8 JSON đồng bộ trạng thái AEC & ERLE hai đầu.
- Cổng mặc định: TCP `8765`, UDP Discovery `8766` (`DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"`).
- Mọi thay đổi giao thức **BẮT BUỘC** cập nhật song song `../aec_mobile_app/lib/data/services/lan_call_socket_service.dart`.

## 2. Phân Tách Trách Nhiệm 4 File LAN Call
- `lan_call_protocol.py`: Đóng/mở gói byte & vòng lặp phản hồi UDP Discovery.
- `lan_call_transport.py`: Socket TCP Server, hàng đợi gửi bất đồng bộ `Queue` và luồng nhận.
- `lan_call_media.py`: `FullDuplexAudioDriver` (`sounddevice`) và thu hình `cv2`.
- `lan_call_service.py`: Điều phối vòng đời cuộc gọi, telemetry và cập nhật nóng `StreamingPBFDAFAEC`.

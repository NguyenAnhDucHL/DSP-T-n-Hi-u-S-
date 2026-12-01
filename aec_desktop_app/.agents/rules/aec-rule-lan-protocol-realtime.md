---
trigger: model_decision
description: "Apply when editing StreamingPBFDAFAEC, LanCallService TCP/UDP binary framing, or real-time audio/video threads."
---

# AEC-RULE-LAN-PROTOCOL-REALTIME

## 1. Giao Thức Khung Nhị Phân LAN (`services/lan_call_service.py`)
- Header cố định `struct.Struct(">BI")`: `[msg_type:u8][length:u32be][payload]` (`MAX_PACKET_SIZE = 2 MB`).
  - `0x01` (`MSG_AUDIO_PCM`): 16 kHz, Mono, Int16 little-endian (`<i2`).
  - `0x02` (`MSG_VIDEO_JPEG`): Camera frame JPEG (~320x240, ~10 fps).
  - `0x03` (`MSG_CONTROL_JSON`): UTF-8 JSON đồng bộ trạng thái AEC & ERLE hai đầu.
- Cổng mặc định: TCP `8765`, UDP Discovery `8766` (`DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"`).
- Mọi thay đổi giao thức **BẮT BUỘC** cập nhật song song `../aec_mobile_app/lib/data/services/lan_call_socket_service.dart`.

## 2. An Toàn Luồng Streaming AEC (`services/realtime_aec_service.py`)
- Tiền lọc thông cao SOS phải giữ trạng thái `zi` giữa các khối `256` mẫu (16 ms) để không tạo tiếng click.
- Hậu lọc Wiener Overlap-Add dùng cửa sổ Hann 50% (Perfect Reconstruction).
- Mọi thay đổi tham số nóng (`enable_aec`, `step_size`, `reset`) phải bọc trong `self._lock`.

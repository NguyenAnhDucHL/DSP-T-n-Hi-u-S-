"""Các lớp dữ liệu (Model / DTO) cho tính năng Gọi Video/Thoại LAN (Demo AEC 2 chiều).

Tầng Model hoàn toàn độc lập, không phụ thuộc PyQt5 hay thư viện phần cứng.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LanCallConfig:
    """Cấu hình cho phiên gọi thoại & video qua mạng LAN giữa Desktop (Python) và Mobile (Flutter iOS/Android)."""

    port: int = 8765
    discovery_port: int = 8766
    sample_rate: int = 16000
    block_size: int = 256
    filter_length: int = 2048
    step_size: float = 0.30
    enable_aec: bool = True
    enable_highpass: bool = True
    enable_dtd: bool = True
    enable_postfilter: bool = True
    dtd_threshold: float = 0.95
    enable_video: bool = True
    mute_mic: bool = False
    in_device: int | None = None
    out_device: int | None = None
    transport_mode: str = "lan"  # "lan" (TCP/UDP nội bộ) hoặc "cloud_relay" (WS khác mạng)
    cloud_server_url: str = ""
    cloud_room_id: str = "DGT501"
    cloud_api_key: str = ""
    cloud_room_action: str = "auto"  # "create", "join" hoặc "auto" (tương thích ngược)
    lan_join_host: str = ""  # Chế độ "lan_join": IP máy đã mở phòng LAN
    lan_join_port: int = 8765


@dataclass(frozen=True)
class LanRoomInfo:
    """Một phòng LAN đang mở tìm thấy qua UDP `DGT501_AEC_DISCOVER`."""

    host: str
    port: int
    name: str

    @property
    def label(self) -> str:
        return f"{self.name} ({self.host}:{self.port})"


CLOUD_ROOM_CAPACITY = 8  # Khớp `MAX_PEERS_PER_ROOM` của aec_dsp_backend/streaming/call_relay.py
SELF_TILE_ID = "__self__"


@dataclass(frozen=True)
class RemotePeerInfo:
    """Thông tin trạng thái thời gian thực của từng thiết bị khác đang tham gia phòng gọi."""

    peer_id: str
    role: str = "mobile"
    platform: str = ""
    aec_enabled: bool = False
    aec_mode: str = "off"
    erle_db: float = 0.0
    video_enabled: bool = True
    # False tới khi nhận gói telemetry đầu tiên có `aec_enabled` (tránh hiện nhầm "TẮT" lúc mới vào)
    aec_known: bool = False

    @property
    def display_name(self) -> str:
        if self.platform:
            return self.platform
        if self.role == "desktop":
            return f"Desktop ({self.peer_id[:6]})"
        if self.role == "mobile":
            return f"Mobile ({self.peer_id[:6]})"
        return f"Thiết bị ({self.peer_id[:6]})"


@dataclass
class LanCallMetrics:
    """Chỉ số đo đạc và trạng thái thời gian thực của cuộc gọi LAN / Cloud nhiều người."""

    server_running: bool = False
    connected: bool = False
    peer_address: str = ""
    peer_platform: str = ""
    peer_aec_enabled: bool = False
    peer_aec_known: bool = False
    peer_aec_mode: str = "off"
    peer_erle_db: float = 0.0
    peer_video_enabled: bool = True
    peer_count: int = 0
    remote_peers: tuple[RemotePeerInfo, ...] = ()
    local_aec_enabled: bool = True
    local_erle_db: float = 0.0
    far_rms_db: float = -60.0
    mic_rms_db: float = -60.0
    out_rms_db: float = -60.0
    dtd_active: bool = False
    estimated_delay_ms: float = 0.0
    tx_audio_frames: int = 0
    rx_audio_frames: int = 0
    audio_error: str = ""  # Lỗi mở micro/loa (rỗng = âm thanh đang chạy hoặc chưa mở)
    last_left_peer_id: str = ""  # Thiết bị vừa rời phòng gần nhất (Cloud nhiều người)
    last_left_network_lost: bool = False  # ... và có phải do mất mạng (máy chủ loại vì im lặng)
    tx_video_frames: int = 0
    rx_video_frames: int = 0

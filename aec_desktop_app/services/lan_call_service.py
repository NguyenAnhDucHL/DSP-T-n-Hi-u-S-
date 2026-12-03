"""Dịch vụ điều phối Gọi Video & Thoại song công qua mạng LAN (`services/lan_call_service.py`)."""

from __future__ import annotations

import json
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from models.lan_call_models import LanCallConfig, LanCallMetrics, RemotePeerInfo  # noqa: E402

from aec_dsp_core.services.streaming_service import StreamingPBFDAFAEC  # noqa: E402
from services.cloud_call_transport import CloudRelayPeerTransport  # noqa: E402
from services.http_api_client import DEFAULT_CLOUD_API_KEY, DEFAULT_CLOUD_DSP_URL  # noqa: E402
from services.lan_call_media import FullDuplexAudioDriver, run_webcam_jpeg_loop  # noqa: E402
from services.lan_call_protocol import (  # noqa: E402
    DISCOVERY_PROBE,
    HEADER_STRUCT,
    MAX_PACKET_SIZE,
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_VIDEO_JPEG,
    encode_packet,
    get_local_lan_ips,
    read_packet,
    recv_exact,
)
from services.lan_call_transport import LanTcpPeerTransport  # noqa: E402
from services.lan_join_transport import LanTcpJoinTransport  # noqa: E402


class LanCallService:
    """Service chạy server gọi Video & Thoại LAN 2 chiều tích hợp `StreamingPBFDAFAEC`."""

    def __init__(
        self,
        *,
        on_metrics: Callable[[LanCallMetrics], None] | None = None,
        on_local_video: Callable[[bytes], None] | None = None,
        on_remote_video: Callable[[bytes], None] | None = None,
        on_peer_video: Callable[[str, bytes], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        on_connection_lost: Callable[[str], None] | None = None,
        enable_hardware_io: bool = True,
    ) -> None:
        self._on_metrics = on_metrics
        self._on_local_video = on_local_video
        self._on_remote_video = on_remote_video
        self._on_peer_video = on_peer_video
        self._on_status = on_status
        self._on_connection_lost = on_connection_lost
        self._enable_hardware_io = enable_hardware_io

        self._config = LanCallConfig()
        self._aec = self._create_aec(self._config)
        self._audio_driver = FullDuplexAudioDriver(
            aec=self._aec,
            on_tx_audio=self._on_driver_tx_audio,
            on_status=self._emit_status,
        )
        self._lan_transport = LanTcpPeerTransport(
            on_peer_connected=self._on_peer_connected,
            on_peer_disconnected=self._on_peer_disconnected,
            on_rx_audio_pcm=self._on_rx_audio_pcm,
            on_rx_video_jpeg=self._on_rx_video_jpeg,
            on_rx_control_json=self._handle_control_json,
            on_peer_rejected=self._on_lan_peer_rejected,
        )
        self._cloud_transport = CloudRelayPeerTransport(
            on_peer_connected=self._on_peer_connected,
            on_peer_disconnected=self._on_peer_disconnected,
            on_rx_audio_pcm=self._on_rx_audio_pcm,
            on_rx_video_jpeg=self._on_rx_video_jpeg,
            on_rx_control_json=self._handle_control_json,
            on_status=self._emit_status,
            on_peer_roster_changed=self._on_cloud_roster_changed,
            on_rx_peer_audio=self._on_rx_peer_audio_pcm,
            on_rx_peer_video=self._on_rx_peer_video_jpeg,
            on_connection_lost=self._on_cloud_connection_lost,
        )
        # Desktop VÀO phòng LAN của máy khác (TCP client, cùng giao thức với điện thoại)
        self._lan_join_transport = LanTcpJoinTransport(
            on_peer_connected=self._on_peer_connected,
            on_peer_disconnected=self._on_lan_join_disconnected,
            on_rx_audio_pcm=self._on_rx_audio_pcm,
            on_rx_video_jpeg=self._on_rx_video_jpeg,
            on_rx_control_json=self._handle_control_json,
        )
        # False khi phiên kết thúc vì chủ phòng chủ động đóng (không nên tự vào lại)
        self.last_end_allows_rejoin: bool = True
        self._transport: LanTcpPeerTransport | CloudRelayPeerTransport = self._lan_transport

        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._metrics = LanCallMetrics()
        self._remote_peers: dict[str, RemotePeerInfo] = {}
        self._aux_threads: list[threading.Thread] = []
        self._video_thread: threading.Thread | None = None
        self._bound_port: int = self._config.port

    @staticmethod
    def _create_aec(cfg: LanCallConfig) -> StreamingPBFDAFAEC:
        return StreamingPBFDAFAEC(
            sample_rate=cfg.sample_rate,
            block_size=cfg.block_size,
            filter_length=cfg.filter_length,
            step_size=cfg.step_size,
            enable_aec=cfg.enable_aec,
            enable_highpass=cfg.enable_highpass,
            enable_dtd=cfg.enable_dtd,
            enable_postfilter=cfg.enable_postfilter,
            dtd_threshold=cfg.dtd_threshold,
        )

    @property
    def is_running(self) -> bool:
        return self._metrics.server_running

    @property
    def bound_port(self) -> int:
        return self._bound_port

    def get_metrics(self) -> LanCallMetrics:
        with self._state_lock:
            return replace(self._metrics)

    def start(self, config: LanCallConfig) -> tuple[list[str], int]:
        self.stop()
        self._config = replace(config)
        self._stop_event.clear()

        self._aec = self._create_aec(config)
        self._audio_driver = FullDuplexAudioDriver(
            aec=self._aec,
            on_tx_audio=self._on_driver_tx_audio,
            on_status=self._emit_status,
        )

        with self._state_lock:
            self._remote_peers.clear()
            self._metrics = LanCallMetrics(
                server_running=True,
                local_aec_enabled=config.enable_aec,
            )

        is_cloud = config.transport_mode == "cloud_relay"
        is_lan_join = config.transport_mode == "lan_join"
        self.last_end_allows_rejoin = True
        try:
            if is_lan_join:
                self._transport = self._lan_join_transport
                self._lan_join_transport.start_client(
                    host=config.lan_join_host, port=config.lan_join_port
                )
                self._bound_port = config.lan_join_port
            elif is_cloud:
                self._transport = self._cloud_transport
                server_url = config.cloud_server_url.strip() or DEFAULT_CLOUD_DSP_URL
                api_key = config.cloud_api_key.strip() or DEFAULT_CLOUD_API_KEY
                self._cloud_transport.start(
                    server_url=server_url,
                    room_id=config.cloud_room_id,
                    api_key=api_key,
                    action=config.cloud_room_action,
                )
                self._bound_port = 0
            else:
                self._transport = self._lan_transport
                self._bound_port = self._lan_transport.start(
                    tcp_port=config.port,
                    discovery_port=config.discovery_port,
                )
        except Exception:
            with self._state_lock:
                self._remote_peers.clear()
                self._metrics = LanCallMetrics(
                    server_running=False,
                    local_aec_enabled=config.enable_aec,
                )
            raise

        t_tel = threading.Thread(target=self._telemetry_loop, name="LAN-Telemetry", daemon=True)
        t_tel.start()
        self._aux_threads.append(t_tel)

        if self._enable_hardware_io:
            self._audio_driver.start(config)
            if self._audio_driver.last_error:
                with self._state_lock:
                    self._metrics.audio_error = self._audio_driver.last_error
            if config.enable_video:
                self._start_video_thread()

        if is_lan_join:
            target = f"{config.lan_join_host}:{config.lan_join_port}"
            self._emit_status(f"Đã vào phòng LAN tại {target}.")
            self._emit_metrics()
            return [target], config.lan_join_port

        if is_cloud:
            room_label = f"Cloud #{self._cloud_transport.room_id}"
            self._emit_status(
                f"Đã mở phòng Cloud Relay {room_label} — chờ điện thoại nhập cùng mã phòng..."
            )
            self._emit_metrics()
            return [room_label], 0

        ips = get_local_lan_ips()
        self._emit_status(
            f"Đang mở phòng gọi LAN tại {ips[0]}:{self._bound_port} — chờ điện thoại kết nối..."
        )
        self._emit_metrics()
        return ips, self._bound_port

    def _start_video_thread(self) -> None:
        if self._video_thread is not None and self._video_thread.is_alive():
            return
        t_vid = threading.Thread(
            target=run_webcam_jpeg_loop,
            kwargs={
                "stop_event": self._stop_event,
                "is_video_enabled": lambda: self._config.enable_video,
                "on_jpeg_frame": self._on_local_webcam_jpeg,
                "on_status": self._emit_status,
            },
            name="LAN-Video",
            daemon=True,
        )
        self._video_thread = t_vid
        t_vid.start()
        self._aux_threads.append(t_vid)

    def stop(self) -> None:
        was_running = self._metrics.server_running
        if self._transport.has_peer:
            bye_payload = json.dumps({"type": "bye", "reason": "desktop_closed"}).encode("utf-8")
            self._transport.send_immediate(MSG_CONTROL_JSON, bye_payload)
            # Chờ đối phương đọc "bye" và tự đóng (tối đa 0,3 s): đóng ngay khi còn dữ liệu chưa đọc
            # làm TCP gửi RST, đối phương có thể nhận lỗi trước khi đọc "bye" và tưởng là mất mạng.
            deadline = time.monotonic() + 0.3
            while self._transport.has_peer and time.monotonic() < deadline:
                time.sleep(0.02)
        self._stop_event.set()
        self._audio_driver.stop()
        self._lan_transport.stop()
        self._lan_join_transport.stop()
        self._cloud_transport.stop()
        for t in self._aux_threads:
            if t is not threading.current_thread():
                t.join(timeout=0.8)
        self._aux_threads.clear()
        self._video_thread = None
        self._audio_driver.clear_buffer()

        with self._state_lock:
            self._remote_peers.clear()
            self._metrics = LanCallMetrics(
                server_running=False,
                local_aec_enabled=self._config.enable_aec,
            )
        if was_running:
            if self._on_remote_video is not None:
                self._on_remote_video(b"")
            if self._on_local_video is not None:
                self._on_local_video(b"")
        self._emit_metrics()

    def _on_lan_peer_rejected(self, peer_ip: str) -> None:
        self._emit_status(
            f"Đã từ chối thiết bị {peer_ip}: phòng LAN đang có cuộc gọi (chỉ gọi 1–1)."
        )

    def _on_lan_join_disconnected(self, _host: str) -> None:
        """Mất kết nối tới phòng LAN đang tham gia: dừng phiên và báo lên như khi mất mạng Cloud."""
        reason = self._lan_join_transport.last_disconnect_reason
        if self.last_end_allows_rejoin:
            reason = f"Mất kết nối tới phòng LAN ({reason or 'máy chủ phòng không phản hồi'})."
        self._on_cloud_connection_lost(reason)

    def _on_cloud_connection_lost(self, reason: str) -> None:
        """Tự dừng phiên gọi sạch sẽ khi chính máy tính bị mất kết nối mạng tới máy chủ Cloud."""
        self._stop_event.set()
        self._audio_driver.stop()
        with self._state_lock:
            self._remote_peers.clear()
            self._metrics = LanCallMetrics(
                server_running=False,
                local_aec_enabled=self._config.enable_aec,
            )
        if self._on_remote_video is not None:
            self._on_remote_video(b"")
        if self._on_local_video is not None:
            self._on_local_video(b"")
        self._emit_metrics()
        if self._on_connection_lost is not None:
            self._on_connection_lost(reason)

    def update_live_config(
        self,
        *,
        enable_aec: bool | None = None,
        enable_highpass: bool | None = None,
        enable_dtd: bool | None = None,
        enable_postfilter: bool | None = None,
        step_size: float | None = None,
        filter_length: int | None = None,
        enable_video: bool | None = None,
        mute_mic: bool | None = None,
    ) -> None:
        if enable_aec is not None:
            self._config.enable_aec = bool(enable_aec)
        if enable_highpass is not None:
            self._config.enable_highpass = bool(enable_highpass)
        if enable_dtd is not None:
            self._config.enable_dtd = bool(enable_dtd)
        if enable_postfilter is not None:
            self._config.enable_postfilter = bool(enable_postfilter)
        if step_size is not None:
            self._config.step_size = float(step_size)
        if filter_length is not None:
            self._config.filter_length = int(filter_length)
        if mute_mic is not None:
            self._config.mute_mic = bool(mute_mic)
            self._audio_driver.mute_mic = bool(mute_mic)

        self._aec.update_params(
            enable_aec=enable_aec,
            enable_highpass=enable_highpass,
            enable_dtd=enable_dtd,
            enable_postfilter=enable_postfilter,
            step_size=step_size,
            filter_length=filter_length,
        )

        if enable_video is not None and bool(enable_video) != self._config.enable_video:
            self._config.enable_video = bool(enable_video)
            if not self._config.enable_video:
                if self._on_local_video is not None:
                    self._on_local_video(b"")
            elif (
                self._enable_hardware_io
                and self._metrics.server_running
                and not self._stop_event.is_set()
            ):
                if self._video_thread is not None and self._video_thread.is_alive():
                    self._video_thread.join(timeout=0.5)
                self._start_video_thread()

        with self._state_lock:
            self._metrics.local_aec_enabled = self._config.enable_aec
        self._send_telemetry_now()
        self._emit_metrics()

    def reset_aec_filter(self) -> None:
        self._aec.reset()
        self._emit_status("Đã reset trọng số bộ lọc PBFDAF thời gian thực.")

    def send_audio_pcm_frame(self, pcm_float: np.ndarray) -> None:
        if not self._transport.has_peer:
            return
        pcm_bytes = (np.clip(pcm_float, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
        self._transport.send_frame(MSG_AUDIO_PCM, pcm_bytes)
        with self._state_lock:
            self._metrics.tx_audio_frames += 1

    def send_video_jpeg_frame(self, jpeg_bytes: bytes) -> None:
        if not self._transport.has_peer or not jpeg_bytes or self._transport.tx_queue_size > 8:
            return
        self._transport.send_frame(MSG_VIDEO_JPEG, jpeg_bytes)
        with self._state_lock:
            self._metrics.tx_video_frames += 1

    def _on_driver_tx_audio(
        self,
        tx_signal: np.ndarray,
        far_db: float,
        mic_db: float,
        out_db: float,
        erle_db: float,
        dtd_active: bool,
    ) -> None:
        if not self._transport.has_peer:
            return
        with self._state_lock:
            self._metrics.far_rms_db = far_db
            self._metrics.mic_rms_db = mic_db
            self._metrics.out_rms_db = out_db
            self._metrics.local_erle_db = erle_db
            self._metrics.dtd_active = dtd_active
            self._metrics.estimated_delay_ms = self._aec.estimated_delay_ms
        self.send_audio_pcm_frame(tx_signal)

    def _on_local_webcam_jpeg(self, jpeg_bytes: bytes) -> None:
        if not self._config.enable_video:
            return
        if self._on_local_video is not None:
            self._on_local_video(jpeg_bytes)
        if self._transport.has_peer:
            self.send_video_jpeg_frame(jpeg_bytes)

    def _sync_metrics_from_peers_locked(self) -> None:
        peers_tuple = tuple(self._remote_peers.values())
        self._metrics.remote_peers = peers_tuple
        self._metrics.peer_count = len(peers_tuple)
        if peers_tuple:
            primary = peers_tuple[0]
            self._metrics.peer_platform = primary.platform or primary.display_name
            self._metrics.peer_aec_enabled = primary.aec_enabled
            self._metrics.peer_aec_known = primary.aec_known
            self._metrics.peer_aec_mode = primary.aec_mode
            self._metrics.peer_erle_db = primary.erle_db
            self._metrics.peer_video_enabled = primary.video_enabled
        else:
            self._metrics.peer_platform = ""
            self._metrics.peer_aec_enabled = False
            self._metrics.peer_aec_known = False
            self._metrics.peer_aec_mode = "off"
            self._metrics.peer_erle_db = 0.0
            self._metrics.peer_video_enabled = True

    def _on_cloud_roster_changed(
        self,
        roster: dict[str, str],
        event_kind: str,
        changed_peer_id: str,
    ) -> None:
        removed_ids: list[str] = []
        with self._state_lock:
            for pid in list(self._remote_peers.keys()):
                if pid not in roster:
                    self._remote_peers.pop(pid, None)
                    removed_ids.append(pid)
            for pid, role in roster.items():
                if pid not in self._remote_peers:
                    self._remote_peers[pid] = RemotePeerInfo(peer_id=pid, role=role)
            if event_kind == "left":
                self._metrics.last_left_peer_id = changed_peer_id
                self._metrics.last_left_network_lost = (
                    self._cloud_transport.last_left_reason == "peer_network_lost"
                )
            self._sync_metrics_from_peers_locked()
            total_in_room = len(self._remote_peers) + 1

        for pid in removed_ids:
            self._audio_driver.remove_peer_buffer(pid)
            if self._on_peer_video is not None:
                self._on_peer_video(pid, b"")

        if event_kind == "joined" and len(roster) >= 1:
            self._send_telemetry_now()
            if len(roster) > 1:
                self._emit_status(
                    f"Thành viên mới đã vào phòng Cloud #{self._cloud_transport.room_id} "
                    f"(hiện có {total_in_room} thiết bị)."
                )
        elif event_kind == "left" and len(roster) >= 1:
            self._emit_status(
                f"Một thành viên ({changed_peer_id[:6]}) đã rời phòng — "
                f"còn {total_in_room} thiết bị đang gọi."
            )
        self._emit_metrics()

    def _on_peer_connected(self, peer_ip: str, peer_port: int) -> None:
        self._audio_driver.clear_buffer()
        with self._state_lock:
            self._metrics.connected = True
            self._metrics.peer_address = f"{peer_ip}:{peer_port}" if peer_port > 0 else peer_ip
            if not self._remote_peers:
                self._remote_peers["lan"] = RemotePeerInfo(peer_id="lan", role="mobile")
            self._sync_metrics_from_peers_locked()
            self._metrics.rx_audio_frames = 0
            self._metrics.tx_audio_frames = 0
            self._metrics.rx_video_frames = 0
            self._metrics.tx_video_frames = 0
        self._aec.reset()
        self._emit_status(
            f"Đã kết nối phòng gọi ({peer_ip}) — cuộc gọi đang hoạt động!"
        )
        self._send_telemetry_now()
        self._emit_metrics()

    def _on_peer_disconnected(self, peer_ip: str) -> None:
        self._audio_driver.clear_buffer()
        self._transport.clear_queue()
        self._aec.reset()
        with self._state_lock:
            self._remote_peers.clear()
            self._metrics.connected = False
            self._metrics.peer_address = ""
            self._sync_metrics_from_peers_locked()
            self._metrics.far_rms_db = -60.0
            self._metrics.mic_rms_db = -60.0
            self._metrics.out_rms_db = -60.0
            self._metrics.local_erle_db = 0.0
            self._metrics.dtd_active = False
            self._metrics.estimated_delay_ms = 0.0
        if self._on_remote_video is not None:
            self._on_remote_video(b"")
        reason = self._transport.last_disconnect_reason
        reason_note = f" ({reason})" if reason and reason != "stopped" else ""
        self._emit_status(
            f"Cuộc gọi ({peer_ip}) đã kết thúc{reason_note} — đang chờ kết nối mới..."
        )
        self._emit_metrics()

    def _on_rx_peer_audio_pcm(self, peer_id: str, payload: bytes) -> None:
        self._audio_driver.push_remote_pcm_bytes(payload, peer_id=peer_id)
        with self._state_lock:
            self._metrics.rx_audio_frames += 1

    def _on_rx_audio_pcm(self, payload: bytes) -> None:
        self._on_rx_peer_audio_pcm("lan", payload)

    def _on_rx_peer_video_jpeg(self, peer_id: str, payload: bytes) -> None:
        if not self._transport.has_peer:
            return
        with self._state_lock:
            peer_info = self._remote_peers.get(peer_id)
            if peer_info is None:
                peer_info = RemotePeerInfo(peer_id=peer_id, role="peer")
                self._remote_peers[peer_id] = peer_info
                self._sync_metrics_from_peers_locked()
            if not peer_info.video_enabled:
                return
            self._metrics.rx_video_frames += 1
            is_single_or_primary = (
                len(self._remote_peers) <= 1 or next(iter(self._remote_peers)) == peer_id
            )
        if self._on_peer_video is not None:
            self._on_peer_video(peer_id, payload)
        if is_single_or_primary and self._on_remote_video is not None:
            self._on_remote_video(payload)

    def _on_rx_video_jpeg(self, payload: bytes) -> None:
        if not self._transport.has_peer:
            return
        with self._state_lock:
            primary_id = next(iter(self._remote_peers), "lan")
        self._on_rx_peer_video_jpeg(primary_id, payload)

    def _handle_control_json(self, payload: bytes) -> None:
        try:
            msg = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(msg, dict):
            return
        if msg.get("type") == "room_busy" and self._transport is self._lan_join_transport:
            # Phòng LAN của máy kia đang bận: không tự vào lại
            self.last_end_allows_rejoin = False
            detail = str(msg.get("detail") or "Phòng LAN đang có cuộc gọi khác.")
            self._transport.close_peer(notify=True, reason=detail)
            return
        if msg.get("type") == "bye":
            # Trong phòng Cloud đa người có gắn peer_id, để relay_peer_left xử lý riêng từng thành viên
            if "peer_id" in msg and self._transport is self._cloud_transport:
                return
            if self._transport is self._lan_join_transport:
                # Chủ phòng chủ động kết thúc: không tự vào lại
                self.last_end_allows_rejoin = False
                self._transport.close_peer(notify=True, reason="Chủ phòng đã kết thúc cuộc gọi.")
                return
            self._transport.close_peer(notify=True, reason="Mobile bấm kết thúc")
            return

        peer_video_changed = False
        peer_video_enabled = True
        is_primary = True
        with self._state_lock:
            pid = str(msg.get("peer_id") or next(iter(self._remote_peers), "lan"))
            role = str(msg.get("peer_role") or "mobile")
            current = self._remote_peers.get(pid) or RemotePeerInfo(peer_id=pid, role=role)
            next_platform = str(msg["platform"]) if "platform" in msg else current.platform
            next_aec = bool(msg["aec_enabled"]) if "aec_enabled" in msg else current.aec_enabled
            next_mode = str(msg["aec_mode"]) if "aec_mode" in msg else current.aec_mode
            next_erle = current.erle_db
            if "erle_db" in msg:
                try:
                    next_erle = float(msg["erle_db"])
                except (TypeError, ValueError):
                    pass
            next_video = (
                bool(msg["video_enabled"]) if "video_enabled" in msg else current.video_enabled
            )
            if next_video != current.video_enabled:
                peer_video_changed = True
                peer_video_enabled = next_video
            self._remote_peers[pid] = RemotePeerInfo(
                peer_id=pid,
                role=current.role if current.role != "peer" else role,
                platform=next_platform,
                aec_enabled=next_aec,
                aec_mode=next_mode,
                erle_db=next_erle,
                video_enabled=next_video,
                aec_known=current.aec_known or "aec_enabled" in msg,
            )
            self._sync_metrics_from_peers_locked()
            is_primary = next(iter(self._remote_peers), pid) == pid

        if peer_video_changed:
            if not peer_video_enabled:
                if self._on_peer_video is not None:
                    self._on_peer_video(pid, b"")
                if is_primary and self._on_remote_video is not None:
                    self._on_remote_video(b"")
            self._emit_metrics()

    def _telemetry_loop(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(0.25)
            if self._stop_event.is_set():
                break
            self._send_telemetry_now()
            self._emit_metrics()

    def _send_telemetry_now(self) -> None:
        if not self._transport.has_peer:
            return
        m = self.get_metrics()
        payload = json.dumps(
            {
                "type": "telemetry",
                "platform": "Desktop Python (PBFDAF)",
                "aec_enabled": m.local_aec_enabled,
                "aec_mode": "pbfdaf" if m.local_aec_enabled else "off",
                "erle_db": round(m.local_erle_db, 2),
                "mic_rms_db": round(m.mic_rms_db, 1),
                "out_rms_db": round(m.out_rms_db, 1),
                "dtd_active": m.dtd_active,
                "video_enabled": self._config.enable_video,
            }
        ).encode("utf-8")
        self._transport.send_frame(MSG_CONTROL_JSON, payload)

    def _emit_metrics(self) -> None:
        if self._on_metrics is not None:
            self._on_metrics(self.get_metrics())

    def _emit_status(self, message: str) -> None:
        if self._on_status is not None:
            self._on_status(message)


__all__ = [
    "DISCOVERY_PROBE",
    "HEADER_STRUCT",
    "LanCallService",
    "MAX_PACKET_SIZE",
    "MSG_AUDIO_PCM",
    "MSG_CONTROL_JSON",
    "MSG_VIDEO_JPEG",
    "encode_packet",
    "get_local_lan_ips",
    "read_packet",
    "recv_exact",
]

"""Dịch vụ Gọi Video & Thoại song công qua mạng LAN (TCP + UDP Discovery) cho Desktop App.

Giao thức nhị phân tối giản dùng chung giữa Desktop (Python) và Mobile (Flutter Android/iOS):
    [1 byte: msg_type][4 bytes uint32 big-endian: payload_length][payload]
    - 0x01 (MSG_AUDIO_PCM)   : Âm thanh 16 kHz, Mono, PCM 16-bit little-endian (Int16).
    - 0x02 (MSG_VIDEO_JPEG)  : Khung hình Camera nén JPEG (~320x240, ~10 fps).
    - 0x03 (MSG_CONTROL_JSON): Thông điệp JSON UTF-8 đồng bộ trạng thái AEC & chỉ số ERLE.

Không cần Server trung gian hay Database — máy tính mở trực tiếp cổng LAN (mặc định 8765)
và phản hồi gói tin tự tìm kiếm UDP trên cổng 8766 để điện thoại kết nối 1 chạm.
"""

from __future__ import annotations

from collections import deque
from dataclasses import replace
import json
import queue
import socket
import struct
import threading
import time
from typing import Callable

import numpy as np

from models.lan_call_models import LanCallConfig, LanCallMetrics
from services.realtime_aec_service import StreamingPBFDAFAEC, rms_db

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

MSG_AUDIO_PCM = 0x01
MSG_VIDEO_JPEG = 0x02
MSG_CONTROL_JSON = 0x03
HEADER_STRUCT = struct.Struct(">BI")
MAX_PACKET_SIZE = 2 * 1024 * 1024  # 2 MB bảo vệ chống gói lỗi
DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"


def encode_packet(msg_type: int, payload: bytes) -> bytes:
    """Đóng gói bản tin nhị phân [msg_type:u8][length:u32be][payload]."""
    return HEADER_STRUCT.pack(msg_type & 0xFF, len(payload)) + payload


def recv_exact(sock: socket.socket, n_bytes: int) -> bytes | None:
    """Đọc đúng `n_bytes` từ TCP socket; trả về None nếu kết nối đã đóng."""
    chunks: list[bytes] = []
    remaining = n_bytes
    while remaining > 0:
        try:
            chunk = sock.recv(remaining)
        except socket.timeout:
            continue
        except OSError:
            return None
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_packet(sock: socket.socket) -> tuple[int, bytes] | None:
    """Đọc trọn vẹn 1 bản tin nhị phân từ TCP socket."""
    header = recv_exact(sock, HEADER_STRUCT.size)
    if header is None:
        return None
    msg_type, payload_len = HEADER_STRUCT.unpack(header)
    if payload_len > MAX_PACKET_SIZE:
        return None
    if payload_len == 0:
        return msg_type, b""
    payload = recv_exact(sock, payload_len)
    if payload is None:
        return None
    return msg_type, payload


def get_local_lan_ips() -> list[str]:
    """Liệt kê địa chỉ IPv4 LAN của máy tính để hiển thị cho điện thoại kết nối."""
    ips: list[str] = []
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            primary_ip = probe.getsockname()[0]
            if primary_ip and not primary_ip.startswith("127."):
                ips.append(primary_ip)
        finally:
            probe.close()
    except OSError:
        pass

    try:
        hostname_ips = socket.gethostbyname_ex(socket.gethostname())[2]
        for ip in hostname_ips:
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    return ips if ips else ["127.0.0.1"]


class LanCallService:
    """Service chạy server gọi Video & Thoại LAN 2 chiều tích hợp Streaming AEC."""

    def __init__(
        self,
        *,
        on_metrics: Callable[[LanCallMetrics], None] | None = None,
        on_local_video: Callable[[bytes], None] | None = None,
        on_remote_video: Callable[[bytes], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        enable_hardware_io: bool = True,
    ) -> None:
        self._on_metrics = on_metrics
        self._on_local_video = on_local_video
        self._on_remote_video = on_remote_video
        self._on_status = on_status
        self._enable_hardware_io = enable_hardware_io

        self._config = LanCallConfig()
        self._aec = StreamingPBFDAFAEC(
            sample_rate=self._config.sample_rate,
            block_size=self._config.block_size,
            filter_length=self._config.filter_length,
            step_size=self._config.step_size,
            enable_aec=self._config.enable_aec,
            enable_highpass=self._config.enable_highpass,
            enable_dtd=self._config.enable_dtd,
            enable_postfilter=self._config.enable_postfilter,
            dtd_threshold=self._config.dtd_threshold,
        )

        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._metrics = LanCallMetrics()

        self._server_sock: socket.socket | None = None
        self._discovery_sock: socket.socket | None = None
        self._client_sock: socket.socket | None = None
        self._client_lock = threading.Lock()

        # Hàng đợi gửi gói TCP (tách khỏi audio callback để tuyệt đối không block luồng âm thanh)
        self._tx_queue: queue.Queue[bytes] = queue.Queue(maxsize=48)
        # Jitter buffer nhận âm thanh từ Mobile (tối đa ~160 ms = 2560 mẫu để không bị dồn trễ)
        self._rx_audio_lock = threading.Lock()
        self._rx_audio_samples: deque[float] = deque(maxlen=4096)

        self._audio_stream = None
        self._threads: list[threading.Thread] = []
        self._bound_port: int = self._config.port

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
        """Khởi động máy chủ LAN Call (TCP + UDP Discovery + Audio Full-Duplex + Webcam)."""
        self.stop()
        self._config = replace(config)
        self._stop_event.clear()

        self._aec = StreamingPBFDAFAEC(
            sample_rate=config.sample_rate,
            block_size=config.block_size,
            filter_length=config.filter_length,
            step_size=config.step_size,
            enable_aec=config.enable_aec,
            enable_highpass=config.enable_highpass,
            enable_dtd=config.enable_dtd,
            enable_postfilter=config.enable_postfilter,
            dtd_threshold=config.dtd_threshold,
        )

        # Mở TCP Server socket
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", config.port))
        srv.listen(2)
        srv.settimeout(0.5)
        self._server_sock = srv
        self._bound_port = int(srv.getsockname()[1])

        with self._state_lock:
            self._metrics = LanCallMetrics(
                server_running=True,
                local_aec_enabled=config.enable_aec,
            )

        self._clear_queues()

        # Mở UDP Discovery responder (cho phép lỗi mềm nếu cổng 8766 bận)
        if config.discovery_port > 0:
            try:
                udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                udp.bind(("0.0.0.0", config.discovery_port))
                udp.settimeout(0.5)
                self._discovery_sock = udp
                t_disc = threading.Thread(
                    target=self._discovery_loop, name="LAN-Discovery", daemon=True
                )
                t_disc.start()
                self._threads.append(t_disc)
            except OSError:
                self._discovery_sock = None

        t_accept = threading.Thread(target=self._accept_loop, name="LAN-Accept", daemon=True)
        t_tx = threading.Thread(target=self._tx_loop, name="LAN-TX", daemon=True)
        t_tel = threading.Thread(target=self._telemetry_loop, name="LAN-Telemetry", daemon=True)
        for t in (t_accept, t_tx, t_tel):
            t.start()
            self._threads.append(t)

        if self._enable_hardware_io:
            self._start_audio_stream()
            if config.enable_video:
                t_vid = threading.Thread(target=self._video_loop, name="LAN-Video", daemon=True)
                t_vid.start()
                self._threads.append(t_vid)

        ips = get_local_lan_ips()
        self._emit_status(
            f"Đang mở phòng gọi LAN tại {ips[0]}:{self._bound_port} — chờ Mobile Flutter kết nối..."
        )
        self._emit_metrics()
        return ips, self._bound_port

    def stop(self) -> None:
        """Dừng sạch toàn bộ socket, luồng âm thanh và webcam."""
        self._stop_event.set()
        self._stop_audio_stream()
        self._close_client()

        for sock_attr in ("_server_sock", "_discovery_sock"):
            sock = getattr(self, sock_attr)
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
                setattr(self, sock_attr, None)

        for t in self._threads:
            t.join(timeout=0.8)
        self._threads.clear()
        self._clear_queues()

        with self._state_lock:
            self._metrics = LanCallMetrics(
                server_running=False,
                local_aec_enabled=self._config.enable_aec,
            )
        self._emit_metrics()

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
        """Cập nhật nóng cấu hình AEC / Camera / Mute ngay trong cuộc gọi."""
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
            if (
                self._config.enable_video
                and self._enable_hardware_io
                and self._metrics.server_running
                and not self._stop_event.is_set()
            ):
                t_vid = threading.Thread(target=self._video_loop, name="LAN-Video", daemon=True)
                t_vid.start()
                self._threads.append(t_vid)

        with self._state_lock:
            self._metrics.local_aec_enabled = self._config.enable_aec
        self._send_telemetry_now()
        self._emit_metrics()

    def reset_aec_filter(self) -> None:
        """Đặt lại trọng số bộ lọc thích nghi khi môi trường/vị trí loa thay đổi."""
        self._aec.reset()
        self._emit_status("Đã reset trọng số bộ lọc PBFDAF thời gian thực.")

    def send_audio_pcm_frame(self, pcm_float: np.ndarray) -> None:
        """Đóng gói 1 khối audio float [-1, 1] sang Int16 PCM và đẩy vào hàng đợi gửi."""
        if self._client_sock is None:
            return
        clipped = np.clip(pcm_float, -1.0, 1.0)
        pcm_bytes = (clipped * 32767.0).astype("<i2").tobytes()
        self._enqueue_packet(encode_packet(MSG_AUDIO_PCM, pcm_bytes))
        with self._state_lock:
            self._metrics.tx_audio_frames += 1

    def send_video_jpeg_frame(self, jpeg_bytes: bytes) -> None:
        """Đẩy 1 khung hình JPEG vào hàng đợi gửi (bỏ qua nếu mạng đang nghẽn để ưu tiên âm thanh)."""
        if self._client_sock is None or not jpeg_bytes:
            return
        if self._tx_queue.qsize() > 12:
            return
        self._enqueue_packet(encode_packet(MSG_VIDEO_JPEG, jpeg_bytes))
        with self._state_lock:
            self._metrics.tx_video_frames += 1

    # -----------------------------------------------------------------
    # Nội bộ: Socket, Audio Full-Duplex, Video Webcam & Telemetry
    # -----------------------------------------------------------------

    def _clear_queues(self) -> None:
        while not self._tx_queue.empty():
            try:
                self._tx_queue.get_nowait()
            except queue.Empty:
                break
        with self._rx_audio_lock:
            self._rx_audio_samples.clear()

    def _enqueue_packet(self, packet: bytes) -> None:
        try:
            self._tx_queue.put_nowait(packet)
        except queue.Full:
            try:
                self._tx_queue.get_nowait()
                self._tx_queue.put_nowait(packet)
            except (queue.Empty, queue.Full):
                pass

    def _close_client(self) -> None:
        with self._client_lock:
            if self._client_sock is not None:
                try:
                    self._client_sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    self._client_sock.close()
                except OSError:
                    pass
                self._client_sock = None
        with self._rx_audio_lock:
            self._rx_audio_samples.clear()
        with self._state_lock:
            self._metrics.connected = False
            self._metrics.peer_address = ""
            self._metrics.peer_platform = ""

    def _discovery_loop(self) -> None:
        udp = self._discovery_sock
        if udp is None:
            return
        hostname = socket.gethostname()
        while not self._stop_event.is_set():
            try:
                data, addr = udp.recvfrom(512)
            except socket.timeout:
                continue
            except OSError:
                break
            if DISCOVERY_PROBE in data:
                ips = get_local_lan_ips()
                reply = json.dumps(
                    {
                        "app": "DGT501_AEC_DESKTOP",
                        "host": ips[0],
                        "port": self._bound_port,
                        "name": hostname,
                    }
                ).encode("utf-8")
                try:
                    udp.sendto(reply, addr)
                except OSError:
                    pass

    def _accept_loop(self) -> None:
        srv = self._server_sock
        if srv is None:
            return
        while not self._stop_event.is_set():
            try:
                conn, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.settimeout(0.5)
            except OSError:
                pass

            self._close_client()
            with self._client_lock:
                self._client_sock = conn
            with self._state_lock:
                self._metrics.connected = True
                self._metrics.peer_address = f"{addr[0]}:{addr[1]}"
                self._metrics.rx_audio_frames = 0
                self._metrics.tx_audio_frames = 0
                self._metrics.rx_video_frames = 0
                self._metrics.tx_video_frames = 0

            self._aec.reset()
            self._emit_status(f"Đã kết nối với thiết bị Mobile Flutter ({addr[0]}) — cuộc gọi đang hoạt động!")
            self._send_telemetry_now()
            self._emit_metrics()

            self._recv_loop(conn, addr[0])

    def _recv_loop(self, conn: socket.socket, peer_ip: str) -> None:
        while not self._stop_event.is_set():
            pkt = read_packet(conn)
            if pkt is None:
                break
            msg_type, payload = pkt
            if msg_type == MSG_AUDIO_PCM and len(payload) >= 2:
                # Cắt chẵn 2 byte để parse Int16 an toàn
                even_len = len(payload) - (len(payload) % 2)
                samples = np.frombuffer(payload[:even_len], dtype="<i2").astype(np.float32) / 32768.0
                with self._rx_audio_lock:
                    self._rx_audio_samples.extend(samples.tolist())
                with self._state_lock:
                    self._metrics.rx_audio_frames += 1
            elif msg_type == MSG_VIDEO_JPEG and payload:
                with self._state_lock:
                    self._metrics.rx_video_frames += 1
                if self._on_remote_video is not None:
                    self._on_remote_video(payload)
            elif msg_type == MSG_CONTROL_JSON and payload:
                self._handle_control_json(payload)

        with self._client_lock:
            is_current = self._client_sock is conn
        if is_current:
            self._close_client()
            if not self._stop_event.is_set():
                self._emit_status(f"Mobile Flutter ({peer_ip}) đã ngắt kết nối — đang chờ kết nối mới...")
                self._emit_metrics()

    def _handle_control_json(self, payload: bytes) -> None:
        try:
            msg = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(msg, dict):
            return
        with self._state_lock:
            if "platform" in msg:
                self._metrics.peer_platform = str(msg["platform"])
            if "aec_enabled" in msg:
                self._metrics.peer_aec_enabled = bool(msg["aec_enabled"])
            if "aec_mode" in msg:
                self._metrics.peer_aec_mode = str(msg["aec_mode"])
            if "erle_db" in msg:
                try:
                    self._metrics.peer_erle_db = float(msg["erle_db"])
                except (TypeError, ValueError):
                    pass

    def _tx_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                packet = self._tx_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            with self._client_lock:
                sock = self._client_sock
            if sock is None:
                continue
            try:
                sock.sendall(packet)
            except OSError:
                self._close_client()

    def _telemetry_loop(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(0.25)
            if self._stop_event.is_set():
                break
            self._send_telemetry_now()
            self._emit_metrics()

    def _send_telemetry_now(self) -> None:
        if self._client_sock is None:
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
            }
        ).encode("utf-8")
        self._enqueue_packet(encode_packet(MSG_CONTROL_JSON, payload))

    def _start_audio_stream(self) -> None:
        if sd is None:
            self._emit_status("Thiếu thư viện sounddevice — chỉ chạy ở chế độ Video/Mạng.")
            return
        try:
            dev_pair = None
            if self._config.in_device is not None or self._config.out_device is not None:
                dev_pair = (self._config.in_device, self._config.out_device)

            self._audio_stream = sd.Stream(
                samplerate=self._config.sample_rate,
                blocksize=self._config.block_size,
                channels=1,
                dtype="float32",
                device=dev_pair,
                latency="low",
                callback=self._audio_callback,
            )
            self._audio_stream.start()
        except Exception as exc:
            self._audio_stream = None
            self._emit_status(f"Không mở được thiết bị âm thanh Full-Duplex: {exc}")

    def _stop_audio_stream(self) -> None:
        stream = self._audio_stream
        self._audio_stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def _audio_callback(
        self,
        indata: np.ndarray,
        outdata: np.ndarray,
        frames: int,
        _time_info: object,
        _status: object,
    ) -> None:
        # 1. Lấy âm thanh nhận từ Mobile phát ra loa Desktop
        x_far = np.zeros(frames, dtype=np.float32)
        with self._rx_audio_lock:
            avail = len(self._rx_audio_samples)
            take = min(frames, avail)
            if take > 0:
                x_far[:take] = [self._rx_audio_samples.popleft() for _ in range(take)]
        outdata[:, 0] = x_far

        # 2. Thu tín hiệu Micro Desktop và chạy Streaming AEC thời gian thực
        d_mic = indata[:, 0].astype(np.float64, copy=True)
        e_out, erle_db, dtd_active = self._aec.process_block(
            x_far.astype(np.float64), d_mic
        )

        # 3. Nếu người dùng bật Mute -> gửi im lặng
        tx_signal = np.zeros_like(e_out) if self._config.mute_mic else e_out

        # 4. Cập nhật thống kê năng lượng & gửi sang Mobile
        with self._state_lock:
            self._metrics.far_rms_db = rms_db(x_far)
            self._metrics.mic_rms_db = rms_db(d_mic)
            self._metrics.out_rms_db = rms_db(tx_signal)
            self._metrics.local_erle_db = erle_db
            self._metrics.dtd_active = dtd_active

        if self._client_sock is not None:
            self.send_audio_pcm_frame(tx_signal)

    def _video_loop(self) -> None:
        if cv2 is None:
            self._emit_status("Thiếu OpenCV (cv2) — cuộc gọi chỉ truyền âm thanh.")
            return
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            self._emit_status("Không mở được Webcam máy tính (kiểm tra quyền Camera) — vẫn gọi thoại bình thường.")
            return
        try:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
            while not self._stop_event.is_set() and self._config.enable_video:
                ok, frame = cap.read()
                if not ok or frame is None:
                    time.sleep(0.05)
                    continue
                resized = cv2.resize(frame, (320, 240))
                encoded_ok, buf = cv2.imencode(
                    ".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 55]
                )
                if encoded_ok:
                    jpeg_bytes = buf.tobytes()
                    if self._on_local_video is not None:
                        self._on_local_video(jpeg_bytes)
                    if self._client_sock is not None:
                        self.send_video_jpeg_frame(jpeg_bytes)
                time.sleep(0.09)  # ~10 fps tối ưu băng thông Wi-Fi LAN
        finally:
            cap.release()

    def _emit_metrics(self) -> None:
        if self._on_metrics is not None:
            self._on_metrics(self.get_metrics())

    def _emit_status(self, message: str) -> None:
        if self._on_status is not None:
            self._on_status(message)

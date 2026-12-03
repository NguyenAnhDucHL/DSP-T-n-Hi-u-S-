"""Tầng thu-phát phần cứng Audio Full-Duplex & Webcam JPEG cho gọi LAN (`services/lan_call_media.py`)."""

from __future__ import annotations

import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from models.lan_call_models import LanCallConfig  # noqa: E402

from aec_dsp_core.processors.metrics import rms_db  # noqa: E402
from aec_dsp_core.services.streaming_service import StreamingPBFDAFAEC  # noqa: E402

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None


class FullDuplexAudioDriver:
    """Quản lý luồng âm thanh song công `sounddevice` kết hợp bộ đệm Jitter và `StreamingPBFDAFAEC`."""

    def __init__(
        self,
        *,
        aec: StreamingPBFDAFAEC,
        on_tx_audio: Callable[[np.ndarray, float, float, float, float, bool], None],
        on_status: Callable[[str], None],
    ) -> None:
        self._aec = aec
        self._on_tx_audio = on_tx_audio
        self._on_status = on_status
        self._rx_lock = threading.Lock()
        self._rx_by_peer: dict[str, deque[float]] = {}
        self._rx_burst_peer: set[str] = set()
        self._rx_priming_peer: set[str] = set()
        self._stream: Any = None
        self.mute_mic: bool = False
        self.last_error: str = ""  # Lỗi mở thiết bị gần nhất (để UI hiển thị lâu dài)

    def push_remote_pcm_bytes(self, payload: bytes, *, peer_id: str = "default") -> None:
        even_len = len(payload) - (len(payload) % 2)
        if even_len <= 0:
            return
        samples = np.frombuffer(payload[:even_len], dtype="<i2").astype(np.float32) / 32768.0
        key = peer_id or "default"
        with self._rx_lock:
            buf = self._rx_by_peer.get(key)
            if buf is None:
                # 8192 mẫu (~512 ms @ 16 kHz) chịu được gói 100 ms từ iOS installTap và jitter Cloud
                buf = deque(maxlen=8192)
                self._rx_by_peer[key] = buf
            if len(samples) >= 800:
                self._rx_burst_peer.add(key)
            buf.extend(samples.tolist())
            if key in self._rx_priming_peer and len(buf) >= 512:
                self._rx_priming_peer.discard(key)

    def remove_peer_buffer(self, peer_id: str) -> None:
        with self._rx_lock:
            self._rx_by_peer.pop(peer_id, None)
            self._rx_burst_peer.discard(peer_id)
            self._rx_priming_peer.discard(peer_id)

    def clear_buffer(self) -> None:
        with self._rx_lock:
            self._rx_by_peer.clear()
            self._rx_burst_peer.clear()
            self._rx_priming_peer.clear()

    def start(self, config: LanCallConfig) -> None:
        self.mute_mic = config.mute_mic
        self.last_error = ""
        if sd is None:
            self.last_error = "thiếu thư viện sounddevice"
            self._on_status("Thiếu thư viện sounddevice — chỉ chạy ở chế độ Video/Mạng.")
            return
        try:
            dev_pair = None
            if config.in_device is not None or config.out_device is not None:
                dev_pair = (config.in_device, config.out_device)

            self._stream = sd.Stream(
                samplerate=config.sample_rate,
                blocksize=config.block_size,
                channels=1,
                dtype="float32",
                device=dev_pair,
                latency="low",
                callback=self._callback,
            )
            self._stream.start()
        except Exception as exc:
            self._stream = None
            self.last_error = "Windows chưa có micro hoặc loa mặc định" if "device -1" in str(exc) else str(exc)
            self._on_status(f"Không mở được thiết bị âm thanh Full-Duplex: {exc}")

    def stop(self) -> None:
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        self.clear_buffer()

    def _callback(
        self,
        indata: np.ndarray,
        outdata: np.ndarray,
        frames: int,
        _time_info: object,
        _status: object,
    ) -> None:
        x_far = np.zeros(frames, dtype=np.float32)
        active_sources = 0
        with self._rx_lock:
            for key, buf in self._rx_by_peer.items():
                if key in self._rx_priming_peer:
                    if len(buf) < 512:
                        continue
                    self._rx_priming_peer.discard(key)
                take = min(frames, len(buf))
                if take > 0:
                    active_sources += 1
                    x_far[:take] += np.fromiter(
                        (buf.popleft() for _ in range(take)),
                        dtype=np.float32,
                        count=take,
                    )
                    if take < frames and key in self._rx_burst_peer:
                        # Đệm 32 ms sau khi hụt gói 4G để loa không bị ngắt đoạn làm lệch trễ AEC
                        self._rx_priming_peer.add(key)
                elif key in self._rx_burst_peer:
                    self._rx_priming_peer.add(key)
        if active_sources > 1:
            # Giới hạn mềm (soft clip) khi nhiều người nói cùng lúc để loa không vỡ tiếng và giữ AEC tuyến tính
            x_far = np.tanh(x_far).astype(np.float32)
        outdata[:, 0] = x_far

        d_mic = indata[:, 0].astype(np.float64, copy=True)
        e_out, erle_db, dtd_active = self._aec.process_block(
            x_far.astype(np.float64), d_mic
        )
        tx_signal = np.zeros_like(e_out) if self.mute_mic else e_out

        self._on_tx_audio(
            tx_signal,
            rms_db(x_far),
            rms_db(d_mic),
            rms_db(tx_signal),
            erle_db,
            dtd_active,
        )


def run_webcam_jpeg_loop(
    *,
    stop_event: threading.Event,
    is_video_enabled: Callable[[], bool],
    on_jpeg_frame: Callable[[bytes], None],
    on_status: Callable[[str], None],
) -> None:
    """Luồng thu hình Webcam máy tính (320x240 JPEG ~10 fps)."""
    if cv2 is None:
        on_status("Thiếu OpenCV (cv2) — cuộc gọi chỉ truyền âm thanh.")
        return
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        on_status(
            "Không mở được Webcam máy tính (kiểm tra quyền Camera) — vẫn gọi thoại bình thường."
        )
        return
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        while not stop_event.is_set() and is_video_enabled():
            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.05)
                continue
            resized = cv2.resize(frame, (320, 240))
            encoded_ok, buf = cv2.imencode(
                ".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 55]
            )
            if encoded_ok:
                on_jpeg_frame(buf.tobytes())
            time.sleep(0.09)
    finally:
        cap.release()

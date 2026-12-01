"""Dịch vụ Live Streaming AEC 16 ms (`services/live_stream_service.py` — tương đương Mobile Tab "Live Hardware").

Luồng xử lý (không import PyQt5):
    sounddevice callback (mỗi 16 ms): phát 1 khối loa tham chiếu x(n) ra loa + thu 1 khối micro thật d(n)
        -> đẩy cặp (x, d) vào hàng đợi (callback tuyệt đối không chờ mạng)
    Luồng `LiveStream-DSP`: mở bộ xử lý (Cloud WebSocket `/api/v1/ws/stream-aec` hoặc Local
        `StreamingPBFDAFAEC`) -> xử lý từng khối -> cập nhật ERLE / DTD / mức âm / độ trễ khối.

Khác Mobile: tín hiệu micro luôn là thu thật (không dùng sóng giả). Nếu không kết nối được Server
hoặc mất kết nối giữa chừng, tự chuyển sang Local và ghi nhãn `execution_origin` trung thực.
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from models.live_stream_models import LiveStreamConfig, LiveStreamMetrics  # noqa: E402

from aec_dsp_core import DemoGeneratorService, StreamingPBFDAFAEC  # noqa: E402
from aec_dsp_core.processors.metrics import rms_db  # noqa: E402
from services.dsp_api_client import RemoteStreamingAecClient  # noqa: E402

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None

LOCAL_STREAM_ORIGIN = "Offline Python Local (StreamingPBFDAFAEC)"
LIVE_PARAM_KEYS = ("enable_aec", "enable_highpass", "enable_dtd", "enable_postfilter", "step_size")


# Bộ xử lý khối: Cloud (WebSocket) hoặc Local — cùng có `process_block`, `update_params`, `reset`
BlockProcessor = RemoteStreamingAecClient | StreamingPBFDAFAEC


class ReferenceLoop:
    """Cấp tín hiệu loa tham chiếu x(n) theo từng khối, phát lặp vòng liên tục."""

    def __init__(self, signal: np.ndarray) -> None:
        self._signal = np.asarray(signal, dtype=np.float64).ravel()
        self._pos = 0

    def next_block(self, n: int) -> np.ndarray:
        out = np.empty(n, dtype=np.float64)
        filled = 0
        while filled < n:
            take = min(n - filled, len(self._signal) - self._pos)
            out[filled : filled + take] = self._signal[self._pos : self._pos + take]
            filled += take
            self._pos = (self._pos + take) % len(self._signal)
        return out


def build_demo_reference(sample_rate: int, gain: float) -> np.ndarray:
    """Giọng đầu xa mô phỏng (đa họa âm, có khoảng lặng) từ `aec_dsp_core` để phát ra loa."""
    x_far, _, _ = DemoGeneratorService().generate(
        sample_rate=sample_rate, duration_s=4.0, delay_ms=0.0
    )
    peak = float(np.max(np.abs(x_far))) or 1.0
    return float(gain) * x_far / peak


def default_remote_factory(ws_url: str) -> RemoteStreamingAecClient:
    return RemoteStreamingAecClient(ws_url)


class LiveStreamService:
    """Điều phối phiên stream AEC thời gian thực: thu-phát phần cứng + xử lý từng khối 16 ms."""

    def __init__(
        self,
        *,
        on_metrics: Callable[[LiveStreamMetrics], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        remote_factory: Callable[[str], RemoteStreamingAecClient] = default_remote_factory,
        enable_hardware_io: bool = True,
        max_queue_blocks: int = 32,
        metrics_every: int = 4,
    ) -> None:
        self._on_metrics = on_metrics
        self._on_status = on_status
        self._remote_factory = remote_factory
        self._enable_hardware_io = enable_hardware_io
        self._metrics_every = max(1, int(metrics_every))

        self._config = LiveStreamConfig()
        self._blocks: queue.Queue[tuple[np.ndarray, np.ndarray]] = queue.Queue(maxsize=max_queue_blocks)
        self._state_lock = threading.Lock()
        self._metrics = LiveStreamMetrics()
        self._pending_params: dict[str, Any] = {}
        self._pending_reset = False
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._stream: Any = None
        self._reference: ReferenceLoop | None = None

    @property
    def is_running(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def set_callbacks(
        self,
        *,
        on_metrics: Callable[[LiveStreamMetrics], None] | None,
        on_status: Callable[[str], None] | None,
    ) -> None:
        """Gắn callback báo chỉ số / trạng thái (Controller truyền `pyqtSignal.emit`)."""
        self._on_metrics = on_metrics
        self._on_status = on_status

    def get_metrics(self) -> LiveStreamMetrics:
        with self._state_lock:
            return replace(self._metrics)

    # -----------------------------------------------------------------
    # Điều khiển phiên (gọi từ Controller — không chặn luồng giao diện)
    # -----------------------------------------------------------------

    def start(self, config: LiveStreamConfig) -> None:
        """Mở phiên mới; việc kết nối WebSocket diễn ra trên luồng nền `LiveStream-DSP`."""
        self.stop()
        self._config = replace(config)
        self._stop_event.clear()
        self._drain_queue()
        with self._state_lock:
            self._metrics = LiveStreamMetrics(running=True, execution_origin="Đang kết nối...")
            self._pending_params = {}
            self._pending_reset = False
        self._worker = threading.Thread(target=self._run, name="LiveStream-DSP", daemon=True)
        self._worker.start()

    def stop(self) -> None:
        self._stop_event.set()
        worker = self._worker
        self._worker = None
        if worker is not None and worker.is_alive():
            worker.join(timeout=3.0)

    def update_params(self, **kwargs: Any) -> None:
        """Ghi nhận tham số nóng; luồng DSP áp dụng trước khối kế tiếp (không chen ngang WebSocket)."""
        params = {k: v for k, v in kwargs.items() if k in LIVE_PARAM_KEYS and v is not None}
        with self._state_lock:
            self._pending_params.update(params)
        self._config = replace(self._config, **params)

    def reset_filter(self) -> None:
        with self._state_lock:
            self._pending_reset = True

    def push_block(self, x_far: np.ndarray, d_mic: np.ndarray) -> None:
        """Đưa 1 cặp khối (loa, micro) vào hàng đợi; đầy thì bỏ khối cũ nhất và đếm `frames_dropped`."""
        item = (np.asarray(x_far, dtype=np.float64), np.asarray(d_mic, dtype=np.float64))
        try:
            self._blocks.put_nowait(item)
        except queue.Full:
            try:
                self._blocks.get_nowait()
            except queue.Empty:
                pass
            with self._state_lock:
                self._metrics.frames_dropped += 1
            try:
                self._blocks.put_nowait(item)
            except queue.Full:
                pass

    def wait_until_processed(self, n_blocks: int, timeout_s: float = 10.0) -> bool:
        """Chờ đến khi đã xử lý đủ `n_blocks` khối (dùng trong kiểm thử)."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.get_metrics().frames_processed >= n_blocks:
                return True
            time.sleep(0.01)
        return False

    # -----------------------------------------------------------------
    # Luồng nền `LiveStream-DSP`
    # -----------------------------------------------------------------

    def _run(self) -> None:
        cfg = self._config
        processor, origin, closer = self._open_processor(cfg)
        with self._state_lock:
            self._metrics.execution_origin = origin
        self._emit_metrics()

        if self._enable_hardware_io and not self._start_audio(cfg):
            closer()
            with self._state_lock:
                self._metrics.running = False
            self._emit_metrics()
            return

        try:
            while not self._stop_event.is_set():
                try:
                    x_blk, d_blk = self._blocks.get(timeout=0.1)
                except queue.Empty:
                    continue
                processor = self._apply_pending(processor)
                t0 = time.perf_counter()
                try:
                    e_blk, erle_db, dtd_active = processor.process_block(x_blk, d_blk)
                except Exception as exc:
                    if isinstance(processor, StreamingPBFDAFAEC):
                        self._emit_status(f"Lỗi xử lý khối Local: {exc} — đã dừng stream.")
                        break
                    closer()
                    processor, closer = self._create_local(self._config), _noop
                    with self._state_lock:
                        self._metrics.execution_origin = LOCAL_STREAM_ORIGIN
                    self._emit_status(f"Mất kết nối Cloud DSP ({exc}) — chuyển sang Local.")
                    e_blk, erle_db, dtd_active = processor.process_block(x_blk, d_blk)
                latency_ms = (time.perf_counter() - t0) * 1000.0
                self._record_block(x_blk, d_blk, e_blk, erle_db, dtd_active, latency_ms)
        finally:
            self._stop_audio()
            closer()
            with self._state_lock:
                self._metrics.running = False
            self._emit_metrics()

    def _open_processor(
        self, cfg: LiveStreamConfig
    ) -> tuple[BlockProcessor, str, Callable[[], None]]:
        if cfg.use_remote and cfg.ws_url:
            client = self._remote_factory(cfg.ws_url)
            try:
                client.connect()
                client.update_params(**self._params_of(cfg))
                self._emit_status(f"Đang stream khối 16 ms tới {cfg.ws_url}")
                return client, f"Cloud DSP WebSocket ({cfg.ws_url})", client.close
            except Exception as exc:
                client.close()
                self._emit_status(
                    f"Không kết nối được WebSocket ({exc}) — dùng dự phòng Local StreamingPBFDAFAEC."
                )
        else:
            self._emit_status("Chế độ Offline: xử lý từng khối 16 ms bằng Local StreamingPBFDAFAEC.")
        return self._create_local(cfg), LOCAL_STREAM_ORIGIN, _noop

    def _create_local(self, cfg: LiveStreamConfig) -> StreamingPBFDAFAEC:
        local = StreamingPBFDAFAEC(sample_rate=cfg.sample_rate, block_size=cfg.block_size)
        local.update_params(**self._params_of(cfg))
        return local

    @staticmethod
    def _params_of(cfg: LiveStreamConfig) -> dict[str, Any]:
        return {key: getattr(cfg, key) for key in LIVE_PARAM_KEYS}

    def _apply_pending(self, processor: BlockProcessor) -> BlockProcessor:
        with self._state_lock:
            params, self._pending_params = self._pending_params, {}
            do_reset, self._pending_reset = self._pending_reset, False
        if params:
            processor.update_params(**params)
        if do_reset:
            processor.reset()
        return processor

    def _record_block(
        self,
        x_blk: np.ndarray,
        d_blk: np.ndarray,
        e_blk: np.ndarray,
        erle_db: float,
        dtd_active: bool,
        latency_ms: float,
    ) -> None:
        with self._state_lock:
            m = self._metrics
            m.frames_processed += 1
            m.erle_db = float(erle_db)
            m.dtd_active = bool(dtd_active)
            m.far_rms_db = rms_db(x_blk)
            m.mic_rms_db = rms_db(d_blk)
            m.out_rms_db = rms_db(e_blk)
            m.block_latency_ms = latency_ms
            should_emit = m.frames_processed == 1 or m.frames_processed % self._metrics_every == 0
        if should_emit:
            self._emit_metrics()

    # -----------------------------------------------------------------
    # Thu-phát phần cứng song công
    # -----------------------------------------------------------------

    def _start_audio(self, cfg: LiveStreamConfig) -> bool:
        if sd is None:
            self._emit_status("Thiếu thư viện sounddevice — không thể thu/phát âm thanh.")
            return False
        self._reference = ReferenceLoop(build_demo_reference(cfg.sample_rate, cfg.reference_gain))
        dev_pair = None
        if cfg.in_device is not None or cfg.out_device is not None:
            dev_pair = (cfg.in_device, cfg.out_device)
        try:
            self._stream = sd.Stream(
                samplerate=cfg.sample_rate,
                blocksize=cfg.block_size,
                channels=1,
                dtype="float32",
                device=dev_pair,
                latency="low",
                callback=self._audio_callback,
            )
            self._stream.start()
            return True
        except Exception as exc:
            self._stream = None
            self._emit_status(f"Không mở được Loa/Micro song công: {exc}")
            return False

    def _stop_audio(self) -> None:
        stream = self._stream
        self._stream = None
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
        reference = self._reference
        x_far = reference.next_block(frames) if reference is not None else np.zeros(frames)
        outdata[:, 0] = x_far.astype(np.float32)
        self.push_block(x_far, indata[:, 0].astype(np.float64, copy=True))

    # -----------------------------------------------------------------

    def _drain_queue(self) -> None:
        while True:
            try:
                self._blocks.get_nowait()
            except queue.Empty:
                return

    def _emit_metrics(self) -> None:
        if self._on_metrics is not None:
            self._on_metrics(self.get_metrics())

    def _emit_status(self, message: str) -> None:
        if self._on_status is not None:
            self._on_status(message)


def _noop() -> None:
    return None

"""Typed API Client cho dịch vụ `aec_dsp_backend` (`services/dsp_api_client.py`).

Chỉ khai báo các endpoint nghiệp vụ DSP (`/api/v1/health`, `/demo/generate`, `/aec/process`,
`WS /api/v1/ws/stream-aec`) và ánh xạ JSON/nhị phân sang Domain Models (`AECConfig`, `AECResult`);
toàn bộ phần giao vận HTTP, auth header và timeout được ủy quyền cho `HttpApiClient`.
"""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
import numpy as np
from models.aec_models import AECConfig, AECRunResult, DiscoveredDspServer

from services.http_api_client import (
    DEFAULT_CLOUD_API_KEY,
    DEFAULT_CLOUD_DSP_URL,
    HttpApiClient,
)
from services.lan_call_protocol import get_local_lan_ips
from services.pcm_audio_codec import (
    decode_bool_mask_b64,
    decode_f32_b64,
    decode_pcm16_b64,
    decode_ws_binary_out,
    encode_pcm16_b64,
    encode_ws_binary_in,
)

# Hợp đồng UDP Discovery với `aec_dsp_backend/common/constants.py` và Mobile `AppConfig`
DSP_DISCOVERY_PORT: int = 8781
DSP_DEFAULT_API_PORT: int = 8780
DSP_DISCOVERY_PROBE: bytes = b"DGT501_DSP_API_DISCOVER"
DSP_SERVICE_NAME: str = "dgt501_python_dsp_backend"


@dataclass(frozen=True)
class RemoteServerHealth:
    """Thông tin sức khỏe & năng lực thực tế của máy chủ Python DSP Backend."""

    status: str
    service: str
    version: str
    hostname: str
    neural_ready: bool
    neural_backend: str
    neural_model_bytes: int
    engines: list[str]
    postfilter_modes: list[str]
    endpoint_url: str
    round_trip_ms: float = 0.0  # Thời gian khứ hồi `GET /api/v1/health` đo phía Client (như Mobile)

    def summary_label(self) -> str:
        """Dòng trạng thái máy chủ: tên máy, hậu lọc Neural, engine hỗ trợ và RTT (như thẻ Mobile)."""
        if self.neural_ready:
            kb = max(1, round(self.neural_model_bytes / 1024))
            neural = f"{self.neural_backend} ({kb} KB)"
        else:
            neural = f"Neural chưa sẵn sàng — {self.neural_backend or 'chỉ Wiener STFT'}"
        engines = ", ".join(self.engines) or "?"
        return (
            f"Trực tuyến · {self.hostname} · {neural}\n"
            f"Engine: {engines} · RTT {self.round_trip_ms:.0f} ms"
        )


class DspApiClient:
    """Typed REST API Client gọi các endpoint DSP của `aec_dsp_backend` qua `HttpApiClient`."""

    def __init__(
        self,
        *,
        api_client: HttpApiClient | None = None,
        base_url: str = DEFAULT_CLOUD_DSP_URL,
        api_key: str = DEFAULT_CLOUD_API_KEY,
        timeout_s: float = 15.0,
        health_timeout_s: float = 3.5,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._http = api_client or HttpApiClient(
            base_url=base_url,
            api_key=api_key,
            timeout_s=timeout_s,
            http_client=http_client,
        )
        self._health_timeout_s = float(health_timeout_s)

    @property
    def base_url(self) -> str:
        return self._http.base_url

    def set_endpoint(self, base_url: str, *, api_key: str | None = None) -> None:
        """Cập nhật nóng địa chỉ máy chủ và khóa xác thực trên `HttpApiClient`."""
        self._http.set_endpoint(base_url, api_key=api_key)

    def build_ws_url(self) -> str:
        """Tạo URL WebSocket `/api/v1/ws/stream-aec` tương ứng với `base_url` hiện tại."""
        return self._http.build_ws_url("/api/v1/ws/stream-aec")

    def check_health(self) -> RemoteServerHealth:
        """`GET /api/v1/health` — Kiểm tra trạng thái & năng lực phần cứng/LiteRT của Server."""
        t0 = time.perf_counter()
        data = self._http.get_json("/api/v1/health", timeout_s=self._health_timeout_s)
        round_trip_ms = (time.perf_counter() - t0) * 1000.0
        return RemoteServerHealth(
            status=str(data.get("status", "ok")),
            service=str(data.get("service", "")),
            version=str(data.get("version", "")),
            hostname=str(data.get("hostname", "remote")),
            neural_ready=bool(data.get("neural_ready", False)),
            neural_backend=str(data.get("neural_backend", "")),
            neural_model_bytes=int(data.get("neural_model_bytes", 0)),
            engines=[str(x) for x in data.get("engines", [])],
            postfilter_modes=[str(x) for x in data.get("postfilter_modes", [])],
            endpoint_url=self._http.base_url,
            round_trip_ms=round_trip_ms,
        )

    def generate_demo(
        self,
        *,
        sample_rate: int = 16000,
        duration_s: float = 4.0,
        delay_ms: float = 25.0,
        seed: int = 42,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """`POST /api/v1/demo/generate` — Sinh tín hiệu phòng vang từ `aec_dsp_core` trên Server."""
        data = self._http.post_json(
            "/api/v1/demo/generate",
            payload={
                "sample_rate": int(sample_rate),
                "duration_s": float(duration_s),
                "delay_ms": float(delay_ms),
                "seed": int(seed),
            },
        )
        x_far = decode_pcm16_b64(str(data.get("x_far_pcm16_b64", "")))
        d_mic = decode_pcm16_b64(str(data.get("d_mic_pcm16_b64", "")))
        s_near = decode_pcm16_b64(str(data.get("s_near_pcm16_b64", "")))
        return x_far, d_mic, s_near

    @staticmethod
    def _normalize_postfilter_mode(config: AECConfig) -> str:
        if not config.enable_postfilter or config.postfilter_mode == "off":
            return "off"
        if config.postfilter_mode in {"wiener", "wiener_stft"}:
            return "wiener_stft"
        return "neural_tflite"

    def process(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        config: AECConfig,
    ) -> AECRunResult:
        """`POST /api/v1/aec/process` — Gửi PCM16 lên Server chạy chuỗi Neural-Hybrid AEC."""
        postfilter_mode = self._normalize_postfilter_mode(config)
        data = self._http.post_json(
            "/api/v1/aec/process",
            payload={
                "x_far_pcm16_b64": encode_pcm16_b64(x_far),
                "d_mic_pcm16_b64": encode_pcm16_b64(d_mic),
                "config": {
                    "sample_rate": int(config.sample_rate),
                    "engine": str(config.engine),
                    "filter_length": int(config.filter_length),
                    "step_size": float(config.step_size),
                    "enable_aec": bool(config.enable_aec),
                    "enable_highpass": bool(config.enable_highpass),
                    "enable_delay_align": bool(config.enable_delay_align),
                    "enable_dtd": bool(config.enable_dtd),
                    "postfilter_mode": postfilter_mode,
                    "dtd_threshold": float(config.dtd_threshold),
                    "max_delay_ms": float(config.max_delay_ms),
                },
            },
        )
        num_samples = int(data["num_samples"])
        exec_host = str(data.get("execution_host", "remote"))

        return AECRunResult(
            x_far=decode_pcm16_b64(str(data["x_far_pcm16_b64"])),
            d_mic=decode_pcm16_b64(str(data["d_mic_pcm16_b64"])),
            e_out=decode_pcm16_b64(str(data["e_out_pcm16_b64"])),
            y_hat=decode_pcm16_b64(str(data["y_hat_pcm16_b64"])),
            dtd_mask=decode_bool_mask_b64(str(data["dtd_mask_bits_b64"]), num_samples),
            weights=decode_f32_b64(
                str(data.get("weights_f32_b64", "")), config.filter_length
            ),
            delay_samples=int(data["delay_samples"]),
            erle_db=float(data["erle_db"]),
            dtd_ratio_pct=float(data["dtd_ratio_pct"]),
            elapsed_ms=float(data["elapsed_ms"]),
            postfilter_backend=str(data.get("postfilter_backend", postfilter_mode)),
            postfilter_ms=float(data.get("postfilter_ms", 0.0)),
            execution_origin=f"Cloud DSP ({exec_host} · {self._http.base_url})",
        )


def build_stream_ws_url(base_url: str) -> str:
    """URL WebSocket `/api/v1/ws/stream-aec` cho 1 địa chỉ máy chủ (không đụng `DspApiClient` đang dùng)."""
    return HttpApiClient(base_url=base_url).build_ws_url("/api/v1/ws/stream-aec")


class RemoteStreamingAecClient:
    """Client Binary WebSocket kết nối `/api/v1/ws/stream-aec` cho xử lý khung 16 ms trên Server."""

    def __init__(
        self,
        ws_url: str,
        *,
        api_key: str = DEFAULT_CLOUD_API_KEY,
        open_timeout_s: float = 5.0,
    ) -> None:
        self.ws_url = ws_url
        self._api_key = api_key.strip()
        self._open_timeout_s = open_timeout_s
        self._ws: Any = None
        self._seq: int = 0

    def connect(self) -> None:
        from websockets.sync.client import connect as ws_connect

        headers = {"Token": self._api_key} if self._api_key else {}
        self._ws = ws_connect(
            self.ws_url,
            additional_headers=headers,
            open_timeout=self._open_timeout_s,
        )

    def update_params(self, **kwargs: Any) -> None:
        if self._ws is None:
            return
        msg = {"type": "config", **{k: v for k, v in kwargs.items() if v is not None}}
        self._ws.send(json.dumps(msg))
        _ = self._ws.recv()

    def reset(self) -> None:
        if self._ws is None:
            return
        self._ws.send(json.dumps({"type": "reset"}))
        _ = self._ws.recv()

    def process_block(
        self, x_far: np.ndarray, d_mic: np.ndarray
    ) -> tuple[np.ndarray, float, bool]:
        if self._ws is None:
            self.connect()
        ws = self._ws
        if ws is None:
            raise RuntimeError("Không thể thiết lập kết nối WebSocket tới Server DSP.")
        self._seq = (self._seq + 1) & 0xFFFFFFFF
        ws.send(encode_ws_binary_in(self._seq, x_far, d_mic))
        reply = ws.recv()
        if isinstance(reply, str):
            raise RuntimeError(f"Lỗi WebSocket Server: {reply}")
        _, e_out, erle_db, dtd_active = decode_ws_binary_out(bytes(reply))
        return e_out, erle_db, dtd_active

    def close(self) -> None:
        ws = self._ws
        self._ws = None
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass


class DspLanDiscoveryService:
    """Quét máy chủ `aec_dsp_backend` trên cùng mạng LAN qua UDP (tương đương Dart `DspLanDiscoveryService`).

    Gửi gói `DGT501_DSP_API_DISCOVER` tới cổng 8781 (broadcast toàn mạng, loopback và broadcast /24
    của từng IP LAN), rồi gom các phản hồi JSON có `service == "dgt501_python_dsp_backend"`.
    Hàm `discover()` chặn trong `timeout_s` nên phải gọi từ luồng nền, không gọi trên Qt Main Thread.
    """

    def __init__(
        self,
        *,
        discovery_port: int = DSP_DISCOVERY_PORT,
        default_api_port: int = DSP_DEFAULT_API_PORT,
        timeout_s: float = 1.1,
        local_ips_provider: Callable[[], list[str]] = get_local_lan_ips,
    ) -> None:
        self.discovery_port = int(discovery_port)
        self.default_api_port = int(default_api_port)
        self.timeout_s = float(timeout_s)
        self._local_ips_provider = local_ips_provider

    def broadcast_targets(self) -> list[str]:
        """Danh sách địa chỉ đích gửi gói thăm dò (giống thứ tự bên Mobile)."""
        targets = ["255.255.255.255", "127.0.0.1"]
        for ip in self._local_ips_provider():
            parts = ip.split(".")
            if len(parts) == 4 and not ip.startswith("127."):
                subnet_bcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
                if subnet_bcast not in targets:
                    targets.append(subnet_bcast)
        return targets

    def parse_reply(self, payload: bytes, sender_ip: str) -> DiscoveredDspServer | None:
        """Giải mã 1 gói phản hồi JSON; trả `None` nếu không phải máy chủ DSP hợp lệ."""
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or data.get("service") != DSP_SERVICE_NAME:
            return None
        try:
            port = int(data.get("port", self.default_api_port))
            model_bytes = int(data.get("neural_model_bytes", 0))
        except (TypeError, ValueError):
            return None
        return DiscoveredDspServer(
            host=sender_ip,
            port=port,
            hostname=str(data.get("hostname") or sender_ip),
            neural_ready=bool(data.get("neural_ready", False)),
            neural_backend=str(data.get("neural_backend", "")),
            neural_model_bytes=model_bytes,
        )

    def discover(self) -> list[DiscoveredDspServer]:
        """Phát gói thăm dò và thu phản hồi trong `timeout_s` giây (chặn luồng gọi)."""
        found: dict[tuple[str, int], DiscoveredDspServer] = {}
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind(("", 0))
            for target in self.broadcast_targets():
                try:
                    sock.sendto(DSP_DISCOVERY_PROBE, (target, self.discovery_port))
                except OSError:
                    continue  # Một số mạng chặn broadcast — vẫn thử các đích còn lại

            deadline = time.monotonic() + self.timeout_s
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                sock.settimeout(remaining)
                try:
                    payload, addr = sock.recvfrom(4096)
                except (TimeoutError, socket.timeout):
                    break
                except OSError:
                    continue  # Windows báo ICMP "port unreachable" dưới dạng lỗi recv
                server = self.parse_reply(payload, str(addr[0]))
                if server is None:
                    continue
                # Cùng 1 máy trả lời qua nhiều địa chỉ (loopback + LAN): ưu tiên loopback
                key = (server.hostname, server.port)
                previous = found.get(key)
                if previous is None or server.host.startswith("127."):
                    found[key] = server
        return sorted(found.values(), key=lambda s: (s.hostname, s.host, s.port))

"""Tầng Service — Client giao tiếp với `aec_dsp_backend` trên Cloud / LAN (`services/remote_dsp_service.py`).

Tuân thủ nghiêm ngặt kiến trúc 4 tầng MVC:
- Tuyệt đối KHÔNG import `PyQt5`, `views/` hay `controllers/`.
- Cho phép `aec_desktop_app` sử dụng trực tiếp `aec_dsp_backend` + `aec_dsp_core` triển khai trên máy chủ
  từ xa (`DSP_API_URL` qua biến môi trường hoặc file `.env` cục bộ bị gitignore) cho cả REST API lẫn Binary WebSocket 16 ms.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import struct
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
import numpy as np

from models.aec_models import AECConfig, AECResult


def _read_dotenv_value(key: str) -> str:
    """Đọc biến cấu hình từ file `.env` cục bộ (nằm ngoài Git) nếu chưa thiết lập trong `os.environ`."""
    direct = os.environ.get(key, "").strip()
    if direct:
        return direct
    app_dir = Path(__file__).resolve().parent.parent
    for env_path in (app_dir / ".env", app_dir.parent / ".env"):
        if not env_path.is_file():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return v.strip().strip('"').strip("'")
        except OSError:
            continue
    return ""


DEFAULT_CLOUD_DSP_URL: str = _read_dotenv_value("DSP_API_URL") or "http://127.0.0.1:8780"
DEFAULT_CLOUD_API_KEY: str = _read_dotenv_value("DSP_API_KEY")

WS_IN_HEADER = struct.Struct(">IH")
WS_OUT_HEADER = struct.Struct(">IBf")


def encode_pcm16_bytes(samples: np.ndarray) -> bytes:
    """Mã hóa mảng float `[-1.0, 1.0]` thành chuỗi byte PCM16 little-endian."""
    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0:
        return b""
    clipped = np.clip(arr, -1.0, 1.0)
    return np.rint(clipped * 32767.0).astype("<i2").tobytes()


def decode_pcm16_bytes(raw: bytes) -> np.ndarray:
    """Giải mã byte PCM16 little-endian sang mảng `float64` trong `[-1.0, 1.0]`."""
    if not raw:
        return np.zeros(0, dtype=np.float64)
    usable = len(raw) - (len(raw) % 2)
    if usable <= 0:
        return np.zeros(0, dtype=np.float64)
    return np.frombuffer(raw[:usable], dtype="<i2").astype(np.float64) / 32768.0


def encode_pcm16_b64(samples: np.ndarray) -> str:
    """Mã hóa mảng âm thanh float thành Base64 PCM16 little-endian."""
    return base64.b64encode(encode_pcm16_bytes(samples)).decode("ascii")


def decode_pcm16_b64(encoded: str) -> np.ndarray:
    """Giải mã Base64 PCM16 little-endian về mảng `float64`."""
    if not encoded:
        return np.zeros(0, dtype=np.float64)
    return decode_pcm16_bytes(base64.b64decode(encoded))


def decode_bool_mask_b64(encoded: str, length: int) -> np.ndarray:
    """Giải mã chuỗi Base64 mặt nạ DTD đóng gói bit (LSB-first) về mảng `bool`."""
    if length <= 0 or not encoded:
        return np.zeros(max(0, length), dtype=np.bool_)
    raw = np.frombuffer(base64.b64decode(encoded), dtype=np.uint8)
    bits = np.unpackbits(raw, bitorder="little")
    if bits.size < length:
        out = np.zeros(length, dtype=np.bool_)
        out[: bits.size] = bits.astype(np.bool_)
        return out
    return bits[:length].astype(np.bool_)


def decode_f32_b64(encoded: str, fallback_len: int) -> np.ndarray:
    """Giải mã trọng số bộ lọc `float32` LE Base64 về `float64`."""
    if not encoded:
        return np.zeros(max(0, fallback_len), dtype=np.float64)
    raw = base64.b64decode(encoded)
    usable = len(raw) - (len(raw) % 4)
    if usable <= 0:
        return np.zeros(max(0, fallback_len), dtype=np.float64)
    return np.frombuffer(raw[:usable], dtype="<f4").astype(np.float64)


def encode_ws_binary_in(seq_id: int, x_far: np.ndarray, d_mic: np.ndarray) -> bytes:
    """Đóng gói khung nhị phân WebSocket đầu vào `[seq:u32][n:u16][x_far PCM16][d_mic PCM16]`."""
    x_arr = np.asarray(x_far, dtype=np.float64).ravel()
    d_arr = np.asarray(d_mic, dtype=np.float64).ravel()
    n = min(len(x_arr), len(d_arr))
    return (
        WS_IN_HEADER.pack(int(seq_id) & 0xFFFFFFFF, n)
        + encode_pcm16_bytes(x_arr[:n])
        + encode_pcm16_bytes(d_arr[:n])
    )


def decode_ws_binary_out(frame: bytes) -> tuple[int, np.ndarray, float, bool]:
    """Giải mã khung nhị phân WebSocket phản hồi thành `(seq_id, e_out, erle_db, dtd_active)`."""
    if len(frame) < WS_OUT_HEADER.size:
        raise ValueError("Khung phản hồi nhị phân WebSocket quá ngắn.")
    seq_id, flags, erle_db = WS_OUT_HEADER.unpack_from(frame, 0)
    e_out = decode_pcm16_bytes(frame[WS_OUT_HEADER.size :])
    return int(seq_id), e_out, float(erle_db), bool(flags & 0x01)


def normalize_base_url(raw_url: str) -> str:
    """Chuẩn hóa địa chỉ máy chủ (`https://dsp.example.com/aec-dsp` hoặc `192.168.1.10:8780`)."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("Địa chỉ máy chủ DSP Backend không được để trống.")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"http://{cleaned}"
    return cleaned.rstrip("/")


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


class RemoteDspBackendService:
    """Client HTTP gọi trực tiếp các API của `aec_dsp_backend` trên Cloud Server hoặc LAN."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_CLOUD_DSP_URL,
        api_key: str = DEFAULT_CLOUD_API_KEY,
        timeout_s: float = 15.0,
        health_timeout_s: float = 3.5,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = normalize_base_url(base_url)
        self._api_key = api_key.strip()
        self._timeout_s = float(timeout_s)
        self._health_timeout_s = float(health_timeout_s)
        self._injected_client = http_client

    @property
    def base_url(self) -> str:
        return self._base_url

    def set_endpoint(self, base_url: str, *, api_key: str | None = None) -> None:
        """Cập nhật nóng địa chỉ máy chủ và khóa xác thực (nếu có)."""
        self._base_url = normalize_base_url(base_url)
        if api_key is not None:
            self._api_key = api_key.strip()

    def build_ws_url(self) -> str:
        """Tạo URL WebSocket `/api/v1/ws/stream-aec` tương ứng với `base_url` hiện tại."""
        parsed = urlparse(self._base_url)
        ws_scheme = "wss" if parsed.scheme == "https" else "ws"
        ws_path = f"{parsed.path.rstrip('/')}/api/v1/ws/stream-aec"
        return urlunparse((ws_scheme, parsed.netloc, ws_path, "", "", ""))

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["Token"] = self._api_key
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        clean_path = path if path.startswith("/") else f"/{path}"
        url = f"{self._base_url}{clean_path}"
        req_timeout = timeout_s if timeout_s is not None else self._timeout_s

        if self._injected_client is not None:
            resp = self._injected_client.request(
                method,
                clean_path,
                json=payload,
                headers=self._headers(),
                timeout=req_timeout,
            )
        else:
            with httpx.Client(timeout=req_timeout, follow_redirects=True) as client:
                resp = client.request(
                    method,
                    url,
                    json=payload,
                    headers=self._headers(),
                )

        if resp.status_code >= 400:
            detail = resp.text
            try:
                err_json = resp.json()
                if isinstance(err_json, dict) and "detail" in err_json:
                    detail = str(err_json["detail"])
            except Exception:
                pass
            raise RuntimeError(f"HTTP {resp.status_code} từ {url}: {detail}")

        data: dict[str, Any] = resp.json()
        return data

    def check_health(self) -> RemoteServerHealth:
        """Kiểm tra trạng thái máy chủ DSP (`/api/v1/health`)."""
        data = self._request_json(
            "GET",
            "/api/v1/health",
            timeout_s=self._health_timeout_s,
        )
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
            endpoint_url=self._base_url,
        )

    def generate_demo(
        self,
        *,
        sample_rate: int = 16000,
        duration_s: float = 4.0,
        delay_ms: float = 25.0,
        seed: int = 42,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Gọi `/api/v1/demo/generate` để sinh tín hiệu phòng vang từ `aec_dsp_core` trên Server."""
        data = self._request_json(
            "POST",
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
    ) -> AECResult:
        """Gửi cặp tín hiệu PCM16 lên `/api/v1/aec/process` để thực thi `aec_dsp_core` trên Server."""
        postfilter_mode = self._normalize_postfilter_mode(config)
        payload = {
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
        }
        data = self._request_json("POST", "/api/v1/aec/process", payload=payload)
        num_samples = int(data["num_samples"])
        exec_host = str(data.get("execution_host", "remote"))
        raw_backend = str(data.get("postfilter_backend", postfilter_mode))
        annotated_backend = f"{raw_backend} @ {exec_host}"

        return AECResult(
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
            postfilter_backend=annotated_backend,
            postfilter_ms=float(data.get("postfilter_ms", 0.0)),
        )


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

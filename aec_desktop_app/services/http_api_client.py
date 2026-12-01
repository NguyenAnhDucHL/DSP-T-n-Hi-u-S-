"""Class bọc tầng giao vận HTTP/HTTPS dùng chung cho Desktop Client (`services/http_api_client.py`).

Tuân thủ kiến trúc 4 tầng MVC (0 phụ thuộc PyQt5):
- Đọc tập trung cấu hình endpoint (`DSP_API_URL`, `DSP_API_KEY`) từ biến môi trường hoặc `.env` cục bộ.
- Tự động gắn header chung (`Accept: application/json`, `Token: <api_key>` khi cấu hình).
- Cung cấp `get_json()` / `post_json()` / `build_ws_url()` và xử lý lỗi HTTP thống nhất cho mọi API Client.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx


def read_dotenv_value(key: str) -> str:
    """Đọc biến cấu hình từ `os.environ` hoặc file `.env` cục bộ (nằm ngoài Git)."""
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


DEFAULT_CLOUD_DSP_URL: str = read_dotenv_value("DSP_API_URL") or "http://127.0.0.1:8780"
DEFAULT_CLOUD_API_KEY: str = read_dotenv_value("DSP_API_KEY")


def normalize_base_url(raw_url: str) -> str:
    """Chuẩn hóa địa chỉ máy chủ (`https://dsp.example.com/aec-dsp` hoặc `192.168.1.10:8780`)."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("Địa chỉ máy chủ DSP Backend không được để trống.")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"http://{cleaned}"
    return cleaned.rstrip("/")


class HttpApiClient:
    """HTTP/HTTPS Client Wrapper tập trung (gắn auth header, timeout, chuẩn hóa lỗi JSON)."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_CLOUD_DSP_URL,
        api_key: str = DEFAULT_CLOUD_API_KEY,
        timeout_s: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = normalize_base_url(base_url)
        self._api_key = api_key.strip()
        self._timeout_s = float(timeout_s)
        self._injected_client = http_client

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def api_key(self) -> str:
        return self._api_key

    def set_endpoint(self, base_url: str, *, api_key: str | None = None) -> None:
        """Cập nhật nóng địa chỉ máy chủ và khóa xác thực (nếu có)."""
        self._base_url = normalize_base_url(base_url)
        if api_key is not None:
            self._api_key = api_key.strip()

    def build_ws_url(self, path: str = "/api/v1/ws/stream-aec") -> str:
        """Tạo URL WebSocket (`ws://` / `wss://`) bảo toàn subpath reverse-proxy."""
        parsed = urlparse(self._base_url)
        ws_scheme = "wss" if parsed.scheme == "https" else "ws"
        clean_path = path if path.startswith("/") else f"/{path}"
        ws_path = f"{parsed.path.rstrip('/')}{clean_path}"
        return urlunparse((ws_scheme, parsed.netloc, ws_path, "", "", ""))

    def _build_headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["Token"] = self._api_key
        return headers

    def get_json(
        self,
        path: str,
        *,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        """Gửi `GET` và trả về JSON dictionary đã kiểm chứng mã trạng thái."""
        return self._request_json("GET", path, timeout_s=timeout_s)

    def post_json(
        self,
        path: str,
        *,
        payload: dict[str, Any],
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        """Gửi `POST` kèm JSON payload và trả về JSON dictionary phản hồi."""
        return self._request_json("POST", path, payload=payload, timeout_s=timeout_s)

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
                headers=self._build_headers(),
                timeout=req_timeout,
            )
        else:
            with httpx.Client(timeout=req_timeout, follow_redirects=True) as client:
                resp = client.request(
                    method,
                    url,
                    json=payload,
                    headers=self._build_headers(),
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

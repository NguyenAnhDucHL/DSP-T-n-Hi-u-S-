"""Xác thực API Key tùy chọn (`common/auth.py` — tuân thủ `docs/contributing/security-rules.md` của `django-crm`).

- Khi `DSP_API_KEY` để trống (mặc định): chế độ mở cho mạng nội bộ LAN / demo học thuật.
- Khi `DSP_API_KEY` được cấu hình khác rỗng: bắt buộc kiểm tra khóa hằng thời gian (`hmac.compare_digest`)
  qua một trong các header chuẩn:
    * `Authorization: Bearer <key>` hoặc `Authorization: Token <key>`
    * `Token: <key>`
    * `X-API-Key: <key>`
  (WebSocket hỗ trợ thêm tham số truy vấn `?token=<key>` cho trình duyệt/client không gửi được custom header).
"""

from __future__ import annotations

import hmac
from typing import Mapping

from fastapi import HTTPException, Request, WebSocket

from aec_dsp_backend.common.status import HTTP_401_UNAUTHORIZED


def extract_api_token_from_headers(headers: Mapping[str, str]) -> str:
    """Trích xuất token xác thực từ bộ header HTTP/WebSocket không phân biệt hoa thường."""
    auth_val = headers.get("authorization", "").strip()
    if auth_val:
        parts = auth_val.split(None, 1)
        if len(parts) == 2 and parts[0].lower() in {"bearer", "token"}:
            return parts[1].strip()
        return auth_val

    for header_name in ("token", "x-api-key"):
        candidate = headers.get(header_name, "").strip()
        if candidate:
            return candidate
    return ""


def verify_api_key(expected_key: str, candidate_key: str) -> bool:
    """So sánh khóa xác thực bằng `hmac.compare_digest` chống tấn công đo thời gian (timing attack)."""
    if not expected_key:
        return True
    if not candidate_key:
        return False
    return hmac.compare_digest(expected_key.encode("utf-8"), candidate_key.encode("utf-8"))


def require_api_key_if_configured(request: Request) -> None:
    """FastAPI Dependency bảo vệ các endpoint xử lý DSP khi `DSP_API_KEY` được kích hoạt."""
    expected_key: str = getattr(request.app.state, "api_key", "")
    if not expected_key:
        return
    candidate = extract_api_token_from_headers(request.headers)
    if not verify_api_key(expected_key, candidate):
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Thiếu hoặc sai khóa xác thực API (DSP_API_KEY).",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_ws_api_key(websocket: WebSocket) -> bool:
    """Kiểm tra khóa xác thực cho kết nối WebSocket (hỗ trợ cả Header lẫn `?token=`)."""
    expected_key: str = getattr(websocket.app.state, "api_key", "")
    if not expected_key:
        return True
    candidate = extract_api_token_from_headers(websocket.headers)
    if not candidate:
        candidate = websocket.query_params.get("token", "").strip()
    return verify_api_key(expected_key, candidate)

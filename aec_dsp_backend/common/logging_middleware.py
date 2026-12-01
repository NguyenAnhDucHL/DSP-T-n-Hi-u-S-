"""Middleware ghi nhật ký có cấu trúc JSON (`common/logging_middleware.py`).

Tuân thủ chuẩn quan sát Production:
- Tự sinh hoặc giữ lại `X-Request-ID` và phản hồi lại trên HTTP header để truy vết xuyên suốt.
- Ghi 1 dòng JSON cho mỗi HTTP request (`timestamp`, `request_id`, `method`, `path`, `status_code`, `elapsed_ms`, `client_ip`).
- Cho phép `websocket` và `lifespan` đi qua an toàn không can thiệp khung nhị phân.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from datetime import datetime, timezone
from typing import Any

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

logger = logging.getLogger("aec_dsp_backend.access")


def _extract_client_ip(scope: Scope) -> str:
    raw_headers: list[tuple[bytes, bytes]] = list(scope.get("headers", []))
    for k, v in raw_headers:
        if k.lower() == b"x-forwarded-for":
            first_hop = v.decode("latin-1", errors="ignore").split(",")[0].strip()
            if first_hop:
                return first_hop
    client = scope.get("client")
    if isinstance(client, (tuple, list)) and client:
        return str(client[0])
    return "unknown"


def _extract_request_id(scope: Scope) -> str:
    raw_headers: list[tuple[bytes, bytes]] = list(scope.get("headers", []))
    for k, v in raw_headers:
        if k.lower() == b"x-request-id":
            candidate = v.decode("latin-1", errors="ignore").strip()
            if candidate and len(candidate) <= 128:
                return candidate
    return uuid.uuid4().hex


class StructuredLoggingMiddleware:
    """ASGI Middleware ghi JSON access log và gắn `X-Request-ID` trên mọi HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type != "http":
            await self.app(scope, receive, send)
            return

        req_id = _extract_request_id(scope)
        client_ip = _extract_client_ip(scope)
        method = str(scope.get("method", "GET"))
        path = str(scope.get("path", "/"))
        t0 = time.perf_counter()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message.get("type") == "http.response.start":
                status_code = int(message.get("status", 200))
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                existing = {k.lower() for k, _ in raw_headers}
                if b"x-request-id" not in existing:
                    raw_headers.append((b"x-request-id", req_id.encode("ascii")))
                message = {**message, "headers": raw_headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            record = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": "INFO" if status_code < 500 else "ERROR",
                "request_id": req_id,
                "method": method,
                "path": path,
                "status_code": status_code,
                "elapsed_ms": elapsed_ms,
                "client_ip": client_ip,
            }
            logger.info(json.dumps(record, ensure_ascii=False))

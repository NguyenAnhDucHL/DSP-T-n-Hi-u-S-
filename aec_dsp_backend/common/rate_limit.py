"""Middleware giới hạn tần suất yêu cầu theo cửa sổ trượt (`common/rate_limit.py`).

Bảo vệ CPU/RAM của tầng xử lý DSP (`/api/v1/aec/process`) trước tình trạng spam request:
- Giới hạn theo địa chỉ IP client (hỗ trợ `X-Forwarded-For` phía sau Nginx Reverse Proxy).
- Miễn trừ endpoint liveness `/healthz` và `/healthz/` để container healthcheck không bị chặn.
- Trả mã `429 Too Many Requests` kèm header `Retry-After` khi vượt ngưỡng.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections import deque
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from aec_dsp_backend.common.status import HTTP_429_TOO_MANY_REQUESTS

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

EXEMPT_PATHS: frozenset[str] = frozenset({"/healthz", "/healthz/"})


def _resolve_client_ip(scope: Scope) -> str:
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


class SlidingWindowRateLimitMiddleware:
    """ASGI Rate Limiter theo cửa sổ trượt trong bộ nhớ (thread-safe, zero external dependency)."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_requests: int = 120,
        window_seconds: float = 60.0,
    ) -> None:
        self.app = app
        self.max_requests = int(max_requests)
        self.window_seconds = max(1.0, float(window_seconds))
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _allow(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets.get(client_key)
            if bucket is None:
                bucket = deque()
                self._buckets[client_key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return False, retry_after

            bucket.append(now)
            return True, 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.max_requests <= 0 or scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path", "/"))
        if path in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        client_ip = _resolve_client_ip(scope)
        allowed, retry_after = self._allow(client_ip)
        if not allowed:
            body = json.dumps(
                {
                    "detail": (
                        f"Vượt quá giới hạn tần suất ({self.max_requests} req / "
                        f"{int(self.window_seconds)}s). Thử lại sau {retry_after} giây."
                    )
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": HTTP_429_TOO_MANY_REQUESTS,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"retry-after", str(retry_after).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)

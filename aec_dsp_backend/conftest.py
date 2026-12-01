"""Fixtures kiểm thử dùng chung cho `aec_dsp_backend` (`conftest.py` — theo chuẩn `django-crm`)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from aec_dsp_backend.config.asgi import create_application
from aec_dsp_backend.config.settings import BackendSettings


@pytest.fixture
def open_client() -> Iterator[TestClient]:
    """TestClient ở chế độ mở (mặc định LAN/demo, không bật `DSP_API_KEY`)."""
    settings = BackendSettings(enable_udp_discovery=False, api_key="")
    with TestClient(create_application(settings)) as client:
        yield client


@pytest.fixture
def protected_client() -> Iterator[tuple[TestClient, str]]:
    """TestClient bật khóa bảo vệ `DSP_API_KEY` để kiểm thử cặp dương tính / âm tính."""
    secret_key = "test-dsp-secret-key-2026"
    settings = BackendSettings(enable_udp_discovery=False, api_key=secret_key)
    with TestClient(create_application(settings)) as client:
        yield client, secret_key

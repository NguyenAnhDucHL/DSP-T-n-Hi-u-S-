"""Điểm khởi chạy CLI cho dịch vụ Python DSP Backend (FastAPI + UDP Discovery).

Ví dụ chạy:
    python3 -m aec_dsp_backend.main --host 0.0.0.0 --port 8780
"""

from __future__ import annotations

import argparse

import uvicorn

from aec_dsp_backend.common.constants import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_HTTP_PORT,
)
from aec_dsp_backend.config.asgi import create_application
from aec_dsp_backend.config.settings import BackendSettings
from aec_dsp_backend.discovery.responder import get_local_lan_ips


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Khởi chạy Python DSP Backend (Neural-Hybrid AEC) theo kiến trúc miền django-crm."
    )
    parser.add_argument("--host", default="0.0.0.0", help="Địa chỉ bind HTTP (mặc định 0.0.0.0)")
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_HTTP_PORT,
        help=f"Cổng HTTP API (mặc định {DEFAULT_HTTP_PORT})",
    )
    parser.add_argument(
        "--discovery-port",
        type=int,
        default=DEFAULT_DISCOVERY_PORT,
        help=f"Cổng UDP Auto-Discovery LAN (mặc định {DEFAULT_DISCOVERY_PORT})",
    )
    parser.add_argument(
        "--no-discovery",
        action="store_true",
        help="Tắt phản hồi UDP Auto-Discovery trên LAN",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    lan_ips = get_local_lan_ips()
    print("=" * 68)
    print(" DGT501 · PYTHON DSP BACKEND (Neural-Hybrid AEC · FastAPI)")
    print("=" * 68)
    for ip in lan_ips:
        print(f"  -> Mobile LAN URL : http://{ip}:{args.port}")
    print(f"  -> Swagger UI     : http://127.0.0.1:{args.port}/swagger-ui/")
    print(f"  -> OpenAPI Schema : http://127.0.0.1:{args.port}/schema/")
    if not args.no_discovery:
        print(f"  -> UDP Discovery  : 0.0.0.0:{args.discovery_port} (probe=DGT501_DSP_API_DISCOVER)")
    print("=" * 68)

    settings = BackendSettings.from_env(
        http_port=args.port,
        discovery_port=args.discovery_port,
        enable_discovery=not args.no_discovery,
    )
    fastapi_app = create_application(settings)
    uvicorn.run(fastapi_app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()

"""Định tuyến WebSocket miền Streaming (`streaming/urls.py`)."""

from __future__ import annotations

from fastapi import APIRouter

from aec_dsp_backend.streaming.views import ws_call_relay_view, ws_stream_aec_view

router = APIRouter(tags=["streaming"])

# Luồng nhị phân xử lý AEC thời gian thực theo khung 16 ms (256 mẫu @ 16 kHz)
router.add_api_websocket_route("/api/v1/ws/stream-aec", ws_stream_aec_view)

# Phòng trung chuyển cuộc gọi Video/Thoại 2 chiều khác mạng (Desktop <-> Mobile)
router.add_api_websocket_route("/api/v1/ws/call/{room_id}", ws_call_relay_view)

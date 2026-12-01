"""View WebSocket thời gian thực miền Streaming (`streaming/views.py` — Binary Frames 16 ms + JSON Control)."""

from __future__ import annotations

import json

from fastapi import WebSocket, WebSocketDisconnect

from aec_dsp_backend.common.auth import verify_ws_api_key
from aec_dsp_backend.common.codecs import (
    decode_pcm16_b64,
    decode_ws_binary_in,
    encode_pcm16_b64,
    encode_ws_binary_out,
)
from aec_dsp_backend.common.status import WS_1008_POLICY_VIOLATION
from aec_dsp_backend.streaming.services import create_streaming_session


async def ws_stream_aec_view(websocket: WebSocket) -> None:
    """WebSocket streaming AEC thời gian thực (1 instance `StreamingPBFDAFAEC` độc lập / kết nối).

    Hỗ trợ song song 2 chế độ:
    1. **Binary Frame (Best Practice độ trễ thấp, không tốn Base64/JSON):**
       - In : `[4B uint32 seq][2B uint16 n_samples][x_far PCM16 LE][d_mic PCM16 LE]`
       - Out: `[4B uint32 seq][1B flags (bit0=dtd)][4B float32 erle_db][e_out PCM16 LE]`
    2. **Text JSON Frame (Điều khiển nóng & tương thích ngược):**
       - `{"type": "config", "enable_aec": true, "step_size": 0.30, ...}`
       - `{"type": "reset"}`
       - `{"type": "block", "x_far_pcm16_b64": "...", "d_mic_pcm16_b64": "..."}`
    """
    if not verify_ws_api_key(websocket):
        await websocket.close(code=WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    streamer = create_streaming_session()
    try:
        while True:
            event = await websocket.receive()
            if event.get("type") == "websocket.disconnect":
                return

            raw_bytes = event.get("bytes")
            if raw_bytes is not None:
                try:
                    seq_id, x_blk, d_blk = decode_ws_binary_in(raw_bytes)
                except ValueError as exc:
                    await websocket.send_json({"type": "error", "detail": str(exc)})
                    continue
                e_blk, erle_db, dtd_active = streamer.process_block(x_blk, d_blk)
                await websocket.send_bytes(
                    encode_ws_binary_out(seq_id, e_blk, erle_db, dtd_active)
                )
                continue

            raw_text = event.get("text")
            if raw_text is None:
                continue

            try:
                msg = json.loads(raw_text)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "detail": "JSON không hợp lệ."})
                continue

            msg_type = str(msg.get("type", ""))
            if msg_type == "reset":
                streamer.reset()
                await websocket.send_json({"type": "ack", "action": "reset"})
            elif msg_type == "config":
                streamer.update_params(
                    enable_aec=msg.get("enable_aec"),
                    enable_highpass=msg.get("enable_highpass"),
                    enable_dtd=msg.get("enable_dtd"),
                    enable_postfilter=msg.get("enable_postfilter"),
                    step_size=msg.get("step_size"),
                    filter_length=msg.get("filter_length"),
                    dtd_threshold=msg.get("dtd_threshold"),
                )
                await websocket.send_json({"type": "ack", "action": "config"})
            elif msg_type == "block":
                x_blk = decode_pcm16_b64(str(msg.get("x_far_pcm16_b64", "")))
                d_blk = decode_pcm16_b64(str(msg.get("d_mic_pcm16_b64", "")))
                e_blk, erle_db, dtd_active = streamer.process_block(x_blk, d_blk)
                await websocket.send_json(
                    {
                        "type": "block_out",
                        "e_out_pcm16_b64": encode_pcm16_b64(e_blk),
                        "erle_db": float(erle_db),
                        "dtd_active": bool(dtd_active),
                    }
                )
            else:
                await websocket.send_json(
                    {"type": "error", "detail": f"Loại thông điệp không hỗ trợ: {msg_type}"}
                )
    except WebSocketDisconnect:
        return

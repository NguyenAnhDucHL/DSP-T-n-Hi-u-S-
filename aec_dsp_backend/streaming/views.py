"""View WebSocket thời gian thực miền Streaming (`streaming/views.py` — Binary Frames 16 ms + JSON Control)."""

from __future__ import annotations

import asyncio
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
from aec_dsp_backend.streaming.call_relay import (
    MAX_RELAY_FRAME_BYTES,
    MSG_AUDIO_PCM,
    MSG_CONTROL_JSON,
    MSG_PEER_AUDIO_PCM,
    MSG_PEER_VIDEO_JPEG,
    MSG_VIDEO_JPEG,
    PACKET_HEADER,
    CallRelayHub,
    RelayPeer,
    encode_peer_media_packet,
    encode_relay_control_packet,
    normalize_action,
    normalize_role,
    normalize_room_id,
)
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


async def _safe_send_bytes(websocket: WebSocket, payload: bytes) -> bool:
    try:
        await websocket.send_bytes(payload)
        return True
    except Exception:
        return False


_PONG_PACKET = encode_relay_control_packet({"type": "pong"})


def _is_ping_frame(raw_bytes: bytes) -> bool:
    """Kiểm tra nhanh khung `0x03` nhịp tim `{"type": "ping"}` để server trả `pong` nội bộ."""
    if len(raw_bytes) < PACKET_HEADER.size:
        return False
    msg_type, payload_len = PACKET_HEADER.unpack(raw_bytes[: PACKET_HEADER.size])
    if msg_type != MSG_CONTROL_JSON or payload_len > 128:
        return False
    if len(raw_bytes) < PACKET_HEADER.size + payload_len:
        return False
    try:
        decoded = json.loads(
            raw_bytes[PACKET_HEADER.size : PACKET_HEADER.size + payload_len].decode("utf-8")
        )
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return isinstance(decoded, dict) and decoded.get("type") == "ping"


def _build_forwarded_frame(sender: RelayPeer, target: RelayPeer, raw_bytes: bytes) -> bytes:
    """Chuyển đổi khung nhị phân theo khả năng `multi_peer` của thiết bị nhận."""
    if not target.multi_peer or len(raw_bytes) < PACKET_HEADER.size:
        return raw_bytes
    msg_type, payload_len = PACKET_HEADER.unpack(raw_bytes[: PACKET_HEADER.size])
    if len(raw_bytes) < PACKET_HEADER.size + payload_len:
        return raw_bytes
    payload = raw_bytes[PACKET_HEADER.size : PACKET_HEADER.size + payload_len]
    if msg_type == MSG_AUDIO_PCM:
        return encode_peer_media_packet(MSG_PEER_AUDIO_PCM, sender.peer_id, payload)
    if msg_type == MSG_VIDEO_JPEG:
        return encode_peer_media_packet(MSG_PEER_VIDEO_JPEG, sender.peer_id, payload)
    if msg_type == MSG_CONTROL_JSON:
        try:
            decoded = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return raw_bytes
        if isinstance(decoded, dict):
            tagged: dict[str, object] = dict(decoded)
            tagged["peer_id"] = sender.peer_id
            tagged["peer_role"] = sender.role
            return encode_relay_control_packet(tagged)
    return raw_bytes


async def ws_call_relay_view(websocket: WebSocket, room_id: str) -> None:
    """WebSocket Cloud Call Relay (`/api/v1/ws/call/{room_id}?role=desktop|mobile&multi=1`).

    Hỗ trợ phòng họp nhiều người (tối đa `MAX_PEERS_PER_ROOM` thiết bị Desktop & Mobile)
    ở khác mạng Internet / 4G / 5G ↔ Wi-Fi thông qua chung một mã phòng.
    """
    if not verify_ws_api_key(websocket):
        await websocket.close(code=WS_1008_POLICY_VIOLATION)
        return

    try:
        clean_room = normalize_room_id(room_id)
    except ValueError:
        await websocket.close(code=WS_1008_POLICY_VIOLATION)
        return

    hub: CallRelayHub | None = getattr(websocket.app.state, "call_relay_hub", None)
    if hub is None:
        hub = CallRelayHub()
        websocket.app.state.call_relay_hub = hub

    role = normalize_role(websocket.query_params.get("role", "peer"))
    action = normalize_action(websocket.query_params.get("action", "auto"))
    multi_peer = websocket.query_params.get("multi", "0").strip().lower() in {"1", "true", "yes"}
    await websocket.accept()

    peer, other_peers, join_error = await hub.join(
        clean_room,
        websocket,
        role=role,
        action=action,
        require_host=(action == "auto" and role == "mobile"),
        multi_peer=multi_peer,
    )
    if peer is None:
        err_payload: dict[str, object]
        if join_error == "room_not_found":
            err_payload = {
                "type": "room_not_found",
                "room_id": clean_room,
                "detail": (
                    f"Phòng gọi Cloud #{clean_room} chưa được tạo. "
                    "Hãy bấm 'Tạo phòng Cloud' trên một thiết bị trước rồi thử lại."
                ),
            }
        elif join_error == "room_already_exists":
            err_payload = {
                "type": "room_already_exists",
                "room_id": clean_room,
                "detail": (
                    f"Phòng gọi Cloud #{clean_room} đã có người mở. "
                    "Hãy bấm 'Vào phòng Cloud' để tham gia hoặc nhập mã phòng khác."
                ),
            }
        else:
            err_payload = {
                "type": "room_full",
                "room_id": clean_room,
                "max_peers": hub.max_peers_per_room,
                "detail": (
                    f"Phòng gọi Cloud #{clean_room} đã đủ {hub.max_peers_per_room} thiết bị."
                ),
            }
        await _safe_send_bytes(websocket, encode_relay_control_packet(err_payload))
        await websocket.close(code=WS_1008_POLICY_VIOLATION)
        return

    leave_reason = "peer_disconnected"
    try:
        total_peers = len(other_peers) + 1
        if not other_peers:
            await _safe_send_bytes(
                websocket,
                encode_relay_control_packet(
                    {
                        "type": "relay_status",
                        "room_id": clean_room,
                        "self_peer_id": peer.peer_id,
                        "peers": 1,
                        "max_peers": hub.max_peers_per_room,
                        "room_created": True,
                        "peer_connected": False,
                        "peer_list": [],
                    }
                ),
            )
        else:
            await _safe_send_bytes(
                websocket,
                encode_relay_control_packet(
                    {
                        "type": "relay_peer_joined",
                        "room_id": clean_room,
                        "self_peer_id": peer.peer_id,
                        "peer_id": other_peers[0].peer_id,
                        "peer_role": other_peers[0].role,
                        "peers": total_peers,
                        "max_peers": hub.max_peers_per_room,
                        "peer_list": [p.to_public_dict() for p in other_peers],
                    }
                ),
            )
            all_peers = [*other_peers, peer]
            for other in other_peers:
                others_for_target = [
                    p.to_public_dict() for p in all_peers if p.peer_id != other.peer_id
                ]
                await _safe_send_bytes(
                    other.websocket,
                    encode_relay_control_packet(
                        {
                            "type": "relay_peer_joined",
                            "room_id": clean_room,
                            "peer_id": peer.peer_id,
                            "peer_role": peer.role,
                            "peers": total_peers,
                            "peer_list": others_for_target,
                        }
                    ),
                )

        while True:
            try:
                event = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=hub.peer_idle_timeout_s,
                )
            except TimeoutError:
                leave_reason = "peer_network_lost"
                try:
                    await websocket.close(code=1001)
                except Exception:
                    pass
                return

            if event.get("type") == "websocket.disconnect":
                return

            raw_bytes = event.get("bytes")
            if raw_bytes is None:
                continue
            if not raw_bytes or len(raw_bytes) > MAX_RELAY_FRAME_BYTES:
                continue

            if _is_ping_frame(raw_bytes):
                await _safe_send_bytes(websocket, _PONG_PACKET)
                continue

            targets = await hub.get_other_peers(clean_room, peer.peer_id)
            for target in targets:
                forwarded = _build_forwarded_frame(peer, target, raw_bytes)
                await _safe_send_bytes(target.websocket, forwarded)
    except WebSocketDisconnect:
        return
    except Exception:
        leave_reason = "peer_network_lost"
        return
    finally:
        remaining = await hub.leave(clean_room, peer.peer_id)
        if remaining:
            has_desktop = any(p.role == "desktop" for p in remaining)
            for rem in remaining:
                others_for_rem = [
                    p.to_public_dict() for p in remaining if p.peer_id != rem.peer_id
                ]
                await _safe_send_bytes(
                    rem.websocket,
                    encode_relay_control_packet(
                        {
                            "type": "relay_peer_left",
                            "room_id": clean_room,
                            "peer_id": peer.peer_id,
                            "peer_role": peer.role,
                            "peers": len(remaining),
                            "has_desktop_host": has_desktop,
                            "peer_list": others_for_rem,
                            "reason": leave_reason,
                        }
                    ),
                )

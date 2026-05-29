"""WebSocket route for live ticks. Browser clients connect via wss to /api/ws/ticks."""
import os
import jwt
import uuid
import asyncio
import json
import logging
from bson import ObjectId
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from database import get_db, get_jwt_secret, JWT_ALGORITHM
from fyers_client import to_fyers_symbol
from fyers_ws import tick_hub

logger = logging.getLogger("ws_routes")

router = APIRouter()


async def _validate_ws_user(websocket: WebSocket) -> bool:
    """Verify the access_token cookie before accepting the WS."""
    token = websocket.cookies.get("access_token")
    if not token:
        return False
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            return False
        db = get_db()
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])}, {"_id": 1})
        return user is not None
    except Exception:
        return False


@router.websocket("/api/ws/ticks")
async def ws_ticks(websocket: WebSocket):
    # Accept first so we can send a close-with-reason on auth fail
    if not await _validate_ws_user(websocket):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    client_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue(maxsize=500)
    loop = asyncio.get_event_loop()
    tick_hub.add_client(client_id, queue, loop)
    await tick_hub.ensure_socket()

    await websocket.send_json({
        "type": "connected",
        "client_id": client_id,
        "instructions": "Send {action: 'subscribe', symbols: ['NIFTY','RELIANCE']} to receive ticks.",
    })

    async def reader():
        while True:
            try:
                msg = await websocket.receive_text()
                data = json.loads(msg)
                action = data.get("action")
                syms = data.get("symbols", [])
                fy_syms = [to_fyers_symbol(s) for s in syms if s]
                if action == "subscribe":
                    tick_hub.subscribe(client_id, fy_syms)
                    await websocket.send_json({"type": "subscribed", "symbols": fy_syms})
                elif action == "unsubscribe":
                    tick_hub.unsubscribe(client_id, fy_syms)
                    await websocket.send_json({"type": "unsubscribed", "symbols": fy_syms})
                elif action == "ping":
                    await websocket.send_json({"type": "pong", "ts": data.get("ts")})
            except WebSocketDisconnect:
                raise
            except Exception as exc:
                logger.warning(f"WS reader error: {exc}")
                break

    async def writer():
        while True:
            tick = await queue.get()
            try:
                await websocket.send_json(tick)
            except Exception:
                break

    try:
        await asyncio.gather(reader(), writer())
    except WebSocketDisconnect:
        pass
    finally:
        tick_hub.remove_client(client_id)

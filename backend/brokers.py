"""Multi-broker connection management."""
import os
import base64
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List

from database import get_db, get_current_user

router = APIRouter(prefix="/api/brokers", tags=["brokers"])


# Derive a Fernet key from JWT_SECRET for at-rest encryption of broker API keys
def _enc_key() -> bytes:
    secret = os.environ["JWT_SECRET"]
    return base64.urlsafe_b64encode(secret.encode("utf-8")[:32].ljust(32, b"0"))


def _fernet() -> Fernet:
    return Fernet(_enc_key())


def _enc(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def _dec(value: str) -> str:
    return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")


SUPPORTED_BROKERS = [
    {"id": "zerodha", "name": "Zerodha Kite", "logo": "Z"},
    {"id": "angelone", "name": "Angel One SmartAPI", "logo": "A"},
    {"id": "upstox", "name": "Upstox", "logo": "U"},
    {"id": "groww", "name": "Groww", "logo": "G"},
    {"id": "dhan", "name": "Dhan", "logo": "D"},
    {"id": "fyers", "name": "Fyers", "logo": "F"},
    {"id": "aliceblue", "name": "Alice Blue", "logo": "AB"},
    {"id": "icicidirect", "name": "ICICI Direct", "logo": "I"},
    {"id": "kotakneo", "name": "Kotak Neo", "logo": "K"},
    {"id": "5paisa", "name": "5Paisa", "logo": "5P"},
    {"id": "shoonya", "name": "Shoonya (Finvasia)", "logo": "S"},
    {"id": "paytmmoney", "name": "Paytm Money", "logo": "PM"},
    {"id": "motilal", "name": "Motilal Oswal", "logo": "MO"},
    {"id": "iifl", "name": "IIFL Securities", "logo": "II"},
    {"id": "sharekhan", "name": "Sharekhan", "logo": "SK"},
]


class BrokerConnectRequest(BaseModel):
    broker_id: str
    api_key: str = Field(min_length=4)
    api_secret: str = Field(min_length=4)
    access_token: Optional[str] = None
    client_id: Optional[str] = None


@router.get("/supported")
async def supported(_user: dict = Depends(get_current_user)):
    return SUPPORTED_BROKERS


@router.get("/connections")
async def connections(user: dict = Depends(get_current_user)):
    db = get_db()
    docs = await db.brokers.find(
        {"user_id": user["id"]}, {"_id": 0, "user_id": 0, "api_key_enc": 0, "api_secret_enc": 0, "access_token_enc": 0}
    ).to_list(50)
    return docs


@router.post("/connect")
async def connect(payload: BrokerConnectRequest, user: dict = Depends(get_current_user)):
    db = get_db()
    broker = next((b for b in SUPPORTED_BROKERS if b["id"] == payload.broker_id), None)
    if not broker:
        raise HTTPException(status_code=400, detail="Unsupported broker")
    doc = {
        "user_id": user["id"],
        "broker_id": payload.broker_id,
        "broker_name": broker["name"],
        "client_id": payload.client_id,
        "api_key_enc": _enc(payload.api_key),
        "api_secret_enc": _enc(payload.api_secret),
        "access_token_enc": _enc(payload.access_token) if payload.access_token else None,
        "status": "CONNECTED",
        "connected_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.brokers.update_one(
        {"user_id": user["id"], "broker_id": payload.broker_id},
        {"$set": doc},
        upsert=True,
    )
    return {
        "broker_id": payload.broker_id,
        "broker_name": broker["name"],
        "status": "CONNECTED",
        "client_id": payload.client_id,
        "connected_at": doc["connected_at"],
    }


@router.delete("/{broker_id}")
async def disconnect(broker_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    res = await db.brokers.delete_one({"user_id": user["id"], "broker_id": broker_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Broker not connected")
    return {"ok": True}

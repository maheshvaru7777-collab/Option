"""Risk management settings."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from database import get_db, get_current_user

router = APIRouter(prefix="/api/risk", tags=["risk"])


class RiskSettings(BaseModel):
    daily_loss_limit: float = Field(default=5000.0, ge=0)
    max_trades_per_day: int = Field(default=10, ge=1, le=200)
    max_position_size: float = Field(default=100000.0, ge=0)
    max_capital_per_trade_pct: float = Field(default=10.0, ge=0, le=100)
    auto_square_off_time: str = Field(default="15:15")
    kill_switch_enabled: bool = False
    trade_cooldown_sec: int = Field(default=30, ge=0, le=3600)


@router.get("/settings")
async def get_settings(user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await db.risk_settings.find_one(
        {"user_id": user["id"]}, {"_id": 0, "user_id": 0}
    )
    if not doc:
        # default
        defaults = RiskSettings().model_dump()
        defaults["user_id"] = user["id"]
        defaults["updated_at"] = datetime.now(timezone.utc).isoformat()
        await db.risk_settings.insert_one(defaults.copy())
        defaults.pop("user_id", None)
        return defaults
    return doc


@router.post("/settings")
async def save_settings(payload: RiskSettings, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = payload.model_dump()
    doc["user_id"] = user["id"]
    doc["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.risk_settings.update_one(
        {"user_id": user["id"]}, {"$set": doc}, upsert=True
    )
    doc.pop("user_id", None)
    return doc


@router.post("/kill-switch")
async def kill_switch(user: dict = Depends(get_current_user)):
    """Emergency kill switch — disables all active strategies."""
    db = get_db()
    await db.strategies.update_many(
        {"user_id": user["id"], "is_active": True},
        {"$set": {"is_active": False}}
    )
    await db.risk_settings.update_one(
        {"user_id": user["id"]},
        {"$set": {"kill_switch_enabled": True, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return {"ok": True, "message": "All strategies disabled. Kill switch activated."}

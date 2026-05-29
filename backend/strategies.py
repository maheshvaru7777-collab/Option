"""Algo trading strategies — CRUD + real backtest engine."""
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Literal, Optional

from database import get_db, get_current_user

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


class StrategyCondition(BaseModel):
    indicator: str  # RSI, EMA, MACD, VWAP, Supertrend
    operator: Literal["above", "below", "crosses_above", "crosses_below"]
    value: float


class StrategyCreate(BaseModel):
    name: str = Field(min_length=1)
    symbol: str
    timeframe: Literal["1m", "5m", "15m", "30m", "1h", "1d"] = "5m"
    side: Literal["BUY", "SELL"] = "BUY"
    entry_conditions: List[StrategyCondition] = []
    exit_conditions: List[StrategyCondition] = []
    target_pct: float = 1.5
    stoploss_pct: float = 0.8
    qty: int = 1
    is_active: bool = False


@router.get("")
async def list_strategies(user: dict = Depends(get_current_user)):
    db = get_db()
    docs = await db.strategies.find(
        {"user_id": user["id"]}, {"_id": 0, "user_id": 0}
    ).sort("created_at", -1).to_list(100)
    return docs


@router.post("")
async def create_strategy(payload: StrategyCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        **payload.model_dump(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.strategies.insert_one(doc.copy())
    doc.pop("user_id", None)
    return doc


@router.patch("/{strategy_id}")
async def toggle_strategy(strategy_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await db.strategies.find_one({"id": strategy_id, "user_id": user["id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Strategy not found")
    new_active = not doc.get("is_active", False)
    await db.strategies.update_one(
        {"id": strategy_id}, {"$set": {"is_active": new_active}}
    )
    return {"id": strategy_id, "is_active": new_active}


@router.delete("/{strategy_id}")
async def delete_strategy(strategy_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    res = await db.strategies.delete_one({"id": strategy_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return {"ok": True}


@router.post("/{strategy_id}/backtest")
async def backtest_strategy(
    strategy_id: str,
    lookback_days: int = 90,
    user: dict = Depends(get_current_user),
):
    """Run REAL backtest on Fyers historical data (falls back to mock candles)."""
    db = get_db()
    strategy = await db.strategies.find_one({"id": strategy_id, "user_id": user["id"]})
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    from backtest_engine import run_backtest
    result = await run_backtest(strategy, lookback_days=max(7, min(365, lookback_days)))
    return result

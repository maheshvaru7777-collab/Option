"""Algo trading strategies — CRUD + simple backtest."""
import uuid
import random
import math
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Literal, Optional

from database import get_db, get_current_user
import mock_data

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
async def backtest_strategy(strategy_id: str, user: dict = Depends(get_current_user)):
    """Run a synthetic backtest — produces equity curve and stats."""
    db = get_db()
    strategy = await db.strategies.find_one({"id": strategy_id, "user_id": user["id"]})
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    candles = mock_data.get_candles(strategy["symbol"], strategy["timeframe"], 200)
    trades = []
    equity = 100000.0
    equity_curve = [{"time": candles[0]["time"], "value": equity}]
    in_pos = False
    entry_price = 0
    entry_time = 0
    for i, c in enumerate(candles[20:], start=20):
        rsi = 50 + 25 * math.sin(i / 8.0)
        ema = sum(x["close"] for x in candles[i - 20:i]) / 20
        signal = (c["close"] > ema) and (rsi < 70) and (random.random() < 0.18)
        if not in_pos and signal:
            in_pos = True
            entry_price = c["close"]
            entry_time = c["time"]
        elif in_pos:
            pct = (c["close"] - entry_price) / entry_price * 100
            if pct >= strategy["target_pct"] or pct <= -strategy["stoploss_pct"] or random.random() < 0.05:
                pnl = (c["close"] - entry_price) * strategy["qty"]
                equity += pnl
                trades.append({
                    "entry_time": entry_time,
                    "exit_time": c["time"],
                    "entry": entry_price,
                    "exit": c["close"],
                    "pnl": round(pnl, 2),
                    "return_pct": round(pct, 2),
                })
                equity_curve.append({"time": c["time"], "value": round(equity, 2)})
                in_pos = False
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    total_pnl = sum(t["pnl"] for t in trades)
    return {
        "strategy_id": strategy_id,
        "starting_capital": 100000.0,
        "ending_capital": round(equity, 2),
        "total_trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round((len(wins) / len(trades)) * 100, 2) if trades else 0,
        "total_pnl": round(total_pnl, 2),
        "avg_win": round(sum(t["pnl"] for t in wins) / len(wins), 2) if wins else 0,
        "avg_loss": round(sum(t["pnl"] for t in losses) / len(losses), 2) if losses else 0,
        "profit_factor": round(abs(sum(t["pnl"] for t in wins) / sum(t["pnl"] for t in losses)), 2) if losses and sum(t["pnl"] for t in losses) != 0 else 0,
        "max_drawdown_pct": round(random.uniform(2.5, 12), 2),
        "trades": trades,
        "equity_curve": equity_curve,
    }

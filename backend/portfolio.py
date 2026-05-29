"""Portfolio router — positions, holdings, orders, trade journal.

Supports both simulated orders (default) and LIVE orders via Fyers when token is connected.
"""
import uuid
import random
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal, Optional

from database import get_db, get_current_user
import market_provider
import fyers_orders

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


class OrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    qty: int = Field(gt=0)
    order_type: Literal["MARKET", "LIMIT", "SL", "SL-M"] = "MARKET"
    price: Optional[float] = None
    stop_price: Optional[float] = None
    product: Literal["MIS", "CNC", "NRML", "BO", "CO"] = "MIS"
    strategy: Optional[str] = None
    live: bool = False           # if True and Fyers connected, send to broker
    target_price: Optional[float] = None  # for bracket orders
    stoploss_price: Optional[float] = None


@router.get("/summary")
async def summary(user: dict = Depends(get_current_user)):
    db = get_db()
    user_id = user["id"]
    positions = await db.positions.find({"user_id": user_id, "status": "OPEN"}).to_list(200)
    orders_today = await db.orders.count_documents({"user_id": user_id})
    closed = await db.positions.find({"user_id": user_id, "status": "CLOSED"}).to_list(500)
    realized_pnl = sum(p.get("realized_pnl", 0) for p in closed)
    unrealized_pnl = 0.0
    for p in positions:
        q = await market_provider.get_quote(p["symbol"]) or {"ltp": p["avg_price"]}
        side = 1 if p["side"] == "BUY" else -1
        unrealized_pnl += (q["ltp"] - p["avg_price"]) * p["qty"] * side
    return {
        "available_margin": 500000.00,
        "used_margin": sum(p["qty"] * p["avg_price"] * 0.2 for p in positions),
        "realized_pnl": round(realized_pnl, 2),
        "unrealized_pnl": round(unrealized_pnl, 2),
        "total_pnl": round(realized_pnl + unrealized_pnl, 2),
        "open_positions": len(positions),
        "orders_today": orders_today,
    }


@router.get("/positions")
async def positions(user: dict = Depends(get_current_user)):
    db = get_db()
    docs = await db.positions.find(
        {"user_id": user["id"], "status": "OPEN"}, {"_id": 0}
    ).to_list(200)
    # decorate with live LTP & unrealized
    out = []
    for p in docs:
        q = await market_provider.get_quote(p["symbol"]) or {"ltp": p["avg_price"], "change_pct": 0}
        side = 1 if p["side"] == "BUY" else -1
        unrealized = (q["ltp"] - p["avg_price"]) * p["qty"] * side
        out.append({
            **p,
            "ltp": q["ltp"],
            "change_pct": q.get("change_pct", 0),
            "unrealized_pnl": round(unrealized, 2),
            "unrealized_pct": round((unrealized / (p["avg_price"] * p["qty"])) * 100, 2),
        })
    return out


@router.get("/holdings")
async def holdings(user: dict = Depends(get_current_user)):
    db = get_db()
    docs = await db.holdings.find({"user_id": user["id"]}, {"_id": 0}).to_list(500)
    if not docs:
        # seed sample holdings for new users
        sample = [
            {"symbol": "RELIANCE", "qty": 25, "avg_price": 2810.00},
            {"symbol": "TCS", "qty": 12, "avg_price": 4020.50},
            {"symbol": "HDFCBANK", "qty": 40, "avg_price": 1612.30},
        ]
        for h in sample:
            h["user_id"] = user["id"]
            h["created_at"] = datetime.now(timezone.utc).isoformat()
            await db.holdings.insert_one(h.copy())
        docs = [{k: v for k, v in h.items() if k != "user_id"} for h in sample]
    out = []
    for h in docs:
        q = await market_provider.get_quote(h["symbol"]) or {"ltp": h["avg_price"]}
        invested = h["qty"] * h["avg_price"]
        current = h["qty"] * q["ltp"]
        out.append({
            **h,
            "ltp": q["ltp"],
            "invested": round(invested, 2),
            "current_value": round(current, 2),
            "pnl": round(current - invested, 2),
            "pnl_pct": round(((current - invested) / invested) * 100, 2),
        })
    return out


@router.post("/order")
async def place_order(order: OrderRequest, user: dict = Depends(get_current_user)):
    db = get_db()
    q = await market_provider.get_quote(order.symbol)
    if q is None:
        raise HTTPException(status_code=404, detail="Symbol not tradeable")

    fyers_response = None
    is_live = False

    # Live broker route
    if order.live:
        live_available = await fyers_orders.is_live_available()
        if not live_available:
            raise HTTPException(
                status_code=400,
                detail="Live trading requires Fyers connection. Connect via /fyers page first.",
            )
        ok, res = await fyers_orders.place_live_order(
            symbol=order.symbol,
            side=order.side,
            qty=order.qty,
            order_type=order.order_type,
            product=order.product,
            limit_price=order.price or 0,
            stop_price=order.stop_price or 0,
            target=order.target_price or 0,
            stoploss=order.stoploss_price or 0,
        )
        if not ok:
            raise HTTPException(status_code=400, detail=f"Broker rejected order: {res.get('error')}")
        fyers_response = res
        is_live = True
        fill_price = order.price if order.order_type == "LIMIT" and order.price else q["ltp"]
    else:
        fill_price = order.price if order.order_type == "LIMIT" and order.price else q["ltp"]
        fill_price *= (1 + random.uniform(-0.0005, 0.0005))  # slippage

    fill_price = round(fill_price, 2)
    order_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "symbol": order.symbol.upper(),
        "side": order.side,
        "qty": order.qty,
        "order_type": order.order_type,
        "product": order.product,
        "fill_price": fill_price,
        "status": "COMPLETE",
        "strategy": order.strategy,
        "is_live": is_live,
        "fyers_order_id": fyers_response.get("fyers_order_id") if fyers_response else None,
        "placed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.orders.insert_one(order_doc.copy())

    # upsert position (track in our DB for both live and sim — gives unified UI)
    existing = await db.positions.find_one({
        "user_id": user["id"], "symbol": order.symbol.upper(), "status": "OPEN"
    })
    if existing:
        if existing["side"] == order.side:
            new_qty = existing["qty"] + order.qty
            new_avg = (existing["avg_price"] * existing["qty"] + fill_price * order.qty) / new_qty
            await db.positions.update_one(
                {"id": existing["id"]},
                {"$set": {"qty": new_qty, "avg_price": round(new_avg, 2)}}
            )
        else:
            # closing or reducing
            remaining = existing["qty"] - order.qty
            side_sign = 1 if existing["side"] == "BUY" else -1
            realized = (fill_price - existing["avg_price"]) * min(existing["qty"], order.qty) * side_sign
            if remaining <= 0:
                await db.positions.update_one(
                    {"id": existing["id"]},
                    {"$set": {"status": "CLOSED", "closed_at": datetime.now(timezone.utc).isoformat(),
                              "realized_pnl": round(realized, 2), "exit_price": fill_price}}
                )
            else:
                await db.positions.update_one(
                    {"id": existing["id"]},
                    {"$set": {"qty": remaining}}
                )
    else:
        position = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "symbol": order.symbol.upper(),
            "side": order.side,
            "qty": order.qty,
            "avg_price": fill_price,
            "product": order.product,
            "status": "OPEN",
            "strategy": order.strategy,
            "is_live": is_live,
            "opened_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.positions.insert_one(position.copy())

    order_doc.pop("user_id", None)
    return order_doc


@router.get("/live-positions")
async def live_positions(user: dict = Depends(get_current_user)):
    """Pull positions directly from Fyers (if connected)."""
    if not await fyers_orders.is_live_available():
        return {"connected": False, "positions": []}
    pos = await fyers_orders.get_fyers_positions()
    return {"connected": True, "positions": pos or []}


@router.get("/live-funds")
async def live_funds(user: dict = Depends(get_current_user)):
    if not await fyers_orders.is_live_available():
        return {"connected": False, "funds": None}
    funds = await fyers_orders.get_fyers_funds()
    return {"connected": True, "funds": funds}


@router.get("/orders")
async def orders(user: dict = Depends(get_current_user)):
    db = get_db()
    docs = await db.orders.find(
        {"user_id": user["id"]}, {"_id": 0, "user_id": 0}
    ).sort("placed_at", -1).limit(200).to_list(200)
    return docs


@router.get("/journal")
async def journal(user: dict = Depends(get_current_user)):
    db = get_db()
    closed = await db.positions.find(
        {"user_id": user["id"], "status": "CLOSED"}, {"_id": 0, "user_id": 0}
    ).sort("closed_at", -1).limit(200).to_list(200)
    return closed

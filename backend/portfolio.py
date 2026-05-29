"""Portfolio router — positions, holdings, orders, trade journal."""
import uuid
import random
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal, Optional

from database import get_db, get_current_user
import market_provider

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


class OrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    qty: int = Field(gt=0)
    order_type: Literal["MARKET", "LIMIT", "SL", "SL-M"] = "MARKET"
    price: Optional[float] = None
    product: Literal["MIS", "CNC", "NRML"] = "MIS"
    strategy: Optional[str] = None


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
        "placed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.orders.insert_one(order_doc.copy())

    # upsert position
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
            "opened_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.positions.insert_one(position.copy())

    order_doc.pop("user_id", None)
    return order_doc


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

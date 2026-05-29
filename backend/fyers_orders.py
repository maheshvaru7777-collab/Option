"""Live order placement via Fyers API v3. Falls back to simulated when not connected."""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple

from fyers_client import fyers_service, to_fyers_symbol, _executor

logger = logging.getLogger("fyers_orders")


# Fyers order type codes
FYERS_TYPE_MAP = {
    "LIMIT": 1,
    "MARKET": 2,
    "SL": 3,        # stop-loss with trigger
    "SL-M": 4,      # stop-loss market with trigger
}

# Fyers side codes
FYERS_SIDE_MAP = {"BUY": 1, "SELL": -1}

# Fyers productType — map our internal to Fyers
FYERS_PRODUCT_MAP = {
    "MIS": "INTRADAY",
    "CNC": "CNC",
    "NRML": "MARGIN",
    "BO": "BO",
    "CO": "CO",
}


def get_fyers_product(internal: str) -> str:
    return FYERS_PRODUCT_MAP.get(internal.upper(), "INTRADAY")


async def is_live_available() -> bool:
    """Check if Fyers client is ready for live trading."""
    client = await fyers_service.get_client()
    return client is not None


async def place_live_order(
    symbol: str,
    side: str,
    qty: int,
    order_type: str = "MARKET",
    product: str = "MIS",
    limit_price: float = 0,
    stop_price: float = 0,
    target: float = 0,        # for bracket orders
    stoploss: float = 0,      # for bracket orders
    validity: str = "DAY",
) -> Tuple[bool, dict]:
    """Place an order via Fyers. Returns (ok, response_dict)."""
    client = await fyers_service.get_client()
    if client is None:
        return False, {"error": "Fyers not connected. Set access token first."}

    fy_symbol = to_fyers_symbol(symbol)
    fy_type = FYERS_TYPE_MAP.get(order_type.upper(), 2)
    fy_side = FYERS_SIDE_MAP.get(side.upper(), 1)
    fy_product = get_fyers_product(product)

    data = {
        "symbol": fy_symbol,
        "qty": qty,
        "type": fy_type,
        "side": fy_side,
        "productType": fy_product,
        "limitPrice": float(limit_price) if fy_type == 1 else 0,
        "stopPrice": float(stop_price) if fy_type in (3, 4) else 0,
        "validity": validity,
        "disclosedQty": 0,
        "offlineOrder": False,
        "stopLoss": float(stoploss) if fy_product == "BO" else 0,
        "takeProfit": float(target) if fy_product == "BO" else 0,
    }

    loop = asyncio.get_event_loop()
    try:
        res = await loop.run_in_executor(_executor, lambda: client.place_order(data))
    except Exception as exc:
        logger.warning(f"Fyers place_order exception: {exc}")
        return False, {"error": str(exc)[:200]}

    if not isinstance(res, dict):
        return False, {"error": "Invalid Fyers response", "raw": str(res)[:200]}
    if res.get("s") != "ok":
        return False, {"error": res.get("message", "Order rejected"), "code": res.get("code"), "raw": res}

    return True, {
        "fyers_order_id": res.get("id") or res.get("order_id") or res.get("orderId"),
        "raw": res,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }


async def get_fyers_positions() -> Optional[list]:
    client = await fyers_service.get_client()
    if client is None:
        return None
    loop = asyncio.get_event_loop()
    try:
        res = await loop.run_in_executor(_executor, client.positions)
        if isinstance(res, dict) and res.get("s") == "ok":
            return res.get("netPositions") or res.get("net_positions") or []
    except Exception as exc:
        logger.warning(f"Fyers positions exception: {exc}")
    return None


async def get_fyers_orderbook() -> Optional[list]:
    client = await fyers_service.get_client()
    if client is None:
        return None
    loop = asyncio.get_event_loop()
    try:
        res = await loop.run_in_executor(_executor, client.orderbook)
        if isinstance(res, dict) and res.get("s") == "ok":
            return res.get("orderBook") or []
    except Exception as exc:
        logger.warning(f"Fyers orderbook exception: {exc}")
    return None


async def get_fyers_funds() -> Optional[dict]:
    client = await fyers_service.get_client()
    if client is None:
        return None
    loop = asyncio.get_event_loop()
    try:
        res = await loop.run_in_executor(_executor, client.funds)
        if isinstance(res, dict) and res.get("s") == "ok":
            return res.get("fund_limit") or res
    except Exception as exc:
        logger.warning(f"Fyers funds exception: {exc}")
    return None

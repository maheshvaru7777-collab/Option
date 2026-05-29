"""Market data router — provides indices, watchlist, option chain, candles, scanners.

Uses market_provider which prefers Fyers live data, falls back to mock.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from database import get_current_user
import market_provider

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/status")
async def market_status(_user: dict = Depends(get_current_user)):
    return await market_provider.get_market_status()


@router.get("/indices")
async def indices(_user: dict = Depends(get_current_user)):
    return await market_provider.get_indices()


@router.get("/watchlist")
async def watchlist(_user: dict = Depends(get_current_user)):
    return await market_provider.get_watchlist()


@router.get("/quote/{symbol}")
async def quote(symbol: str, _user: dict = Depends(get_current_user)):
    q = await market_provider.get_quote(symbol)
    if q is None:
        raise HTTPException(status_code=404, detail="Symbol not found")
    return q


@router.get("/candles/{symbol}")
async def candles(
    symbol: str,
    timeframe: str = Query("5m"),
    count: int = Query(200, ge=50, le=500),
    _user: dict = Depends(get_current_user),
):
    candles_data = await market_provider.get_candles(symbol, timeframe, count)
    return {
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "candles": candles_data,
    }


@router.get("/option-chain")
async def option_chain(
    symbol: str = Query("NIFTY"),
    expiry: str = Query(None),
    _user: dict = Depends(get_current_user),
):
    return await market_provider.get_option_chain(symbol, expiry)


@router.get("/sectors")
async def sectors(_user: dict = Depends(get_current_user)):
    return await market_provider.get_sectors()


@router.get("/scanner/{scanner_type}")
async def scanner(scanner_type: str, _user: dict = Depends(get_current_user)):
    valid = ["breakout", "breakdown", "oi_spike", "volume_spike", "momentum", "smart_money"]
    if scanner_type not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid scanner. Must be one of {valid}")
    results = await market_provider.get_scanner(scanner_type)
    return {
        "scanner": scanner_type,
        "results": results,
    }

"""Market data router — provides indices, watchlist, option chain, candles, scanners."""
from fastapi import APIRouter, Depends, HTTPException, Query
from database import get_current_user
import mock_data

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/status")
async def market_status(_user: dict = Depends(get_current_user)):
    return mock_data.get_market_status()


@router.get("/indices")
async def indices(_user: dict = Depends(get_current_user)):
    return mock_data.get_indices()


@router.get("/watchlist")
async def watchlist(_user: dict = Depends(get_current_user)):
    return mock_data.get_watchlist()


@router.get("/quote/{symbol}")
async def quote(symbol: str, _user: dict = Depends(get_current_user)):
    q = mock_data.get_quote(symbol)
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
    return {
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "candles": mock_data.get_candles(symbol, timeframe, count),
    }


@router.get("/option-chain")
async def option_chain(
    symbol: str = Query("NIFTY"),
    expiry: str = Query(None),
    _user: dict = Depends(get_current_user),
):
    return mock_data.get_option_chain(symbol, expiry)


@router.get("/sectors")
async def sectors(_user: dict = Depends(get_current_user)):
    return mock_data.get_sectors()


@router.get("/scanner/{scanner_type}")
async def scanner(scanner_type: str, _user: dict = Depends(get_current_user)):
    valid = ["breakout", "breakdown", "oi_spike", "volume_spike", "momentum", "smart_money"]
    if scanner_type not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid scanner. Must be one of {valid}")
    return {
        "scanner": scanner_type,
        "results": mock_data.get_scanner(scanner_type),
    }

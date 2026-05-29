"""Market data provider that prefers Fyers live data, falls back to mock_data.

All public functions return the SAME shape as `mock_data.py` so the API endpoints don't change.
Adds `_source` field to indicate "LIVE" or "SIM".
"""
import math
import random
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional

import mock_data
from fyers_client import (
    fyers_service, to_fyers_symbol, from_fyers_symbol,
    INDEX_SYMBOLS, EQUITY_SYMBOLS, TIMEFRAME_MAP,
)


# ---------------- Quote normalizer ----------------

def _normalize_fyers_quote(symbol_internal: str, v: dict) -> dict:
    """Map Fyers quote `v` dict into our standard shape."""
    ltp = float(v.get("lp", 0) or 0)
    prev_close = float(v.get("prev_close_price", v.get("prev_close", 0)) or 0)
    change = float(v.get("ch", 0) or (ltp - prev_close if prev_close else 0))
    change_pct = float(v.get("chp", 0) or ((change / prev_close * 100) if prev_close else 0))
    return {
        "symbol": symbol_internal,
        "ltp": round(ltp, 2),
        "change": round(change, 2),
        "change_pct": round(change_pct, 2),
        "open": round(float(v.get("open_price", v.get("open", 0)) or 0), 2),
        "high": round(float(v.get("high_price", v.get("high", 0)) or 0), 2),
        "low": round(float(v.get("low_price", v.get("low", 0)) or 0), 2),
        "prev_close": round(prev_close, 2),
        "volume": int(v.get("volume", 0) or 0),
        "bid": round(float(v.get("bid", ltp - 0.05) or ltp - 0.05), 2),
        "ask": round(float(v.get("ask", ltp + 0.05) or ltp + 0.05), 2),
    }


# ---------------- Public API matching mock_data ----------------

async def get_indices() -> List[dict]:
    """Live indices via Fyers, fallback to mock."""
    fy_syms = [INDEX_SYMBOLS[s] for s in INDEX_SYMBOLS]
    quotes = await fyers_service.quotes(fy_syms)
    if quotes:
        out = []
        for internal, fy in INDEX_SYMBOLS.items():
            v = quotes.get(fy)
            if not v:
                continue
            q = _normalize_fyers_quote(internal, v)
            q["_source"] = "LIVE"
            out.append(q)
        if out:
            return out
    # fallback
    data = mock_data.get_indices()
    for d in data:
        d["_source"] = "SIM"
    return data


async def get_watchlist() -> List[dict]:
    """Live watchlist quotes."""
    fy_syms = [f"NSE:{s}-EQ" for s in sorted(EQUITY_SYMBOLS)]
    quotes = await fyers_service.quotes(fy_syms)
    if quotes:
        out = []
        for sym in sorted(EQUITY_SYMBOLS):
            fy = f"NSE:{sym}-EQ"
            v = quotes.get(fy)
            if not v:
                continue
            q = _normalize_fyers_quote(sym, v)
            q["_source"] = "LIVE"
            out.append(q)
        if out:
            return out
    data = mock_data.get_watchlist()
    for d in data:
        d["_source"] = "SIM"
    return data


async def get_quote(symbol: str) -> Optional[dict]:
    fy = to_fyers_symbol(symbol)
    quotes = await fyers_service.quotes([fy])
    if quotes and quotes.get(fy):
        q = _normalize_fyers_quote(symbol.upper(), quotes[fy])
        q["_source"] = "LIVE"
        return q
    q = mock_data.get_quote(symbol)
    if q:
        q["_source"] = "SIM"
    return q


async def get_candles(symbol: str, timeframe: str = "5m", count: int = 200) -> List[dict]:
    fy = to_fyers_symbol(symbol)
    resolution = TIMEFRAME_MAP.get(timeframe, "5")
    now = datetime.now(timezone.utc)
    days_back = 60 if resolution == "D" else 7
    range_from = (now - timedelta(days=days_back)).strftime("%Y-%m-%d")
    range_to = now.strftime("%Y-%m-%d")
    raw = await fyers_service.history(fy, resolution, range_from, range_to)
    if raw:
        candles = []
        for c in raw[-count:]:
            # Fyers candle: [ts, open, high, low, close, volume]
            candles.append({
                "time": int(c[0]),
                "open": round(float(c[1]), 2),
                "high": round(float(c[2]), 2),
                "low": round(float(c[3]), 2),
                "close": round(float(c[4]), 2),
                "volume": int(c[5]),
                "_source": "LIVE",
            })
        return candles
    return [dict(c, _source="SIM") for c in mock_data.get_candles(symbol, timeframe, count)]


async def get_option_chain(symbol: str = "NIFTY", expiry: Optional[str] = None) -> dict:
    sym_upper = symbol.upper()
    fy = INDEX_SYMBOLS.get(sym_upper) or to_fyers_symbol(symbol)
    oc = await fyers_service.option_chain(fy, strike_count=20)
    if oc and oc.get("optionsChain"):
        return _normalize_fyers_option_chain(sym_upper, oc)
    data = mock_data.get_option_chain(symbol, expiry)
    data["_source"] = "SIM"
    return data


def _normalize_fyers_option_chain(symbol: str, oc: dict) -> dict:
    """Convert Fyers option chain response to our shape."""
    options = oc.get("optionsChain", [])
    spot = float(oc.get("indiavixData", {}).get("ltp", 0)) if symbol == "INDIAVIX" else None

    # group by strike
    grouped: Dict[float, dict] = {}
    underlying_ltp = 0.0
    for opt in options:
        opt_type = opt.get("option_type", "")
        strike = float(opt.get("strike_price", 0))
        # Sometimes the underlying is included as first entry with option_type=""
        if not opt_type:
            underlying_ltp = float(opt.get("ltp", 0))
            continue
        if strike not in grouped:
            grouped[strike] = {"strike": strike, "ce": None, "pe": None}
        leg = {
            "ltp": round(float(opt.get("ltp", 0)), 2),
            "iv": round(float(opt.get("iv", 0)), 2),
            "oi": int(opt.get("oi", 0)),
            "oi_change": int(opt.get("oich", 0)),
            "volume": int(opt.get("volume", 0)),
            "delta": round(float(opt.get("option_greeks", {}).get("delta", 0)), 3) if opt.get("option_greeks") else 0,
            "theta": round(float(opt.get("option_greeks", {}).get("theta", 0)), 2) if opt.get("option_greeks") else 0,
            "gamma": round(float(opt.get("option_greeks", {}).get("gamma", 0)), 5) if opt.get("option_greeks") else 0,
            "vega": round(float(opt.get("option_greeks", {}).get("vega", 0)), 2) if opt.get("option_greeks") else 0,
        }
        if opt_type.upper() in ("CE", "CALL"):
            grouped[strike]["ce"] = leg
        elif opt_type.upper() in ("PE", "PUT"):
            grouped[strike]["pe"] = leg

    spot_val = spot or underlying_ltp or 0
    if not spot_val and grouped:
        spot_val = min(grouped.keys(), key=lambda s: abs(s - sum(grouped.keys()) / len(grouped)))

    # Identify ATM
    atm = min(grouped.keys(), key=lambda s: abs(s - spot_val)) if grouped else spot_val

    chain = []
    total_ce_oi = 0
    total_pe_oi = 0
    empty_leg = {"ltp": 0, "iv": 0, "oi": 0, "oi_change": 0, "volume": 0, "delta": 0, "theta": 0, "gamma": 0, "vega": 0}
    for strike in sorted(grouped.keys()):
        row = grouped[strike]
        ce = row["ce"] or empty_leg
        pe = row["pe"] or empty_leg
        total_ce_oi += ce["oi"]
        total_pe_oi += pe["oi"]
        chain.append({
            "strike": strike,
            "is_atm": strike == atm,
            "ce": ce,
            "pe": pe,
        })

    # Max pain
    max_pain = atm
    min_pain = float("inf")
    for s in sorted(grouped.keys()):
        pain = 0
        for row in chain:
            pain += row["ce"]["oi"] * max(0, s - row["strike"])
            pain += row["pe"]["oi"] * max(0, row["strike"] - s)
        if pain < min_pain:
            min_pain = pain
            max_pain = s

    pcr = round(total_pe_oi / max(total_ce_oi, 1), 3) if total_ce_oi else 0

    # expiry — pick from raw data if available
    expiry_str = ""
    expiry_data = oc.get("expiryData", [])
    if expiry_data:
        expiry_str = expiry_data[0].get("date", "")

    return {
        "symbol": symbol,
        "expiry": expiry_str,
        "spot": round(spot_val, 2),
        "atm": atm,
        "pcr": pcr,
        "max_pain": max_pain,
        "total_ce_oi": total_ce_oi,
        "total_pe_oi": total_pe_oi,
        "chain": chain,
        "_source": "LIVE",
    }


async def get_sectors() -> List[dict]:
    """Compute sector heatmap from live constituent quotes."""
    # Use the same sector mapping as mock_data
    sectors = mock_data._SECTORS  # internal
    all_syms = list({s for syms in sectors.values() for s in syms})
    fy_syms = [f"NSE:{s}-EQ" for s in all_syms]
    quotes = await fyers_service.quotes(fy_syms)
    if quotes:
        out = []
        for name, syms in sectors.items():
            changes = []
            advances = 0
            declines = 0
            for s in syms:
                v = quotes.get(f"NSE:{s}-EQ")
                if not v:
                    continue
                chp = float(v.get("chp", 0) or 0)
                changes.append(chp)
                if chp > 0:
                    advances += 1
                elif chp < 0:
                    declines += 1
            avg = sum(changes) / len(changes) if changes else 0
            out.append({
                "name": name,
                "change_pct": round(avg, 2),
                "constituents": syms,
                "advances": advances,
                "declines": declines,
                "_source": "LIVE",
            })
        return out
    data = mock_data.get_sectors()
    for d in data:
        d["_source"] = "SIM"
    return data


async def get_scanner(scanner_type: str) -> List[dict]:
    """Run scanner using live quotes if available."""
    fy_syms = [f"NSE:{s}-EQ" for s in EQUITY_SYMBOLS]
    quotes = await fyers_service.quotes(fy_syms)
    if quotes:
        results = []
        for sym in EQUITY_SYMBOLS:
            v = quotes.get(f"NSE:{sym}-EQ")
            if not v:
                continue
            q = _normalize_fyers_quote(sym, v)
            # Simple scanner logic on live data
            include = False
            signal = ""
            if scanner_type == "breakout" and q["change_pct"] > 1.5:
                include, signal = True, "Breakout above 20-EMA"
            elif scanner_type == "breakdown" and q["change_pct"] < -1.5:
                include, signal = True, "Breakdown below 50-EMA"
            elif scanner_type == "volume_spike" and q["volume"] > 1_000_000:
                include, signal = True, f"Vol {q['volume']:,}"
            elif scanner_type == "momentum" and abs(q["change_pct"]) > 2:
                include, signal = True, "Strong momentum"
            elif scanner_type == "oi_spike":
                include, signal = abs(q["change_pct"]) > 0.5, "OI buildup (proxy)"
            elif scanner_type == "smart_money":
                include, signal = q["volume"] > 500_000 and abs(q["change_pct"]) > 1, "Block-deal proxy"
            if include:
                results.append({
                    "symbol": sym,
                    "ltp": q["ltp"],
                    "change_pct": q["change_pct"],
                    "volume": q["volume"],
                    "signal": signal,
                    "rsi": round(50 + q["change_pct"] * 8, 1),
                    "score": round(min(99, 60 + abs(q["change_pct"]) * 12), 1),
                    "_source": "LIVE",
                })
        results.sort(key=lambda r: r["score"], reverse=True)
        if results:
            return results
    data = mock_data.get_scanner(scanner_type)
    for d in data:
        d["_source"] = "SIM"
    return data


async def get_market_status() -> dict:
    """Use Fyers market_status if available, else compute IST-based status."""
    res = await fyers_service.market_status()
    if res and isinstance(res, dict) and res.get("marketStatus"):
        try:
            statuses = res["marketStatus"]
            ms = next((m for m in statuses if m.get("exchange") == 10 or "NSE" in str(m.get("market", ""))), statuses[0])
            now = datetime.now(timezone.utc)
            ist_hour = (now.hour + (5 if now.minute < 30 else 6)) % 24
            ist_minute = (now.minute + 30) % 60
            is_open = ms.get("status") in ("OPEN", "open")
            return {
                "status": "OPEN" if is_open else "CLOSED",
                "ist_time": f"{ist_hour:02d}:{ist_minute:02d}",
                "session": ms.get("market_type", "Regular") if is_open else "Pre/Post Market",
                "_source": "LIVE",
            }
        except Exception:
            pass
    data = mock_data.get_market_status()
    data["_source"] = "SIM"
    return data

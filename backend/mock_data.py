"""Mock data generator for Indian stock market — used for live data simulation."""
import random
import math
from datetime import datetime, timezone, timedelta
from typing import List, Dict


# Persistent base prices that drift over time (in-memory)
_BASE_PRICES: Dict[str, float] = {
    "NIFTY": 23850.55,
    "BANKNIFTY": 51420.30,
    "FINNIFTY": 23150.10,
    "SENSEX": 78650.20,
    "MIDCPNIFTY": 13280.45,
    "INDIAVIX": 14.22,
}

_STOCK_BASE: Dict[str, float] = {
    "RELIANCE": 2965.40,
    "TCS": 4180.60,
    "HDFCBANK": 1680.25,
    "INFY": 1875.10,
    "ICICIBANK": 1245.55,
    "BHARTIARTL": 1620.80,
    "SBIN": 815.30,
    "ITC": 462.75,
    "KOTAKBANK": 1755.40,
    "LT": 3625.90,
    "AXISBANK": 1185.65,
    "HINDUNILVR": 2480.20,
    "BAJFINANCE": 6985.50,
    "MARUTI": 12640.10,
    "SUNPHARMA": 1810.85,
    "ADANIENT": 2850.30,
    "TATAMOTORS": 970.45,
    "WIPRO": 565.20,
    "ULTRACEMCO": 11480.70,
    "HCLTECH": 1855.95,
}

_SECTORS = {
    "Nifty Bank": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK"],
    "Nifty IT": ["TCS", "INFY", "WIPRO", "HCLTECH"],
    "Nifty Auto": ["MARUTI", "TATAMOTORS"],
    "Nifty Energy": ["RELIANCE"],
    "Nifty FMCG": ["ITC", "HINDUNILVR"],
    "Nifty Pharma": ["SUNPHARMA"],
    "Nifty Metal": ["ADANIENT"],
    "Nifty Realty": ["LT", "ULTRACEMCO"],
}


def _drift(base: float, vol: float = 0.0008) -> float:
    """Random walk drift around a base price."""
    return base * (1 + random.gauss(0, vol))


def get_indices() -> List[dict]:
    """Returns live ticker strip for major indices."""
    out = []
    for symbol, base in _BASE_PRICES.items():
        new_price = _drift(base, vol=0.0006)
        change = new_price - base
        pct = (change / base) * 100
        _BASE_PRICES[symbol] = new_price  # drift forward slightly
        out.append({
            "symbol": symbol,
            "ltp": round(new_price, 2),
            "change": round(change, 2),
            "change_pct": round(pct, 2),
            "open": round(base * 0.998, 2),
            "high": round(new_price * 1.004, 2),
            "low": round(new_price * 0.996, 2),
        })
    return out


def get_watchlist() -> List[dict]:
    """Returns watchlist tape for major stocks."""
    out = []
    for symbol, base in _STOCK_BASE.items():
        new_price = _drift(base, vol=0.0012)
        change = new_price - base
        pct = (change / base) * 100
        _STOCK_BASE[symbol] = new_price
        vol = random.randint(120000, 9800000)
        out.append({
            "symbol": symbol,
            "ltp": round(new_price, 2),
            "change": round(change, 2),
            "change_pct": round(pct, 2),
            "volume": vol,
            "high": round(new_price * 1.008, 2),
            "low": round(new_price * 0.992, 2),
        })
    return out


def get_quote(symbol: str) -> dict:
    base = _BASE_PRICES.get(symbol.upper()) or _STOCK_BASE.get(symbol.upper())
    if base is None:
        return None
    new_price = _drift(base, vol=0.001)
    change = new_price - base
    return {
        "symbol": symbol.upper(),
        "ltp": round(new_price, 2),
        "change": round(change, 2),
        "change_pct": round((change / base) * 100, 2),
        "open": round(base * 0.998, 2),
        "high": round(new_price * 1.008, 2),
        "low": round(new_price * 0.992, 2),
        "prev_close": round(base, 2),
        "volume": random.randint(120000, 9800000),
        "bid": round(new_price - 0.05, 2),
        "ask": round(new_price + 0.05, 2),
    }


def get_candles(symbol: str, timeframe: str = "5m", count: int = 200) -> List[dict]:
    """Generate synthetic OHLC candles ending now."""
    tf_minutes = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "1d": 1440}.get(timeframe, 5)
    base = _BASE_PRICES.get(symbol.upper()) or _STOCK_BASE.get(symbol.upper()) or 1000.0
    now = datetime.now(timezone.utc)
    candles = []
    price = base * (1 - 0.01 * math.sin(now.hour))
    for i in range(count, 0, -1):
        ts = now - timedelta(minutes=tf_minutes * i)
        open_p = price
        close_p = price * (1 + random.gauss(0, 0.0015))
        high_p = max(open_p, close_p) * (1 + abs(random.gauss(0, 0.0008)))
        low_p = min(open_p, close_p) * (1 - abs(random.gauss(0, 0.0008)))
        vol = random.randint(50000, 800000)
        candles.append({
            "time": int(ts.timestamp()),
            "open": round(open_p, 2),
            "high": round(high_p, 2),
            "low": round(low_p, 2),
            "close": round(close_p, 2),
            "volume": vol,
        })
        price = close_p
    return candles


def get_option_chain(symbol: str = "NIFTY", expiry: str = None) -> dict:
    """Generate a realistic option chain with Greeks, OI, IV."""
    base = _BASE_PRICES.get(symbol.upper()) or 23850.0
    atm = round(base / 50) * 50  # nearest 50 strike for NIFTY
    if symbol.upper() == "BANKNIFTY":
        atm = round(base / 100) * 100
    strikes = []
    step = 100 if symbol.upper() == "BANKNIFTY" else 50
    for i in range(-10, 11):
        strikes.append(atm + i * step)

    if not expiry:
        # next thursday
        today = datetime.now(timezone.utc)
        days_ahead = (3 - today.weekday()) % 7 or 7
        expiry_dt = today + timedelta(days=days_ahead)
        expiry = expiry_dt.strftime("%d-%b-%Y").upper()

    chain = []
    total_ce_oi = 0
    total_pe_oi = 0
    for strike in strikes:
        moneyness = (base - strike) / base
        # CE
        ce_iv = max(8, 16 - abs(moneyness) * 40 + random.gauss(0, 1.2))
        ce_premium = max(0.5, (base - strike) + random.uniform(20, 180) * math.exp(-abs(moneyness) * 6))
        ce_oi = random.randint(50000, 9500000)
        ce_oi_change = random.randint(-500000, 500000)
        ce_delta = max(0.02, min(0.98, 0.5 + moneyness * 4))
        ce_theta = -round(random.uniform(2, 14), 2)
        ce_gamma = round(0.0008 + abs(moneyness) * 0.0002, 5)
        ce_vega = round(random.uniform(8, 28), 2)
        ce_volume = random.randint(10000, 2500000)
        # PE
        pe_iv = max(8, 16 - abs(moneyness) * 40 + random.gauss(0, 1.2))
        pe_premium = max(0.5, (strike - base) + random.uniform(20, 180) * math.exp(-abs(moneyness) * 6))
        pe_oi = random.randint(50000, 9500000)
        pe_oi_change = random.randint(-500000, 500000)
        pe_delta = -max(0.02, min(0.98, 0.5 - moneyness * 4))
        pe_theta = -round(random.uniform(2, 14), 2)
        pe_gamma = round(0.0008 + abs(moneyness) * 0.0002, 5)
        pe_vega = round(random.uniform(8, 28), 2)
        pe_volume = random.randint(10000, 2500000)

        total_ce_oi += ce_oi
        total_pe_oi += pe_oi

        chain.append({
            "strike": strike,
            "is_atm": strike == atm,
            "ce": {
                "ltp": round(ce_premium, 2),
                "iv": round(ce_iv, 2),
                "oi": ce_oi,
                "oi_change": ce_oi_change,
                "volume": ce_volume,
                "delta": round(ce_delta, 3),
                "theta": ce_theta,
                "gamma": ce_gamma,
                "vega": ce_vega,
            },
            "pe": {
                "ltp": round(pe_premium, 2),
                "iv": round(pe_iv, 2),
                "oi": pe_oi,
                "oi_change": pe_oi_change,
                "volume": pe_volume,
                "delta": round(pe_delta, 3),
                "theta": pe_theta,
                "gamma": pe_gamma,
                "vega": pe_vega,
            },
        })

    # Max Pain calc — strike where total option seller pain is minimum
    max_pain = atm
    min_pain_value = float("inf")
    for s in strikes:
        pain = 0
        for row in chain:
            ce = row["ce"]["oi"] * max(0, s - row["strike"])
            pe = row["pe"]["oi"] * max(0, row["strike"] - s)
            pain += ce + pe
        if pain < min_pain_value:
            min_pain_value = pain
            max_pain = s

    pcr = round(total_pe_oi / max(total_ce_oi, 1), 3)

    return {
        "symbol": symbol.upper(),
        "expiry": expiry,
        "spot": round(base, 2),
        "atm": atm,
        "pcr": pcr,
        "max_pain": max_pain,
        "total_ce_oi": total_ce_oi,
        "total_pe_oi": total_pe_oi,
        "chain": chain,
    }


def get_sectors() -> List[dict]:
    sectors = []
    for name, syms in _SECTORS.items():
        change = round(random.gauss(0, 0.85), 2)
        sectors.append({
            "name": name,
            "change_pct": change,
            "constituents": syms,
            "advances": sum(1 for _ in syms if random.random() > 0.4),
            "declines": sum(1 for _ in syms if random.random() < 0.45),
        })
    return sectors


def get_scanner(scanner_type: str) -> List[dict]:
    """Returns mock scanner results."""
    results = []
    sample = random.sample(list(_STOCK_BASE.keys()), k=min(10, len(_STOCK_BASE)))
    for sym in sample:
        base = _STOCK_BASE[sym]
        ltp = _drift(base, vol=0.005)
        change_pct = ((ltp - base) / base) * 100
        signal_map = {
            "breakout": "Breakout above 20-EMA",
            "breakdown": "Breakdown below 50-EMA",
            "oi_spike": "OI Buildup +35%",
            "volume_spike": "Volume 3.2x avg",
            "momentum": "RSI > 70",
            "smart_money": "Block deal detected",
        }
        results.append({
            "symbol": sym,
            "ltp": round(ltp, 2),
            "change_pct": round(change_pct, 2),
            "volume": random.randint(120000, 5800000),
            "signal": signal_map.get(scanner_type, "Pattern detected"),
            "rsi": round(random.uniform(28, 82), 1),
            "score": round(random.uniform(60, 98), 1),
        })
    results.sort(key=lambda r: r["score"], reverse=True)
    return results


def get_market_status() -> dict:
    now = datetime.now(timezone.utc)
    # IST = UTC+5:30
    ist_hour = (now.hour + 5) % 24
    ist_minute = (now.minute + 30) % 60
    if now.minute >= 30:
        ist_hour = (ist_hour + 1) % 24
    is_weekday = now.weekday() < 5
    is_open = is_weekday and (
        (ist_hour == 9 and ist_minute >= 15) or
        (10 <= ist_hour < 15) or
        (ist_hour == 15 and ist_minute < 30)
    )
    return {
        "status": "OPEN" if is_open else "CLOSED",
        "ist_time": f"{ist_hour:02d}:{ist_minute:02d}",
        "session": "Regular" if is_open else "Pre/Post Market",
    }

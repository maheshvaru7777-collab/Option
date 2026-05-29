"""Fyers API v3 client wrapper — handles auth, symbol mapping, quotes, history, option chain.

Falls back to mock data if Fyers token is missing or API call fails.
"""
import os
import time
import asyncio
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

from fyers_apiv3 import fyersModel

from database import get_db

logger = logging.getLogger("fyers")

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="fyers")
_cache: Dict[str, Dict[str, Any]] = {}  # {key: {data, expires_at}}


# ---------------- Symbol mapping ----------------

INDEX_SYMBOLS = {
    "NIFTY": "NSE:NIFTY50-INDEX",
    "BANKNIFTY": "NSE:NIFTYBANK-INDEX",
    "FINNIFTY": "NSE:FINNIFTY-INDEX",
    "MIDCPNIFTY": "NSE:MIDCPNIFTY-INDEX",
    "SENSEX": "BSE:SENSEX-INDEX",
    "INDIAVIX": "NSE:INDIAVIX-INDEX",
}

EQUITY_SYMBOLS = {
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "BHARTIARTL",
    "SBIN", "ITC", "KOTAKBANK", "LT", "AXISBANK", "HINDUNILVR",
    "BAJFINANCE", "MARUTI", "SUNPHARMA", "ADANIENT", "TATAMOTORS",
    "WIPRO", "ULTRACEMCO", "HCLTECH",
}

TIMEFRAME_MAP = {
    "1m": "1", "5m": "5", "15m": "15", "30m": "30", "1h": "60", "1d": "D",
}


def to_fyers_symbol(symbol: str) -> str:
    """Map internal symbol to Fyers format."""
    s = symbol.upper().strip()
    if s in INDEX_SYMBOLS:
        return INDEX_SYMBOLS[s]
    if s.startswith(("NSE:", "BSE:", "NFO:", "MCX:")):
        return s  # already formatted
    return f"NSE:{s}-EQ"


def from_fyers_symbol(fy_symbol: str) -> str:
    """Map Fyers symbol back to internal name."""
    for k, v in INDEX_SYMBOLS.items():
        if v == fy_symbol:
            return k
    if fy_symbol.startswith("NSE:") and fy_symbol.endswith("-EQ"):
        return fy_symbol[4:-3]
    return fy_symbol


# ---------------- Token management ----------------

class FyersService:
    """Singleton service. Token loaded lazily from DB, falls back to env."""

    def __init__(self):
        self._client: Optional[fyersModel.FyersModel] = None
        self._client_token: Optional[str] = None  # token used to build current client
        self._last_failure_at: float = 0
        self._failure_cooldown_sec = 30  # circuit breaker

    @property
    def app_id(self) -> str:
        return os.environ.get("FYERS_APP_ID", "")

    @property
    def secret_key(self) -> str:
        return os.environ.get("FYERS_SECRET_KEY", "")

    @property
    def redirect_uri(self) -> str:
        return os.environ.get("FYERS_REDIRECT_URI", "")

    async def get_token(self) -> Optional[str]:
        """Return current access token (DB first, then env)."""
        db = get_db()
        doc = await db.fyers_tokens.find_one({"key": "system"})
        if doc and doc.get("access_token"):
            return doc["access_token"]
        env_token = os.environ.get("FYERS_ACCESS_TOKEN", "").strip()
        return env_token or None

    async def save_token(self, access_token: str) -> dict:
        db = get_db()
        doc = {
            "key": "system",
            "access_token": access_token,
            "app_id": self.app_id,
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.fyers_tokens.update_one({"key": "system"}, {"$set": doc}, upsert=True)
        # invalidate cache, reset client and circuit breaker so next call retries immediately
        self._client = None
        self._client_token = None
        self._last_failure_at = 0
        _cache.clear()
        return {"saved": True, "app_id": self.app_id}

    async def clear_token(self) -> dict:
        db = get_db()
        await db.fyers_tokens.delete_one({"key": "system"})
        self._client = None
        self._client_token = None
        _cache.clear()
        return {"cleared": True}

    async def get_client(self) -> Optional[fyersModel.FyersModel]:
        """Get a working FyersModel client. Returns None if no token."""
        token = await self.get_token()
        if not token:
            return None
        if self._client and self._client_token == token:
            return self._client
        # build new client
        self._client = fyersModel.FyersModel(
            client_id=self.app_id,
            token=token,
            is_async=False,
            log_path="/tmp",
        )
        self._client_token = token
        return self._client

    def generate_auth_url(self) -> Optional[str]:
        """Build Fyers login URL the user can visit to generate auth_code."""
        if not (self.app_id and self.secret_key and self.redirect_uri):
            return None
        session = fyersModel.SessionModel(
            client_id=self.app_id,
            secret_key=self.secret_key,
            redirect_uri=self.redirect_uri,
            response_type="code",
            grant_type="authorization_code",
            state="algotrade",
        )
        return session.generate_authcode()

    async def exchange_auth_code(self, auth_code: str) -> dict:
        """Exchange auth_code for access_token."""
        loop = asyncio.get_event_loop()

        def _exchange():
            session = fyersModel.SessionModel(
                client_id=self.app_id,
                secret_key=self.secret_key,
                redirect_uri=self.redirect_uri,
                response_type="code",
                grant_type="authorization_code",
            )
            session.set_token(auth_code)
            return session.generate_token()

        result = await loop.run_in_executor(_executor, _exchange)
        if not result or "access_token" not in result:
            return {"ok": False, "error": result}
        await self.save_token(result["access_token"])
        return {"ok": True, "access_token": result["access_token"]}

    async def status(self) -> dict:
        token = await self.get_token()
        if not token:
            return {"connected": False, "app_id": self.app_id, "configured": bool(self.app_id and self.secret_key)}
        # Try a lightweight profile call
        client = await self.get_client()
        loop = asyncio.get_event_loop()
        try:
            res = await loop.run_in_executor(_executor, client.get_profile)
            ok = isinstance(res, dict) and res.get("s") == "ok"
            return {
                "connected": ok,
                "app_id": self.app_id,
                "configured": True,
                "profile": res.get("data") if ok else None,
                "error": None if ok else (res.get("message") if isinstance(res, dict) else str(res)),
            }
        except Exception as exc:
            return {"connected": False, "app_id": self.app_id, "configured": True, "error": str(exc)[:200]}

    def _is_circuit_open(self) -> bool:
        return (time.time() - self._last_failure_at) < self._failure_cooldown_sec

    def _record_failure(self):
        self._last_failure_at = time.time()

    # ---------------- Cached data calls ----------------

    async def _run(self, fn, *args, **kwargs):
        """Run sync Fyers SDK call in executor."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(_executor, lambda: fn(*args, **kwargs))

    async def quotes(self, fy_symbols: List[str]) -> Optional[Dict[str, dict]]:
        """Fetch quotes from Fyers. Returns {fy_symbol: data} or None on error."""
        if self._is_circuit_open():
            return None
        client = await self.get_client()
        if not client:
            return None
        cache_key = f"quotes:{','.join(sorted(fy_symbols))}"
        cached = _cache.get(cache_key)
        if cached and cached["expires_at"] > time.time():
            return cached["data"]
        try:
            res = await self._run(client.quotes, {"symbols": ",".join(fy_symbols)})
            if not isinstance(res, dict) or res.get("s") != "ok":
                logger.warning(f"Fyers quotes failed: {res}")
                self._record_failure()
                return None
            data = {}
            for item in res.get("d", []):
                sym = item.get("n") or item.get("symbol")
                v = item.get("v") or {}
                if sym:
                    data[sym] = v
            _cache[cache_key] = {"data": data, "expires_at": time.time() + 2}
            return data
        except Exception as exc:
            logger.warning(f"Fyers quotes exception: {exc}")
            self._record_failure()
            return None

    async def history(self, fy_symbol: str, resolution: str, range_from: str, range_to: str) -> Optional[List[list]]:
        if self._is_circuit_open():
            return None
        client = await self.get_client()
        if not client:
            return None
        cache_key = f"hist:{fy_symbol}:{resolution}:{range_from}:{range_to}"
        cached = _cache.get(cache_key)
        if cached and cached["expires_at"] > time.time():
            return cached["data"]
        try:
            res = await self._run(client.history, {
                "symbol": fy_symbol,
                "resolution": resolution,
                "date_format": "1",
                "range_from": range_from,
                "range_to": range_to,
                "cont_flag": "1",
            })
            if not isinstance(res, dict) or res.get("s") != "ok":
                logger.warning(f"Fyers history failed: {res}")
                self._record_failure()
                return None
            candles = res.get("candles", [])
            _cache[cache_key] = {"data": candles, "expires_at": time.time() + 30}
            return candles
        except Exception as exc:
            logger.warning(f"Fyers history exception: {exc}")
            self._record_failure()
            return None

    async def option_chain(self, fy_symbol: str, strike_count: int = 20) -> Optional[dict]:
        if self._is_circuit_open():
            return None
        client = await self.get_client()
        if not client:
            return None
        cache_key = f"oc:{fy_symbol}:{strike_count}"
        cached = _cache.get(cache_key)
        if cached and cached["expires_at"] > time.time():
            return cached["data"]
        try:
            res = await self._run(client.optionchain, {
                "symbol": fy_symbol,
                "strikecount": strike_count,
                "timestamp": "",
            })
            if not isinstance(res, dict) or res.get("s") != "ok":
                logger.warning(f"Fyers optionchain failed: {res}")
                self._record_failure()
                return None
            data = res.get("data", {})
            _cache[cache_key] = {"data": data, "expires_at": time.time() + 4}
            return data
        except Exception as exc:
            logger.warning(f"Fyers optionchain exception: {exc}")
            self._record_failure()
            return None

    async def market_status(self) -> Optional[dict]:
        if self._is_circuit_open():
            return None
        client = await self.get_client()
        if not client:
            return None
        cache_key = "market_status"
        cached = _cache.get(cache_key)
        if cached and cached["expires_at"] > time.time():
            return cached["data"]
        try:
            res = await self._run(client.market_status)
            if not isinstance(res, dict) or res.get("s") != "ok":
                return None
            _cache[cache_key] = {"data": res, "expires_at": time.time() + 30}
            return res
        except Exception:
            return None


# Singleton
fyers_service = FyersService()

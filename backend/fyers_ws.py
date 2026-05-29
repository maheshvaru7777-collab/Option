"""Fyers WebSocket data socket manager — pushes live ticks to subscribed browser clients."""
import os
import asyncio
import logging
import threading
import time
from typing import Set, Dict, Any
from collections import defaultdict

from fyers_apiv3.FyersWebsocket import data_ws

from fyers_client import fyers_service, to_fyers_symbol

logger = logging.getLogger("fyers_ws")


class FyersTickHub:
    """Singleton hub that:
    - Holds one Fyers DataSocket (when token available).
    - Manages reference-counted symbol subscriptions across browser clients.
    - Maintains last_tick cache.
    - Fans out ticks to per-client asyncio.Queues.
    """

    def __init__(self):
        self._socket = None
        self._socket_token = None
        self._lock = threading.Lock()
        self._sub_refs: Dict[str, int] = defaultdict(int)
        self._last_tick: Dict[str, dict] = {}
        # client_id -> {queue, symbols, loop}
        self._clients: Dict[str, dict] = {}
        self._running = False
        self._mock_thread = None
        self._stop_mock = threading.Event()

    # ---------------- Client management ----------------

    def add_client(self, client_id: str, queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        with self._lock:
            self._clients[client_id] = {"queue": queue, "symbols": set(), "loop": loop}

    def remove_client(self, client_id: str):
        with self._lock:
            client = self._clients.pop(client_id, None)
            if client:
                # Drop subscription refcounts and unsubscribe symbols with zero refs
                to_unsub = []
                for sym in client["symbols"]:
                    self._sub_refs[sym] -= 1
                    if self._sub_refs[sym] <= 0:
                        self._sub_refs.pop(sym, None)
                        to_unsub.append(sym)
                if to_unsub and self._socket is not None:
                    try:
                        self._socket.unsubscribe(symbols=to_unsub)
                    except Exception:
                        pass

    def subscribe(self, client_id: str, fy_symbols: list):
        with self._lock:
            client = self._clients.get(client_id)
            if not client:
                return
            new_subs = []
            for sym in fy_symbols:
                if sym in client["symbols"]:
                    continue
                client["symbols"].add(sym)
                self._sub_refs[sym] += 1
                if self._sub_refs[sym] == 1:
                    new_subs.append(sym)
            # Send last cached tick immediately for snappy UI
            for sym in fy_symbols:
                cached = self._last_tick.get(sym)
                if cached:
                    try:
                        client["loop"].call_soon_threadsafe(
                            client["queue"].put_nowait, cached
                        )
                    except Exception:
                        pass
            if new_subs and self._socket is not None:
                try:
                    self._socket.subscribe(symbols=new_subs, data_type="SymbolUpdate")
                except Exception as exc:
                    logger.warning(f"Fyers subscribe failed: {exc}")

    def unsubscribe(self, client_id: str, fy_symbols: list):
        with self._lock:
            client = self._clients.get(client_id)
            if not client:
                return
            to_unsub = []
            for sym in fy_symbols:
                if sym not in client["symbols"]:
                    continue
                client["symbols"].discard(sym)
                self._sub_refs[sym] -= 1
                if self._sub_refs[sym] <= 0:
                    self._sub_refs.pop(sym, None)
                    to_unsub.append(sym)
            if to_unsub and self._socket is not None:
                try:
                    self._socket.unsubscribe(symbols=to_unsub)
                except Exception:
                    pass

    # ---------------- Fyers socket lifecycle ----------------

    def _normalize_tick(self, raw: dict) -> dict:
        """Convert Fyers tick to our standard payload."""
        sym = raw.get("symbol") or raw.get("n") or ""
        ltp = float(raw.get("ltp", raw.get("lp", 0)) or 0)
        ch = float(raw.get("ch", 0) or 0)
        chp = float(raw.get("chp", 0) or 0)
        return {
            "type": "tick",
            "symbol": sym,
            "ltp": round(ltp, 2),
            "change": round(ch, 2),
            "change_pct": round(chp, 2),
            "volume": int(raw.get("vol_traded_today", raw.get("volume", 0)) or 0),
            "bid": round(float(raw.get("bid_price", ltp - 0.05) or ltp - 0.05), 2),
            "ask": round(float(raw.get("ask_price", ltp + 0.05) or ltp + 0.05), 2),
            "ts": int(time.time()),
            "source": "LIVE",
        }

    def _on_message(self, msg):
        try:
            tick = self._normalize_tick(msg if isinstance(msg, dict) else {})
            sym = tick["symbol"]
            if not sym:
                return
            self._last_tick[sym] = tick
            with self._lock:
                for client_id, client in self._clients.items():
                    if sym in client["symbols"]:
                        try:
                            client["loop"].call_soon_threadsafe(
                                client["queue"].put_nowait, tick
                            )
                        except Exception:
                            pass
        except Exception as exc:
            logger.warning(f"_on_message error: {exc}")

    def _on_error(self, err):
        logger.warning(f"Fyers WS error: {err}")

    def _on_close(self, code=None, reason=None):
        logger.info(f"Fyers WS closed: code={code} reason={reason}")

    def _on_open(self):
        logger.info("Fyers WS open")
        # Re-subscribe any active symbols
        with self._lock:
            syms = list(self._sub_refs.keys())
        if syms and self._socket is not None:
            try:
                self._socket.subscribe(symbols=syms, data_type="SymbolUpdate")
            except Exception as exc:
                logger.warning(f"resubscribe failed: {exc}")

    async def ensure_socket(self):
        """Spin up the Fyers WS if not already running."""
        token = await fyers_service.get_token()
        if not token:
            self._maybe_start_mock_loop()
            return False
        if self._socket is not None and self._socket_token == token:
            return True
        # Tear down existing
        self._stop_mock.set()
        self._mock_thread = None
        try:
            if self._socket is not None:
                self._socket.close_connection()
        except Exception:
            pass
        try:
            full_token = f"{fyers_service.app_id}:{token}"
            self._socket = data_ws.FyersDataSocket(
                access_token=full_token,
                log_path="/tmp",
                litemode=False,
                write_to_file=False,
                reconnect=True,
                on_connect=self._on_open,
                on_close=self._on_close,
                on_error=self._on_error,
                on_message=self._on_message,
            )
            self._socket_token = token
            t = threading.Thread(target=self._socket.connect, daemon=True, name="fyers-ws")
            t.start()
            return True
        except Exception as exc:
            logger.warning(f"Fyers WS connect failed: {exc}; using mock loop")
            self._socket = None
            self._maybe_start_mock_loop()
            return False

    # ---------------- Mock fallback ticker ----------------

    def _maybe_start_mock_loop(self):
        if self._mock_thread and self._mock_thread.is_alive():
            return
        self._stop_mock.clear()
        self._mock_thread = threading.Thread(target=self._mock_loop, daemon=True, name="mock-ticks")
        self._mock_thread.start()

    def _mock_loop(self):
        import mock_data
        from fyers_client import INDEX_SYMBOLS
        while not self._stop_mock.is_set():
            with self._lock:
                subs = list(self._sub_refs.keys())
            for fy_sym in subs:
                # Reverse-lookup to internal
                internal = None
                for k, v in INDEX_SYMBOLS.items():
                    if v == fy_sym:
                        internal = k
                        break
                if internal is None and fy_sym.startswith("NSE:") and fy_sym.endswith("-EQ"):
                    internal = fy_sym[4:-3]
                if not internal:
                    continue
                q = mock_data.get_quote(internal)
                if not q:
                    continue
                tick = {
                    "type": "tick",
                    "symbol": fy_sym,
                    "ltp": q["ltp"],
                    "change": q["change"],
                    "change_pct": q["change_pct"],
                    "volume": q["volume"],
                    "bid": q["bid"],
                    "ask": q["ask"],
                    "ts": int(time.time()),
                    "source": "SIM",
                }
                self._last_tick[fy_sym] = tick
                with self._lock:
                    for client_id, client in self._clients.items():
                        if fy_sym in client["symbols"]:
                            try:
                                client["loop"].call_soon_threadsafe(
                                    client["queue"].put_nowait, tick
                                )
                            except Exception:
                                pass
            time.sleep(1.5)

    def shutdown(self):
        self._stop_mock.set()
        try:
            if self._socket is not None:
                self._socket.close_connection()
        except Exception:
            pass
        self._socket = None


tick_hub = FyersTickHub()

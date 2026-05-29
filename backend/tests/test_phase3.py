"""Phase-3 tests: real backtest, live orders, websocket ticks."""
import os
import json
import time
import asyncio
import pytest
import requests
import websockets

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://smartmoney-desk.preview.emergentagent.com").rstrip("/")
WS_URL = BASE_URL.replace("https://", "wss://").replace("http://", "ws://") + "/api/ws/ticks"
ADMIN_EMAIL = "admin@algotrade.in"
ADMIN_PASSWORD = "Admin@1234"


@pytest.fixture(scope="module")
def admin_session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"login failed: {r.status_code}")
    return s


@pytest.fixture(scope="module")
def test_strategy(admin_session):
    payload = {
        "name": "TEST_PH3_Strat",
        "symbol": "NIFTY",
        "timeframe": "5m",
        "side": "BUY",
        "target_pct": 1.5,
        "stoploss_pct": 0.8,
        "qty": 50,
    }
    r = admin_session.post(f"{BASE_URL}/api/strategies", json=payload)
    assert r.status_code in (200, 201), r.text
    sid = r.json()["id"]
    yield sid
    admin_session.delete(f"{BASE_URL}/api/strategies/{sid}")


# -------------------- Backtest --------------------
class TestBacktest:
    def test_backtest_default_emas(self, admin_session, test_strategy):
        r = admin_session.post(f"{BASE_URL}/api/strategies/{test_strategy}/backtest?lookback_days=60")
        assert r.status_code == 200, r.text
        d = r.json()
        # All required fields
        for k in ("source", "candles_used", "lookback_days", "starting_capital", "ending_capital",
                  "total_trades", "wins", "losses", "win_rate", "total_pnl", "total_return_pct",
                  "avg_win", "avg_loss", "profit_factor", "max_drawdown_pct", "sharpe",
                  "avg_bars_held", "trades", "equity_curve"):
            assert k in d, f"missing {k} in backtest response"
        assert d["source"] in ("LIVE", "SIM")
        assert d["lookback_days"] == 60
        assert isinstance(d["trades"], list)
        assert isinstance(d["equity_curve"], list)
        # Sharpe cap ±5
        assert -5 <= d["sharpe"] <= 5
        # trade detail fields if any trades
        if d["trades"]:
            t = d["trades"][0]
            for k in ("exit_reason", "bars_held", "fees", "return_pct"):
                assert k in t, f"missing {k} in trade"
            assert t["exit_reason"] in ("TARGET", "STOPLOSS", "SIGNAL", "EOD")

    def test_backtest_lookback_clamp_low(self, admin_session, test_strategy):
        r = admin_session.post(f"{BASE_URL}/api/strategies/{test_strategy}/backtest?lookback_days=2")
        assert r.status_code == 200, r.text
        assert r.json()["lookback_days"] == 7  # clamped up

    def test_backtest_lookback_clamp_high(self, admin_session, test_strategy):
        r = admin_session.post(f"{BASE_URL}/api/strategies/{test_strategy}/backtest?lookback_days=9999")
        assert r.status_code == 200, r.text
        assert r.json()["lookback_days"] == 365  # clamped down

    def test_backtest_with_conditions(self, admin_session):
        # Create strategy with RSI/EMA conditions
        payload = {
            "name": "TEST_PH3_Cond",
            "symbol": "RELIANCE",
            "timeframe": "5m",
            "side": "BUY",
            "entry_conditions": [
                {"indicator": "RSI", "operator": "below", "value": 70},
                {"indicator": "EMA", "operator": "crosses_above", "value": 21},
            ],
            "exit_conditions": [
                {"indicator": "RSI", "operator": "above", "value": 75},
            ],
            "target_pct": 1.0,
            "stoploss_pct": 0.5,
            "qty": 10,
        }
        r = admin_session.post(f"{BASE_URL}/api/strategies", json=payload)
        sid = r.json()["id"]
        try:
            bt = admin_session.post(f"{BASE_URL}/api/strategies/{sid}/backtest?lookback_days=30")
            assert bt.status_code == 200, bt.text
            d = bt.json()
            assert "total_trades" in d
            assert d["source"] in ("LIVE", "SIM")
        finally:
            admin_session.delete(f"{BASE_URL}/api/strategies/{sid}")


# -------------------- Live order routing --------------------
class TestLiveOrder:
    def test_order_sim(self, admin_session):
        payload = {"symbol": "RELIANCE", "side": "BUY", "qty": 1, "order_type": "MARKET", "live": False}
        r = admin_session.post(f"{BASE_URL}/api/portfolio/order", json=payload)
        assert r.status_code in (200, 201), r.text
        d = r.json()
        assert d["is_live"] is False
        assert d.get("fyers_order_id") is None

    def test_order_live_routes_to_fyers(self, admin_session):
        """Fyers connected — request should hit place_live_order. Account has 0 funds so likely 400 (rejected),
        OR if it succeeds we get is_live=true. Either way proves routing."""
        # Skip if Fyers is currently disconnected (the destructive test_clear_token in backend_test.py
        # may have wiped the user's daily token earlier in the run).
        st = admin_session.get(f"{BASE_URL}/api/fyers/status").json()
        if not st.get("connected"):
            pytest.skip("Fyers not connected — cannot verify live-order routing.")
        payload = {
            "symbol": "RELIANCE", "side": "BUY", "qty": 1,
            "order_type": "MARKET", "product": "MIS", "live": True,
        }
        r = admin_session.post(f"{BASE_URL}/api/portfolio/order", json=payload)
        # Acceptable: 200 (broker accepted) or 400 (broker rejected: insufficient funds etc).
        # NOT acceptable: "Live trading requires Fyers connection" because Fyers IS connected.
        assert r.status_code in (200, 201, 400), r.text
        if r.status_code == 400:
            detail = (r.json().get("detail") or "").lower()
            assert "fyers connection" not in detail, f"should not require connection: {detail}"
            assert "broker rejected" in detail or "insufficient" in detail or "fund" in detail or "broker" in detail, \
                f"unexpected error: {detail}"
        else:
            d = r.json()
            assert d.get("is_live") is True

    def test_order_schema_accepts_all_types(self, admin_session):
        # LIMIT order, with stop_price/target/sl — sim only (live=False)
        payload = {
            "symbol": "RELIANCE", "side": "BUY", "qty": 1,
            "order_type": "LIMIT", "product": "CNC", "live": False,
            "price": 2500.0, "stop_price": 2480.0,
            "target_price": 2550.0, "stoploss_price": 2470.0,
        }
        r = admin_session.post(f"{BASE_URL}/api/portfolio/order", json=payload)
        assert r.status_code in (200, 201), r.text


# -------------------- Live positions/funds --------------------
class TestLiveData:
    def test_live_positions(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/live-positions")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "connected" in d
        assert "positions" in d
        assert isinstance(d["positions"], list)

    def test_live_funds(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/live-funds")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "connected" in d
        assert "funds" in d


# -------------------- Indicators --------------------
class TestIndicators:
    def test_indicator_funcs(self):
        import sys
        sys.path.insert(0, "/app/backend")
        from indicators import ema, sma, rsi, macd, atr, vwap, supertrend, crossed_above, crossed_below
        closes = [100 + i * 0.5 for i in range(50)]
        highs = [c + 1 for c in closes]
        lows = [c - 1 for c in closes]
        vols = [1000] * 50
        e = ema(closes, 9)
        assert len(e) == len(closes)
        assert e[0] is None
        assert e[-1] is not None
        s = sma(closes, 9)
        assert len(s) == len(closes) and s[-1] is not None
        r = rsi(closes, 14)
        assert len(r) == len(closes)
        assert r[-1] is not None and 0 <= r[-1] <= 100
        macd_line, signal, hist = macd(closes)
        assert len(macd_line) == len(closes)
        a = atr(highs, lows, closes, 14)
        assert len(a) == len(closes)
        v = vwap(highs, lows, closes, vols)
        assert len(v) == len(closes)
        st_line, st_dir = supertrend(highs, lows, closes, 10, 3.0)
        assert len(st_line) == len(closes)
        # crossed_above(prev_a, prev_b, curr_a, curr_b)
        assert crossed_above(1.0, 2.0, 3.0, 2.0) is True
        assert crossed_above(3.0, 2.0, 4.0, 2.0) is False
        assert crossed_below(3.0, 2.0, 1.0, 2.0) is True
        assert crossed_below(1.0, 2.0, 0.5, 2.0) is False


# -------------------- WebSocket --------------------
class TestWebSocket:
    def _login_cookies(self):
        s = requests.Session()
        r = s.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200
        return s.cookies.get_dict()

    def test_ws_rejects_without_cookie(self):
        async def _run():
            try:
                async with websockets.connect(WS_URL, open_timeout=10) as ws:
                    # If it connects, that's a bug
                    await asyncio.wait_for(ws.recv(), timeout=3)
                    return "connected"
            except Exception as e:
                return str(e)
        result = asyncio.run(_run())
        # Expect rejection (4401 or handshake fail)
        assert "4401" in result or "rejected" in result.lower() or "closed" in result.lower() or "401" in result, \
            f"WS should reject without cookie, got: {result}"

    def test_ws_connect_and_subscribe(self):
        cookies = self._login_cookies()
        cookie_header = "; ".join(f"{k}={v}" for k, v in cookies.items())

        async def _run():
            messages = []
            try:
                async with websockets.connect(
                    WS_URL,
                    additional_headers={"Cookie": cookie_header},
                    open_timeout=10,
                ) as ws:
                    # First message: connected
                    first = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    messages.append(first)
                    assert first.get("type") == "connected", f"first msg: {first}"
                    assert "client_id" in first

                    # Subscribe
                    await ws.send(json.dumps({"action": "subscribe", "symbols": ["NIFTY", "RELIANCE"]}))

                    # Collect messages for ~6s
                    deadline = time.time() + 6
                    while time.time() < deadline:
                        try:
                            m = json.loads(await asyncio.wait_for(ws.recv(), timeout=deadline - time.time()))
                            messages.append(m)
                            if len([m for m in messages if m.get("type") == "tick"]) >= 1:
                                break
                        except asyncio.TimeoutError:
                            break

                    # Ping/pong
                    await ws.send(json.dumps({"action": "ping", "ts": 12345}))
                    try:
                        pong = json.loads(await asyncio.wait_for(ws.recv(), timeout=3))
                        messages.append(pong)
                    except asyncio.TimeoutError:
                        pass
                    return messages
            except Exception as e:
                return {"error": str(e), "messages": messages}

        result = asyncio.run(_run())
        assert isinstance(result, list), f"WS failed: {result}"
        types = [m.get("type") for m in result]
        assert "connected" in types
        assert "subscribed" in types, f"no subscribed conf: {types}"
        # Tick or pong should be present
        ticks = [m for m in result if m.get("type") == "tick"]
        pongs = [m for m in result if m.get("type") == "pong"]
        # at least one of: ticks (markets may be closed, but mock or cached should arrive) or pong
        assert ticks or pongs, f"no ticks or pongs received: {types}"
        if ticks:
            t = ticks[0]
            for k in ("symbol", "ltp", "ts", "source"):
                assert k in t, f"tick missing {k}: {t}"
            assert t["source"] in ("LIVE", "SIM")
        if pongs:
            assert pongs[0].get("ts") == 12345

    def test_ws_unsubscribe_and_disconnect(self):
        cookies = self._login_cookies()
        cookie_header = "; ".join(f"{k}={v}" for k, v in cookies.items())

        async def _run():
            async with websockets.connect(
                WS_URL,
                additional_headers={"Cookie": cookie_header},
                open_timeout=10,
            ) as ws:
                await asyncio.wait_for(ws.recv(), timeout=5)  # connected
                await ws.send(json.dumps({"action": "subscribe", "symbols": ["NIFTY"]}))
                await asyncio.wait_for(ws.recv(), timeout=5)  # subscribed
                await ws.send(json.dumps({"action": "unsubscribe", "symbols": ["NIFTY"]}))
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                return msg
        msg = asyncio.run(_run())
        # we may receive a tick before unsubscribed; tolerate
        assert msg.get("type") in ("unsubscribed", "tick"), msg

"""Backend regression tests for AlgoTrade India API.

Covers: Auth, Market data, Portfolio, Strategies, Brokers, Risk, AI.
Uses httpOnly cookie auth via requests.Session.
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://smartmoney-desk.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "admin@algotrade.in"
ADMIN_PASSWORD = "Admin@1234"


# ----------------------------- Fixtures -----------------------------
@pytest.fixture(scope="session")
def admin_session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    r = s.post(f"{BASE_URL}/api/auth/login",
               json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"Admin login failed: {r.status_code} {r.text}")
    return s


# ----------------------------- Health -----------------------------
class TestHealth:
    def test_root(self):
        r = requests.get(f"{BASE_URL}/api")
        assert r.status_code == 200
        assert r.json()["status"] == "running"

    def test_health(self):
        r = requests.get(f"{BASE_URL}/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


# ----------------------------- Auth -----------------------------
class TestAuth:
    def test_login_admin_sets_cookies(self):
        s = requests.Session()
        r = s.post(f"{BASE_URL}/api/auth/login",
                   json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["email"] == ADMIN_EMAIL
        assert data["role"] == "admin"
        assert "id" in data
        # httpOnly cookies set
        cookies = s.cookies.get_dict()
        assert "access_token" in cookies
        assert "refresh_token" in cookies

    def test_login_invalid(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": ADMIN_EMAIL, "password": "WRONG_PASS"})
        assert r.status_code in (401, 429)

    def test_register_and_me(self):
        s = requests.Session()
        unique = f"TESTuser_{int(time.time()*1000)}@example.com"
        r = s.post(f"{BASE_URL}/api/auth/register",
                   json={"name": "Test User", "email": unique, "password": "secret123"})
        assert r.status_code == 200, r.text
        body = r.json()
        # backend lowercases email — verify case-insensitively
        assert body["email"].lower() == unique.lower()
        unique = unique.lower()
        assert body["role"] == "user"

        me = s.get(f"{BASE_URL}/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == unique

    def test_register_duplicate(self, admin_session):
        r = admin_session.post(f"{BASE_URL}/api/auth/register",
                               json={"name": "Admin", "email": ADMIN_EMAIL, "password": "Admin@1234"})
        assert r.status_code == 400

    def test_me_unauthenticated(self):
        r = requests.get(f"{BASE_URL}/api/auth/me")
        assert r.status_code == 401

    def test_logout_clears(self, admin_session):
        # use a separate session so we don't disturb shared admin_session
        s = requests.Session()
        s.post(f"{BASE_URL}/api/auth/login",
               json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        r = s.post(f"{BASE_URL}/api/auth/logout")
        assert r.status_code == 200
        assert r.json().get("ok") is True


# ----------------------------- Market Data -----------------------------
class TestMarket:
    def test_indices(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/indices")
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data, list)
        symbols = {d["symbol"] for d in data}
        for s in ["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY", "INDIAVIX"]:
            assert s in symbols, f"missing {s}"

    def test_watchlist(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/watchlist")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and len(data) > 0
        assert "symbol" in data[0] and "ltp" in data[0]

    def test_quote_single(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/quote/RELIANCE")
        assert r.status_code == 200
        d = r.json()
        assert d["symbol"] == "RELIANCE"
        assert isinstance(d.get("ltp"), (int, float))

    def test_candles(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/candles/NIFTY?timeframe=5m")
        assert r.status_code == 200
        d = r.json()
        assert "candles" in d
        assert len(d["candles"]) > 0
        c = d["candles"][0]
        for k in ("time", "open", "high", "low", "close"):
            assert k in c

    def test_option_chain(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/option-chain?symbol=NIFTY")
        assert r.status_code == 200
        d = r.json()
        for k in ("spot", "atm", "pcr", "max_pain", "chain"):
            assert k in d, f"missing {k}"
        assert len(d["chain"]) > 0
        row = d["chain"][0]
        assert "strike" in row and "ce" in row and "pe" in row
        assert "iv" in row["ce"] and "oi" in row["ce"]

    def test_sectors(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/sectors")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    @pytest.mark.parametrize("scan", ["breakout", "breakdown", "oi_spike", "volume_spike", "momentum", "smart_money"])
    def test_scanner_types(self, admin_session, scan):
        r = admin_session.get(f"{BASE_URL}/api/market/scanner/{scan}")
        assert r.status_code == 200, f"{scan}: {r.text}"
        data = r.json()
        # Backend returns {scanner, results: [...]}
        results = data.get("results") if isinstance(data, dict) else data
        assert isinstance(results, list)

    def test_scanner_invalid(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/scanner/invalid_type")
        assert r.status_code == 400


# ----------------------------- Portfolio -----------------------------
class TestPortfolio:
    def test_summary(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/summary")
        assert r.status_code == 200
        d = r.json()
        for k in ("total_pnl", "open_positions"):
            assert k in d

    def test_positions(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/positions")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_holdings_seed(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/holdings")
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d, list)

    def test_place_order_creates_position(self, admin_session):
        payload = {"symbol": "RELIANCE", "side": "BUY", "qty": 10, "order_type": "MARKET"}
        r = admin_session.post(f"{BASE_URL}/api/portfolio/order", json=payload)
        assert r.status_code in (200, 201), r.text
        order = r.json()
        assert order.get("symbol") == "RELIANCE"
        assert order.get("side") == "BUY"
        assert order.get("qty") == 10

        # Verify order list contains it
        orders = admin_session.get(f"{BASE_URL}/api/portfolio/orders")
        assert orders.status_code == 200
        ids = [o.get("id") for o in orders.json()]
        assert order.get("id") in ids

        # Verify a position appeared
        pos = admin_session.get(f"{BASE_URL}/api/portfolio/positions").json()
        assert any(p.get("symbol") == "RELIANCE" for p in pos)

    def test_journal(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/portfolio/journal")
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ----------------------------- Strategies -----------------------------
class TestStrategies:
    def test_strategy_crud_and_backtest(self, admin_session):
        payload = {
            "name": "TEST_Strat",
            "symbol": "NIFTY",
            "timeframe": "5m",
            "side": "BUY",
            "target_pct": 2.0,
            "stoploss_pct": 1.0,
            "qty": 50,
        }
        r = admin_session.post(f"{BASE_URL}/api/strategies", json=payload)
        assert r.status_code in (200, 201), r.text
        sid = r.json().get("id")
        assert sid

        # list
        lst = admin_session.get(f"{BASE_URL}/api/strategies")
        assert lst.status_code == 200
        assert any(s.get("id") == sid for s in lst.json())

        # toggle active
        patch = admin_session.patch(f"{BASE_URL}/api/strategies/{sid}", json={"is_active": True})
        assert patch.status_code == 200
        assert patch.json().get("is_active") is True

        # backtest
        bt = admin_session.post(f"{BASE_URL}/api/strategies/{sid}/backtest")
        assert bt.status_code == 200, bt.text
        bdata = bt.json()
        assert "equity_curve" in bdata or "equity" in bdata
        # stats
        assert any(k in bdata for k in ("stats", "win_rate", "total_return", "total_trades"))

        # delete
        d = admin_session.delete(f"{BASE_URL}/api/strategies/{sid}")
        assert d.status_code in (200, 204)


# ----------------------------- Brokers -----------------------------
class TestBrokers:
    def test_supported_15(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/brokers/supported")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        assert len(data) == 15, f"expected 15 brokers, got {len(data)}"

    def test_connect_and_disconnect(self, admin_session):
        # list initial
        admin_session.get(f"{BASE_URL}/api/brokers/connections")
        # connect
        r = admin_session.post(f"{BASE_URL}/api/brokers/connect",
                               json={"broker_id": "zerodha", "api_key": "test_key", "api_secret": "test_secret"})
        assert r.status_code in (200, 201), r.text
        # connections list shows it
        conns = admin_session.get(f"{BASE_URL}/api/brokers/connections").json()
        assert any(c.get("broker_id") == "zerodha" for c in conns)
        # api_secret should not be exposed
        for c in conns:
            if c.get("broker_id") == "zerodha":
                assert "api_secret" not in c or c.get("api_secret") in (None, "")
        # disconnect
        d = admin_session.delete(f"{BASE_URL}/api/brokers/zerodha")
        assert d.status_code in (200, 204)


# ----------------------------- Risk -----------------------------
class TestRisk:
    def test_settings_get_post(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/risk/settings")
        assert r.status_code == 200
        cur = r.json()
        assert isinstance(cur, dict)
        # update
        update = dict(cur)
        update["daily_loss_limit"] = 12345
        r2 = admin_session.post(f"{BASE_URL}/api/risk/settings", json=update)
        assert r2.status_code in (200, 201)
        verify = admin_session.get(f"{BASE_URL}/api/risk/settings").json()
        assert verify.get("daily_loss_limit") == 12345

    def test_kill_switch(self, admin_session):
        r = admin_session.post(f"{BASE_URL}/api/risk/kill-switch")
        assert r.status_code == 200
        d = r.json()
        assert "disabled" in d or "ok" in d or "count" in d


# ----------------------------- AI -----------------------------
class TestAI:
    def test_chat(self, admin_session):
        r = admin_session.post(f"{BASE_URL}/api/ai/chat",
                               json={"message": "What is NIFTY?"}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "response" in d or "reply" in d or "message" in d
        assert "session_id" in d

    def test_signal(self, admin_session):
        r = admin_session.post(f"{BASE_URL}/api/ai/signal",
                               json={"symbol": "NIFTY"}, timeout=90)
        assert r.status_code == 200, r.text

    def test_history(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/ai/history")
        assert r.status_code == 200
        assert isinstance(r.json(), list)



# ----------------------------- Fyers Integration -----------------------------
class TestFyers:
    def test_status_disconnected(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/fyers/status")
        assert r.status_code == 200, r.text
        d = r.json()
        # When no token, should be disconnected but configured
        assert "connected" in d
        assert "app_id" in d
        assert "configured" in d
        # APP_ID O9M243GFJS-100 is in env per problem statement
        assert d["app_id"], "app_id should be present from env"

    def test_login_url(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/fyers/login-url")
        assert r.status_code == 200, r.text
        d = r.json()
        assert "auth_url" in d
        assert "redirect_uri" in d
        assert "app_id" in d
        assert d["app_id"]
        # Should be a Fyers OAuth URL with the app_id
        assert "fyers" in d["auth_url"].lower() or "api-t1" in d["auth_url"].lower() or "myapi" in d["auth_url"].lower()

    def test_exchange_code_invalid(self, admin_session):
        r = admin_session.post(f"{BASE_URL}/api/fyers/exchange-code",
                               json={"auth_code": "INVALID_DUMMY_AUTH_CODE_12345"})
        # Should return 400 since auth code is invalid
        assert r.status_code in (400, 422), r.text

    def test_set_token_invalid_then_status(self, admin_session):
        # Save a fake token
        r = admin_session.post(f"{BASE_URL}/api/fyers/set-token",
                               json={"access_token": "FAKE_TOKEN_FOR_TESTING_PURPOSES_ONLY_xxxxxxxxxx"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("saved") is True
        # Now status — should be connected=false because the token is fake (Fyers will reject)
        s = admin_session.get(f"{BASE_URL}/api/fyers/status")
        assert s.status_code == 200
        sd = s.json()
        assert sd.get("connected") is False
        assert sd.get("configured") is True
        # an error message should be present
        # cleanup
        c = admin_session.delete(f"{BASE_URL}/api/fyers/token")
        assert c.status_code == 200
        assert c.json().get("cleared") is True

    def test_set_token_validation(self, admin_session):
        # Too short token
        r = admin_session.post(f"{BASE_URL}/api/fyers/set-token",
                               json={"access_token": "abc"})
        assert r.status_code == 422  # Pydantic min_length

    def test_clear_token(self, admin_session):
        r = admin_session.delete(f"{BASE_URL}/api/fyers/token")
        assert r.status_code == 200
        assert r.json().get("cleared") is True


# ----------------------------- Market data _source field -----------------------------
class TestMarketSource:
    """Verify the new _source field added by market_provider."""
    def test_indices_source_sim(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/indices")
        assert r.status_code == 200
        data = r.json()
        # All should have _source field (SIM since no valid Fyers token)
        for d in data:
            assert "_source" in d, f"missing _source in {d.get('symbol')}"
            assert d["_source"] in ("LIVE", "SIM")

    def test_watchlist_source(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/watchlist")
        assert r.status_code == 200
        data = r.json()
        for d in data:
            assert "_source" in d

    def test_quote_source(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/quote/RELIANCE")
        assert r.status_code == 200
        assert "_source" in r.json()

    def test_candles_source(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/candles/NIFTY?timeframe=5m")
        assert r.status_code == 200
        candles = r.json()["candles"]
        assert len(candles) > 0
        assert "_source" in candles[0]

    def test_option_chain_source_and_strikes(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/option-chain?symbol=NIFTY")
        assert r.status_code == 200
        d = r.json()
        assert "_source" in d
        # At least many strikes (SIM gives 21 typically)
        assert len(d["chain"]) >= 10

    def test_sectors_source(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/sectors")
        assert r.status_code == 200
        data = r.json()
        for d in data:
            assert "_source" in d

    def test_scanner_source(self, admin_session):
        r = admin_session.get(f"{BASE_URL}/api/market/scanner/breakout")
        assert r.status_code == 200
        data = r.json()
        results = data.get("results") if isinstance(data, dict) else data
        # results may be empty list, still acceptable
        if results:
            assert "_source" in results[0]

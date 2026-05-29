# AlgoTrade India - Trading Terminal MVP

## Original Problem Statement
User requested a large-scale enterprise-grade Indian Stock Market Analysis & Algo Trading desktop application (Windows .exe). Native .exe is not supported by Emergent platform, so we pivoted to a professional **web-based MVP** (browser trading terminal) that can later be wrapped with Electron for desktop distribution.

## User Choices Confirmed
- Web app MVP (Electron-ready architecture)
- GPT-5.2 via Emergent Universal Key (AI trading assistant)
- JWT email/password auth (custom)
- Mock/simulated NSE/BSE data for MVP (real broker keys to be plugged in later)
- "Your choice" on modules — built the trading cockpit

## Architecture
- **Frontend**: React (CRA + craco), Tailwind, shadcn/ui, lightweight-charts, recharts, phosphor-icons
- **Backend**: FastAPI + Motor (async MongoDB)
- **Auth**: JWT in httpOnly cookies (access 1h, refresh 7d) + brute force lockout
- **AI**: GPT-5.2 via emergentintegrations LlmChat
- **Theme**: Dark-only Bloomberg-terminal aesthetic (Chivo + IBM Plex Sans + JetBrains Mono)

## Core Requirements (Static)
1. Real-time market watch (NIFTY/BANKNIFTY/FINNIFTY/SENSEX/MIDCAP/INDIA VIX)
2. Option Chain Analyzer (Greeks, OI, IV, PCR, Max Pain)
3. Algo trading + backtesting
4. AI signals & chat copilot
5. Multi-broker connection management (15 supported)
6. Risk management with kill switch
7. Portfolio (positions/holdings/orders/journal)
8. Charting with Lightweight Charts
9. 6 scanners (breakout/breakdown/OI spike/volume spike/momentum/smart money)
10. Sector heatmap

## What's Implemented (2026-02-XX – MVP v1)
- ✅ JWT auth with httpOnly cookies, brute force protection, admin seeding
- ✅ Dashboard with live ticker strip, indices grid, P&L cards, market watch, sector heatmap, open positions
- ✅ Option Chain Analyzer (NIFTY/BANKNIFTY/FINNIFTY) with full Greeks, OI bars, PCR, Max Pain
- ✅ Charts (TradingView Lightweight Charts) with multi-timeframe candlesticks + volume + market depth + Quick Order
- ✅ 6 Market Scanners with real-time filters
- ✅ Strategies module with CRUD + synthetic backtest + equity curve
- ✅ Portfolio with 4 tabs (Positions/Holdings/Orders/Journal) + auto-seeded sample holdings
- ✅ 15 broker connections grid with encrypted API key storage (Fernet)
- ✅ Risk management with daily loss limits, position sizing, auto square-off, kill switch
- ✅ AI Trading Assistant (GPT-5.2): full-page chat + signal generation + slide-out drawer accessible from any page
- ✅ Settings page
- ✅ Backend tests: 34/34 pytest passing

## What's Implemented (2026-02-XX – v2 Fyers LIVE Integration)
- ✅ Fyers API v3 SDK integration (fyers-apiv3)
- ✅ Daily token management UI (/fyers page) with 3 paths: Generate OAuth URL → Exchange auth_code, OR direct token paste
- ✅ Encrypted token storage in MongoDB (`fyers_tokens` collection)
- ✅ All market endpoints prefer Fyers LIVE data, fall back to mock with `_source` field
- ✅ Symbol mapping (internal `NIFTY` ↔ Fyers `NSE:NIFTY50-INDEX`, `RELIANCE` ↔ `NSE:RELIANCE-EQ`)
- ✅ In-memory cache with TTL (quotes 2s, option chain 4s, history 30s) to respect rate limits
- ✅ Circuit breaker — Fyers failures cool down 30s before retry, but reset on new token save
- ✅ Async wrapper around sync Fyers SDK via ThreadPoolExecutor
- ✅ TopBar "FYERS · LIVE / SIM" status badge linking to Fyers page
- ✅ Sidebar "Fyers Live" nav with broadcast icon
- ✅ Real NSE option chain with Greeks/IV/OI now flows from Fyers when connected
- ✅ Backend tests: 47/47 pytest passing (13 new Fyers tests)

## Test Credentials
- admin@algotrade.in / Admin@1234 (auto-seeded)
- Fyers APP_ID configured; ACCESS_TOKEN updated daily by user via UI

## Backlog (P0/P1/P2)
### P0 — to make production-ready
- Wire real broker APIs (Zerodha Kite WebSocket / Angel SmartAPI) when keys provided
- Replace mock data with real NSE feeds via broker SDK
- WebSocket-based tick streaming to replace 4-5s polling

### P1 — high value features
- Strategy no-code drag-drop builder (currently form-based)
- Tick-by-tick historical backtesting (currently synthetic)
- Notifications (Telegram/Email/Desktop)
- Custom dashboard layouts (dockable panels)
- More indicators on charts (EMA, RSI overlays, Supertrend)

### P2 — future
- Mobile app
- Copy trading / Strategy marketplace
- Cloud sync of strategies & journal
- Footprint charts / Order flow / DOM ladder
- Voice assistant
- Plugin architecture
- Subscription & licensing (admin panel)
- Electron wrapper for .exe distribution
- News/Economic calendar integration
- IPO tracker, FII/DII data

## Next Tasks
1. Plug in real Zerodha Kite Connect when user provides keys → replace `mock_data.py` with `kite_client.py`
2. Add WebSocket streaming endpoint for real-time ticks
3. Build no-code visual strategy builder
4. Add Telegram/Email alerts on order fills and price thresholds

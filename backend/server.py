"""Main FastAPI entry — Algo Trading Platform."""
from dotenv import load_dotenv
load_dotenv()

import os
import logging
from datetime import datetime, timezone
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from database import get_db, hash_password, verify_password
from auth import router as auth_router
from market_data import router as market_router
from portfolio import router as portfolio_router
from strategies import router as strategies_router
from brokers import router as brokers_router
from risk import router as risk_router
from ai_assistant import router as ai_router
from fyers_routes import router as fyers_router
from ws_routes import router as ws_router


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("algotrade")


app = FastAPI(title="AlgoTrade India - Trading Terminal API", version="1.0.0")


# CORS — credentials require explicit origin (not wildcard)
frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
allowed_origins = [frontend_url]
if frontend_url != "http://localhost:3000":
    allowed_origins.append("http://localhost:3000")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(market_router)
app.include_router(portfolio_router)
app.include_router(strategies_router)
app.include_router(brokers_router)
app.include_router(risk_router)
app.include_router(ai_router)
app.include_router(fyers_router)
app.include_router(ws_router)


@app.get("/api")
async def root():
    return {
        "name": "AlgoTrade India API",
        "status": "running",
        "time": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/health")
async def health():
    return {"status": "ok"}


async def seed_admin():
    db = get_db()
    email = os.environ.get("ADMIN_EMAIL", "admin@algotrade.in").lower()
    password = os.environ.get("ADMIN_PASSWORD", "Admin@1234")
    existing = await db.users.find_one({"email": email})
    if not existing:
        await db.users.insert_one({
            "email": email,
            "password_hash": hash_password(password),
            "name": "Administrator",
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
        })
        logger.info(f"Seeded admin user: {email}")
    elif not verify_password(password, existing["password_hash"]):
        await db.users.update_one(
            {"email": email},
            {"$set": {"password_hash": hash_password(password)}}
        )
        logger.info(f"Updated admin password for: {email}")


async def create_indexes():
    db = get_db()
    await db.users.create_index("email", unique=True)
    await db.login_attempts.create_index("identifier")
    await db.positions.create_index([("user_id", 1), ("status", 1)])
    await db.orders.create_index([("user_id", 1), ("placed_at", -1)])
    await db.strategies.create_index([("user_id", 1)])
    await db.brokers.create_index([("user_id", 1), ("broker_id", 1)], unique=True)
    await db.ai_messages.create_index([("user_id", 1), ("session_id", 1)])


@app.on_event("startup")
async def on_startup():
    await create_indexes()
    await seed_admin()


@app.on_event("shutdown")
async def on_shutdown():
    try:
        from fyers_ws import tick_hub
        tick_hub.shutdown()
    except Exception:
        pass

"""AI Trading Assistant — GPT-5.2 powered chat + signal generation."""
import os
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from emergentintegrations.llm.chat import LlmChat, UserMessage

from database import get_db, get_current_user
import market_provider

router = APIRouter(prefix="/api/ai", tags=["ai"])


SYSTEM_PROMPT = """You are an expert AI trading assistant for the Indian stock market (NSE/BSE/MCX).
You specialize in:
- Option buying strategies (NIFTY, BANKNIFTY, FINNIFTY weekly/monthly)
- Smart money concepts (liquidity, order blocks, institutional flow)
- Technical analysis (price action, EMA, VWAP, RSI, Supertrend, Volume Profile)
- Risk management (position sizing, stop loss discipline)
- Market structure & sentiment

Rules:
- Be concise, precise, data-driven. Use bullet points.
- ALWAYS include disclaimers: "Not financial advice. Markets carry risk."
- Use Indian context (Rupees ₹, lakh/crore, IST timezone, NSE/BSE)
- Quote India VIX for volatility context when relevant
- For option strategies, mention strike, expiry, lot size, and risk:reward
- If asked about specific symbols, use the provided market context"""


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: Optional[str] = None
    include_market_context: bool = True


class SignalRequest(BaseModel):
    symbol: str = "NIFTY"


@router.post("/chat")
async def chat(payload: ChatRequest, user: dict = Depends(get_current_user)):
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="AI service not configured")
    session_id = payload.session_id or str(uuid.uuid4())
    db = get_db()

    # Build context
    context_block = ""
    if payload.include_market_context:
        indices = await market_provider.get_indices()
        idx_lines = [f"{i['symbol']}: ₹{i['ltp']} ({'+' if i['change']>=0 else ''}{i['change_pct']}%)" for i in indices]
        ctx = "Current Indian Market Snapshot:\n" + "\n".join(idx_lines)
        status = await market_provider.get_market_status()
        ctx += f"\nMarket Status: {status['status']} | IST: {status['ist_time']} | Source: {status.get('_source', 'SIM')}"
        context_block = f"\n\n[MARKET_CONTEXT]\n{ctx}\n[/MARKET_CONTEXT]\n"

    chat_client = LlmChat(
        api_key=api_key,
        session_id=session_id,
        system_message=SYSTEM_PROMPT + context_block,
    ).with_model("openai", "gpt-5.2")

    try:
        response = await chat_client.send_message(UserMessage(text=payload.message))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI service error: {str(exc)[:200]}")

    # Persist conversation
    await db.ai_messages.insert_one({
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "session_id": session_id,
        "user_message": payload.message,
        "ai_response": response,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    return {
        "session_id": session_id,
        "response": response,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/signal")
async def generate_signal(payload: SignalRequest, user: dict = Depends(get_current_user)):
    """Generate an AI trading signal for a given symbol."""
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="AI service not configured")
    symbol = payload.symbol.upper()
    quote = await market_provider.get_quote(symbol)
    if quote is None:
        raise HTTPException(status_code=404, detail="Symbol not found")
    chain = None
    if symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY"):
        chain = await market_provider.get_option_chain(symbol)

    context = (
        f"Symbol: {symbol}\n"
        f"LTP: ₹{quote['ltp']} | Change: {quote['change_pct']}%\n"
        f"Day High: ₹{quote['high']} | Day Low: ₹{quote['low']}\n"
        f"Volume: {quote['volume']:,}\n"
    )
    if chain:
        context += (
            f"\nOptions Snapshot:\n"
            f"ATM Strike: {chain['atm']} | PCR: {chain['pcr']} | Max Pain: {chain['max_pain']}\n"
            f"Expiry: {chain['expiry']}\n"
        )

    chat_client = LlmChat(
        api_key=api_key,
        session_id=f"signal-{user['id']}-{uuid.uuid4()}",
        system_message=(
            SYSTEM_PROMPT +
            "\n\nReturn a concise trade signal in this exact structure:\n"
            "BIAS: <BULLISH/BEARISH/NEUTRAL>\n"
            "ENTRY: <price>\n"
            "TARGET: <price>\n"
            "STOPLOSS: <price>\n"
            "SETUP: <one line>\n"
            "OPTION_STRATEGY: <if applicable>\n"
            "CONFIDENCE: <LOW/MEDIUM/HIGH>\n"
            "RATIONALE: <2-3 lines>\n"
        ),
    ).with_model("openai", "gpt-5.2")

    try:
        response = await chat_client.send_message(
            UserMessage(text=f"Generate a trading signal based on this snapshot:\n{context}")
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI service error: {str(exc)[:200]}")

    return {
        "symbol": symbol,
        "snapshot": quote,
        "signal_text": response,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/history")
async def history(user: dict = Depends(get_current_user), session_id: Optional[str] = None):
    db = get_db()
    query = {"user_id": user["id"]}
    if session_id:
        query["session_id"] = session_id
    docs = await db.ai_messages.find(
        query, {"_id": 0, "user_id": 0}
    ).sort("created_at", -1).limit(50).to_list(50)
    return list(reversed(docs))

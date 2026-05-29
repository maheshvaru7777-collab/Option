"""Real backtest engine — runs strategies on historical OHLCV from Fyers (with mock fallback).

Supports:
- Conditions on RSI / EMA / VWAP / Supertrend
- Operators: above / below / crosses_above / crosses_below
- Target / Stoploss percentage exits
- Brokerage + slippage simulation
- Walk-forward bar-by-bar
"""
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
import logging

import market_provider
from indicators import sma, ema, rsi, macd, vwap, supertrend, crossed_above, crossed_below

logger = logging.getLogger("backtest")

# Brokerage assumptions (intraday Fyers): ~0.03% per leg or ₹20 max
BROKERAGE_PCT = 0.0003
BROKERAGE_MAX = 20.0
SLIPPAGE_BPS = 2  # 2 bps per leg


def _brokerage(value: float) -> float:
    return min(BROKERAGE_MAX, value * BROKERAGE_PCT)


def _apply_slippage(price: float, side: str) -> float:
    bps = SLIPPAGE_BPS / 10000
    return price * (1 + bps) if side == "BUY" else price * (1 - bps)


def _eval_condition(cond: dict, ctx_now: dict, ctx_prev: dict) -> bool:
    """Evaluate a single condition at current bar with previous bar context."""
    ind = cond["indicator"].upper()
    op = cond["operator"]
    val = float(cond["value"])

    now_v = ctx_now.get(ind)
    prev_v = ctx_prev.get(ind)
    if now_v is None:
        return False
    price_now = ctx_now.get("CLOSE")
    price_prev = ctx_prev.get("CLOSE")

    # For PRICE-vs-indicator conditions, "above 100" on RSI means RSI > 100,
    # while EMA above/below uses price-vs-EMA crossover semantics.
    if ind in ("RSI",):
        if op == "above":
            return now_v > val
        if op == "below":
            return now_v < val
        if op == "crosses_above":
            return prev_v is not None and prev_v <= val < now_v
        if op == "crosses_below":
            return prev_v is not None and prev_v >= val > now_v

    if ind in ("EMA", "SMA", "VWAP", "SUPERTREND"):
        # use price-vs-indicator crossover semantics
        if op == "above":
            return price_now is not None and price_now > now_v
        if op == "below":
            return price_now is not None and price_now < now_v
        if op == "crosses_above":
            return crossed_above(price_prev, prev_v, price_now, now_v)
        if op == "crosses_below":
            return crossed_below(price_prev, prev_v, price_now, now_v)

    return False


async def run_backtest(strategy: dict, lookback_days: int = 90, starting_capital: float = 100000.0) -> dict:
    """Run backtest on historical Fyers data."""
    symbol = strategy["symbol"]
    timeframe = strategy["timeframe"]
    side_buy = strategy["side"] == "BUY"
    target_pct = strategy["target_pct"]
    stop_pct = strategy["stoploss_pct"]
    qty = max(1, strategy["qty"])
    entry_conds = strategy.get("entry_conditions") or []
    exit_conds = strategy.get("exit_conditions") or []

    # Determine count of candles based on lookback
    tf_to_minutes = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "1d": 1440}
    minutes_per_bar = tf_to_minutes.get(timeframe, 5)
    # Indian market trades ~6.25 hours/day = 375 min
    bars_per_day = max(1, 375 // minutes_per_bar) if minutes_per_bar < 1440 else 1
    target_count = min(500, max(50, bars_per_day * lookback_days))
    candles = await market_provider.get_candles(symbol, timeframe, target_count)
    source = candles[0].get("_source", "SIM") if candles else "SIM"

    if not candles or len(candles) < 30:
        return {
            "strategy_id": strategy.get("id"),
            "error": "Insufficient historical data",
            "source": source,
            "candles_used": len(candles) if candles else 0,
            "starting_capital": starting_capital,
            "ending_capital": starting_capital,
            "total_trades": 0,
            "wins": 0, "losses": 0, "win_rate": 0, "total_pnl": 0,
            "avg_win": 0, "avg_loss": 0, "profit_factor": 0,
            "max_drawdown_pct": 0,
            "trades": [], "equity_curve": [],
        }

    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    volumes = [c["volume"] for c in candles]

    # Precompute indicators
    indicators_state = {
        "EMA": ema(closes, 20),
        "SMA": sma(closes, 20),
        "RSI": rsi(closes, 14),
        "VWAP": vwap(highs, lows, closes, volumes),
    }
    st_vals, st_dir = supertrend(highs, lows, closes, 10, 3.0)
    indicators_state["SUPERTREND"] = st_vals

    # Default rule when no conditions specified
    use_default = not entry_conds
    default_ema_short = ema(closes, 9)
    default_ema_long = ema(closes, 21)

    equity = starting_capital
    equity_curve = [{"time": candles[0]["time"], "value": equity}]
    trades = []
    in_pos = False
    entry_price = 0
    entry_time = 0
    entry_index = 0

    for i in range(1, len(candles)):
        ctx_now = {
            "CLOSE": closes[i], "HIGH": highs[i], "LOW": lows[i],
            "EMA": indicators_state["EMA"][i],
            "SMA": indicators_state["SMA"][i],
            "RSI": indicators_state["RSI"][i],
            "VWAP": indicators_state["VWAP"][i],
            "SUPERTREND": indicators_state["SUPERTREND"][i],
        }
        ctx_prev = {
            "CLOSE": closes[i - 1], "HIGH": highs[i - 1], "LOW": lows[i - 1],
            "EMA": indicators_state["EMA"][i - 1],
            "SMA": indicators_state["SMA"][i - 1],
            "RSI": indicators_state["RSI"][i - 1],
            "VWAP": indicators_state["VWAP"][i - 1],
            "SUPERTREND": indicators_state["SUPERTREND"][i - 1],
        }

        if not in_pos:
            # Check entry signal
            if use_default:
                # Default: 9-EMA crosses 21-EMA in trade direction
                a_prev, a_curr = default_ema_short[i - 1], default_ema_short[i]
                b_prev, b_curr = default_ema_long[i - 1], default_ema_long[i]
                trigger = (
                    crossed_above(a_prev, b_prev, a_curr, b_curr) if side_buy
                    else crossed_below(a_prev, b_prev, a_curr, b_curr)
                )
            else:
                trigger = all(_eval_condition(c, ctx_now, ctx_prev) for c in entry_conds)

            if trigger:
                in_pos = True
                entry_price = _apply_slippage(closes[i], strategy["side"])
                entry_time = candles[i]["time"]
                entry_index = i
        else:
            close = closes[i]
            high = highs[i]
            low = lows[i]
            sign = 1 if side_buy else -1
            hit_target = ((high if side_buy else low) - entry_price) / entry_price * 100 * sign >= target_pct
            hit_stop = ((low if side_buy else high) - entry_price) / entry_price * 100 * sign <= -stop_pct
            # exit conditions
            user_exit = False
            if exit_conds:
                user_exit = all(_eval_condition(c, ctx_now, ctx_prev) for c in exit_conds)
            exit_signal = hit_target or hit_stop or user_exit

            if exit_signal:
                if hit_target:
                    exit_price = entry_price * (1 + sign * target_pct / 100)
                elif hit_stop:
                    exit_price = entry_price * (1 - sign * stop_pct / 100)
                else:
                    exit_price = close
                exit_price = _apply_slippage(exit_price, "SELL" if side_buy else "BUY")
                gross_pnl = (exit_price - entry_price) * qty * sign
                fees = _brokerage(entry_price * qty) + _brokerage(exit_price * qty)
                pnl = gross_pnl - fees
                equity += pnl
                trades.append({
                    "entry_time": entry_time,
                    "exit_time": candles[i]["time"],
                    "entry": round(entry_price, 2),
                    "exit": round(exit_price, 2),
                    "qty": qty,
                    "side": strategy["side"],
                    "pnl": round(pnl, 2),
                    "return_pct": round(((exit_price - entry_price) / entry_price) * 100 * sign, 2),
                    "fees": round(fees, 2),
                    "bars_held": i - entry_index,
                    "exit_reason": "TARGET" if hit_target else ("STOPLOSS" if hit_stop else "SIGNAL"),
                })
                equity_curve.append({"time": candles[i]["time"], "value": round(equity, 2)})
                in_pos = False

    # Force close last open position at last close
    if in_pos:
        last = candles[-1]
        exit_price = _apply_slippage(last["close"], "SELL" if side_buy else "BUY")
        sign = 1 if side_buy else -1
        gross_pnl = (exit_price - entry_price) * qty * sign
        fees = _brokerage(entry_price * qty) + _brokerage(exit_price * qty)
        pnl = gross_pnl - fees
        equity += pnl
        trades.append({
            "entry_time": entry_time,
            "exit_time": last["time"],
            "entry": round(entry_price, 2),
            "exit": round(exit_price, 2),
            "qty": qty,
            "side": strategy["side"],
            "pnl": round(pnl, 2),
            "return_pct": round(((exit_price - entry_price) / entry_price) * 100 * sign, 2),
            "fees": round(fees, 2),
            "bars_held": len(candles) - 1 - entry_index,
            "exit_reason": "EOD",
        })
        equity_curve.append({"time": last["time"], "value": round(equity, 2)})

    # Stats
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    total_pnl = sum(t["pnl"] for t in trades)
    gross_win = sum(t["pnl"] for t in wins)
    gross_loss = abs(sum(t["pnl"] for t in losses))
    # Max drawdown
    peak = starting_capital
    max_dd = 0
    for p in equity_curve:
        peak = max(peak, p["value"])
        dd = (peak - p["value"]) / peak * 100 if peak else 0
        max_dd = max(max_dd, dd)
    # Sharpe (approximate — annualized per timeframe)
    returns = []
    prev = starting_capital
    for p in equity_curve[1:]:
        returns.append((p["value"] - prev) / prev if prev else 0)
        prev = p["value"]
    mean_r = sum(returns) / len(returns) if returns else 0
    var = sum((r - mean_r) ** 2 for r in returns) / len(returns) if returns else 0
    std = var ** 0.5
    # Trade-based Sharpe (un-annualized — meaningful only with N>=10 trades)
    if std > 0 and len(returns) >= 2:
        sharpe = mean_r / std
        # cap to reasonable display range
        sharpe = max(-5.0, min(5.0, sharpe))
    else:
        sharpe = 0

    return {
        "strategy_id": strategy.get("id"),
        "source": source,
        "candles_used": len(candles),
        "lookback_days": lookback_days,
        "timeframe": timeframe,
        "starting_capital": starting_capital,
        "ending_capital": round(equity, 2),
        "total_trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round((len(wins) / len(trades)) * 100, 2) if trades else 0,
        "total_pnl": round(total_pnl, 2),
        "total_return_pct": round((equity - starting_capital) / starting_capital * 100, 2),
        "avg_win": round(gross_win / len(wins), 2) if wins else 0,
        "avg_loss": round(-gross_loss / len(losses), 2) if losses else 0,
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else 0,
        "max_drawdown_pct": round(max_dd, 2),
        "sharpe": round(sharpe, 2),
        "avg_bars_held": round(sum(t["bars_held"] for t in trades) / len(trades), 1) if trades else 0,
        "trades": trades,
        "equity_curve": equity_curve,
    }

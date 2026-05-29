"""Technical indicators — pure Python (no pandas/numpy required, fast enough)."""
from typing import List, Optional


def sma(values: List[float], period: int) -> List[Optional[float]]:
    out = [None] * len(values)
    if period <= 0:
        return out
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= period:
            running -= values[i - period]
        if i >= period - 1:
            out[i] = running / period
    return out


def ema(values: List[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if not values or period <= 0:
        return out
    k = 2 / (period + 1)
    # seed with SMA of first `period` values
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    for i in range(period, len(values)):
        out[i] = (values[i] - out[i - 1]) * k + out[i - 1]
    return out


def rsi(closes: List[float], period: int = 14) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(closes)
    if len(closes) < period + 1:
        return out
    gains: List[float] = [0.0]
    losses: List[float] = [0.0]
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    # Wilder smoothing
    avg_gain = sum(gains[1:period + 1]) / period
    avg_loss = sum(losses[1:period + 1]) / period
    out[period] = 100 - (100 / (1 + (avg_gain / avg_loss))) if avg_loss > 0 else 100
    for i in range(period + 1, len(closes)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            out[i] = 100
        else:
            rs = avg_gain / avg_loss
            out[i] = 100 - (100 / (1 + rs))
    return out


def macd(closes: List[float], fast: int = 12, slow: int = 26, signal_p: int = 9):
    fast_ema = ema(closes, fast)
    slow_ema = ema(closes, slow)
    macd_line = [
        (f - s) if f is not None and s is not None else None
        for f, s in zip(fast_ema, slow_ema)
    ]
    # signal line = EMA of macd (skip Nones)
    valid_macd = [v for v in macd_line if v is not None]
    sig_full = ema(valid_macd, signal_p)
    signal = [None] * len(closes)
    j = 0
    for i, v in enumerate(macd_line):
        if v is not None:
            signal[i] = sig_full[j] if j < len(sig_full) else None
            j += 1
    histogram = [
        (m - s) if (m is not None and s is not None) else None
        for m, s in zip(macd_line, signal)
    ]
    return macd_line, signal, histogram


def atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(closes)
    if len(closes) < period + 1:
        return out
    trs: List[float] = []
    for i in range(len(closes)):
        if i == 0:
            trs.append(highs[i] - lows[i])
        else:
            trs.append(max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            ))
    sum_first = sum(trs[1:period + 1])
    out[period] = sum_first / period
    for i in range(period + 1, len(closes)):
        out[i] = (out[i - 1] * (period - 1) + trs[i]) / period
    return out


def vwap(highs: List[float], lows: List[float], closes: List[float], volumes: List[float]) -> List[Optional[float]]:
    """Session VWAP — cumulative from start of supplied series."""
    out: List[Optional[float]] = []
    cum_pv = 0.0
    cum_v = 0.0
    for h, lo, c, v in zip(highs, lows, closes, volumes):
        typical = (h + lo + c) / 3
        cum_pv += typical * v
        cum_v += v
        out.append(cum_pv / cum_v if cum_v > 0 else None)
    return out


def supertrend(highs: List[float], lows: List[float], closes: List[float], period: int = 10, multiplier: float = 3.0):
    """Returns supertrend value and trend direction (+1 bullish, -1 bearish)."""
    atr_vals = atr(highs, lows, closes, period)
    st: List[Optional[float]] = [None] * len(closes)
    direction: List[Optional[int]] = [None] * len(closes)
    for i in range(len(closes)):
        if atr_vals[i] is None:
            continue
        hl2 = (highs[i] + lows[i]) / 2
        upper = hl2 + multiplier * atr_vals[i]
        lower = hl2 - multiplier * atr_vals[i]
        if i == 0 or st[i - 1] is None:
            st[i] = lower
            direction[i] = 1
        else:
            prev_st = st[i - 1]
            if closes[i] > prev_st:
                st[i] = max(lower, prev_st)
                direction[i] = 1
            else:
                st[i] = min(upper, prev_st)
                direction[i] = -1
    return st, direction


def crossed_above(prev_a, prev_b, curr_a, curr_b) -> bool:
    return prev_a is not None and prev_b is not None and curr_a is not None and curr_b is not None \
        and prev_a <= prev_b and curr_a > curr_b


def crossed_below(prev_a, prev_b, curr_a, curr_b) -> bool:
    return prev_a is not None and prev_b is not None and curr_a is not None and curr_b is not None \
        and prev_a >= prev_b and curr_a < curr_b

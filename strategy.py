"""Trend-pullback strategy: 4H trend bias -> 1H pullback to EMA20/50 -> candle confirmation."""
from dataclasses import dataclass, field

from indicators import atr, ema, rsi


@dataclass
class Setup:
    symbol: str
    side: str            # "long" or "short"
    entry: float
    sl: float
    tps: dict            # {"TP1 (1R)": price, ...}
    score: int
    reasons: list = field(default_factory=list)


def resample_4h(df):
    return df.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def htf_bias(df) -> str:
    h4 = resample_4h(df)
    if len(h4) < 60:
        return "none"
    e20, e50 = ema(h4.close, 20), ema(h4.close, 50)
    c = h4.close.iloc[-1]
    if c > e50.iloc[-1] and e20.iloc[-1] > e50.iloc[-1] and e50.iloc[-1] > e50.iloc[-4]:
        return "long"
    if c < e50.iloc[-1] and e20.iloc[-1] < e50.iloc[-1] and e50.iloc[-1] < e50.iloc[-4]:
        return "short"
    return "none"


def find_setup(symbol: str, df):
    """Returns (Setup or None, message). Evaluated on the last CLOSED 1H candle."""
    bias = htf_bias(df)
    if bias == "none":
        return None, "No clear 4H trend (choppy) - no trade."

    d = df.copy()
    d["e20"], d["e50"], d["atr"], d["rsi"] = ema(d.close, 20), ema(d.close, 50), atr(d), rsi(d.close)
    if bias == "short":
        # mirror the market so the same 'long' logic can be reused for shorts
        d = d.assign(open=-d.open, high=-d.low, low=-d.high, close=-d.close, e20=-d.e20, e50=-d.e50, rsi=100 - d.rsi)

    last, prev, recent = d.iloc[-1], d.iloc[-2], d.iloc[-6:]
    a = float(last.atr)

    pulled_back = bool((recent.low <= recent.e20 + 0.25 * a).any())
    trend_held = bool(last.close > last.e50 and (recent.low >= recent.e50 - a).all())
    if not (pulled_back and trend_held):
        return None, f"4H bias is {bias}, but no clean pullback to the EMA20/50 zone yet - wait."

    body = abs(last.close - last.open)
    rng = last.high - last.low
    engulf = bool(last.close > last.open and prev.close < prev.open and last.close >= prev.open and last.open <= prev.close)
    lower_wick = min(last.open, last.close) - last.low
    pin = bool(rng > 0 and lower_wick / rng >= 0.55 and lower_wick >= 2 * body)
    if not (engulf or pin):
        return None, "Pullback is there, but no engulfing/pin-bar confirmation candle yet - wait."
    if not (40 <= last.rsi <= 70):
        return None, "RSI outside the healthy 40-70 zone - skip."

    entry = float(last.close)
    sl = float(recent.low.min() - 0.1 * a)
    risk = entry - sl
    if not (0.5 * a <= risk <= 2.5 * a):
        return None, "Stop distance is too tight or too wide for current volatility - skip."

    score, reasons = 50, [f"4H trend is {bias}", "1H pullback into EMA20/50 zone"]
    if engulf and pin:
        score += 15; reasons.append("Engulfing candle + pin-bar rejection")
    elif engulf:
        score += 10; reasons.append("Engulfing confirmation candle")
    else:
        score += 8; reasons.append("Pin-bar rejection candle")
    if d.e20.iloc[-1] > d.e20.iloc[-5]:
        score += 10; reasons.append("1H EMA20 sloping with the trend")
    if 45 <= last.rsi <= 62:
        score += 10; reasons.append("RSI in a healthy zone (not stretched)")
    if risk <= 1.5 * a:
        score += 10; reasons.append("Tight, well-defined stop")

    if bias == "short":
        entry, sl = -entry, -sl
    s = 1 if bias == "long" else -1
    tps = {f"TP{k} ({k}R)": entry + s * risk * k for k in (1, 2, 3)}
    return Setup(symbol, bias, entry, sl, tps, min(score, 100), reasons), "Setup found."

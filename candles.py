"""How candles work: anatomy + pattern detection.  (Plain-English guide: LEARN.md)"""
import numpy as np
import pandas as pd

BULL = ["hammer", "bull_pin", "bull_engulf", "morning_star", "bull_harami", "tweezer_bottom", "three_white"]
BEAR = ["shooting_star", "bear_pin", "bear_engulf", "evening_star", "bear_harami", "tweezer_top", "three_black"]


def anatomy(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = df.open, df.high, df.low, df.close
    rng = h - l
    body = (c - o).abs()
    return pd.DataFrame({
        "body": body, "range": rng,
        "upper": h - np.maximum(o, c), "lower": np.minimum(o, c) - l,
        "body_pct": (body / rng.replace(0, np.nan)).fillna(0), "bull": c > o,
    }, index=df.index)


def patterns(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = df.open, df.high, df.low, df.close
    a = anatomy(df)
    rng = a["range"].replace(0, np.nan)
    body, uw, lw, bp = a.body, a.upper, a.lower, a.body_pct
    bull, bear = c > o, c < o
    po, ph, pl, pc, pbody = o.shift(), h.shift(), l.shift(), c.shift(), body.shift()
    down, up = c.shift(1) < c.shift(8), c.shift(1) > c.shift(8)
    avg = a["range"].rolling(14).mean()

    P = pd.DataFrame(index=df.index)
    P["doji"] = bp < 0.1
    P["marubozu_bull"] = bull & (bp >= 0.9)
    P["marubozu_bear"] = bear & (bp >= 0.9)
    P["inside_bar"] = (h < ph) & (l > pl)
    P["hammer"] = down & (lw >= 2 * body) & (uw <= 0.25 * rng) & (bp > 0.02)
    P["shooting_star"] = up & (uw >= 2 * body) & (lw <= 0.25 * rng) & (bp > 0.02)
    P["bull_pin"] = (lw / rng >= 0.6) & (body <= 0.3 * rng)
    P["bear_pin"] = (uw / rng >= 0.6) & (body <= 0.3 * rng)
    P["bull_engulf"] = bull & (pc < po) & (c >= po) & (o <= pc) & (body > pbody)
    P["bear_engulf"] = bear & (pc > po) & (c <= po) & (o >= pc) & (body > pbody)
    P["morning_star"] = ((c.shift(2) < o.shift(2)) & (bp.shift(2) > 0.5) & (bp.shift(1) < 0.3)
                         & bull & (c > (o.shift(2) + c.shift(2)) / 2))
    P["evening_star"] = ((c.shift(2) > o.shift(2)) & (bp.shift(2) > 0.5) & (bp.shift(1) < 0.3)
                         & bear & (c < (o.shift(2) + c.shift(2)) / 2))
    P["bull_harami"] = (pc < po) & (pbody > 0.5 * avg.shift()) & bull & (o > pc) & (c < po) & (body < pbody)
    P["bear_harami"] = (pc > po) & (pbody > 0.5 * avg.shift()) & bear & (o < pc) & (c > po) & (body < pbody)
    P["tweezer_bottom"] = ((l - pl).abs() <= 0.05 * avg) & (pc < po) & bull & down
    P["tweezer_top"] = ((h - ph).abs() <= 0.05 * avg) & (pc > po) & bear & up
    strong = bp > 0.5
    P["three_white"] = (bull & bull.shift(1, fill_value=False) & bull.shift(2, fill_value=False) & (c > pc)
                        & (pc > c.shift(2)) & strong & strong.shift(1, fill_value=False) & strong.shift(2, fill_value=False))
    P["three_black"] = (bear & bear.shift(1, fill_value=False) & bear.shift(2, fill_value=False) & (c < pc)
                        & (pc < c.shift(2)) & strong & strong.shift(1, fill_value=False) & strong.shift(2, fill_value=False))
    return P.fillna(False).astype(bool)


def last_patterns(df: pd.DataFrame, bars: int = 2):
    """Pattern names seen on the last `bars` closed candles, split into bullish / bearish / neutral."""
    P = patterns(df).iloc[-bars:]
    seen = [c for c in P.columns if P[c].any()]
    bu = [p for p in seen if p in BULL or p == "marubozu_bull"]
    be = [p for p in seen if p in BEAR or p == "marubozu_bear"]
    ne = [p for p in seen if p not in bu and p not in be]
    return bu, be, ne


def describe(df: pd.DataFrame) -> str:
    a = anatomy(df).iloc[-1]
    side = "Bullish (buyers closed it higher)" if a.bull else "Bearish (sellers closed it lower)"
    rng = a["range"] or 1e-12
    text = (f"{side}. Body {a.body_pct * 100:.0f}% of the range, upper wick {a.upper / rng * 100:.0f}%, "
            f"lower wick {a.lower / rng * 100:.0f}%.")
    if a.body_pct >= 0.7:
        text += " Big body = strong conviction."
    elif a.body_pct <= 0.15:
        text += " Tiny body = indecision."
    if a.lower / rng >= 0.5:
        text += " Long lower wick = sellers pushed down but were rejected."
    if a.upper / rng >= 0.5:
        text += " Long upper wick = buyers pushed up but were rejected."
    bu, be, ne = last_patterns(df)
    if bu or be or ne:
        text += " Patterns (last 2 candles): " + ", ".join(bu + be + ne) + "."
    return text

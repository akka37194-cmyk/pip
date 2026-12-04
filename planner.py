"""Combines everything into one trade plan: baseline setup + validated-strategy consensus + candles + news + risk."""
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from config import TAKE_SCORE
from risk import lot_size, money_at_risk
from strategies_lib import Ctx


def consensus(votes):
    longs = [v for v in votes if v["side"] == 1]
    shorts = [v for v in votes if v["side"] == -1]
    wl, ws = sum(v["weight"] for v in longs), sum(v["weight"] for v in shorts)
    side = 1 if wl > ws else (-1 if ws > wl else 0)
    return dict(n=len(votes), long=len(longs), short=len(shorts), flat=len(votes) - len(longs) - len(shorts), side=side,
                agree=(max(wl, ws) / (wl + ws)) if (wl + ws) else 0.0, active=len(longs) + len(shorts),
                top=[v for v in sorted(votes, key=lambda v: -v["weight"]) if v["side"] != 0][:6])


@dataclass
class Plan:
    symbol: str
    side: str
    entry: float
    sl: float
    tps: dict
    source: str
    lots: float = 0.0
    sl_pips: float = 0.0
    risk_money: float = 0.0
    limit_entry: Optional[float] = None
    reasons: list = field(default_factory=list)


def build_plan(symbol, df, setup, cons, risk_amt, max_lots):
    atr = float(Ctx(df).atr(14)[-1])
    last = float(df.close.iloc[-1])
    plan = None
    if setup:
        plan = Plan(symbol, setup.side, setup.entry, setup.sl, dict(setup.tps), "Trend-pullback setup", reasons=list(setup.reasons))
    elif cons["side"] != 0 and cons["active"] >= 3 and cons["agree"] >= 0.7:
        agreeing = [v for v in cons["top"] if v["side"] == cons["side"]] or []
        sl_mult = float(np.median([v["sl"] for v in agreeing])) if agreeing else 1.5
        s = cons["side"]
        risk = sl_mult * atr
        plan = Plan(symbol, "long" if s == 1 else "short", last, last - s * risk,
                    {f"TP{k} ({k}R)": last + s * risk * k for k in (1, 2, 3)},
                    f"Strategy consensus ({cons['active']} validated strategies agree)",
                    reasons=[f"{cons['long']} long vs {cons['short']} short signals among validated strategies"])
    if not plan:
        return None
    plan.lots, plan.sl_pips = lot_size(symbol, plan.entry, plan.sl, risk_amt, max_lots)
    plan.risk_money = money_at_risk(symbol, plan.entry, plan.sl, plan.lots)
    side = 1 if plan.side == "long" else -1
    plan.limit_entry = plan.entry - side * 0.25 * atr      # a slightly better price if the market dips back
    return plan


def confluence(plan, setup, cons, candle, news, events, blackout):
    """Transparent 0-100 score. Each part is shown in the report so you can see WHY."""
    parts = {}
    if not plan:
        return 0, {"setup": 0, "strategies": 0, "candles": 0, "news": 0}
    s = 1 if plan.side == "long" else -1
    parts["setup"] = round(setup.score * 0.35) if setup else 0                      # max 35
    same = cons["long"] if s == 1 else cons["short"]
    opp = cons["short"] if s == 1 else cons["long"]
    parts["strategies"] = max(0, min(35, 7 * same) - 8 * opp)                        # max 35
    bu, be = candle
    mine, theirs = (bu, be) if s == 1 else (be, bu)
    parts["candles"] = 15 if mine and not theirs else (-10 if theirs and not mine else 5)  # max 15
    ev_pen = 4 * len(events) if events is not None else 6
    heat = min(1.0, (news or {}).get("impact_total", 0) / 25) if news and news.get("live") else 0.3
    parts["news"] = 0 if blackout else max(0, round(15 - 8 * heat - ev_pen))          # max 15
    return max(0, min(100, sum(parts.values()))), parts


def verdict(plan, score, risk_amt, blackout, rules, weekend_risk):
    if not plan:
        return "NO TRADE", "No setup and no strategy consensus today."
    if risk_amt <= 0:
        return "SKIP", "Risk limit reached - do not trade."
    if plan.lots < 0.01:
        return "SKIP", "Stop is too wide for your risk budget (lot size < 0.01)."
    if blackout:
        return "WAIT", f"High-impact news within the blackout window ({rules.news_blackout_min}+ min)."
    if weekend_risk and not rules.weekend_holding_allowed:
        return "WAIT", "Friday: your account type must be flat before market close."
    if score >= TAKE_SCORE:
        return "TAKE", f"Confluence {score}/100."
    if score >= TAKE_SCORE - 15:
        return "WAIT", f"Confluence {score}/100 - not enough yet."
    return "SKIP", f"Confluence {score}/100 - too weak."

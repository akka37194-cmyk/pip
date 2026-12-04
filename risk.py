"""Position sizing + prop-firm rule guard."""
import math
from dataclasses import dataclass
from typing import Optional

# symbol: (pip/point size, USD value of 1 pip per 1.00 lot).  APPROXIMATE - VERIFY with your broker's contract specs!
# pip_value None = analysis-only instrument (no lot sizing).
SPECS = {
    "EURUSD": (0.0001, 10.0),
    "GBPUSD": (0.0001, 10.0),
    "USDJPY": (0.01, 6.5),      # varies with USDJPY rate
    "XAUUSD": (0.1, 10.0),
    "USOIL": (0.01, 10.0),
    "US30": (1.0, 1.0),
    "NAS100": (1.0, 1.0),
    "GER40": (1.0, 1.1),        # EUR-denominated
    "BTCUSD": (1.0, 1.0),
    "USDINR": (0.01, None),     # analysis only
    "NIFTY50": (1.0, None),     # analysis only
}


@dataclass
class Account:
    start_balance: float
    equity: float
    day_start_equity: float
    peak_equity: Optional[float] = None


def floors(rules, acct: Account):
    """(firm daily floor, firm max-loss floor) in account currency."""
    firm_daily = acct.day_start_equity * (1 - rules.max_daily_loss_pct / 100)
    if rules.trailing_drawdown:
        peak = max(acct.peak_equity or acct.equity, acct.equity)
        total = min(peak * (1 - rules.max_total_loss_pct / 100), acct.start_balance)  # locks at start balance
    else:
        total = acct.start_balance * (1 - rules.max_total_loss_pct / 100)
    return firm_daily, total


def risk_budget(rules, acct: Account, base_risk_pct: float, self_daily_stop_pct: float):
    """How much money may be risked on the next trade. Never more than half of the remaining buffer."""
    daily_stop = min(self_daily_stop_pct, 0.4 * rules.max_daily_loss_pct)
    daily_floor = acct.day_start_equity * (1 - daily_stop / 100)
    firm_daily_floor, total_floor = floors(rules, acct)

    daily_left = acct.equity - daily_floor
    total_left = acct.equity - total_floor
    info = (f"own daily stop at {daily_floor:,.2f} | firm daily limit at {firm_daily_floor:,.2f} | "
            f"firm max-loss floor at {total_floor:,.2f}")
    if total_left <= 0:
        return 0.0, "STOP: max-loss floor reached. " + info
    if daily_left <= 0:
        return 0.0, "STOP for today: your own daily loss limit is hit. " + info

    base = acct.equity * base_risk_pct / 100
    allowed = min(base, 0.5 * daily_left, 0.5 * total_left)
    note = "OK" if allowed >= base else "Risk reduced because you are close to a limit"
    return allowed, f"{note}. " + info


def lot_size(symbol: str, entry: float, sl: float, risk_amount: float, max_lots: float = 20.0):
    pip, pip_value = SPECS[symbol]
    sl_pips = abs(entry - sl) / pip
    if not pip_value or sl_pips <= 0:
        return 0.0, sl_pips
    lots = math.floor(min(risk_amount / (sl_pips * pip_value), max_lots) * 100) / 100
    return lots, sl_pips


def money_at_risk(symbol: str, entry: float, sl: float, lots: float) -> float:
    pip, pip_value = SPECS[symbol]
    if not pip_value:
        return 0.0
    return abs(entry - sl) / pip * pip_value * lots

"""Tracks your funded-account progress day by day so risk limits are always accurate.

    python tracker.py init --firm fp_2step_std_p1 --balance 10000
    python tracker.py log --symbol EURUSD --side long --pnl -48.5 --note "stopped out"
    python tracker.py status
    python tracker.py setequity 10120.50        # sync with your platform's equity any time
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

from config import DEFAULT_FIRM, PLATFORM_UTC_OFFSET_H, PRESETS
from risk import Account, floors

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")


def today():
    return (datetime.now(timezone.utc) + timedelta(hours=PLATFORM_UTC_OFFSET_H)).strftime("%Y-%m-%d")


def load():
    if not os.path.exists(STATE):
        return None
    with open(STATE) as f:
        return json.load(f)


def save(s):
    with open(STATE, "w") as f:
        json.dump(s, f, indent=1)


def new_state(firm, balance):
    return dict(firm=firm, start_balance=balance, equity=balance, peak_equity=balance, day=today(),
                day_start_equity=balance, trades=[], history=[dict(date=today(), equity=balance)])


def roll_day(s):
    if s["day"] != today():
        s["day"] = today()
        s["day_start_equity"] = s["equity"]
        s["history"].append(dict(date=today(), equity=s["equity"]))
    return s


def set_equity(s, eq):
    s["equity"] = round(eq, 2)
    s["peak_equity"] = max(s["peak_equity"], s["equity"])
    return s


def log_trade(s, symbol, side, pnl, note=""):
    roll_day(s)
    s["trades"].append(dict(ts=datetime.now().isoformat(timespec="seconds"), day=s["day"], symbol=symbol, side=side,
                            pnl=pnl, note=note))
    return set_equity(s, s["equity"] + pnl)


def account(s):
    roll_day(s)
    return Account(s["start_balance"], s["equity"], s["day_start_equity"], s["peak_equity"])


def progress(s, rules):
    """Numbers the dashboard shows. Percent-of-limit values are 0-100+ (100 = breach)."""
    roll_day(s)
    acct = account(s)
    fd, ft = floors(rules, acct)
    pnl = s["equity"] - s["start_balance"]
    target_amt = s["start_balance"] * rules.profit_target_pct / 100
    day_pnl = s["equity"] - s["day_start_equity"]
    daily_room = s["day_start_equity"] - fd
    total_room = (min(s["peak_equity"], 1e18) if rules.trailing_drawdown else s["start_balance"]) - ft
    days = len({t["day"] for t in s["trades"]})
    return dict(
        equity=s["equity"], start=s["start_balance"], pnl=pnl, pnl_pct=pnl / s["start_balance"] * 100,
        target_pct=rules.profit_target_pct, target_progress=(pnl / target_amt * 100) if target_amt else None,
        day_pnl=day_pnl, daily_used=max(0.0, -day_pnl) / daily_room * 100 if daily_room else 0.0, daily_floor=fd,
        total_used=max(0.0, total_room - (s["equity"] - ft)) / total_room * 100 if total_room else 0.0, total_floor=ft,
        days_traded=days, min_days=rules.min_trading_days, trades=len(s["trades"]))


def status_text(s, rules):
    p = progress(s, rules)
    tgt = f"{p['target_progress']:.0f}% of the {rules.profit_target_pct}% target" if p["target_progress"] is not None else "no profit target"
    return (f"{rules.name}\nEquity {p['equity']:,.2f} (start {p['start']:,.2f}) | P&L {p['pnl']:+,.2f} ({p['pnl_pct']:+.2f}%) = {tgt}\n"
            f"Today {p['day_pnl']:+,.2f} | daily-loss limit used {p['daily_used']:.0f}% (floor {p['daily_floor']:,.2f})\n"
            f"Max-loss limit used {p['total_used']:.0f}% (floor {p['total_floor']:,.2f}) | trading days {p['days_traded']}/{p['min_days']}")


def load_or_default(firm=None):
    s = load()
    if s:
        rules = PRESETS[s["firm"] if not firm else firm]
        return s, rules, False
    rules = PRESETS[firm or DEFAULT_FIRM]
    return new_state(firm or DEFAULT_FIRM, rules.account_size), rules, True   # (state, rules, is_default)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init"); a.add_argument("--firm", default=DEFAULT_FIRM, choices=list(PRESETS)); a.add_argument("--balance", type=float)
    b = sub.add_parser("log"); b.add_argument("--symbol", required=True); b.add_argument("--side", default="")
    b.add_argument("--pnl", type=float, required=True); b.add_argument("--note", default="")
    sub.add_parser("status")
    c = sub.add_parser("setequity"); c.add_argument("equity", type=float)
    args = ap.parse_args()
    if args.cmd == "init":
        save(new_state(args.firm, args.balance or PRESETS[args.firm].account_size))
        print("Initialised", args.firm)
    else:
        st = load()
        if not st:
            raise SystemExit("Run `python tracker.py init` first.")
        if args.cmd == "log":
            log_trade(st, args.symbol, args.side, args.pnl, args.note); save(st)
        elif args.cmd == "setequity":
            roll_day(st); set_equity(st, args.equity); save(st)
        print(status_text(st, PRESETS[st["firm"]]))

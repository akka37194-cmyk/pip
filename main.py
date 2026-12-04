"""PipPilot - prop-firm trade assistant.  Run:  python main.py --symbol EURUSD --firm generic_phase1 --ai"""
import argparse

from chart import save_chart
from config import BASE_RISK_PCT, MIN_SCORE, NEWS_BUFFER_MIN, PRESETS, SELF_DAILY_STOP_PCT
from data import DEMO_START, demo_data, fetch
from risk import SPECS, Account, lot_size, risk_budget
from strategy import find_setup


def main():
    ap = argparse.ArgumentParser(description="PipPilot - prop-firm trade assistant")
    ap.add_argument("--symbol", default="EURUSD", choices=list(SPECS))
    ap.add_argument("--firm", default="generic_phase1", choices=list(PRESETS))
    ap.add_argument("--balance", type=float, help="starting balance (default: firm account size)")
    ap.add_argument("--equity", type=float, help="current equity (default: starting balance)")
    ap.add_argument("--day-start", type=float, help="equity at the start of today")
    ap.add_argument("--peak", type=float, help="highest equity so far (needed for trailing drawdown)")
    ap.add_argument("--notes", default="", help="headlines / your own fundamental notes for the AI review")
    ap.add_argument("--chart", default="chart.png")
    ap.add_argument("--ai", action="store_true", help="add a Claude second opinion (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--demo", action="store_true", help="use synthetic data (offline test)")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    rules = PRESETS[args.firm]
    start = args.balance or rules.account_size
    equity = args.equity or start
    acct = Account(start, equity, args.day_start or equity, args.peak)

    df = demo_data(DEMO_START[args.symbol], seed=args.seed) if args.demo else fetch(args.symbol)
    risk_amt, status = risk_budget(rules, acct, BASE_RISK_PCT, SELF_DAILY_STOP_PCT)
    setup, why = find_setup(args.symbol, df)

    events, blackout, cal_msg = [], False, ""
    if not args.demo:
        try:
            from fundamentals import upcoming_events
            events, blackout = upcoming_events(args.symbol, NEWS_BUFFER_MIN)
        except Exception as e:  # feed down / offline
            cal_msg = f"Economic calendar unavailable ({type(e).__name__}) - check it manually before entering."

    out = [f"=== PipPilot | {args.symbol} | {rules.name} ===",
           f"Equity {equity:,.2f} (start {start:,.2f}) | profit target {rules.profit_target_pct}% | "
           f"firm limits: daily {rules.max_daily_loss_pct}%, total {rules.max_total_loss_pct}%"
           f"{' (trailing)' if rules.trailing_drawdown else ''}",
           f"Risk status: {status}", ""]

    out.append("FUNDAMENTALS (high-impact, next 24h, IST):")
    if args.demo:
        out.append("  (demo mode - no live calendar)")
    elif cal_msg:
        out.append("  " + cal_msg)
    elif events:
        for e in events:
            out.append(f"  {e['time']:%a %H:%M}  {e['ccy']}  {e['title']}  (forecast {e['forecast']}, previous {e['previous']})")
    else:
        out.append("  No high-impact events in the next 24h.")
    out.append("")

    verdict, lots, sl_pips = "SKIP", 0.0, 0.0
    out.append("TECHNICALS (4H bias + 1H trigger):")
    out.append("  " + why)
    if setup:
        lots, sl_pips = lot_size(args.symbol, setup.entry, setup.sl, risk_amt, rules.max_lots)
        out.append(f"  Score {setup.score}/100 - " + "; ".join(setup.reasons))
        if risk_amt <= 0:
            verdict = "SKIP - risk limits reached, do not trade today"
        elif blackout:
            verdict = f"WAIT - high-impact news within {NEWS_BUFFER_MIN} min"
        elif setup.score < MIN_SCORE:
            verdict = f"SKIP - score below {MIN_SCORE}"
        elif lots < 0.01:
            verdict = "SKIP - stop too wide for your risk budget (lot < 0.01)"
        else:
            verdict = "TAKE"
    out += ["", f"VERDICT: {verdict}"]

    if setup and verdict == "TAKE":
        side = setup.side.upper()
        tp = list(setup.tps.values())
        out += [f"  {side} {args.symbol} @ {setup.entry:.5g} | SL {setup.sl:.5g} ({sl_pips:.1f} pips) | "
                f"{lots:.2f} lots | risk ${risk_amt:,.2f}", "", "OPTIONS:",
                f"  A) Balanced - close 50% at TP1 {tp[0]:.5g}, move SL to breakeven, rest at TP2 {tp[1]:.5g}",
                f"  B) Runner   - close 1/3 at TP1, 1/3 at TP2 {tp[1]:.5g}, trail the rest toward TP3 {tp[2]:.5g}",
                "  C) Pass     - if price breaks the stop level before you enter, or news appears, cancel the idea"]
        save_chart(df, setup, args.chart)
        out.append(f"\nChart saved: {args.chart}")
    else:
        save_chart(df, None, args.chart)

    report = "\n".join(out)
    print(report)

    if args.ai:
        from ai_analyst import review
        print("\n--- CLAUDE REVIEW ---")
        print(review(report, args.chart, args.notes))
    print("\nAnalysis support only, not financial advice. Verify prices/specs on your broker platform.")


if __name__ == "__main__":
    main()

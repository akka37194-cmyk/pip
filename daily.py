"""PipPilot daily run: charts + strategies + global news + risk + Shark Tank -> one HTML brief.

    python daily.py --demo                       # offline test (synthetic data, fake headlines)
    python daily.py                              # live data (needs internet), local rules
    python daily.py --ai                         # + Claude Shark Tank (needs ANTHROPIC_API_KEY)
    python daily.py --symbols NIFTY50 USDINR --countries all --ai --firm fp_2step_std_p1
Schedule it once a day (see README) so the brief is waiting each morning.
"""
import argparse
import base64
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone

import candles
import news as news_mod
import planner
import report
import shark_tank
import tracker
from chart import save_chart
from config import (BASE_RISK_PCT, BOOK_TFS, DEFAULT_WATCHLIST, NEWS_BUFFER_MIN, PRESETS, SELF_DAILY_STOP_PCT)
from countries import ASSETS
from data import demo_tf, fetch_tf
from research import current_votes, load_book
from risk import floors, risk_budget
from strategy import find_setup

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "reports")


def analyze_symbol(sym, rules, st, prog, args, book, OUT):
    getdf = (lambda tf: demo_tf(sym, tf)) if args.demo else (lambda tf: fetch_tf(sym, tf))
    acct = tracker.account(st)
    risk_amt, status = risk_budget(rules, acct, BASE_RISK_PCT, SELF_DAILY_STOP_PCT)
    df = getdf("1h")
    setup, setup_msg = find_setup(sym, df)

    votes = []
    for tf in BOOK_TFS:
        try:
            votes += current_votes(book, sym, tf, df if tf == "1h" else getdf(tf))
        except Exception as e:
            print(f"   ! votes {sym} {tf}: {type(e).__name__}")
    cons = planner.consensus(votes)

    bu, be, _ = candles.last_patterns(df)
    candle_text = candles.describe(df)

    if args.demo:
        nws, events, blackout, cal_msg = news_mod.demo_news(sym), [], False, ""
    else:
        n = None if args.countries == "all" else int(args.countries)
        nws = news_mod.analyze(sym, n)
        events, blackout, cal_msg = None, False, ""
        try:
            from fundamentals import upcoming_events
            events, blackout = upcoming_events(sym, max(NEWS_BUFFER_MIN, rules.news_blackout_min))
        except Exception as e:
            cal_msg = f"Economic calendar unavailable ({type(e).__name__}) - check it manually before entering."

    plan = planner.build_plan(sym, df, setup, cons, risk_amt, rules.max_lots)
    score, parts = planner.confluence(plan, setup, cons, (bu, be), nws, events, blackout)
    friday = datetime.now(timezone.utc).weekday() == 4
    ver, why_v = planner.verdict(plan, score, risk_amt, blackout, rules, friday)

    chart_path = os.path.join(OUT, f"_chart_{sym}.png")
    save_chart(df, plan, chart_path)
    b64 = base64.b64encode(open(chart_path, "rb").read()).decode()
    os.remove(chart_path)

    fd, ft = floors(rules, acct)
    packet = dict(
        date=datetime.now().strftime("%Y-%m-%d"), symbol=sym, market=ASSETS[sym]["name"], firm=rules.name, firm_notes=rules.notes,
        rules=dict(daily_loss_pct=rules.max_daily_loss_pct, max_loss_pct=rules.max_total_loss_pct, trailing=rules.trailing_drawdown,
                   news_blackout_min=rules.news_blackout_min, weekend_holding=rules.weekend_holding_allowed),
        account=dict(equity=acct.equity, start=acct.start_balance, target_amt=acct.start_balance * rules.profit_target_pct / 100),
        limits=dict(daily_floor=fd, total_floor=ft, daily_room=acct.equity - fd, risk_status=status),
        plan=asdict(plan) if plan else None, score=score, score_parts=parts, verdict_rule_based=ver, technical_note=setup_msg,
        consensus={k: v for k, v in cons.items() if k != "top"} | {"top": [{k: v[k] for k in ("label", "tf", "side", "test_exp")} for v in cons["top"]]},
        candle_read=candle_text,
        news=dict(live=nws.get("live"), demo=nws.get("demo", False), risk_tone=nws.get("risk_tone"), themes=nws.get("themes"),
                  countries=[dict(country=c["name"], link_weight=c["weight"], channel=c["channel"], themes=c["themes"],
                                  headlines=[h["title"] for h in c["headlines"]]) for c in nws["countries"][:12]],
                  theme_headlines=[h["title"] for h in nws.get("theme_headlines", [])]),
        events=[dict(time=str(e["time"]), ccy=e["ccy"], title=e["title"], forecast=e["forecast"], previous=e["previous"]) for e in (events or [])],
    )
    shark_in = dict(packet, events=events or [], news=nws)       # local rules need the rich objects
    if plan:
        if args.ai:
            # AI gets the compact packet + chart image; fall back to local rules (with rich objects) on failure
            cp = os.path.join(OUT, f"_ai_{sym}.png")
            save_chart(df, plan, cp)
            try:
                shark = shark_tank.interrogate(packet, cp, args.notes, True, args.research)
            finally:
                if os.path.exists(cp):
                    os.remove(cp)
            if shark.get("engine", "").startswith("Local"):
                shark = {**shark_tank.local_shark(shark_in), "engine": shark["engine"]}
        else:
            shark = shark_tank.local_shark(shark_in)
    else:
        shark = shark_tank.local_shark(shark_in)

    return dict(symbol=sym, name=ASSETS[sym]["name"], verdict=ver, why_v=why_v, score=score, parts=parts,
                plan=asdict(plan) if plan else None, cons=cons, candle_text=candle_text, setup_msg=setup_msg, news=nws,
                events=events, cal_msg=cal_msg, shark=shark, chart_b64=b64, equity=acct.equity), packet


def main():
    ap = argparse.ArgumentParser(description="PipPilot daily brief")
    ap.add_argument("--symbols", nargs="+", default=DEFAULT_WATCHLIST, choices=list(ASSETS))
    ap.add_argument("--firm", default=None, choices=list(PRESETS))
    ap.add_argument("--countries", default="25", help="number of countries to scan per market, or 'all' (~150)")
    ap.add_argument("--ai", action="store_true", help="Claude Shark Tank (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--research", action="store_true", help="let Claude use web search for fresh facts (extra cost)")
    ap.add_argument("--notes", default="", help="your own headlines / views for the AI")
    ap.add_argument("--demo", action="store_true", help="offline test with synthetic data and fake headlines")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    OUT = args.out
    os.makedirs(OUT, exist_ok=True)

    st, rules, is_default = tracker.load_or_default(args.firm)
    prog = tracker.progress(st, rules)
    doc = load_book()
    book = doc["book"] if doc else []
    if not book:
        print("! No strategy book yet - run `python research.py` first (strategy votes will be empty).")

    items, packets = [], []
    for sym in args.symbols:
        print(f"== {sym}")
        try:
            it, pk = analyze_symbol(sym, rules, st, prog, args, book, OUT)
        except Exception as e:
            print(f"   ! skipped {sym}: {type(e).__name__}: {e}")
            continue
        print(f"   {it['verdict']:8s} score {it['score']:3d}  {it['why_v']}")
        items.append(it)
        packets.append(pk)
    if not items:
        raise SystemExit("Nothing could be analysed (no data). Check your internet connection or use --demo.")

    engine = (shark_tank.MODEL if (args.ai and shark_tank.ai_available()) else "Local rules (add --ai + ANTHROPIC_API_KEY for Claude)")
    meta = dict(date=datetime.now().strftime("%A %d %B %Y"), generated=datetime.now().strftime("%H:%M"), engine=engine,
                demo=args.demo, default_account=is_default)
    html_out = report.render(meta, prog, rules, items, doc)
    stamp = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(OUT, f"{stamp}.html")
    for p in (path, os.path.join(OUT, "latest.html")):
        with open(p, "w", encoding="utf-8") as f:
            f.write(html_out)
    with open(os.path.join(OUT, "latest.json"), "w") as f:
        json.dump(dict(meta=meta, progress=prog, packets=packets), f, default=str)
    print(f"\nBrief saved: {path}")


if __name__ == "__main__":
    main()

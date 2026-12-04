"""Renders the daily brief as one self-contained, good-looking HTML file (works offline, light/dark)."""
import html
from datetime import datetime

E = lambda x: html.escape(str(x))
fp = lambda x: f"{x:.6g}"
GRADE = {"pass": "good", "concern": "warn", "fail": "bad"}
VCLS = {"TAKE": "good", "WAIT": "warn", "SKIP": "bad", "NO TRADE": "muted"}

CSS = """
:root{--bg:#0b1020;--card:#131a2e;--card2:#18213a;--ink:#e8ebf7;--muted:#93a0bf;--line:#26314f;--good:#2ecc8f;--bad:#ff6b6b;
--warn:#ffb84d;--accent:#6ea8ff;--accent2:#b18cff}
@media (prefers-color-scheme:light){:root{--bg:#f4f6fb;--card:#fff;--card2:#f0f3fa;--ink:#141a2e;--muted:#5b6788;--line:#dde3f0;
--good:#13a36b;--bad:#d64545;--warn:#c98200;--accent:#2f6bff;--accent2:#7a4dff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:20px 16px 60px}
header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:18px}
.logo{font-size:26px;font-weight:800;letter-spacing:-.5px;background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;color:transparent}
.sub{color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.kpi{background:var(--card2);border-radius:12px;padding:12px}.kpi b{display:block;font-size:22px}
.kpi span{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin-top:8px}.bar i{display:block;height:100%;border-radius:99px}
.chip{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700;border:1px solid currentColor}
.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}.muted{color:var(--muted)}
.bg-good{background:var(--good)}.bg-bad{background:var(--bad)}.bg-warn{background:var(--warn)}.bg-acc{background:var(--accent)}
.strip{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.strip a{text-decoration:none;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 12px;display:flex;gap:8px;align-items:center}
h2{margin:0 0 4px;font-size:20px}h3{margin:18px 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.row{display:grid;grid-template-columns:1fr 1.25fr;gap:16px}@media(max-width:860px){.row{grid-template-columns:1fr}}
.ring{width:64px;height:64px;border-radius:50%;background:conic-gradient(var(--accent) calc(var(--p)*1%),var(--line) 0);display:grid;place-items:center}
.ring span{width:50px;height:50px;border-radius:50%;background:var(--card);display:grid;place-items:center;font-weight:800}
.head{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}
table{width:100%;border-collapse:collapse;font-size:14px;display:block;overflow-x:auto;max-width:100%}
.pill{max-width:100%;overflow-wrap:anywhere}th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.05em}
.ticket td:first-child{color:var(--muted)}.ticket td:last-child{font-weight:700;text-align:right}
img.chart{width:100%;border-radius:12px;border:1px solid var(--line)}
.pill{display:inline-block;background:var(--card2);border-radius:8px;padding:1px 8px;margin:1px 3px 1px 0;font-size:12px;color:var(--muted)}
details{background:var(--card2);border-radius:12px;padding:10px 12px;margin:8px 0}summary{cursor:pointer;font-weight:600}
.q{display:flex;gap:8px;align-items:flex-start}.small{font-size:13px}.note{border-left:3px solid var(--warn);padding:6px 12px;background:var(--card2);border-radius:0 8px 8px 0;margin:8px 0}
.wbar{display:inline-block;width:60px;height:6px;background:var(--line);border-radius:9px;vertical-align:middle}.wbar i{display:block;height:100%;background:var(--accent);border-radius:9px}
ul{margin:6px 0 6px 18px;padding:0}footer{color:var(--muted);font-size:12px;margin-top:24px}
"""


def bar(pct, cls="bg-acc"):
    return f'<div class="bar"><i class="{cls}" style="width:{max(0, min(100, pct)):.0f}%"></i></div>'


def used_cls(p):
    return "bg-good" if p < 50 else ("bg-warn" if p < 80 else "bg-bad")


def kpis(p, rules):
    tp = p["target_progress"]
    cards = [
        f'<div class="kpi"><span>Equity</span><b>{p["equity"]:,.2f}</b><span>start {p["start"]:,.0f} · P&amp;L '
        f'<span class="{"good" if p["pnl"] >= 0 else "bad"}">{p["pnl"]:+,.2f} ({p["pnl_pct"]:+.2f}%)</span></span></div>',
        f'<div class="kpi"><span>Profit target ({rules.profit_target_pct}%)</span><b>{"n/a" if tp is None else f"{max(tp, 0):.0f}%"}</b>'
        f'{bar(tp or 0)}</div>',
        f'<div class="kpi"><span>Daily-loss limit used</span><b>{p["daily_used"]:.0f}%</b>{bar(p["daily_used"], used_cls(p["daily_used"]))}'
        f'<span>today {p["day_pnl"]:+,.2f} · floor {p["daily_floor"]:,.0f}</span></div>',
        f'<div class="kpi"><span>Max-loss limit used</span><b>{p["total_used"]:.0f}%</b>{bar(p["total_used"], used_cls(p["total_used"]))}'
        f'<span>floor {p["total_floor"]:,.0f}</span></div>',
        f'<div class="kpi"><span>Trading days</span><b>{p["days_traded"]} / {rules.min_trading_days}</b><span>{p["trades"]} trades logged</span></div>',
    ]
    return '<div class="kpis">' + "".join(cards) + "</div>"


def ticket(it):
    pl = it["plan"]
    if not pl:
        return '<p class="muted">No order ticket - nothing worth risking money on right now.</p>'
    eq = it["equity"]
    tps = list(pl["tps"].items())
    rows = [("Direction", f'<span class="{"good" if pl["side"] == "long" else "bad"}">{pl["side"].upper()} {it["symbol"]}</span>'),
            ("Entry (market)", fp(pl["entry"])), ("Better-price limit", fp(pl["limit_entry"])),
            ("Stop loss", f'{fp(pl["sl"])} <span class="muted small">({pl["sl_pips"]:.1f} pips)</span>')]
    rows += [(n, fp(v)) for n, v in tps]
    rows += [("Lot size", f'{pl["lots"]:.2f}' if pl["lots"] else "n/a (analysis only)"),
             ("Money at risk", f'${pl["risk_money"]:,.2f} <span class="muted small">({pl["risk_money"] / eq * 100:.2f}% equity)</span>')]
    t = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows)
    return (f'<table class="ticket">{t}</table><p class="small muted">Source: {E(pl["source"])}. Place this by hand in your platform. '
            f'Option A: half off at TP1, stop to breakeven, rest at TP2. Option B: thirds at TP1/TP2, trail the rest.</p>')


def parts_html(parts):
    mx = {"setup": 35, "strategies": 35, "candles": 15, "news": 15}
    out = ""
    for k, v in parts.items():
        out += f'<div class="small">{k} <span class="muted">{v}/{mx[k]}</span>{bar(100 * max(v, 0) / mx[k])}</div>'
    return out


def votes_html(c):
    if not c["n"]:
        return '<p class="muted small">No strategy book yet - run <code>python research.py</code>.</p>'
    s = f'<p class="small"><b class="good">{c["long"]} long</b> · <b class="bad">{c["short"]} short</b> · <span class="muted">{c["flat"]} flat</span> of {c["n"]} validated strategies</p>'
    s += "".join(f'<span class="pill">{"▲" if v["side"] == 1 else "▼"} {E(v["label"][:38])} · {v["tf"]}</span>' for v in c["top"])
    return s


def news_html(n, events, cal_msg):
    if not n:
        return '<p class="muted">News not collected.</p>'
    h = ""
    if n.get("demo"):
        h += '<div class="note">DEMO headlines (offline test) - not real news.</div>'
    elif not n.get("live"):
        h += '<div class="note">Live news feed unreachable on this run - check headlines manually.</div>'
    else:
        tone = n["risk_tone"]
        h += (f'<p class="small">Scanned {n["scanned"]} countries ranked by how strongly they link to this market. '
              f'Risk tone <b class="{"good" if tone > 0.15 else ("bad" if tone < -0.15 else "muted")}">{tone:+.2f}</b> '
              f'(−1 fearful … +1 optimistic).</p>')
    rows = ""
    for c in n["countries"][:8]:
        head = c["headlines"][0]["title"] if c["headlines"] else "-"
        pills = "".join(f'<span class="pill">{E(t)}</span>' for t in c["themes"][:3])
        rows += (f'<tr><td><b>{E(c["name"])}</b><br><span class="wbar"><i style="width:{c["weight"] * 100:.0f}%"></i></span></td>'
                 f'<td class="small">{E(c["channel"])}</td><td>{pills}</td><td class="small">{E(head)}</td></tr>')
    h += f'<table><tr><th>Country · link</th><th>Why it moves this market</th><th>Themes</th><th>Top headline</th></tr>{rows}</table>'
    h += "<h3>Scheduled high-impact events (next 24h, IST)</h3>"
    if cal_msg:
        h += f'<p class="small warn">{E(cal_msg)}</p>'
    elif events:
        h += "<ul>" + "".join(f'<li class="small"><b>{e["time"]:%a %H:%M}</b> {E(e["ccy"])} {E(e["title"])} '
                              f'<span class="muted">(forecast {E(e["forecast"])}, prev {E(e["previous"])})</span></li>' for e in events) + "</ul>"
    else:
        h += '<p class="small muted">None found.</p>'
    return h


def shark_html(s):
    h = f'<p class="small muted">Engine: {E(s.get("engine", ""))}</p>'
    h += f'<p><span class="chip {VCLS.get(s["verdict"], "muted")}">{E(s["verdict"])}</span> <span class="muted">conviction {E(s.get("conviction", ""))}</span><br>{E(s.get("thesis", ""))}</p>'
    for q in s.get("questions", []):
        g = GRADE.get(q.get("grade"), "muted")
        h += (f'<details><summary><span class="chip {g}">{E(q.get("shark", ""))}</span> {E(q.get("question", ""))}</summary>'
              f'<p>{E(q.get("answer", ""))}</p><p class="small muted">Evidence: {E(q.get("evidence", ""))}</p></details>')
    if s.get("country_links"):
        h += "<h3>How news elsewhere reaches this trade</h3><ul>" + "".join(
            f'<li class="small"><b>{E(c.get("country", ""))}</b>: {E(c.get("effect", ""))}</li>' for c in s["country_links"]) + "</ul>"
    if s.get("scenarios"):
        rows = "".join(f'<tr><td><b>{E(x.get("name", ""))}</b></td><td class="small">{E(x.get("trigger", ""))}</td>'
                       f'<td class="small">{"" if x.get("probability") is None else f"{float(x["probability"]) * 100:.0f}%"}</td>'
                       f'<td class="small">{E(x.get("action", ""))}</td><td class="small">{E(x.get("pnl_note", ""))}</td></tr>'
                       for x in s["scenarios"])
        h += (f'<h3>What if…? Scenarios</h3><table><tr><th>Scenario</th><th>Trigger</th><th>Prob.*</th><th>What to do</th><th>P&amp;L</th></tr>{rows}</table>'
              f'<p class="small muted">*AI probabilities are subjective estimates, not forecasts.</p>')
    rt = s.get("red_team")
    if rt:
        h += ('<h3>Red-team (harshest shark)</h3><div class="note"><b>Flaws:</b><ul>' + "".join(f"<li>{E(f)}</li>" for f in rt.get("flaws", []))
              + f'</ul><b>Final:</b> {E(rt.get("final_verdict", ""))} ({E(rt.get("final_conviction", ""))}) '
              + ("<br><b>Adjust:</b> " + "; ".join(E(a) for a in rt.get("adjustments", [])) if rt.get("adjustments") else "") + "</div>")
    if s.get("what_would_change_my_mind"):
        h += "<h3>What would change the call</h3><ul>" + "".join(f"<li class='small'>{E(x)}</li>" for x in s["what_would_change_my_mind"]) + "</ul>"
    return h


def section(it):
    v = it["verdict"]
    pl_ring = f'<div class="ring" style="--p:{it["score"]}"><span>{it["score"]}</span></div>'
    img = f'<img class="chart" alt="chart" src="data:image/png;base64,{it["chart_b64"]}">' if it.get("chart_b64") else ""
    return f"""
<section class="card" id="{E(it["symbol"])}">
 <div class="head"><div><h2>{E(it["name"])} <span class="muted small">{E(it["symbol"])}</span></h2>
  <span class="chip {VCLS.get(v, "muted")}">{E(v)}</span> <span class="small muted">{E(it["why_v"])}</span></div>{pl_ring}</div>
 <div class="row"><div><h3>Order ticket</h3>{ticket(it)}<h3>Confluence (why this score)</h3>{parts_html(it["parts"])}
   <h3>Validated strategies</h3>{votes_html(it["cons"])}</div>
  <div>{img}<h3>Candle read</h3><p class="small">{E(it["candle_text"])}</p><p class="small muted">{E(it["setup_msg"])}</p></div></div>
 <h3>Global news linked to this market</h3>{news_html(it["news"], it["events"], it.get("cal_msg"))}
 <h3>🦈 Shark Tank panel</h3>{shark_html(it["shark"])}
</section>"""


def leaderboard(book_doc):
    if not book_doc or not book_doc.get("book"):
        return ""
    m = book_doc["meta"]
    top = sorted(book_doc["book"], key=lambda e: -e["score"])[:10]
    rows = "".join(f'<tr><td>{E(e["symbol"])} {e["tf"]}</td><td class="small">{E(e["label"])}</td><td>SL {e["sl"]}×ATR · {e["rr"]}R · {e["hold"]}b</td>'
                   f'<td>{e["test"]["n"]}</td><td>{e["test"]["exp"]:+.2f}R</td><td>{e["test"]["pf"]}</td><td>{e["train"]["exp"]:+.2f}R</td></tr>' for e in top)
    both = sum(x["both_positive"] for x in m["markets"].values())
    tested = max(m["total_tested"], 1)
    demo = '<div class="note">Strategy book was built on DEMO (synthetic) data - not real markets.</div>' if m.get("demo") else ""
    return (f'<section class="card"><h2>Strategy leaderboard</h2>{demo}<p class="small muted">{m["total_tested"]:,} variants tested ({m["mode"]} grid, built {E(m["created"])}). '
            f'{both / tested * 100:.0f}% were profitable in both halves of the data - luck alone gives ~25%, so only out-of-sample survivors are kept and they still need demo-account proof.</p>'
            f'<table><tr><th>Market</th><th>Strategy</th><th>Exit</th><th>Test trades</th><th>Test exp.</th><th>PF</th><th>Train exp.</th></tr>{rows}</table></section>')


def render(meta, prog, rules, items, book_doc):
    strip = "".join(f'<a href="#{E(i["symbol"])}"><b>{E(i["symbol"])}</b><span class="chip {VCLS.get(i["verdict"], "muted")}">{E(i["verdict"])}</span>'
                    f'<span class="muted small">{i["score"]}</span></a>' for i in items)
    warn = ""
    if meta.get("default_account"):
        warn = '<div class="note">No account state found - using a fresh account. Run <code>python tracker.py init</code> and log trades so limits are exact.</div>'
    if meta.get("demo"):
        warn += '<div class="note">DEMO MODE: synthetic prices and fake headlines. For testing only.</div>'
    firm_notes = f'<p class="small muted">{E(rules.notes)}</p>' if rules.notes else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PipPilot Daily Brief {E(meta["date"])}</title><style>{CSS}</style></head><body><div class="wrap">
<header><div><div class="logo">PipPilot</div><div class="sub">Daily brief · {E(meta["date"])} · generated {E(meta["generated"])} · {E(rules.name)}</div></div>
<div class="sub">AI engine: {E(meta["engine"])}</div></header>{warn}
<section class="card">{kpis(prog, rules)}{firm_notes}</section>
<div class="strip">{strip}</div>
{"".join(section(i) for i in items)}
{leaderboard(book_doc)}
<section class="card"><h2>FundingPips rules check</h2><ul class="small">
<li><b>Manual orders only.</b> FundingPips' help centre says third-party EAs are allowed only as trade/risk managers; any other EA/bot is not allowed. PipPilot therefore never places trades.</li>
<li>Prohibited per FundingPips: HFT, tick scalping, latency arbitrage, hedging, copy trading, third-party account management, gap trading. This tool targets 15m-1D swing/intraday ideas.</li>
<li>Don't deliberately trade news to exploit volatility. Zero accounts: nothing opened/closed within 10 min of high-impact news and flat before Friday close.</li>
<li>Rules change often - confirm limits on your FundingPips dashboard. Ask their support whether AI-assisted analysis is fine for your account type.</li></ul></section>
<footer>Analysis support only, not financial advice or a guarantee of passing any challenge. Verify prices and contract specs on your broker platform. Market data: Yahoo Finance (delayed). News: Google News RSS. Calendar: unofficial public feed.</footer>
</div></body></html>"""

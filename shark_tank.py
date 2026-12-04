"""The 'Shark Tank' AI. The trade idea is the founder; three sharks grill it, then decide.

AI mode  (--ai, needs ANTHROPIC_API_KEY): Claude plays a 15-year veteran across macro, risk and company/accounts research,
asks tough questions, answers them from the data packet, runs what-if scenarios, then a second pass tries to tear the plan apart.
Local mode (no key / offline): the same questions answered by plain rules, with exact $ scenarios.
"""
import json
import os

MODEL = os.environ.get("PIPPILOT_MODEL", "claude-sonnet-5-5")

PERSONA = """You are a composite of three veterans with 15+ years each, sitting as a 'Shark Tank' panel:
 - MACRO SHARK: global macro and central banks; traces how news in specific countries flows into the traded market.
 - RISK SHARK: prop-firm risk officer; protects the funded account (daily loss, max loss, trailing drawdown, news and weekend rules).
 - COMPANY SHARK: forensic accountant and equity/commodity research analyst; asks about earnings quality, valuation, supply/demand,
   index constituents, balance-sheet stress.
The 'founder' is a trade idea produced by an automated tool. The sharks grill it with hard, specific questions, answer them
ONLY from the data packet, then decide. Rules: never invent prices, headlines, dates or data not in the packet (say 'not in packet');
probabilities are subjective estimates and must be labelled so; protect the account first; SKIP/WAIT are often the right answer;
keep every answer short and concrete. Respond with JSON only."""

SCHEMA = """Return ONE JSON object:
{"verdict":"TAKE|WAIT|SKIP","conviction":0-100,"thesis":"1-2 sentences",
 "questions":[{"shark":"MACRO|RISK|COMPANY","question":"...","answer":"...","evidence":"quote from packet","grade":"pass|concern|fail"}],  // 8-10 items
 "country_links":[{"country":"...","effect":"how news there reaches this market, direction if clear"}],                       // 3-6 items
 "scenarios":[{"name":"...","trigger":"price/news condition","probability":0.0-1.0,"action":"what to do","pnl_note":"$ / R impact"}], // include: strong rally, mild rally, chop, mild drop, stop-out, news shock
 "entry_plan":{"type":"market|limit|none","entry":null,"stop":null,"targets":[],"management":"..."},
 "what_would_change_my_mind":["..."]}"""

RED_TEAM = """You are the harshest shark. You receive the packet and the panel's draft JSON. Find the 3-5 most serious flaws (hidden
assumptions, data gaps, rule-breaking risk, overconfidence). Return JSON only:
{"flaws":["..."],"final_verdict":"TAKE|WAIT|SKIP","final_conviction":0-100,"adjustments":["concrete changes to entry/stop/size/timing"]}"""


def _json(text):
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("no JSON in reply")
    return json.loads(text[a:b + 1])


def ai_available():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def ai_shark(packet: dict, chart_path=None, notes="", research=False):
    import base64

    import anthropic

    client = anthropic.Anthropic()
    content = []
    if chart_path and os.path.exists(chart_path):
        with open(chart_path, "rb") as f:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                        "data": base64.standard_b64encode(f.read()).decode()}})
    content.append({"type": "text", "text": "DATA PACKET:\n" + json.dumps(packet, default=str, indent=1)
                    + (f"\n\nTRADER NOTES:\n{notes}" if notes else "") + "\n\n" + SCHEMA})
    kw = dict(model=MODEL, max_tokens=6000, system=PERSONA, messages=[{"role": "user", "content": content}])
    if research:
        kw["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]
        kw["system"] += " You may use web search for fresh facts; cite the source name for anything you add beyond the packet."
    try:
        msg = client.messages.create(**kw)
    except Exception:
        if not research:
            raise
        kw.pop("tools"); kw["system"] = PERSONA
        msg = client.messages.create(**kw)
    draft = _json("".join(b.text for b in msg.content if getattr(b, "type", "") == "text"))
    try:
        r = client.messages.create(model=MODEL, max_tokens=2000, system=RED_TEAM, messages=[{"role": "user", "content": [
            {"type": "text", "text": "PACKET:\n" + json.dumps(packet, default=str) + "\n\nDRAFT:\n" + json.dumps(draft)}]}])
        draft["red_team"] = _json("".join(b.text for b in r.content if getattr(b, "type", "") == "text"))
    except Exception as e:
        draft["red_team"] = {"flaws": [f"Red-team pass failed: {type(e).__name__}"], "final_verdict": draft.get("verdict", "WAIT"),
                             "final_conviction": draft.get("conviction", 0), "adjustments": []}
    draft["engine"] = f"Claude ({MODEL})"
    return draft


def _usd(x):
    return f"{'+' if x >= 0 else '-'}${abs(x):,.2f}"


def local_shark(p: dict) -> dict:
    """Rule-based panel: deterministic answers + exact scenario maths. Works offline."""
    plan, acct, lim = p.get("plan"), p["account"], p["limits"]
    cons, news, ev = p["consensus"], p.get("news") or {}, p.get("events") or []
    qs = []

    def q(shark, question, answer, evidence, grade):
        qs.append(dict(shark=shark, question=question, answer=answer, evidence=evidence, grade=grade))

    if not plan:
        q("MACRO", "What is the edge here today?", "None: no clean setup and the validated strategies do not agree.",
          f"consensus: {cons['long']} long / {cons['short']} short / {cons['flat']} flat", "fail")
        return dict(verdict="NO TRADE", conviction=0, thesis="No edge today - protecting the account is the trade.", questions=qs,
                    country_links=[], scenarios=[], entry_plan=dict(type="none"), what_would_change_my_mind=[
                        "A pullback into the 20/50 EMA with a confirmation candle", "3+ validated strategies agreeing on a direction"],
                    engine="Local rules (no API key)")
    side = 1 if plan["side"] == "long" else -1
    risk = plan["risk_money"] or 0.0
    eq = acct["equity"]
    q("MACRO", "Is the higher-timeframe trend on your side?", f"Setup source: {plan['source']}.", "; ".join(plan["reasons"][:3]), "pass")
    q("RISK", "Where exactly is this trade wrong, and what does being wrong cost?",
      f"Stop {plan['sl']:.6g} ({plan['sl_pips']:.1f} pips) = {_usd(-risk)} = {risk / eq * 100:.2f}% of equity.",
      f"{plan['lots']:.2f} lots", "pass" if risk / eq <= 0.0075 else "concern")
    dl = lim["daily_room"]
    q("RISK", "If this loses, how close does it push you to the firm's daily limit?",
      f"It uses {risk / dl * 100:.0f}% of today's remaining room to the firm's daily-loss floor." if dl > 0 else "No room left today.",
      f"daily floor {lim['daily_floor']:,.2f}, equity {eq:,.2f}", "pass" if dl > 0 and risk / dl < 0.4 else "concern")
    same = cons["long"] if side == 1 else cons["short"]
    opp = cons["short"] if side == 1 else cons["long"]
    q("MACRO", "Do the validated strategies agree?", f"{same} agree, {opp} disagree, {cons['flat']} flat.",
      f"{cons['n']} strategies checked", "pass" if same > opp and same >= 2 else ("concern" if same >= opp else "fail"))
    top = (news.get("countries") or [])[:3]
    if news.get("live") and top:
        q("MACRO", "Which countries' news matters most for this market right now?",
          "; ".join(f"{c['name']} ({', '.join(c['themes'][:2]) or 'quiet'})" for c in top),
          f"risk tone {news.get('risk_tone', 0):+.2f}", "concern" if news.get("risk_tone", 0) * side < -0.2 else "pass")
    else:
        q("MACRO", "Which countries' news matters most right now?", "Live news was not available - check headlines manually.",
          "news feed offline", "concern")
    q("RISK", "Is scheduled high-impact news coming before the target is reached?",
      (f"{len(ev)} event(s): " + ", ".join(f"{e['ccy']} {e['title']}" for e in ev[:3])) if ev else "None found in the next 24h.",
      "economic calendar", "concern" if ev else "pass")
    q("COMPANY", "What fundamental driver could break the thesis (earnings, supply/demand, rates)?",
      "Not assessed by local rules - enable --ai for company/commodity-level analysis.", "n/a", "concern")
    tgt = acct.get("target_amt") or 0
    tp2 = risk * 2
    q("RISK", "What does a good outcome do for the challenge?",
      f"TP2 pays {_usd(tp2)}" + (f" = {tp2 / tgt * 100:.0f}% of the profit target." if tgt else "."), "challenge target", "pass")

    A = 0.5 * risk + 0.5 * risk * 2          # option A: half at 1R, half at 2R
    scen = [
        dict(name="Strong move your way (TP3)", trigger=f"price reaches {list(plan['tps'].values())[2]:.6g}", probability=None,
             action="Take profit per your option (A or B); trail the rest.", pnl_note=f"{_usd(risk * 3)} (+3R) for the full size"),
        dict(name="Reaches TP2", trigger=f"price reaches {list(plan['tps'].values())[1]:.6g}", probability=None,
             action="Option A: half closed at 1R, rest at 2R.", pnl_note=f"Option A total {_usd(A)} (+1.5R)"),
        dict(name="Reaches TP1 then reverses", trigger=f"touches {list(plan['tps'].values())[0]:.6g}, falls back", probability=None,
             action="Stop already moved to breakeven after TP1.", pnl_note=f"about {_usd(0.5 * risk)} (+0.5R) on Option A"),
        dict(name="Chop / no follow-through", trigger="price drifts sideways for 24+ bars", probability=None,
             action="Close at breakeven or small loss; don't hold hoping.", pnl_note=f"roughly {_usd(-0.2 * risk)} after costs"),
        dict(name="Stopped out", trigger=f"price hits {plan['sl']:.6g}", probability=None,
             action="Accept it. Log it. No revenge trade.", pnl_note=f"{_usd(-risk)}; daily-loss room left ~{max(0, dl - risk):,.0f}"),
        dict(name="News shock / gap through the stop", trigger="surprise headline or data print", probability=None,
             action="Be flat before scheduled news; slippage can exceed 1R.", pnl_note=f"possible {_usd(-1.5 * risk)} or worse"),
    ]
    country_links = [dict(country=c["name"], effect=c["channel"]) for c in top]
    grades = [x["grade"] for x in qs]
    ver = "SKIP" if "fail" in grades else ("TAKE" if grades.count("concern") <= 2 else "WAIT")
    return dict(verdict=ver, conviction=int(p.get("score", 0)), thesis=f"{plan['side'].upper()} {p['symbol']} - {plan['source']}.",
                questions=qs, country_links=country_links, scenarios=scen,
                entry_plan=dict(type="market or limit", entry=plan["entry"], stop=plan["sl"], targets=list(plan["tps"].values()),
                                management="Option A: half off at 1R, stop to breakeven, rest at 2R."),
                what_would_change_my_mind=[f"Price closes beyond {plan['sl']:.6g} before entry", "High-impact news appears",
                                           "Validated strategies flip to the other side"],
                engine="Local rules (no API key)")


def interrogate(packet, chart_path=None, notes="", use_ai=False, research=False):
    if use_ai and ai_available():
        try:
            return ai_shark(packet, chart_path, notes, research)
        except Exception as e:
            r = local_shark(packet)
            r["engine"] = f"Local rules (AI call failed: {type(e).__name__})"
            return r
    r = local_shark(packet)
    if use_ai:
        r["engine"] = "Local rules (set ANTHROPIC_API_KEY to enable Claude)"
    return r


def chat(question, context_json, history=None):
    """Free-form Q&A with the same persona, grounded in today's analysis (used by the app)."""
    import anthropic

    client = anthropic.Anthropic()
    system = (PERSONA.replace("Respond with JSON only.", "Answer conversationally and concisely in plain text.")
              + "\nYou are talking to the trader. Ground every answer in TODAY'S ANALYSIS below; if it is not there, say so.\n"
              + "TODAY'S ANALYSIS:\n" + context_json[:60000])
    msgs = (history or []) + [{"role": "user", "content": question}]
    msg = client.messages.create(model=MODEL, max_tokens=1500, system=system, messages=msgs)
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

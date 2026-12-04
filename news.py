"""Global news engine: pulls headlines for the countries linked to a market (Google News RSS - free, no key),
tags themes, and scores which countries matter most for the market RIGHT NOW (impact = link weight x tagged headlines)."""
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import quote

from countries import ASSETS, COUNTRIES, NAME, channel_for, ranked, weight_for

THEMES = {
    "hawkish": ["rate hike", "hawkish", "raises rates", "tightening", "higher for longer", "inflation surge", "hot inflation"],
    "dovish": ["rate cut", "dovish", "cuts rates", "easing", "stimulus", "pivot", "slashes rates"],
    "inflation": ["inflation", "cpi", "prices surge", "price rise"],
    "growth_scare": ["recession", "slowdown", "contraction", "layoffs", "gdp falls", "unemployment rises", "shrinks"],
    "growth_up": ["gdp grows", "expansion", "strong jobs", "record growth", "beats expectations", "booming"],
    "war_geopolitics": ["war", "missile", "strike", "invasion", "ceasefire", "attack", "border clash", "sanction", "tension", "military"],
    "oil_energy": ["opec", "oil price", "crude", "pipeline", "refinery", "brent", "gas supply"],
    "tariff_trade": ["tariff", "trade deal", "export ban", "import duty", "trade war", "export control"],
    "risk_off": ["crash", "selloff", "sell-off", "plunge", "default", "bank run", "panic", "turmoil", "crisis", "slump"],
    "risk_on": ["rally", "record high", "surge", "all-time high", "optimism", "soars"],
    "currency": ["currency", "devaluation", "forex reserves", "rupee", "dollar index", "yen", "intervention"],
    "politics": ["election", "coup", "protest", "impeach", "government collapse", "no-confidence", "resigns"],
}
POS = {"risk_on", "growth_up", "dovish"}
NEG = {"risk_off", "growth_scare", "war_geopolitics", "hawkish"}
UA = {"User-Agent": "Mozilla/5.0 (PipPilot research tool)"}


def tag(text):
    t = text.lower()
    return [k for k, words in THEMES.items() if any(w in t for w in words)]


def gnews_url(q):
    return f"https://news.google.com/rss/search?q={quote(q + ' when:2d')}&hl=en-IN&gl=IN&ceid=IN:en"


def fetch_rss(url, max_items=6, timeout=10):
    import requests

    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if " - " in title and not src:
            title, src = title.rsplit(" - ", 1)
        out.append(dict(title=re.sub(r"\s+", " ", title), source=src, published=(it.findtext("pubDate") or "")[:25]))
        if len(out) >= max_items:
            break
    return out


def _country_query(name):
    return f'"{name}" (economy OR inflation OR "central bank" OR trade OR sanctions OR oil OR war OR election)'


def analyze(asset, n_countries=25, per=5, workers=12):
    """n_countries=None scans all ~150 countries (slower)."""
    picks = ranked(asset, n_countries)
    jobs = [(c[0], c[1], gnews_url(_country_query(c[1]))) for c in picks]
    jobs += [("THEME", q, gnews_url(q)) for q in ASSETS[asset]["themes"]]

    def run(job):
        try:
            return job, fetch_rss(job[2], per), None
        except Exception as e:  # network / feed errors must not kill the report
            return job, [], f"{type(e).__name__}"

    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(run, jobs))

    rows, theme_heads, totals, fails = [], [], {}, 0
    for (iso, name, _), heads, err in results:
        if err:
            fails += 1
        for h in heads:
            h["themes"] = tag(h["title"])
        if iso == "THEME":
            theme_heads += [dict(h, query=name) for h in heads]
            continue
        tagged = [h for h in heads if h["themes"]]
        w = weight_for(asset, iso)
        tone = sum((t in POS) - (t in NEG) for h in tagged for t in h["themes"])
        for h in tagged:
            for t in h["themes"]:
                totals[t] = totals.get(t, 0) + 1
        rows.append(dict(iso=iso, name=name, weight=w, channel=channel_for(asset, iso), n=len(heads), tagged=len(tagged),
                         impact=round(w * len(tagged), 2), tone=tone, themes=sorted({t for h in tagged for t in h["themes"]}),
                         headlines=(tagged or heads)[:3]))
    rows.sort(key=lambda r: (-r["impact"], -r["weight"]))
    tone_total = sum(r["tone"] * r["weight"] for r in rows)
    norm = sum(r["tagged"] * r["weight"] for r in rows) or 1
    return dict(asset=asset, name=ASSETS[asset]["name"], countries=rows, theme_headlines=theme_heads[:8], themes=totals,
                risk_tone=round(max(-1, min(1, tone_total / norm)), 2), impact_total=round(sum(r["impact"] for r in rows), 1),
                scanned=len(picks), failed=fails, live=fails < len(jobs), asof=datetime.now().strftime("%Y-%m-%d %H:%M"))


def demo_news(asset, n=12):
    """Clearly-labelled fake headlines so the pipeline can be tested offline."""
    rows = []
    for k, (iso, name, _) in enumerate(ranked(asset, n)):
        w = weight_for(asset, iso)
        th = ["risk_off", "war_geopolitics"] if k % 4 == 0 else (["hawkish", "inflation"] if k % 4 == 1 else (["growth_up"] if k % 4 == 2 else ["dovish"]))
        heads = [dict(title=f"[DEMO] {name}: sample headline about {th[0].replace('_', ' ')}", source="demo", published="", themes=th)]
        rows.append(dict(iso=iso, name=name, weight=w, channel=channel_for(asset, iso), n=1, tagged=1, impact=round(w, 2),
                         tone=sum((t in POS) - (t in NEG) for t in th), themes=th, headlines=heads))
    rows.sort(key=lambda r: -r["impact"])
    return dict(asset=asset, name=ASSETS[asset]["name"], countries=rows, theme_headlines=[], themes={"demo": len(rows)},
                risk_tone=0.0, impact_total=round(sum(r["impact"] for r in rows), 1), scanned=n, failed=0, live=False, demo=True,
                asof="demo")


if __name__ == "__main__":
    import sys
    a = analyze(sys.argv[1] if len(sys.argv) > 1 else "NIFTY50", 15)
    print(a["asof"], "scanned", a["scanned"], "failed", a["failed"], "tone", a["risk_tone"])
    for r in a["countries"][:8]:
        print(f"{r['iso']} {r['name']:15s} w={r['weight']} impact={r['impact']} {r['themes']}")
        for h in r["headlines"][:1]:
            print("    ", h["title"])

"""PipPilot app: a local dashboard in your browser.  Run:  python app.py   (then open http://127.0.0.1:5055)

 - Run the daily brief / rebuild the strategy book with one click
 - Read the brief (charts, news, Shark Tank, scenarios)
 - Log your trade results (keeps FundingPips limits exact)
 - Chat with the AI about today's analysis (needs ANTHROPIC_API_KEY)
Binds to 127.0.0.1 only - nobody else on your network can use it or spend your API credit.
"""
import hmac
import json
import os
import socket
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime

from flask import Flask, Response, jsonify, request, send_from_directory

import shark_tank
import tracker
from config import PRESETS

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.join(HERE, "reports")
app = Flask(__name__)
JOB = {"running": False, "log": "", "started": None, "what": ""}
LOCK = threading.Lock()
HOST = os.environ.get("PIPPILOT_HOST", "127.0.0.1")
PASSWORD = os.environ.get("PIPPILOT_PASSWORD", "")


@app.before_request
def require_password():
    """HTTP Basic auth (username: pippilot). Always on when a password is set - required for phone mode."""
    if not PASSWORD:
        return None
    a = request.authorization
    ok = bool(a and a.password is not None and hmac.compare_digest(a.password.encode(), PASSWORD.encode()))
    if not ok:
        return Response("Password required", 401, {"WWW-Authenticate": 'Basic realm="PipPilot"'})
    return None


@app.get("/manifest.webmanifest")
def manifest():
    return jsonify(name="PipPilot", short_name="PipPilot", start_url="/", display="standalone", background_color="#0b1020",
                   theme_color="#0b1020", icons=[{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}])


@app.get("/icon.svg")
def icon():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108"><rect width="108" height="108" rx="22" fill="#0b1020"/>'
           '<path d="M54 22 84 80 54 66 24 80Z" fill="#6ea8ff"/></svg>')
    return Response(svg, mimetype="image/svg+xml")

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PipPilot</title><link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#0b1020"><style>
:root{--bg:#0b1020;--card:#131a2e;--ink:#e8ebf7;--muted:#93a0bf;--line:#26314f;--accent:#6ea8ff;--good:#2ecc8f;--bad:#ff6b6b}
@media(prefers-color-scheme:light){:root{--bg:#f4f6fb;--card:#fff;--ink:#141a2e;--muted:#5b6788;--line:#dde3f0;--accent:#2f6bff;--good:#13a36b;--bad:#d64545}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,Segoe UI,Roboto,sans-serif}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding:12px 16px;background:var(--card);border-bottom:1px solid var(--line)}
.logo{font-weight:800;font-size:20px;color:var(--accent);margin-right:8px}
button{background:var(--accent);color:#fff;border:0;border-radius:10px;padding:8px 14px;font-weight:600;cursor:pointer}
button.alt{background:transparent;color:var(--ink);border:1px solid var(--line)}button:disabled{opacity:.5}
label{font-size:13px;color:var(--muted)}input,select{background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 8px}
main{display:grid;grid-template-columns:1fr 360px;gap:12px;padding:12px;height:calc(100vh - 66px)}
@media(max-width:900px){main{grid-template-columns:1fr;height:auto}iframe{height:80vh}}
iframe{width:100%;height:100%;border:1px solid var(--line);border-radius:12px;background:var(--bg)}
.side{display:flex;flex-direction:column;gap:12px;min-height:0}.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
#chat{flex:1;display:flex;flex-direction:column;min-height:300px}#msgs{flex:1;overflow:auto;font-size:14px}
.m{margin:6px 0;padding:8px 10px;border-radius:10px;background:var(--bg);white-space:pre-wrap}.m.u{border-left:3px solid var(--accent)}
#st{font-size:12px;color:var(--muted);white-space:pre-wrap;max-height:90px;overflow:auto}
</style></head><body>
<div class="bar"><span class="logo">PipPilot</span>
<button id="run" onclick="run('daily')">Run daily brief</button>
<button class="alt" onclick="run('research')">Rebuild strategy book</button>
<label><input type="checkbox" id="ai"> Claude AI</label><label><input type="checkbox" id="demo"> Demo data</label>
<span id="state" class="muted"></span></div>
<main><iframe id="rep" src="/report"></iframe>
<div class="side"><div class="box"><b>Log a closed trade</b><br><br>
<input id="sym" placeholder="EURUSD" size="8"> <input id="pnl" placeholder="P&amp;L in $ (-48.5)" size="14"> <button onclick="logTrade()">Log</button>
<br><br><label>or sync equity</label> <input id="eq" placeholder="10120.50" size="10"> <button class="alt" onclick="setEq()">Set</button>
<div id="st"></div></div>
<div class="box" id="chat"><b>Ask the Shark Tank</b><div id="msgs"></div>
<div style="display:flex;gap:6px;margin-top:8px"><input id="q" style="flex:1" placeholder="What happens if gold rallies 20 pips?" onkeydown="if(event.key==='Enter')ask()"><button onclick="ask()">Ask</button></div></div></div></main>
<script>
const $=id=>document.getElementById(id);let hist=[];
async function j(u,b){const r=await fetch(u,b?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}:{});return r.json()}
async function run(what){const r=await j('/api/run',{what,ai:$('ai').checked,demo:$('demo').checked});$('st').textContent=r.msg||'';poll()}
async function poll(){const s=await j('/api/status');$('state').textContent=s.running?('running '+s.what+'…'):'';$('run').disabled=s.running;
 if(s.log)$('st').textContent=s.log.split('\\n').slice(-6).join('\\n');
 if(s.running)setTimeout(poll,2000);else{$('rep').src='/report?'+Date.now()}}
async function logTrade(){const r=await j('/api/log',{symbol:$('sym').value,pnl:parseFloat($('pnl').value)});$('st').textContent=r.msg;$('rep').src='/report?'+Date.now()}
async function setEq(){const r=await j('/api/equity',{equity:parseFloat($('eq').value)});$('st').textContent=r.msg;$('rep').src='/report?'+Date.now()}
function add(t,c){const d=document.createElement('div');d.className='m '+c;d.textContent=t;$('msgs').appendChild(d);$('msgs').scrollTop=1e9}
async function ask(){const q=$('q').value.trim();if(!q)return;$('q').value='';add(q,'u');const r=await j('/api/chat',{q,history:hist});
 add(r.answer||r.error,'a');if(r.answer){hist.push({role:'user',content:q},{role:'assistant',content:r.answer})}}
poll();
</script></body></html>"""


@app.get("/")
def index():
    return PAGE


@app.get("/report")
def report():
    latest = os.path.join(REPORTS, "latest.html")
    if not os.path.exists(latest):
        return ("<body style='font-family:system-ui;padding:40px'><h2>No brief yet</h2><p>Click <b>Run daily brief</b> above "
                "(tick <b>Demo data</b> to test without internet). First time? Click <b>Rebuild strategy book</b> once.</p></body>")
    return send_from_directory(REPORTS, "latest.html")


def _worker(cmd, what):
    try:
        p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            JOB["log"] += line
        p.wait()
        JOB["log"] += f"\n[{what} finished with code {p.returncode}]"
    except Exception as e:
        JOB["log"] += f"\n[failed: {e}]"
    finally:
        JOB["running"] = False


@app.post("/api/run")
def run():
    d = request.get_json(force=True)
    with LOCK:
        if JOB["running"]:
            return jsonify(msg="Already running.")
        what = "research" if d.get("what") == "research" else "daily"
        cmd = [sys.executable, "research.py" if what == "research" else "daily.py"]
        if d.get("demo"):
            cmd.append("--demo")
        if what == "daily" and d.get("ai"):
            cmd.append("--ai")
        JOB.update(running=True, log="", started=datetime.now().isoformat(), what=what)
    threading.Thread(target=_worker, args=(cmd, what), daemon=True).start()
    return jsonify(msg=f"Started {what}…")


@app.get("/api/status")
def status():
    return jsonify(running=JOB["running"], log=JOB["log"][-2000:], what=JOB["what"])


def _state():
    st = tracker.load()
    if not st:
        return None, None
    return st, PRESETS[st["firm"]]


@app.post("/api/log")
def log_trade():
    d = request.get_json(force=True)
    st, rules = _state()
    if not st:
        return jsonify(msg="Run `python tracker.py init` first.")
    if not d.get("symbol") or d.get("pnl") is None or d["pnl"] != d["pnl"]:
        return jsonify(msg="Enter a symbol and a P&L number.")
    tracker.log_trade(st, d["symbol"].upper(), "", float(d["pnl"]))
    tracker.save(st)
    return jsonify(msg=tracker.status_text(st, rules))


@app.post("/api/equity")
def set_equity():
    d = request.get_json(force=True)
    st, rules = _state()
    if not st:
        return jsonify(msg="Run `python tracker.py init` first.")
    if d.get("equity") is None or d["equity"] != d["equity"]:
        return jsonify(msg="Enter a number.")
    tracker.roll_day(st)
    tracker.set_equity(st, float(d["equity"]))
    tracker.save(st)
    return jsonify(msg=tracker.status_text(st, rules))


@app.post("/api/chat")
def chat():
    d = request.get_json(force=True)
    if not shark_tank.ai_available():
        return jsonify(error="Set the ANTHROPIC_API_KEY environment variable and restart the app to chat with Claude.")
    path = os.path.join(REPORTS, "latest.json")
    if not os.path.exists(path):
        return jsonify(error="Run the daily brief first so there is an analysis to discuss.")
    try:
        ctx = open(path, encoding="utf-8").read()
        return jsonify(answer=shark_tank.chat(d["q"], ctx, d.get("history", [])[-10:]))
    except Exception as e:
        return jsonify(error=f"AI call failed: {type(e).__name__}: {e}")


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as k:
            k.connect(("10.255.255.255", 1))
            return k.getsockname()[0]
    except Exception:
        return "YOUR-COMPUTER-IP"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    if HOST != "127.0.0.1" and not PASSWORD:
        raise SystemExit("Phone mode needs a password: set PIPPILOT_PASSWORD first (use start_phone.bat / start_phone.sh).")
    if HOST == "127.0.0.1":
        threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    else:
        print(f"\nPHONE MODE: on your phone (same Wi-Fi) open  http://{lan_ip()}:{port}\n"
              f"Login: username pippilot, password = the one you chose. Do NOT port-forward this to the internet; "
              f"use a VPN such as Tailscale for access away from home.\n")
    app.run(host=HOST, port=port)

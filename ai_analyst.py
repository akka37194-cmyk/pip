"""Optional second opinion from Claude: reads the chart image + fundamentals + firm rules and can veto the trade.

Needs:  pip install anthropic   and the ANTHROPIC_API_KEY environment variable.
"""
import base64
import os

MODEL = "claude-sonnet-5-5"

SYSTEM = """You are a risk-first trading analyst helping a trader pass a prop-firm challenge.
You receive a rules-based setup, the firm's limits, upcoming high-impact economic events, optional trader notes/headlines,
and optionally a chart image. Rules: never invent prices, data or news that were not provided; protect the account first;
you may (and should) veto weak setups; check the setup against the firm's rules. Be concise. Reply in this format:
VERDICT: TAKE / WAIT / SKIP
CHART READ: (2-3 lines on what the image shows, if provided)
FUNDAMENTALS: (2-3 lines, using only the provided events/notes)
RISKS / WHAT INVALIDATES THE TRADE: (bullets)
This is analysis support, not financial advice."""


def review(report: str, chart_path: str = None, notes: str = "") -> str:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    content = []
    if chart_path and os.path.exists(chart_path):
        with open(chart_path, "rb") as f:
            data = base64.standard_b64encode(f.read()).decode()
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}})
    text = report + (f"\n\nTrader notes / headlines:\n{notes}" if notes else "")
    content.append({"type": "text", "text": text})
    msg = client.messages.create(model=MODEL, max_tokens=900, system=SYSTEM,
                                 messages=[{"role": "user", "content": content}])
    return msg.content[0].text

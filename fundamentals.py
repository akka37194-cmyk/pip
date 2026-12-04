"""Economic-calendar check (high-impact news blackout). Unofficial free feed - may change or go down."""
from datetime import datetime, timedelta, timezone

CAL_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
IST = timezone(timedelta(hours=5, minutes=30))
_CACHE = {}

CURRENCIES = {
    "EURUSD": ["EUR", "USD"], "GBPUSD": ["GBP", "USD"], "USDJPY": ["JPY", "USD"], "XAUUSD": ["USD"],
    "USOIL": ["USD"], "US30": ["USD"], "NAS100": ["USD"], "GER40": ["EUR"], "BTCUSD": ["USD"],
    "USDINR": ["INR", "USD"], "NIFTY50": ["INR", "USD"],
}


def _calendar():
    import requests

    if "cal" not in _CACHE:
        r = requests.get(CAL_URL, timeout=15)
        r.raise_for_status()
        _CACHE["cal"] = r.json()
    return _CACHE["cal"]


def upcoming_events(symbol: str, buffer_min: int = 30, look_ahead_hours: int = 24):
    """Returns (events, blackout). blackout=True if a high-impact event is within +/- buffer_min minutes."""
    now = datetime.now(timezone.utc)
    events, blackout = [], False
    for e in _calendar():
        if e.get("impact") != "High" or e.get("country") not in CURRENCIES.get(symbol, ["USD"]):
            continue
        t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        delta = (t - now).total_seconds() / 60
        if -buffer_min <= delta <= look_ahead_hours * 60:
            events.append({"time": t.astimezone(IST), "ccy": e["country"], "title": e["title"],
                           "forecast": e.get("forecast") or "-", "previous": e.get("previous") or "-"})
            if abs(delta) <= buffer_min:
                blackout = True
    return sorted(events, key=lambda x: x["time"]), blackout

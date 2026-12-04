"""Market data: Yahoo Finance (free, delayed) with a daily disk cache, plus offline synthetic data for testing."""
import os
import time

import numpy as np
import pandas as pd

TICKERS = {
    "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "JPY=X",
    "XAUUSD": "GC=F",      # gold futures as a proxy for spot gold
    "USOIL": "CL=F", "US30": "YM=F", "NAS100": "NQ=F", "GER40": "^GDAXI", "BTCUSD": "BTC-USD",
    "USDINR": "INR=X", "NIFTY50": "^NSEI",
}
DEMO_START = {"EURUSD": 1.08, "GBPUSD": 1.27, "USDJPY": 150.0, "XAUUSD": 2650.0, "USOIL": 72.0, "US30": 44000.0,
              "NAS100": 21000.0, "GER40": 19500.0, "BTCUSD": 95000.0, "USDINR": 84.5, "NIFTY50": 24500.0}
# approximate round-trip trading cost (spread+slippage) in PRICE units, used by the backtester - an assumption!
COST = {"EURUSD": 0.00010, "GBPUSD": 0.00013, "USDJPY": 0.012, "XAUUSD": 0.35, "USOIL": 0.04, "US30": 3.0,
        "NAS100": 1.5, "GER40": 1.5, "BTCUSD": 40.0, "USDINR": 0.02, "NIFTY50": 3.0}

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_cache")
YF = {"15m": ("15m", "59d"), "1h": ("1h", "729d"), "1d": ("1d", "10y")}
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def _clean(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close"]].dropna()
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_convert("UTC").tz_localize(None)
    return df[~df.index.duplicated()].sort_index()


def fetch_tf(symbol: str, tf: str = "1h", max_age_h: float = 6.0) -> pd.DataFrame:
    """Closed candles only (the still-forming candle is dropped). tf: 15m, 1h, 4h, 1d."""
    if tf == "4h":
        return fetch_tf(symbol, "1h", max_age_h).resample("4h").agg(AGG).dropna()
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"{symbol}_{tf}.csv")
    if os.path.exists(path) and (time.time() - os.path.getmtime(path)) < max_age_h * 3600:
        return pd.read_csv(path, index_col=0, parse_dates=True)
    import yfinance as yf

    interval, period = YF[tf]
    df = yf.download(TICKERS[symbol], period=period, interval=interval, auto_adjust=False, progress=False)
    df = _clean(df).iloc[:-1]
    if len(df) < 100:
        raise RuntimeError(f"No usable data for {symbol} {tf}")
    df.to_csv(path)
    return df


def fetch(symbol: str, days: int = 60, interval: str = "1h") -> pd.DataFrame:
    """Backwards-compatible helper used by main.py."""
    return fetch_tf(symbol, interval).tail(days * 24 if interval == "1h" else 2000)


def demo_data(start: float = 1.08, n: int = 1500, seed: int = 7, freq: str = "h", vol: float = 0.0005) -> pd.DataFrame:
    """Synthetic trending-with-pullbacks data so everything can be tested offline. NOT real market data."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    drift = vol * 0.25 * np.sin(t / 220.0) + vol * 0.04
    ret = drift + rng.normal(0, vol, n)
    close = start * np.exp(np.cumsum(ret))
    open_ = np.r_[start, close[:-1]]
    wick = np.abs(rng.normal(0, vol * 0.6, (n, 2))) * close[:, None]
    high = np.maximum(open_, close) + wick[:, 0]
    low = np.minimum(open_, close) - wick[:, 1]
    idx = pd.date_range("2025-01-01", periods=n, freq=freq)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=idx)


def demo_tf(symbol: str, tf: str = "1h", n_hours: int = 9000) -> pd.DataFrame:
    seed = (sum(ord(ch) for ch in symbol) * 31) % 997
    start = DEMO_START[symbol]
    if tf == "15m":
        return demo_data(start, 6000, seed, "15min", 0.00025)
    base = demo_data(start, n_hours, seed, "h", 0.0005)
    if tf == "1h":
        return base
    return base.resample({"4h": "4h", "1d": "1D"}[tf]).agg(AGG).dropna()

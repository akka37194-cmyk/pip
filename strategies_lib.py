"""Strategy library: ~21 classic strategy FAMILIES, each with a parameter grid. Every (family, params) is one strategy
variant; the backtester combines them with exit settings (ATR stop, reward:risk, max hold) to test hundreds of thousands
of variants. Each function returns an int8 array: +1 = long signal at that bar's close, -1 = short, 0 = nothing."""
from itertools import product

import numpy as np
import pandas as pd

from candles import patterns


def sh(a, k=1):
    out = np.full(len(a), np.nan)
    out[k:] = a[:-k]
    return out


def _arr(a, like):
    return np.full(len(like), float(a)) if np.isscalar(a) else a


def cross_up(a, b):
    a = _arr(a, b if not np.isscalar(b) else a)
    b = _arr(b, a)
    with np.errstate(invalid="ignore"):
        return (a > b) & (sh(a) <= sh(b))


def cross_dn(a, b):
    a = _arr(a, b if not np.isscalar(b) else a)
    b = _arr(b, a)
    with np.errstate(invalid="ignore"):
        return (a < b) & (sh(a) >= sh(b))


def to_sig(long, short):
    s = np.zeros(len(long), np.int8)
    s[np.asarray(short, bool)] = -1
    s[np.asarray(long, bool)] = 1
    return s


class Ctx:
    """Indicator cache for one price series, so thousands of variants reuse the same calculations."""

    def __init__(self, df):
        self.df = df
        self.o, self.h, self.l, self.c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
        self.n = len(df)
        self._k = {}

    def _g(self, key, fn):
        if key not in self._k:
            self._k[key] = fn()
        return self._k[key]

    def ema(self, n):
        return self._g(("ema", n), lambda: pd.Series(self.c).ewm(span=n, adjust=False).mean().to_numpy())

    def sma(self, n):
        return self._g(("sma", n), lambda: pd.Series(self.c).rolling(n).mean().to_numpy())

    def std(self, n):
        return self._g(("std", n), lambda: pd.Series(self.c).rolling(n).std(ddof=0).to_numpy())

    def rsi(self, n):
        def f():
            d = pd.Series(self.c).diff()
            up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
            dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
            return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).to_numpy()
        return self._g(("rsi", n), f)

    def atr(self, n=14):
        def f():
            pc = pd.Series(self.c).shift()
            h, l = pd.Series(self.h), pd.Series(self.l)
            tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
            return tr.ewm(alpha=1 / n, adjust=False).mean().to_numpy()
        return self._g(("atr", n), f)

    def hh(self, n):  # highest high of the PREVIOUS n bars
        return self._g(("hh", n), lambda: pd.Series(self.h).rolling(n).max().shift(1).to_numpy())

    def ll(self, n):
        return self._g(("ll", n), lambda: pd.Series(self.l).rolling(n).min().shift(1).to_numpy())

    def hhx(self, n):  # including current bar
        return self._g(("hhx", n), lambda: pd.Series(self.h).rolling(n).max().to_numpy())

    def llx(self, n):
        return self._g(("llx", n), lambda: pd.Series(self.l).rolling(n).min().to_numpy())

    def adx(self, n):
        def f():
            up, dn = self.h - sh(self.h), sh(self.l) - self.l
            pdm = np.where((up > dn) & (up > 0), up, 0.0)
            mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
            a = self.atr(n)
            pdi = 100 * pd.Series(pdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
            mdi = 100 * pd.Series(mdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
            dx = 100 * np.abs(pdi - mdi) / np.where((pdi + mdi) == 0, np.nan, pdi + mdi)
            adx = pd.Series(dx).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
            return pdi, mdi, adx
        return self._g(("adx", n), f)

    def pat(self):
        return self._g("pat", lambda: {k: v.to_numpy() for k, v in patterns(self.df).items()})

    def trend_ok(self, e):
        """(long_ok, short_ok) filters: price above / below EMA(e); e=0 means no filter."""
        if not e:
            t = np.ones(self.n, bool)
            return t, t
        m = self.ema(e)
        with np.errstate(invalid="ignore"):
            return self.c > m, self.c < m


FAMILIES = {}


def family(name, desc, **grid):
    def deco(fn):
        FAMILIES[name] = (fn, grid, desc)
        return fn
    return deco


@family("ema_cross", "Fast EMA crosses slow EMA (trend following)",
        fast=[3, 5, 8, 10, 13, 20, 21, 34], slow=[21, 30, 40, 50, 89, 100, 150, 200])
def ema_cross(x, fast, slow):
    if fast >= slow:
        return None
    return to_sig(cross_up(x.ema(fast), x.ema(slow)), cross_up(x.ema(slow), x.ema(fast)))


@family("ema_pullback", "Trend above/below a slow EMA, buy/sell the dip to a fast EMA",
        trend=[50, 100, 200], pull=[8, 10, 13, 20, 21])
def ema_pullback(x, trend, pull):
    t, p = x.ema(trend), x.ema(pull)
    with np.errstate(invalid="ignore"):
        up = (x.c > t) & (t > sh(t, 5))
        dn = (x.c < t) & (t < sh(t, 5))
        return to_sig(up & (x.l <= p) & (x.c > p) & (x.c > x.o), dn & (x.h >= p) & (x.c < p) & (x.c < x.o))


@family("rsi_reversion", "RSI leaves oversold/overbought (mean reversion)",
        n=[5, 7, 10, 14, 21], lvl=[15, 20, 25, 30, 35])
def rsi_reversion(x, n, lvl):
    r = x.rsi(n)
    return to_sig(cross_up(r, lvl), cross_dn(r, 100 - lvl))


@family("rsi_trend", "RSI crosses 50 in the direction of the big trend",
        n=[7, 14, 21], ema=[50, 100, 200])
def rsi_trend(x, n, ema):
    r = x.rsi(n)
    lo, sh_ = x.trend_ok(ema)
    return to_sig(cross_up(r, 50) & lo, cross_dn(r, 50) & sh_)


@family("boll_reversion", "Close back inside the Bollinger Band after poking outside",
        n=[14, 20, 30, 50], k=[1.5, 2.0, 2.5, 3.0])
def boll_reversion(x, n, k):
    m, s = x.sma(n), x.std(n)
    up, lo = m + k * s, m - k * s
    with np.errstate(invalid="ignore"):
        return to_sig((sh(x.c) < sh(lo)) & (x.c > lo), (sh(x.c) > sh(up)) & (x.c < up))


@family("boll_breakout", "Close breaks out of the Bollinger Band (momentum)",
        n=[14, 20, 30, 50], k=[1.5, 2.0, 2.5])
def boll_breakout(x, n, k):
    m, s = x.sma(n), x.std(n)
    return to_sig(cross_up(x.c, m + k * s), cross_dn(x.c, m - k * s))


@family("donchian", "Breakout of the N-bar high/low (turtle style)",
        n=[5, 10, 15, 20, 25, 30, 40, 55, 80, 100])
def donchian(x, n):
    return to_sig(cross_up(x.c, x.hh(n)), cross_dn(x.c, x.ll(n)))


@family("macd", "MACD line crosses its signal line",
        set=[(12, 26, 9), (8, 21, 5), (5, 35, 5), (19, 39, 9)], ema=[0, 100, 200])
def macd(x, set, ema):
    f, s, g = set
    m = x.ema(f) - x.ema(s)
    sig = pd.Series(m).ewm(span=g, adjust=False).mean().to_numpy()
    lo, sh_ = x.trend_ok(ema)
    return to_sig(cross_up(m, sig) & lo, cross_dn(m, sig) & sh_)


def _supertrend(x, n, mult):
    a = x.atr(n)
    hl2 = (x.h + x.l) / 2
    ub, lb = hl2 + mult * a, hl2 - mult * a
    fub, flb, d = ub.copy(), lb.copy(), np.ones(x.n, np.int8)
    for i in range(1, x.n):
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or x.c[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or x.c[i - 1] < flb[i - 1]) else flb[i - 1]
        if d[i - 1] == 1:
            d[i] = -1 if x.c[i] < flb[i] else 1
        else:
            d[i] = 1 if x.c[i] > fub[i] else -1
    return d


@family("supertrend", "SuperTrend (ATR trailing band) flips direction",
        n=[7, 10, 14, 20], mult=[1.5, 2.0, 3.0, 4.0])
def supertrend(x, n, mult):
    d = x._g(("st", n, mult), lambda: _supertrend(x, n, mult))
    p = np.r_[0, d[:-1]].astype(np.int8)
    return to_sig((d == 1) & (p == -1), (d == -1) & (p == 1))


@family("stochastic", "Stochastic %K leaves oversold/overbought",
        k=[5, 9, 14, 21], os=[15, 20, 25, 30])
def stochastic(x, k, os):
    hi, lo = x.hhx(k), x.llx(k)
    kk = 100 * (x.c - lo) / np.where(hi - lo == 0, np.nan, hi - lo)
    kk = pd.Series(kk).rolling(3).mean().to_numpy()
    return to_sig(cross_up(kk, os), cross_dn(kk, 100 - os))


@family("keltner_breakout", "Close breaks the Keltner channel (EMA +/- ATR)",
        n=[10, 20, 30], mult=[1.0, 1.5, 2.0, 2.5])
def keltner_breakout(x, n, mult):
    m, a = x.ema(n), x.atr(n)
    return to_sig(cross_up(x.c, m + mult * a), cross_dn(x.c, m - mult * a))


@family("candle_trend", "Reversal candle pattern in the direction of the trend",
        ema=[50, 100, 200], mode=["engulf", "pin", "star", "all"])
def candle_trend(x, ema, mode):
    P = x.pat()
    sets = {"engulf": (["bull_engulf"], ["bear_engulf"]),
            "pin": (["bull_pin", "hammer"], ["bear_pin", "shooting_star"]),
            "star": (["morning_star", "bull_harami", "tweezer_bottom"], ["evening_star", "bear_harami", "tweezer_top"]),
            "all": (["bull_engulf", "bull_pin", "hammer", "morning_star", "bull_harami", "tweezer_bottom"],
                    ["bear_engulf", "bear_pin", "shooting_star", "evening_star", "bear_harami", "tweezer_top"])}
    bu, be = sets[mode]
    lo, sh_ = x.trend_ok(ema)
    return to_sig(np.any([P[k] for k in bu], axis=0) & lo, np.any([P[k] for k in be], axis=0) & sh_)


@family("inside_bar", "Break of the 'mother bar' after an inside bar",
        ema=[0, 50, 100, 200])
def inside_bar(x, ema):
    ins = x.pat()["inside_bar"]
    prev_ins = np.r_[False, ins[:-1]]
    lo, sh_ = x.trend_ok(ema)
    with np.errstate(invalid="ignore"):
        return to_sig(prev_ins & (x.c > sh(x.h, 2)) & lo, prev_ins & (x.c < sh(x.l, 2)) & sh_)


@family("session_break", "Break of the Asian-session range during London/NY (intraday only)",
        rng_end=[6, 8], until=[12, 16])
def session_break(x, rng_end, until):
    idx = x.df.index
    if len(idx) < 3 or (idx[1] - idx[0]) > pd.Timedelta(hours=2):
        return None
    hrs = np.asarray(idx.hour)
    day = pd.factorize(idx.normalize())[0]
    long, short = np.zeros(x.n, bool), np.zeros(x.n, bool)
    for d in np.unique(day):
        ii = np.where(day == d)[0]
        asia = ii[hrs[ii] < rng_end]
        trade = ii[(hrs[ii] >= rng_end) & (hrs[ii] < until)]
        if len(asia) < 3 or len(trade) == 0:
            continue
        hi, lo = x.h[asia].max(), x.l[asia].min()
        up = trade[x.c[trade] > hi]
        dn = trade[x.c[trade] < lo]
        if len(up) and (not len(dn) or up[0] < dn[0]):
            long[up[0]] = True
        elif len(dn):
            short[dn[0]] = True
    return to_sig(long, short)


@family("adx_di", "+DI/-DI cross while ADX shows a real trend",
        n=[10, 14, 20], thr=[15, 20, 25, 30])
def adx_di(x, n, thr):
    pdi, mdi, adx = x.adx(n)
    with np.errstate(invalid="ignore"):
        return to_sig(cross_up(pdi, mdi) & (adx > thr), cross_up(mdi, pdi) & (adx > thr))


@family("zscore_reversion", "Price stretched N sigma from its mean snaps back",
        n=[10, 20, 30, 50], z=[1.5, 2.0, 2.5, 3.0])
def zscore_reversion(x, n, z):
    zs = (x.c - x.sma(n)) / np.where(x.std(n) == 0, np.nan, x.std(n))
    return to_sig(cross_up(zs, -z), cross_dn(zs, z))


@family("momentum", "N-bar price change measured in ATRs crosses a threshold",
        n=[5, 10, 20], thr=[1.0, 2.0, 3.0, 4.0])
def momentum(x, n, thr):
    m = (x.c - sh(x.c, n)) / x.atr(14)
    return to_sig(cross_up(m, thr), cross_dn(m, -thr))


@family("heikin_ashi", "Heikin-Ashi candle colour flip with a trend filter", ema=[0, 50, 100, 200])
def heikin_ashi(x, ema):
    hc = (x.o + x.h + x.l + x.c) / 4
    ho = np.empty(x.n)
    ho[0] = (x.o[0] + x.c[0]) / 2
    for i in range(1, x.n):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    bull = hc > ho
    p = np.r_[bull[0], bull[:-1]]
    lo, sh_ = x.trend_ok(ema)
    return to_sig(bull & ~p & lo, ~bull & p & sh_)


@family("ichimoku", "Tenkan/Kijun cross on the right side of the cloud",
        set=[(9, 26, 52), (7, 22, 44), (10, 30, 60), (12, 34, 68)])
def ichimoku(x, set):
    t, k, s = set
    ten = (x.hhx(t) + x.llx(t)) / 2
    kij = (x.hhx(k) + x.llx(k)) / 2
    a = sh((ten + kij) / 2, k)
    b = sh((x.hhx(s) + x.llx(s)) / 2, k)
    top, bot = np.fmax(a, b), np.fmin(a, b)
    with np.errstate(invalid="ignore"):
        return to_sig(cross_up(ten, kij) & (x.c > top), cross_dn(ten, kij) & (x.c < bot))


@family("fib_pullback", "Retrace to a Fibonacci level of the recent swing, then bounce, with the trend",
        n=[30, 50, 80], fib=[0.382, 0.5, 0.618], ema=[50, 100])
def fib_pullback(x, n, fib, ema):
    hi, lo = x.hh(n), x.ll(n)
    r = hi - lo
    lv_l, lv_s = hi - fib * r, lo + fib * r
    t = x.ema(ema)
    with np.errstate(invalid="ignore"):
        return to_sig((x.c > t) & (x.l <= lv_l) & (x.c > lv_l) & (x.c > x.o),
                      (x.c < t) & (x.h >= lv_s) & (x.c < lv_s) & (x.c < x.o))


@family("liquidity_sweep", "Price sweeps the N-bar low/high then closes back inside (stop-hunt reversal)",
        n=[10, 20, 40, 60], ema=[0, 50, 100])
def liquidity_sweep(x, n, ema):
    lo, hi = x.ll(n), x.hh(n)
    tl, ts = x.trend_ok(ema)
    with np.errstate(invalid="ignore"):
        return to_sig((x.l < lo) & (x.c > lo) & (x.c > x.o) & tl, (x.h > hi) & (x.c < hi) & (x.c < x.o) & ts)


# ---------- grids ----------
SL_MULTS_FULL, RRS_FULL, HOLDS_FULL = [0.75, 1.0, 1.5, 2.0, 3.0], [1.0, 1.5, 2.0, 3.0], [12, 24, 48, 96]
SL_MULTS_FAST, RRS_FAST, HOLDS_FAST = [1.5, 2.0], [1.5, 2.0], [48]


def exit_grid(fast=False):
    return list(product(*((SL_MULTS_FAST, RRS_FAST, HOLDS_FAST) if fast else (SL_MULTS_FULL, RRS_FULL, HOLDS_FULL))))


def param_sets(name, fast=False):
    _, grid, _ = FAMILIES[name]
    keys = list(grid)
    sets = [dict(zip(keys, v)) for v in product(*grid.values())]
    return sets[::3] if fast else sets


def count_variants(fast=False, n_markets=1):
    sig_sets = sum(len(param_sets(f, fast)) for f in FAMILIES)
    return sig_sets, sig_sets * len(exit_grid(fast)) * n_markets


def label(family_name, params):
    return family_name + "(" + ", ".join(f"{k}={'/'.join(map(str, v)) if isinstance(v, tuple) else v}"
                                         for k, v in params.items()) + ")"

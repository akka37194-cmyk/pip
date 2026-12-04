"""Backtest engine + ranking.  Tests every strategy variant x exit settings on each market/timeframe, scores them on
data the optimiser did NOT see (out-of-sample), and saves the survivors to strategy_book.json.

    python research.py --demo --fast                  # offline smoke test
    python research.py --symbols EURUSD XAUUSD --tfs 1h 4h
    python research.py --full --symbols EURUSD GBPUSD XAUUSD US30 NAS100 USDJPY --tfs 15m 1h 4h 1d
"""
import argparse
import json
import os
import time
from datetime import datetime

import numpy as np

from strategies_lib import FAMILIES, Ctx, count_variants, exit_grid, label, param_sets

try:
    from numba import njit
    HAVE_NUMBA = True
except Exception:  # pragma: no cover
    HAVE_NUMBA = False

    def njit(*a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

BOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "strategy_book.json")
TRAIN_FRAC = 0.6
MIN_TRAIN, MIN_TEST = 20, 12


@njit(cache=True)
def simulate(o, h, l, c, atr, sig, sl_mult, rr, max_hold, cost):
    """Enter next bar's open after a signal; ATR stop; target = rr x risk; time-stop after max_hold bars.
    If stop and target are both touched in one bar the STOP is assumed hit first (conservative). One trade at a time.
    Returns R-multiples (after cost) and the exit bar index of each trade."""
    n = len(c)
    out_r = np.empty(n)
    out_i = np.empty(n, np.int64)
    cnt = 0
    i = 0
    while i < n - 1:
        s = sig[i]
        if s != 0 and atr[i] > 0.0:
            entry = o[i + 1]
            d = sl_mult * atr[i]
            sl = entry - s * d
            tp = entry + s * d * rr
            end = min(n - 1, i + 1 + max_hold)
            k = end
            r = 0.0
            done = False
            for j in range(i + 1, end + 1):
                if s == 1:
                    hs = l[j] <= sl
                    ht = h[j] >= tp
                else:
                    hs = h[j] >= sl
                    ht = l[j] <= tp
                if hs:
                    r = -1.0
                    k = j
                    done = True
                    break
                if ht:
                    r = rr
                    k = j
                    done = True
                    break
            if not done:
                r = s * (c[k] - entry) / d
            r -= cost / d
            out_r[cnt] = r
            out_i[cnt] = k
            cnt += 1
            i = k + 1
        else:
            i += 1
    return out_r[:cnt], out_i[:cnt]


def stats(r):
    n = len(r)
    if n == 0:
        return dict(n=0, wr=0.0, exp=0.0, pf=0.0, tot=0.0, dd=0.0)
    w, ls = r[r > 0].sum(), -r[r < 0].sum()
    pf = min(9.99, w / ls) if ls > 0 else (9.99 if w > 0 else 0.0)
    cum = np.cumsum(r)
    return dict(n=int(n), wr=round(float((r > 0).mean()), 3), exp=round(float(r.mean()), 3), pf=round(float(pf), 2),
                tot=round(float(cum[-1]), 2), dd=round(float((np.maximum.accumulate(cum) - cum).max()), 2))


def research_market(symbol, tf, df, cost, fast=False, top_k=40, per_family=4):
    x = Ctx(df)
    atr = x.atr(14)
    split = int(len(df) * TRAIN_FRAC)
    exits = exit_grid(fast)
    tested = both_pos = 0
    keep = []
    for fam in FAMILIES:
        fn = FAMILIES[fam][0]
        for p in param_sets(fam, fast):
            sig = fn(x, **p)
            if sig is None or np.count_nonzero(sig) < 30:
                continue
            for sl, rr, hold in exits:
                r, idx = simulate(x.o, x.h, x.l, x.c, atr, sig, sl, rr, hold, cost)
                tr, te = r[idx < split], r[idx >= split]
                if len(tr) < MIN_TRAIN or len(te) < MIN_TEST:
                    continue
                tested += 1
                a, b = stats(tr), stats(te)
                if a["exp"] > 0 and b["exp"] > 0:
                    both_pos += 1
                    if a["exp"] > 0.05 and b["exp"] > 0.05 and b["pf"] > 1.15:
                        keep.append(dict(symbol=symbol, tf=tf, family=fam, params=p, sl=sl, rr=rr, hold=hold,
                                         train=a, test=b, score=round(b["exp"] * np.sqrt(b["n"]), 3)))
    keep.sort(key=lambda e: -e["score"])
    out, cnt = [], {}
    for e in keep:
        if cnt.get(e["family"], 0) >= per_family:
            continue
        cnt[e["family"]] = cnt.get(e["family"], 0) + 1
        e["label"] = label(e["family"], e["params"])
        out.append(e)
        if len(out) >= top_k:
            break
    return out, dict(tested=tested, both_positive=both_pos, passed=len(keep), bars=len(df))


def run(symbols, tfs, fast=True, demo=False, top_k=40):
    from data import COST, demo_tf, fetch_tf

    book, meta = [], {"markets": {}, "numba": HAVE_NUMBA, "mode": "fast" if fast else "full", "demo": demo}
    t0 = time.time()
    total = 0
    for sym in symbols:
        for tf in tfs:
            try:
                df = demo_tf(sym, tf) if demo else fetch_tf(sym, tf)
            except Exception as e:
                print(f"  ! {sym} {tf}: data unavailable ({type(e).__name__}: {e})")
                continue
            t1 = time.time()
            res, m = research_market(sym, tf, df, COST[sym], fast, top_k)
            book += res
            meta["markets"][f"{sym}_{tf}"] = m
            total += m["tested"]
            print(f"  {sym:7s} {tf:3s} bars={m['bars']:6d} tested={m['tested']:8,d} "
                  f"profitable in BOTH halves={m['both_positive']:6,d} kept={len(res):3d}  ({time.time() - t1:.1f}s)")
    meta.update(total_tested=total, seconds=round(time.time() - t0, 1), created=datetime.now().isoformat(timespec="seconds"))
    with open(BOOK_PATH, "w") as f:
        json.dump({"meta": meta, "book": book}, f)
    return book, meta


def load_book():
    if not os.path.exists(BOOK_PATH):
        return None
    with open(BOOK_PATH) as f:
        return json.load(f)


def current_votes(book, symbol, tf, df, recent=3, top=30):
    """Which validated strategies are signalling right now (within the last `recent` closed candles)?"""
    mine = [e for e in book if e["symbol"] == symbol and e["tf"] == tf][:top]
    if not mine:
        return []
    x = Ctx(df)
    votes = []
    for e in mine:
        sig = FAMILIES[e["family"]][0](x, **e["params"])
        if sig is None:
            continue
        tail = sig[-recent:]
        nz = tail[tail != 0]
        side = int(nz[-1]) if len(nz) else 0
        votes.append(dict(label=e["label"], tf=tf, side=side, sl=e["sl"], rr=e["rr"], weight=max(e["score"], 0.1),
                          test_exp=e["test"]["exp"], test_pf=e["test"]["pf"]))
    return votes


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", nargs="+", default=["EURUSD", "GBPUSD", "XAUUSD", "US30", "NAS100", "USDJPY"])
    ap.add_argument("--tfs", nargs="+", default=["1h", "4h"])
    ap.add_argument("--full", action="store_true", help="full grid (needs numba; hundreds of thousands of variants)")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--demo", action="store_true", help="synthetic data (offline test)")
    a = ap.parse_args()
    fast = not a.full
    sets, per_market = count_variants(fast)
    print(f"Mode: {'FAST' if fast else 'FULL'} | numba: {HAVE_NUMBA} | {sets} signal sets x {len(exit_grid(fast))} exit settings "
          f"= {per_market:,} variants per market x {len(a.symbols) * len(a.tfs)} markets = "
          f"{per_market * len(a.symbols) * len(a.tfs):,} variants")
    if a.full and not HAVE_NUMBA:
        raise SystemExit("Full grid needs numba:  pip install numba")
    _, meta = run(a.symbols, a.tfs, fast, a.demo)
    print(f"\nTested {meta['total_tested']:,} variants in {meta['seconds']}s -> saved {BOOK_PATH}")
    print("NOTE: with this many variants some always look great by luck. Only out-of-sample survivors are kept, "
          "and they still need demo-account proof.")

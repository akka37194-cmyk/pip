"""Draws the chart image with EMAs and the trade levels (also fed to Claude for the optional visual review)."""
from indicators import ema


def save_chart(df, setup=None, path="chart.png", bars=80):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    e20, e50 = ema(df.close, 20).iloc[-bars:], ema(df.close, 50).iloc[-bars:]
    d = df.iloc[-bars:]
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, (_, r) in enumerate(d.iterrows()):
        col = "#2e9e5b" if r.close >= r.open else "#d64545"
        ax.plot([i, i], [r.low, r.high], color=col, lw=1)
        ax.add_patch(plt.Rectangle((i - 0.3, min(r.open, r.close)), 0.6, abs(r.close - r.open) or 1e-9, color=col))
    ax.plot(range(len(d)), e20.values, color="#1f77b4", lw=1.2, label="EMA20")
    ax.plot(range(len(d)), e50.values, color="#ff7f0e", lw=1.2, label="EMA50")
    if setup:
        ax.axhline(setup.entry, color="#1f4fd8", lw=1.2, label=f"Entry {setup.entry:.5g}")
        ax.axhline(setup.sl, color="#d64545", lw=1.2, ls="--", label=f"SL {setup.sl:.5g}")
        for name, p in setup.tps.items():
            ax.axhline(p, color="#2e9e5b", lw=1, ls=":", label=f"{name} {p:.5g}")
    ax.set_title(f"{setup.symbol if setup else ''} 1H - {'last 80 candles'}")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path

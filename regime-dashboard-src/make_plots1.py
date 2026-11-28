"""Plots part 1: hero (SPY regime-colored) + all indicator panels + composite transparency."""

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from plotstyle import REGIME_ALPHA, REGIME_COLORS, annotate_current, fmt_date, save, shade

BASE = os.path.expanduser("~/workspace/regime-dashboard")
OUT = f"{BASE}/output"
PL = f"{BASE}/plots"
os.makedirs(PL, exist_ok=True)
P = pd.read_parquet(f"{OUT}/regime_panel.parquet")
P.index = pd.to_datetime(P.index)
COMP = pd.read_parquet(f"{OUT}/regime_components.parquet")
COMP.index = pd.to_datetime(COMP.index)
manifest = []


def add(sec, fn, title):
    manifest.append({"section": sec, "file": f"plots/{fn}", "title": title})


def panel(series, fn, title, sec, ylabel=None, pct=None, hlines=(), logy=False, color="#1f77b4", breakers=False):
    fig, ax = plt.subplots()
    s = series.dropna()
    ax.plot(s.index, s.values, color=color, lw=1.2)
    for y, ls, c, lb in hlines:
        ax.axhline(y, color=c, ls=ls, lw=1, label=lb)
    if hlines:
        ax.legend(fontsize=8, loc="upper left")
    if logy:
        ax.set_yscale("log")
    shade(ax, breakers=breakers)
    fmt_date(ax)
    ax.set_title(title)
    ax.set_ylabel(ylabel or "")
    annotate_current(ax, s, pct=pct)
    save(fig, f"{PL}/{fn}")
    add(sec, fn, title)


# ================= HERO =================
fig, ax = plt.subplots(figsize=(14, 6))
reg = P["regime"]
# contiguous blocks
blocks = []
start = reg.index[0]
cur = reg.iloc[0]
for d, v in reg.iloc[1:].items():
    if v != cur:
        blocks.append((start, d, cur))
        start, cur = d, v
blocks.append((start, reg.index[-1], cur))
for a, b, r in blocks:
    ax.axvspan(a, b, color=REGIME_COLORS[r], alpha=REGIME_ALPHA[r], zorder=0, lw=0)
ax.plot(P.index, P["spy"], color="black", lw=1.1, zorder=3)
ax.set_yscale("log")
shade(ax, label=True)
fmt_date(ax)
ax.set_title(
    "S&P 500 with composite regime overlay  (green=risk-on  gray=neutral  orange=caution  red=crisis)", fontsize=13
)
from matplotlib.patches import Patch

ax.legend(
    handles=[Patch(color=REGIME_COLORS[k], alpha=0.5, label=k) for k in REGIME_COLORS],
    loc="upper left",
    fontsize=9,
    framealpha=0.9,
)
cur = P.iloc[-1]
ax.text(
    0.99,
    0.05,
    f"NOW: {cur['regime'].upper()}  (score {cur['regime_score']:.0f}/100, {P.index[-1].date()})",
    transform=ax.transAxes,
    ha="right",
    fontsize=11,
    weight="bold",
    bbox=dict(boxstyle="round,pad=0.4", fc="white", ec="0.6"),
)
save(fig, f"{PL}/hero_spy_regime.png")
add("hero", "hero_spy_regime.png", "S&P 500 with regime overlay")

# ================= VOLATILITY =================
SEC = "Volatility"
panel(
    P["vix"],
    "vix.png",
    "VIX spot — the market's fear gauge",
    SEC,
    "VIX",
    hlines=[(30, "--", "red", "30 = stress"), (20, ":", "gray", "20 = long-run avg")],
    breakers=True,
)
panel(
    P["term_struct"],
    "term_structure.png",
    "VIX term structure (VIX / VIX3M) — <1 = backwardation = panic",
    SEC,
    "ratio",
    hlines=[(1.0, "--", "red", "1.0 = backwardation")],
)
panel(P["rv21"], "rv21.png", "Realized volatility, 21-day", SEC, "ann. %", hlines=[(30, "--", "red", "30")])
panel(P["rv63"], "rv63.png", "Realized volatility, 63-day", SEC, "ann. %")
panel(P["volofvol"], "volofvol.png", "Vol-of-vol: 21-day std of VIX", SEC, "VIX pts")
panel(P["vrp"], "vrp.png", "Variance risk premium (VIX² − RV²) — what investors pay for insurance", SEC, "variance pts")

# ================= CORRELATION =================
SEC = "Correlation"
panel(
    P["sector_corr"],
    "sector_corr.png",
    "Avg pairwise sector correlation (63d) — diversification killer in crises",
    SEC,
    "correlation",
    hlines=[(0.7, "--", "red", "0.7")],
)
panel(
    P["spy_tlt_corr"],
    "spy_tlt_corr.png",
    "SPY/TLT 63d correlation — the stock-bond hedge (note 2022 flip)",
    SEC,
    "correlation",
    hlines=[(0, "--", "gray", "0")],
)

# ================= CREDIT =================
SEC = "Credit"
panel(P["hyg_lqd"], "hyg_lqd.png", "HYG/LQD — high-yield vs investment-grade appetite", SEC, "ratio")
panel(P["hyg_dd"], "hyg_dd.png", "HYG drawdown from all-time high", SEC, "%")
panel(P["hyg_spy"], "hyg_spy.png", "HYG/SPY — credit vs equity", SEC, "ratio")

# ================= TREND =================
SEC = "Trend"
panel(
    P["spy_vs_ma200"],
    "spy_ma200.png",
    "SPY vs 200-day MA — the classic TAA canary",
    SEC,
    "% above/below",
    hlines=[(0, "--", "red", "200-day MA")],
)
panel(
    P["spy_vs_ma50"], "spy_ma50.png", "SPY vs 50-day MA", SEC, "% above/below", hlines=[(0, "--", "red", "50-day MA")]
)
panel(
    P["spy_dd"],
    "spy_dd.png",
    "S&P 500 drawdown from all-time high",
    SEC,
    "%",
    hlines=[(-10, "--", "orange", "-10% correction"), (-20, "--", "red", "-20% bear")],
)
panel(
    P["spy_vs_ma20"],
    "spy_ma20.png",
    "SPY vs 20-day MA — short-term trend",
    SEC,
    "% above/below",
    hlines=[(0, "--", "red", "20-day MA")],
)

# ================= BREADTH =================
SEC = "Breadth"
panel(P["rsp_spy"], "rsp_spy.png", "RSP/SPY — equal-weight vs cap-weight (breadth proxy)", SEC, "ratio")
panel(P["iwm_spy"], "iwm_spy.png", "IWM/SPY — small caps vs large caps", SEC, "ratio")
panel(P["sector_disp"], "sector_disp.png", "Sector return dispersion (cross-sectional std)", SEC, "%")

# ================= MACRO =================
SEC = "Macro"
panel(P["tnx"], "tnx.png", "10-year Treasury yield", SEC, "%")
panel(P["curve"], "curve_10y3m.png", "Yield curve: 10Y − 3M", SEC, "pp", hlines=[(0, "--", "red", "inversion")])
panel(P["tlt_ief"], "tlt_ief.png", "TLT/IEF — duration appetite", SEC, "ratio")

# ================= MOMENTUM =================
SEC = "Momentum"
panel(P["spy_12_1"], "spy_12_1.png", "SPY 12-1 month momentum", SEC, "%")
panel(P["sector_mom_disp"], "sector_mom_disp.png", "Sector momentum dispersion (126d)", SEC, "%")

# ================= LIQUIDITY =================
SEC = "Liquidity"
panel(
    P["spy_volz"],
    "spy_volz.png",
    "SPY volume z-score (63d) — capitulation spikes",
    SEC,
    "std devs",
    hlines=[(3, "--", "red", "+3σ")],
)
panel(P["amihud"], "amihud.png", "Amihud illiquidity proxy — price impact per volume", SEC, "index", logy=True)

# ================= SENTIMENT =================
SEC = "Sentiment"
vpct = P["vix"].expanding().rank(pct=True) * 100
panel(
    vpct,
    "vix_pct.png",
    "VIX historical percentile — where is fear vs history?",
    SEC,
    "percentile",
    hlines=[(80, "--", "red", "80th"), (20, ":", "green", "20th")],
)
panel(P["qqq_spy"], "qqq_spy.png", "QQQ/SPY — growth risk appetite", SEC, "ratio")

# ================= COMPOSITE TRANSPARENCY =================
fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
w = {"vix_p": 0.25, "ts_p": 0.15, "rv21_p": 0.15, "dd_p": 0.15, "corr_p": 0.10, "credit_p": 0.10, "trend_p": 0.10}
labels = {
    "vix_p": "VIX 25%",
    "ts_p": "Term struct 15%",
    "rv21_p": "RV21 15%",
    "dd_p": "Drawdown 15%",
    "corr_p": "Correl 10%",
    "credit_p": "Credit 10%",
    "trend_p": "Trend 10%",
}
ax = axes[0]
bottom = np.zeros(len(COMP))
for k in w:
    v = (COMP[k].fillna(0.5) * w[k] * 100).values
    ax.fill_between(COMP.index, bottom, bottom + v, label=labels[k], alpha=0.8)
    bottom += v
ax.set_ylim(0, 100)
shade(ax)
fmt_date(ax)
ax.set_title("Composite regime score — component contributions (weights shown, no black box)")
ax.legend(ncol=4, fontsize=8, loc="upper left")
ax.set_ylabel("score")
ax2 = axes[1]
ax2.plot(P.index, P["spy"], color="black", lw=1)
ax2.set_yscale("log")
shade(ax2)
fmt_date(ax2)
ax2.set_title("S&P 500 (log) for reference")
save(fig, f"{PL}/composite_decomp.png")
add("Composite", "composite_decomp.png", "Composite score decomposition")

import json

json.dump(manifest, open(f"{PL}/manifest1.json", "w"), indent=1)
print("part1 done:", len(manifest), "plots")

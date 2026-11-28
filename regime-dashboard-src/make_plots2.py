"""Plots part 2: date-predicting algos, TAA canaries, model comparison."""

import json
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from plotstyle import fmt_date, save, shade

BASE = os.path.expanduser("~/workspace/regime-dashboard")
OUT = f"{BASE}/output"
PL = f"{BASE}/plots"
P = pd.read_parquet(f"{OUT}/regime_panel.parquet")
P.index = pd.to_datetime(P.index)
manifest = []


def add(sec, fn, title):
    manifest.append({"section": sec, "file": f"plots/{fn}", "title": title})


def save2(fig, fn, sec, title):
    save(fig, f"{PL}/{fn}")
    add(sec, fn, title)


# ================= ALGOS =================
SEC = "Algorithms"
A1 = pd.read_parquet(f"{OUT}/algo_panic.parquet")
A1.index = pd.to_datetime(A1.index)
fig, ax = plt.subplots(figsize=(14, 5))
ax.plot(A1.index, A1["frac_down"], color="#1f77b4", lw=0.8)
pan = A1[A1.panic == 1]
jmp = A1[A1.jump == 1]
ax.scatter(pan.index, pan["frac_down"], color="red", s=8, label=f"panic day (n={len(pan)})", zorder=3)
ax.scatter(
    jmp.index,
    np.full(len(jmp), 0.02),
    color="purple",
    s=10,
    marker="|",
    label=f"±2.5% jump day (n={len(jmp)})",
    zorder=3,
)
ax.axhline(0.9, color="red", ls="--", lw=1)
shade(ax)
fmt_date(ax)
nj = len(pan)
hits = int((pan["jump"].rolling(6, min_periods=1).max() == 1).sum())
ax.set_title(
    f"Collective-panic detector: fraction of sectors down per day  —  {nj} panic days, "
    f"{hits} followed by a ±2.5% jump within 5d ({hits / max(nj, 1) * 100:.0f}%)"
)
ax.legend(fontsize=9, loc="upper left")
ax.set_ylabel("fraction down")
ax.set_ylim(0, 1.05)
save2(fig, "algo_panic.png", SEC, "Collective panic detector")

# panic stats per episode
episodes = [
    ("1997 Asia", "1997-10-01", "1997-12-31"),
    ("Dot-com", "2000-03-24", "2002-10-09"),
    ("GFC", "2007-10-09", "2009-03-09"),
    ("COVID", "2020-02-19", "2020-03-23"),
    ("2022 bear", "2022-01-03", "2022-10-12"),
]
rows = []
for name, a, b in episodes:
    w = A1[(A1.index >= a) & (A1.index <= b)]
    rows.append((name, int(w["panic"].sum()), int(w["jump"].sum())))
fig, ax = plt.subplots(figsize=(10, 4))
x = np.arange(len(rows))
wdt = 0.35
ax.bar(x - wdt / 2, [r[1] for r in rows], wdt, label="panic days", color="red", alpha=0.7)
ax.bar(x + wdt / 2, [r[2] for r in rows], wdt, label="±2.5% jump days", color="purple", alpha=0.7)
ax.set_xticks(x)
ax.set_xticklabels([r[0] for r in rows], rotation=15)
ax.set_title("Panic days vs jump days per crisis episode — honest hit/miss count")
ax.legend(fontsize=9)
save2(fig, "algo_panic_episodes.png", SEC, "Panic days per crisis episode")

A2 = pd.read_parquet(f"{OUT}/algo_voltime.parquet")
A2.index = pd.to_datetime(A2.index)
fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
axes[0].plot(A2.index, A2["vol_timed"], label="Volatility-timed (Moreira-Muir)", color="#1f77b4", lw=1.2)
axes[0].plot(A2.index, A2["buy_hold"], label="Buy-and-hold SPY", color="black", lw=1.2)
axes[0].set_yscale("log")
shade(axes[0])
fmt_date(axes[0])
axes[0].set_title("Moreira-Muir volatility timing: scale equity by target/RV21")
axes[0].legend(fontsize=9)
axes[1].plot(A2.index, A2["weight"], color="#1f77b4", lw=0.8)
axes[1].axhline(1.0, color="gray", ls=":")
shade(axes[1])
fmt_date(axes[1])
axes[1].set_title("Equity weight (capped 0–1.5x)")
axes[1].set_ylim(0, 1.6)
save2(fig, "algo_voltime.png", SEC, "Moreira-Muir volatility timing")

A3 = pd.read_parquet(f"{OUT}/algo_hmm.parquet")
A3.index = pd.to_datetime(A3.index)
fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
axes[0].plot(P.index, P["spy"], color="black", lw=1)
axes[0].set_yscale("log")
shade(axes[0], label=True)
fmt_date(axes[0])
axes[0].set_title("S&P 500")
axes[1].fill_between(A3.index, 0, A3["bear_prob"], color="red", alpha=0.6)
shade(axes[1])
fmt_date(axes[1])
axes[1].set_title("2-state Gaussian HMM (monthly): P(bear market) — Maheu-McCurdy style")
axes[1].set_ylim(0, 1)
save2(fig, "algo_hmm_monthly.png", SEC, "Monthly HMM bear probability")

# ================= CANARIES =================
SEC = "TAA Canaries"
C = pd.read_parquet(f"{OUT}/canaries.parquet")
C.index = pd.to_datetime(C.index)
ST = json.load(open(f"{OUT}/canary_stats.json"))
CAN = [
    ("spy200", "SPY vs 200-day MA", "SPY % vs 200MA", P["spy_vs_ma200"], 0),
    ("faber", "Faber 10-month MA (6 assets)", "fraction below 10m MA", C["faber_cashfrac"], 0.5),
    ("sahm", "Sahm rule (unemployment)", "Sahm indicator", C["sahm_val"], 0.5),
    ("curve_inv", "Yield curve 10Y−2Y", "10Y−2Y spread (pp)", C["curve_10y2y"], 0),
    ("credit", "Credit: HYG/LQD vs 200MA", "HYG/LQD", C["hyg_lqd"], None),
    ("vix_trend", "VIX vs 200-day MA", "VIX", P["vix"], None),
    ("breadth", "Breadth: sectors above 200MA", "fraction above", C["breadth_frac"], 0.5),
    ("dd10", "Drawdown > 10%", "SPY drawdown %", P["spy_dd"], -10),
]
for key, title, ylab, raw, thresh in CAN:
    st = ST[key]
    sig = C[key]
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    ax = axes[0]
    ax.plot(C.index, C["spy"], color="black", lw=1)
    ax.set_yscale("log")
    ro = sig == 1
    # shade risk-off blocks
    d = sig.index
    v = ro.values
    i = 0
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j]:
                j += 1
            ax.axvspan(d[i], d[j - 1], color="red", alpha=0.18, zorder=0, lw=0)
            i = j
        else:
            i += 1
    shade(ax)
    fmt_date(ax)
    ax.set_title(
        f"{title}  —  crisis hit-rate {st['hit'] * 100:.0f}%, false-positive {st['fp'] * 100:.0f}%, "
        f"timing CAGR {st['cagr'] * 100:.1f}% vs BH {ST['buy_hold']['cagr'] * 100:.1f}%, "
        f"MaxDD {st['maxdd'] * 100:.0f}% (risk-off {st['riskoff_pct'] * 100:.0f}% of time)"
    )
    a2 = axes[1]
    r = raw.dropna()
    a2.plot(r.index, r.values, color="#1f77b4", lw=1)
    if thresh is not None:
        a2.axhline(thresh, color="red", ls="--", lw=1)
    shade(a2)
    fmt_date(a2)
    a2.set_ylabel(ylab)
    save2(fig, f"canary_{key}.png", SEC, title)

# ================= MODELS =================
SEC = "Models vs Simple Rules"
M = pd.read_parquet(f"{OUT}/models.parquet")
M.index = pd.to_datetime(M.index)
MS = json.load(open(f"{OUT}/model_stats.json"))
oos = M.index > "2004-12-31"

fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
axes[0].plot(M.index, M["spy"], color="black", lw=1)
axes[0].set_yscale("log")
shade(axes[0], label=True)
fmt_date(axes[0])
axes[0].set_title("S&P 500 (OOS from 2005)")
axes[1].fill_between(M.index[oos], 0, M["hmm_bearprob"][oos], color="red", alpha=0.6)
shade(axes[1])
fmt_date(axes[1])
axes[1].set_title("Daily 2-state HMM: P(bear) — trained 1995–2004, forward-filtered OOS")
axes[1].set_ylim(0, 1)
save2(fig, "model_hmm.png", SEC, "Daily HMM bear probability (OOS)")

fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
axes[0].plot(M.index, M["spy"], color="black", lw=1)
axes[0].set_yscale("log")
shade(axes[0])
fmt_date(axes[0])
axes[0].set_title("S&P 500 (OOS from 2005)")
ax = axes[1]
g = M["gmm_stress"][oos]
d = g.index
v = g.values
i = 0
ax.plot(M.index[oos], M["spy"][oos], color="black", lw=0.8)
while i < len(v):
    if v[i]:
        j = i
        while j < len(v) and v[j]:
            j += 1
        ax.axvspan(d[i], d[j - 1], color="red", alpha=0.25, zorder=0, lw=0)
        i = j
    else:
        i += 1
ax.set_yscale("log")
shade(ax)
fmt_date(ax)
ax.set_title("GMM(3) on [RV21, VIX, sector corr]: stress-cluster periods (trained 2000–2004, OOS)")
save2(fig, "model_gmm.png", SEC, "GMM stress regimes (OOS)")

fig, ax = plt.subplots(figsize=(14, 5))
ax.plot(M.index[oos], M["ewma_vol"][oos] * 1, color="red", lw=1, label="EWMA high-vol regime")
ax.plot(P.index[oos], P["rv21"][oos], color="#1f77b4", lw=0.8, alpha=0.7, label="RV21")
shade(ax)
fmt_date(ax)
ax.set_title("RiskMetrics EWMA vol regime vs realized vol")
ax.legend(fontsize=9)
save2(fig, "model_ewma.png", SEC, "EWMA vol regime")

# comparison bars
methods = ["simple_vix30", "simple_vixp80", "simple_ma200", "composite50", "hmm_bear", "gmm_stress", "ewma_vol"]
labels = ["VIX>30", "VIX pct>80", "SPY<200MA", "Composite≥50", "HMM bear", "GMM stress", "EWMA vol"]
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
x = np.arange(len(methods))
axes[0].bar(x, [MS[m]["hit"] * 100 for m in methods], color="#d62728", alpha=0.7)
axes[0].set_xticks(x)
axes[0].set_xticklabels(labels, rotation=20, ha="right")
axes[0].set_title("Crisis hit-rate % (OOS 2005→)")
axes[0].set_ylabel("% of crisis days flagged")
axes[1].bar(x, [MS[m]["fp"] * 100 for m in methods], color="#ff7f0e", alpha=0.7)
axes[1].set_xticks(x)
axes[1].set_xticklabels(labels, rotation=20, ha="right")
axes[1].set_title("False-positive rate % (OOS 2005→)")
axes[1].set_ylabel("% of calm days flagged")
fig.suptitle("Do fancy models beat simple rules? Crisis detection, strictly out-of-sample", fontweight="bold")
save2(fig, "model_compare_bars.png", SEC, "Model comparison: hit-rate vs false-positives")

# timing equity curves OOS
fig, ax = plt.subplots(figsize=(14, 6))
r = np.log(M["spy"] / M["spy"].shift(1)).fillna(0)
shy = pd.read_parquet(f"{BASE}/data/shy.parquet")["close"]
shy.index = pd.to_datetime(shy.index)
shy_r = np.log(shy / shy.shift(1)).reindex(M.index).fillna(0)
for m, lb, c in [
    ("simple_ma200", "SPY<200MA → SHY", "#1f77b4"),
    ("simple_vix30", "VIX>30 → SHY", "#ff7f0e"),
    ("hmm_bear", "HMM bear → SHY", "#d62728"),
    ("composite50", "Composite≥50 → SHY", "#9467bd"),
]:
    s = M[m][oos].shift(1).fillna(0)
    er = pd.Series(np.where(s == 1, shy_r[oos], r[oos]), index=M.index[oos])
    eq = (1 + er).cumprod()
    eq = eq / eq.iloc[0]
    ax.plot(
        eq.index, eq, label=f"{lb} (CAGR {MS[m]['cagr'] * 100:.1f}%, DD {MS[m]['maxdd'] * 100:.0f}%)", color=c, lw=1.2
    )
bh = (1 + r[oos]).cumprod()
bh = bh / bh.iloc[0]
ax.plot(
    bh.index,
    bh,
    label=f"Buy-hold (CAGR {MS['buy_hold_oos']['cagr'] * 100:.1f}%, DD {MS['buy_hold_oos']['maxdd'] * 100:.0f}%)",
    color="black",
    lw=1.5,
)
ax.set_yscale("log")
shade(ax)
fmt_date(ax)
ax.set_title("Timing backtest OOS (2005→2026): risk-off → SHY, 1-day lag")
ax.legend(fontsize=9, loc="upper left")
save2(fig, "model_timing_curves.png", SEC, "Timing backtest equity curves (OOS)")

json.dump(manifest, open(f"{PL}/manifest2.json", "w"), indent=1)
print("part2 done:", len(manifest), "plots")

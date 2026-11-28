#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Steven D. Dolvin & Bryan Foltice (2023), "Using the
    Volatility Index (VIX) as a Trading Indicator," Journal of Beta
    Investment Strategies, Vol. 14, Issue 4, p. 81.
  - Status: LABELED RECONSTRUCTION. PDF paywalled (pm-research.com).
    Rules from the published abstract + AAII summary of the paper
    (see docs/literature/dolvin_foltice_vix_trading_indicator_2023_notes.md
    and docs/literature/DOWNLOAD_LOG.md).
  - What the paper does: rotates out of stocks and into bonds when the
    VIX rises above a threshold, and vice versa when it falls below.
    Sample 2000–2021, closing prices, no taxes/costs. Findings: excess
    risk-adjusted returns across thresholds 15–59; excess raw returns
    at high thresholds (40–59) and at low thresholds (17–24, the latter
    dependent on leveraged stock exposure — SSO 2x / UPRO 3x).
  - What we implemented:
    Rule: at month-end, if VIX close <= threshold -> 100% stocks for
      next month; if VIX close > threshold -> 100% IEF (10-yr Treasury
      proxy) for next month. T+1 execution. No costs.
    Modes (threshold / stock leg):
      - vixsb_20 / vixsb_25 / vixsb_30 / vixsb_40 / vixsb_50: SPY leg.
      - vixsb_20_sso: SSO (2x) leg at threshold 20.
      - vixsb_25_upro: UPRO (3x) leg at threshold 25.
    Window: 2000-01 -> 2026-10 (^VIX from 1990; SPY/IEF available).
    Benchmark: SPY buy-and-hold.
  - Our deviations / choices:
    (a) D1 month-end VIX sampling (paper's rebalance frequency not
        confirmed from abstract; may be daily).
    (b) D2 IEF as the 10-year bond proxy (paper: "10-year bonds").
    (c) D3 SSO/UPRO start 2006/2009 — leveraged modes begin then.
  - OUR RESULT (2026-10-18, 2000-2026, month-end VIX):
    vixsb_20      4.94% / 0.44 / -46.27%;
    vixsb_25      6.74% / 0.52 / -46.51%;
    vixsb_30      7.73% / 0.54 / -46.51%;
    vixsb_40      8.89% / 0.57 / -47.52%;
    vixsb_50      8.62% / 0.53 / -47.52%;
    vixsb_20_sso  8.81% / 0.52 / -42.20%;
    vixsb_25_upro 17.08% / 0.64 / -68.51%;
    SPY          13.82% / 0.51 / -55.19%.
    Verdict: WEAK PARTIAL. Risk-adjusted improvement replicates
    directionally (Sharpe 0.57 vs 0.51 at threshold 40; MaxDD -47% vs
    -55%), and the leveraged UPRO version is the best (17.08%/0.64).
    But the paper's "excess raw returns at 40–59" does NOT replicate —
    all SPY-leg versions trail SPY on CAGR. Likely causes: (a) our
    month-end sampling vs the paper's (likely daily) signals; (b) our
    window includes the 2022 bond crash; (c) IEF proxy vs 10-yr bonds.
    Implementation bug caught and fixed during build: weight ffill was
    double-counting across leg switches (200% invested).

ALGORITHM INTUITION:
  The VIX is the market's fear gauge. When it's low, stay in stocks;
  when fear spikes above a threshold, hide in bonds until calm
  returns. It's a binary risk-on/risk-off switch — dead simple, no
  forecasting, just reacting to the current fear level.

WHEN IT WORKS:
  In sharp selloffs where bonds rally as stocks fall (flight to
  quality). High thresholds (40+) catch only true panics and avoid
  whipsaw.

WHEN IT DOESN'T:
  When VIX hovers near the threshold (whipsaw in/out of bonds), or
  when stocks and bonds fall together (2022 — the bond hedge fails).

PAPER-UNIQUE ITEMS:
  - Single-threshold binary rotation (not a continuous signal).
  - Wide threshold robustness (15–59 all work risk-adjusted).
  - Leveraged equity leg at low thresholds.

DRAWDOWN ANATOMY:
  (To be filled from our run.)

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (vixsb entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_vixstockbond.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. Monthly
    weights were stamped on the NEXT trading day (W.loc[idx[j0 + 1]])
    and then W.shift(1) was applied -- T+2 in effect, contradicting
    the stated T+1 execution. Fixed: weights are stamped at the signal
    close idx[j0]; the single W.shift(1) is the only lag. Before ->
    after (standalone re-run 2026-10-22, CAGR / Sharpe): vixsb_20
    4.99%/0.44 -> 5.51%/0.48; vixsb_25 6.78%/0.52 -> 7.22%/0.55;
    vixsb_30 7.78%/0.55 -> 8.10%/0.57; vixsb_40 8.94%/0.57 ->
    8.75%/0.56; vixsb_50 8.67%/0.53 -> 8.79%/0.54; vixsb_20_sso
    8.92%/0.53 -> 9.79%/0.57; vixsb_25_upro 17.25%/0.65 ->
    18.02%/0.67. Verdict unchanged: WEAK PARTIAL.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  month-end sampling (D1) is our choice — if the paper's frequency is
  confirmed, update. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

VIX = "^VIX"
STOCK_LEGS = {"SPY": "SPY", "SSO": "SSO", "UPRO": "UPRO"}
BOND = "IEF"


def _load():
    cols = ["Date", VIX, "SPY", "SSO", "UPRO", BOND]
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=cols, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    return px


def run_backtest(px: pd.DataFrame, threshold: float = 25.0, stock: str = "SPY"):
    """Month-end VIX threshold stocks<->bonds rotation."""
    px = px.ffill()
    rets = px.pct_change(fill_method=None)
    months = px.resample("ME").last().index
    months = months[months >= "2000-01-31"]
    idx = px.index
    W = pd.DataFrame(np.nan, index=idx, columns=[stock, BOND])

    for m in months:
        v = px[VIX].loc[:m].iloc[-1]
        if np.isnan(v):
            continue
        leg = stock if v <= threshold else BOND
        # Skip if the stock leg has no data yet (leveraged ETFs).
        if px[leg].loc[:m].dropna().empty:
            continue
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp at the signal close idx[j0];
        # the W.shift(1) below is the one T+1 lag.
        d = idx[j0]
        W.loc[d, stock] = 1.0 if leg == stock else 0.0
        W.loc[d, BOND] = 1.0 if leg == BOND else 0.0

    W = W.ffill().fillna(0.0)
    Be = W.shift(1).fillna(0.0)
    Xg = rets.loc[Be.index]
    port = (Be * Xg.fillna(0.0)).sum(axis=1).fillna(0.0)
    equity = (1.0 + port).cumprod()
    nz = W.abs().sum(axis=1)
    if (nz > 0).any():
        first = nz[nz > 0].index.min()
        equity = equity.loc[first:]
        port = port.loc[first:]
    return equity, port


VIXSB_MODE_REGISTRY = {
    "vixsb_20": {
        "label": "VIX<=20 -> SPY else IEF",
        "threshold": 20.0,
        "stock": "SPY",
        "tickers": {"vix": VIX, "stock": "SPY", "bond": BOND},
        "citation": "Dolvin & Foltice (2023) threshold 20.",
    },
    "vixsb_25": {
        "label": "VIX<=25 -> SPY else IEF",
        "threshold": 25.0,
        "stock": "SPY",
        "tickers": {"vix": VIX, "stock": "SPY", "bond": BOND},
        "citation": "Dolvin & Foltice (2023) threshold 25.",
    },
    "vixsb_30": {
        "label": "VIX<=30 -> SPY else IEF",
        "threshold": 30.0,
        "stock": "SPY",
        "tickers": {"vix": VIX, "stock": "SPY", "bond": BOND},
        "citation": "Dolvin & Foltice (2023) threshold 30.",
    },
    "vixsb_40": {
        "label": "VIX<=40 -> SPY else IEF",
        "threshold": 40.0,
        "stock": "SPY",
        "tickers": {"vix": VIX, "stock": "SPY", "bond": BOND},
        "citation": "Dolvin & Foltice (2023): excess raw returns 40-59.",
    },
    "vixsb_50": {
        "label": "VIX<=50 -> SPY else IEF",
        "threshold": 50.0,
        "stock": "SPY",
        "tickers": {"vix": VIX, "stock": "SPY", "bond": BOND},
        "citation": "Dolvin & Foltice (2023): excess raw returns 40-59.",
    },
    "vixsb_20_sso": {
        "label": "VIX<=20 -> SSO (2x) else IEF",
        "threshold": 20.0,
        "stock": "SSO",
        "tickers": {"vix": VIX, "stock": "SSO", "bond": BOND},
        "citation": "Paper's leveraged variant at low thresholds.",
    },
    "vixsb_25_upro": {
        "label": "VIX<=25 -> UPRO (3x) else IEF",
        "threshold": 25.0,
        "stock": "UPRO",
        "tickers": {"vix": VIX, "stock": "UPRO", "bond": BOND},
        "citation": "Paper's leveraged variant at low thresholds.",
    },
}

MODE_REGISTRY = VIXSB_MODE_REGISTRY


class VixStockBond(Algo):
    """Dolvin & Foltice (2023) VIX threshold stocks/bonds rotation."""

    def __init__(self, threshold: float = 25.0, stock: str = "SPY", mode: str = "vixsb_25", **kwargs):
        super().__init__(min_history_days=60, **kwargs)
        self.threshold = threshold
        self.stock = stock
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VixStockBond":
        key = mode if mode in VIXSB_MODE_REGISTRY else mode.lower()
        if key not in VIXSB_MODE_REGISTRY:
            raise ValueError(f"Unknown vixsb mode: {mode}")
        cfg = VIXSB_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VixStockBond(threshold=cfg["threshold"], stock=cfg["stock"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        equity, port = run_backtest(px, threshold=self.threshold, stock=self.stock)
        return {"equity": equity, "returns": port}


__all__ = ["VixStockBond", "VIXSB_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    res = {}
    for mname in VIXSB_MODE_REGISTRY:
        algo = VixStockBond.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        res[mname] = (c, s, d)
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
    px = _load().ffill()
    e = (1.0 + px["SPY"].pct_change(fill_method=None).fillna(0.0)).cumprod()
    e = e.loc["2000-01-31":]
    c, s, d = _stats(e)
    print(f"{'SPY':>14}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")

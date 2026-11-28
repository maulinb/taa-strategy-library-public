#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: John Rothe, CMT, "Dynamic Sector Rotation" (SSRN 4573209,
    50 pages, posted 11 Oct 2023). Whitepaper.
  - Status: LABELED RECONSTRUCTION. PDF download-blocked (SSRN login
    wall). Abstract captured (see
    docs/literature/rothe_dynamic_sector_rotation_2023_abstract.html
    and docs/literature/DOWNLOAD_LOG.md); methodology supplemented by
    the author's site (johnrothe.com, "How to Use Relative Rotation
    Graphs for Selecting the Best Sectors," Jun 2023).
  - What the paper does (from abstract + author site): combines
    momentum investing, relative strength (Relative Rotation Graphs —
    RS-Ratio on x-axis vs benchmark, RS-Momentum on y-axis), and
    risk-managed volatility methodology into a dynamic sector rotation
    model "designed to outperform the S&P 500 momentum index while
    exposing the portfolio to lower drawdowns." Author's site rule:
    buy sectors entering the RRG "improving" quadrant with distance
    from center > 2; combine RRGs with volatility stops.
  - What we implemented:
    Universe: 9 SPDR sector ETFs with full history from 1998-12-22
      (XLB XLE XLF XLI XLK XLP XLU XLV XLY) from data/taa_prices.csv.
      (XLRE/XLC excluded — start 2015/2018, too short for the
      momentum formation window; labeled D1.)
    RRG proxy (month-end): RS_i = 63-day sector return minus 63-day
      SPY return (relative strength vs benchmark); RS-MOM_i = RS_i
      minus its 21-day-ago value (momentum of relative strength).
      Score_i = RS_i + RS-MOM_i. Select top 3 by score (Leading/
      Improving quadrants proxy).
    Risk management: weight selected by inverse 63-day realized vol;
      headline mode scales total equity exposure to a 12% annualized
      vol target (min(1, target/realized)) — the "volatility stop".
    Rebalanced monthly, T+1. No costs. Window: 2000-01 -> 2026-10.
    Benchmarks: MTUM (S&P 500 momentum index proxy), SPY.
  - Our deviations / choices:
    (a) D1 RRG JdK RS-Ratio/RS-Momentum replaced by 63d RS + 21d
        RS-momentum proxy (Optuma's exact normalization unknown).
    (b) D2 "distance > 2" filter replaced by top-3 selection.
    (c) D3 12% vol target is ours (paper's risk target unstated).
  - OUR RESULT (2026-10-18, 2000-2026, 9 sectors):
    rothe_rrg      16.85% / 0.59 / -73.92%;
    rothe_notarget 19.23% / 0.59 / -90.40%;
    rothe_mom      17.30% / 0.56 / -95.28%;
    SPY            13.82% / 0.51 / -55.19%;
    MTUM            7.40% / 0.56 / -34.08% (from 2013 only).
    Verdict: PARTIAL. The RRG version beats both SPY and MTUM on CAGR
    and Sharpe, and the vol target cuts MaxDD meaningfully (-74% vs
    -90% untargeted). But absolute drawdowns remain very large, and
    the paper's "lower drawdowns than the momentum index" claim cannot
    be cleanly verified — MTUM starts 2013, missing 2008. Sector
    concentration (top-3) drives the tail risk our vol target only
    partly tames.

ALGORITHM INTUITION:
  Don't just buy what's gone up — buy what's gaining strength relative
  to the market AND accelerating. The RRG framework separates level
  (relative strength) from change (momentum): the "improving" quadrant
  catches sectors turning up before they become crowded. The volatility
  overlay then sizes positions so no single sector's noise dominates.

WHEN IT WORKS:
  In trending sector regimes where relative-strength leadership
  persists (e.g. tech leadership 2010s, energy 2022). The vol target
  helps in choppy markets by de-risking.

WHEN IT DOESN'T:
  In violent rotations where leadership flips monthly (whipsaw); the
  vol target caps upside in strong low-vol bull runs.

PAPER-UNIQUE ITEMS:
  - RRG-based selection (relative strength + its momentum) rather
    than plain price momentum.
  - Explicit volatility risk-management overlay on sector rotation.

DRAWDOWN ANATOMY:
  (To be filled from our run.)

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (rothe entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_rothe.py

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The RRG
  proxy (D1) is an approximation — if the paper's exact normalization
  is obtained, update. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
BENCH = ["SPY", "MTUM"]


def _load():
    cols = ["Date"] + SECTORS + BENCH
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=cols, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    return px


def run_backtest(px: pd.DataFrame, kind: str = "rrg", vol_target: float = 0.12):
    """Month-end RRG-proxy sector rotation."""
    px = px.ffill()
    rets = px.pct_change(fill_method=None)
    months = px.resample("ME").last().index
    months = months[months >= "2000-01-31"]
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=SECTORS)

    r63 = px.pct_change(63, fill_method=None)
    for m in months:
        if m not in r63.index:
            continue
        loc = r63.index.get_loc(m)
        if loc < 21:
            continue
        rs = r63.loc[m, SECTORS] - r63.loc[m, "SPY"]
        rs_prev = r63.iloc[loc - 21][SECTORS] - r63.iloc[loc - 21]["SPY"]
        rs_mom = rs - rs_prev
        if rs.isna().all():
            continue
        if kind == "mom":
            mom12 = px.pct_change(252, fill_method=None).loc[m, SECTORS]
            mom1 = px.pct_change(21, fill_method=None).loc[m, SECTORS]
            score = (mom12 - mom1).dropna()
        else:
            score = (rs.fillna(-np.inf) + rs_mom.fillna(0)).dropna()
        score = score[~np.isinf(score)]
        if len(score) < 3:
            continue
        top3 = score.nlargest(3).index.tolist()
        # Inverse 63-day vol weighting within selected.
        vols = {}
        for s in top3:
            v = rets[s].loc[:m].iloc[-63:].std()
            vols[s] = max(float(v) * np.sqrt(252), 1e-4)
        inv = {s: 1.0 / v for s, v in vols.items()}
        tot = sum(inv.values())
        wts = {s: v / tot for s, v in inv.items()}
        if kind == "rrg" and vol_target:
            # Vol-target overlay: scale by target / trailing portfolio vol.
            pw = pd.Series(wts)
            pr = (rets[top3].loc[:m].iloc[-63:] * pw).sum(axis=1)
            pv = max(float(pr.std()) * np.sqrt(252), 1e-4)
            scale = min(1.0, vol_target / pv)
            wts = {s: w * scale for s, w in wts.items()}
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        d = idx[j0 + 1]
        for s, w in wts.items():
            W.loc[d, s] = w

    W = W.replace(0, np.nan).ffill().fillna(0.0)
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


ROTHE_MODE_REGISTRY = {
    "rothe_rrg": {
        "label": "RRG-proxy sector rotation: top-3 relative-strength + momentum, inverse-vol weighted, 12% vol target",
        "kind": "rrg",
        "tickers": {"sectors": SECTORS},
        "citation": "Rothe (2023): momentum + relative strength + "
        "risk-managed volatility; beat S&P 500 momentum "
        "with lower drawdowns.",
    },
    "rothe_notarget": {
        "label": "RRG-proxy sector rotation without vol target",
        "kind": "notarget",
        "tickers": {"sectors": SECTORS},
        "citation": "Isolates the vol-target contribution.",
    },
    "rothe_mom": {
        "label": "Top-3 12-1 momentum, inverse-vol weighted (no RRG)",
        "kind": "mom",
        "tickers": {"sectors": SECTORS},
        "citation": "Plain-momentum control.",
    },
}

MODE_REGISTRY = ROTHE_MODE_REGISTRY


class Rothe(Algo):
    """Rothe (2023) dynamic sector rotation."""

    def __init__(self, kind: str = "rrg", mode: str = "rothe_rrg", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Rothe":
        key = mode if mode in ROTHE_MODE_REGISTRY else mode.lower()
        if key not in ROTHE_MODE_REGISTRY:
            raise ValueError(f"Unknown rothe mode: {mode}")
        kwargs.pop("mode", None)
        return Rothe(kind=ROTHE_MODE_REGISTRY[key]["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        equity, port = run_backtest(px, kind=self.kind)
        return {"equity": equity, "returns": port}


__all__ = ["Rothe", "ROTHE_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    res = {}
    for mname in ROTHE_MODE_REGISTRY:
        algo = Rothe.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        res[mname] = (c, s, d)
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
    # Benchmarks
    px = _load().ffill()
    for b in BENCH:
        e = (1.0 + px[b].pct_change(fill_method=None).fillna(0.0)).cumprod()
        e = e.loc["2000-01-31":]
        c, s, d = _stats(e)
        print(f"{b:>14}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")

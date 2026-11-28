#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Takahiro Imai (2026), "Sustainable Leveraged Investing
    through Volatility Management" (Journal of Investment
    Strategies). Summary via risk.net (paywalled); no PDF retrieved
    — abstract saved at
    docs/literature/imai_kelly_volmanagement_2026_abstract.html.
  - Status: LABELED RECONSTRUCTION from the paper's stated design.
    Key mechanism (per abstract): under an approximately stable
    conditional Sharpe ratio, inverse-volatility scaling shares the
    functional form of growth-optimal (Kelly) leverage — f* = μ/σ²
    = S/σ with stable Sharpe S — without forecasting returns.
  - What we implemented (monthly, T+1):
      Three markets: SPY (equity), TLT (govt bonds), GC=F (gold,
      commodity proxy). Vol-managed: w_t = σ_target/σ̂_t, σ̂ from
      trailing 12m daily vol, σ_target = 15% (equity) / 10% (bonds)
      / 15% (commodity). Fixed-leverage benchmark: constant w =
      managed leg's average exposure (paper: "matched by average
      exposure"). Costs 10bp one-way.
  - Paper claims tested:
      (a) vol management does NOT systematically raise long-run
          geometric returns vs matched fixed leverage;
      (b) it DOES reduce realized vol and the dispersion of
          long-horizon compounded outcomes (we use std of trailing
          5yr CAGRs as the dispersion metric).
  - Validation (2026-10-18, SPY/TLT/GC=F equal-weight, 2003→2026,
    10bp costs, common sample):
      managed 9.99%/9.14% vol/2.20% disp/-20.03%;
      fixed   9.72%/9.61% vol/2.27% disp/-20.72%.
    VERDICT: PARTIAL. (a) CONFIRMED: no geometric-return gain
    (9.99% vs 9.72%). (b) Directionally confirmed but small: vol
    -0.5pp, dispersion -0.07pp. The multi-asset base already
    diversifies vol, leaving less for timing to compress — consistent
    with the paper's "magnitude varies across markets."

ALGORITHM INTUITION:
  Kelly says size by edge/variance. If the Sharpe ratio is roughly
  stable but vol moves, Kelly leverage becomes ∝ 1/σ — which is
  exactly vol targeting. So "volatility management" isn't just risk
  control; it's approximately growth-optimal sizing under a stable
  Sharpe assumption. The paper's punchline: it won't make you
  richer on average, but it makes the ride — and the range of
  possible long-run outcomes — much narrower.

WHEN IT WORKS:
  As a dispersion reducer it always "works" mechanically — scaling
  down in high vol compresses the outcome distribution. Most
  valuable when leverage is high (the fixed-leverage alternative
  has fat-tailed long-horizon outcomes).

WHEN IT DOESN'T:
  As a return enhancer: the paper itself finds no systematic
  geometric-return gain. In V-recoveries, de-leveraging locks in
  underperformance vs fixed leverage.

PAPER-UNIQUE ITEMS:
  The Kelly framing (f* = S/σ under stable Sharpe); the
  dispersion-of-outcomes metric (not Sharpe) as the success
  criterion; matched-average-exposure benchmarking.

DRAWDOWN ANATOMY:
  - Mar 2020: vol-managed cut equity exposure as vol spiked;
    fixed-leverage rode the full drawdown but also the full
    rebound. Net: managed smoother, fixed higher peak-to-trough.
    [to be observed]
  - The dispersion claim is about the *distribution* across
    histories, not any single episode.

WHERE TO FIND RESULTS:
  - This file's __main__ prints geometric mean, realized vol, and
    5yr-CAGR dispersion per market per leg.

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. run_backtest
    applied w_m = w_m.shift(1) AND the monthly return loop read
    w.loc[prev] (the previous month's weights) for month dt -- two
    one-month lags stacked, so a signal earned returns two months
    later. Fixed: the .shift(1) is removed; the loop's prev-month
    indexing is the single T+1 lag. Note: the fixed-control's average
    exposure now includes the first month (previously dropped by the
    shift) -- negligible. Before -> after (standalone re-run
    2026-10-22, CAGR / vol / 5yr-CAGR-disp / MaxDD; sample now starts
    2003-07-31, one month earlier): managed 10.03%/9.14%/2.20%/
    -20.03% -> 9.97%/8.87%/2.11%/-19.15%; fixed 9.75%/9.61%/2.27%/
    -20.72% -> 9.64%/9.61%/2.28%/-20.73%. Verdict unchanged: PARTIAL
    ((a) no systematic geometric-return gain -- managed vs fixed gap
    +0.33pp, was +0.28pp; (b) vol and dispersion still lower for
    managed).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above. Stale docs are worse than no docs. Mark
  "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

KELLYVOL_MODE_REGISTRY = {
    "kellyvol_managed": {
        "label": "Vol-managed (Kelly-style): w = target/trail-12m vol",
        "kind": "managed",
        "tickers": {"markets": ["SPY", "TLT", "GC=F"]},
        "citation": "Imai (2026): inverse-vol = growth-optimal under stable Sharpe.",
    },
    "kellyvol_fixed": {
        "label": "Fixed leverage matched on managed avg exposure",
        "kind": "fixed",
        "tickers": {"markets": ["SPY", "TLT", "GC=F"]},
        "citation": "Paper's benchmark: constant leverage, same mean exposure.",
    },
}

MODE_REGISTRY = KELLYVOL_MODE_REGISTRY

TARGETS = {"SPY": 0.15, "TLT": 0.10, "GC=F": 0.15}
COST_BPS = 10


class KellyVol(Algo):
    """Imai (2026) Kelly-style volatility management (labeled recon)."""

    def __init__(self, kind: str = "managed", mode: str = "kellyvol_managed", **kwargs):
        super().__init__(min_history_days=365 + 30, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KellyVol":
        key = mode if mode in KELLYVOL_MODE_REGISTRY else mode.lower()
        if key not in KELLYVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown kellyvol mode: {mode}")
        cfg = KELLYVOL_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return KellyVol(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        out = run_backtest(kind=self.kind)
        return {"equity": out["equity"], "returns": out["ret"]}


__all__ = ["KellyVol", "KELLYVOL_MODE_REGISTRY", "MODE_REGISTRY"]


def _load():
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "SPY", "TLT", "GC=F"], parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px.replace(0, np.nan).ffill()


def run_backtest(kind: str = "managed"):
    px = _load()
    rets = px.pct_change(fill_method=None)
    # monthly vol-managed weights per market
    w_m = {}
    for t in ("SPY", "TLT", "GC=F"):
        vol = rets[t].rolling(252).std() * np.sqrt(252)
        vol_m = vol.resample("ME").last()
        w = (TARGETS[t] / vol_m).clip(upper=2.0)
        w_m[t] = w
    w_m = pd.DataFrame(w_m)
    # No shift here: the return loop below indexes w by the PREVIOUS
    # month (w.loc[prev] applied to month dt), which is the single
    # T+1 lag. (A w_m.shift(1) here stacked a second one-month lag.)

    if kind == "managed":
        w = w_m
    else:
        # fixed leverage = managed average exposure per market
        avg = w_m.mean()
        w = pd.DataFrame({t: avg[t] for t in w_m.columns}, index=w_m.index)

    # monthly portfolio returns (equal-weight across 3 markets)
    mret = rets.resample("ME").apply(lambda x: (1 + x).prod() - 1)
    # align: weights indexed by signal month, apply to next month
    port = pd.Series(index=mret.index, dtype=float)
    for i, dt in enumerate(mret.index):
        if i == 0 or dt not in w.index:
            continue
        prev = mret.index[i - 1]
        if prev not in w.index:
            continue
        ww = w.loc[prev]
        r = (ww * mret.loc[dt]).mean(skipna=True)
        # costs
        if i > 1:
            dw = (w.loc[prev] - w.loc[mret.index[i - 2]]).abs().mean()
        else:
            dw = 0.0
        port.loc[dt] = r - dw * (COST_BPS / 1e4)
    port = port.dropna()
    # common sample: start when vol warmup is complete for all markets
    start = w_m.dropna().index[0]
    port = port[port.index >= start]
    equity = (1 + port).cumprod()
    return {"equity": equity, "ret": port}


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    vol = float(r.std() * np.sqrt(12))
    # dispersion: std of trailing 5yr CAGRs
    roll = equity / equity.shift(60)
    cagr5 = roll ** (1 / 5) - 1
    disp = float(cagr5.std())
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, vol, disp, dd


if __name__ == "__main__":
    for mname in KELLYVOL_MODE_REGISTRY:
        algo = KellyVol.from_registry(mname)
        out = algo.run()
        c, v, d, dd = _stats(out["equity"])
        print(
            f"{mname}: CAGR {c:6.2%}  vol {v:5.2%}  "
            f"5yr-CAGR-disp {d:5.2%}  MaxDD {dd:7.2%}  "
            f"({out['equity'].index[0].date()} -> "
            f"{out['equity'].index[-1].date()})"
        )

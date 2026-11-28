#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Xiafei Li, "Industry classification, industry momentum and
    short-term reversal" (Finance Research Letters, 2022, vol. 45,
    102119). Abstract/parent-brief used (paywalled; full text not
    retrieved). Key claims from abstract: (1) coarser industry
    classifications produce STRONGER momentum; (2) finer
    classifications can FLIP into short-term reversal; (3) sample
    1963-2018.
  - Status: TESTABLE CLAIM replication. We test industry momentum and
    1-month reversal at 12 / 30 / 48-industry granularity using Kenneth
    French's daily industry panels (value-weight).
  - What we implemented:
    Data: data/french_{12,30,48}_industry_vw_daily.parquet (percent
      returns; -99.99 = missing). 1926-07 -> 2026-08.
    Monthly rebalance:
      - MOMENTUM: rank industries by past 6-month total return
        (1-month skip, Moskowitz-Grinblatt style). Long top tercile,
        short bottom tercile, equal-weight. Also long-only top tercile.
      - REVERSAL: rank by past 1-month return. Long bottom tercile
        (losers), short top tercile (winners) — tests whether fine
        granularity flips to reversal.
    Execution: month-end signal -> next trading day (T+1). No costs
      (comparison is relative across granularities).
    Window: 1963-07 -> 2018-12 (paper's sample) for the headline test;
      also full 1927 -> 2026 for context.
  - Our deviations / choices:
    (a) D1 6-month formation (paper's exact formation window unknown
        from abstract; 6m is the industry-momentum standard).
    (b) D2 terciles long-short (paper's portfolio construction unknown;
        terciles are standard).
    (c) D3 French industries (paper likely uses SIC-based or French;
        French is the standard implementable choice).
  - OUR RESULT (2026-10-18, 1963-2018): Momentum Sharpe 12: 0.06,
    30: 0.20, 48: 0.27 — momentum STRENGTHENS with fineness (OPPOSITE
    of paper's claim). Reversal Sharpe 12: 0.04, 30: -0.07, 48: -0.13
    — reversal WEAKENS with fineness (OPPOSITE). Verdict: REJECTS the
    paper's directional claim. Caveat: paper's exact formation window
    unknown (we use 6m/skip-1); if the paper used a different window
    the comparison may not be apples-to-apples. But under the standard
    industry-momentum construction, finer granularity does NOT weaken
    momentum or strengthen reversal in 1963-2018.

ALGORITHM INTUITION:
  Industries are just groupings of stocks. Coarse groupings (12) capture
  slow-moving economic themes (tech vs utilities) — momentum persists.
  Fine groupings (48) slice into noisy sub-industries where
  microstructure and overreaction dominate — prices snap back.

WHEN IT WORKS (i.e. when the claim holds):
  Trending macro regimes: coarse momentum rides sector rotation.
  Choppy markets: fine-granularity reversal harvests overreaction.

WHEN IT DOESN'T:
  If the classification doesn't matter (all granularities similar),
  the claim is rejected.

PAPER-UNIQUE ITEMS:
  - The granularity dimension itself: most momentum work fixes one
    classification; this paper varies it.
  - The momentum→reversal FLIP: not just weaker momentum, but sign
    change at fine granularity + short horizon.

DRAWDOWN ANATOMY:
  Industry momentum crashes (2009: value/industry reversal). The
  comparison of interest is Sharpe across granularities.

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (indgran entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_indgran.py
  - Recalibration 2026-10-22: TWO defects fixed, aligning code to
    this docstring's stated construction (supersedes OUR RESULT in
    SOURCE above). (i) Skip double-count / stale reversal: momentum
    was m.shift(2).rolling(6) held via W.shift(1) = effective
    2-month skip (docstring: 1-month skip); reversal was m.shift(1)
    held in dt+1 = 1 month stale. Fixed: momentum shift(1) before
    the 6m roll (formation ends dt-1, held dt+1); reversal ranks on
    the just-ended month (sig = m), executed via the existing
    W.shift(1). (ii) Suspect-trim (PAA pattern): the panel was
    sliced to [1963-07, 2018-12] BEFORE signal computation,
    destroying ~8 formation months (first portfolio month was
    1964-03). Fixed: signals on the full 1926 panel, only the
    output sliced (first portfolio month now 1963-07).
    Before (1963-2018): mom Sharpe 0.06/0.20/0.27, CAGR
    0.19%/0.96%/1.29%; rev Sharpe 0.04/-0.07/-0.13.
    After: mom Sharpe 0.09/0.27/0.39, CAGR 0.35%/1.41%/2.01%;
    rev Sharpe -0.55/-0.66/-0.61, CAGR -2.86%/-3.45%/-3.00%.
    Attribution (48): the reversal collapse is the de-staling fix
    (-0.13 -> -0.61 alone); untrim alone barely moves Sharpe but
    restores the first 8 months. Verdict UNCHANGED: REJECTS both
    directional claims.

MAINTENANCE NOTE FOR AI AGENTS:
  This is a CLAIM TEST, not a tradable strategy. The 12/30 panels were
  pulled 2026-10-18 via data/pull_french_industry_daily.py conventions.
  Don't promote. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

START = "1963-07-01"
END = "2018-12-31"


def _load(n: int) -> pd.DataFrame:
    df = pd.read_parquet(os.path.join(REPO_ROOT, f"data/french_{n}_industry_vw_daily.parquet"))
    df = df.replace(-99.99, np.nan) / 100.0
    df.index = pd.to_datetime(df.index)
    return df.sort_index()


def _monthly_rets(daily: pd.DataFrame) -> pd.DataFrame:
    return (1.0 + daily.fillna(0.0)).resample("ME").prod() - 1.0


def run_granularity(n: int, signal: str = "momentum", start: str = START, end: str = END):
    """Long-short tercile industry portfolio."""
    m = _monthly_rets(_load(n))
    # Signals are computed on the FULL panel (starts 1926); only the
    # OUTPUT is sliced to [start:end] below. Slicing the panel here
    # would destroy the formation history for the first months of the
    # sample (PAA pre-trim pattern).
    months = m.index
    # Signal: 6m momentum (skip 1) or 1m reversal.
    # Momentum: formation ends at dt-1 (shift(1) before the 6m roll);
    # W.shift(1) below holds in dt+1, so exactly one month (dt) is
    # skipped — the docstring's 1-month skip.
    if signal == "momentum":
        sig = m.shift(1).rolling(6).apply(lambda x: (1 + x).prod() - 1, raw=True)
    else:  # reversal: rank on the just-ended month (dt) return;
        # W.shift(1) below executes it in dt+1 (no staleness).
        sig = m
    # Monthly weights (T+1 within month — use next month's return).
    W = pd.DataFrame(0.0, index=months, columns=m.columns)
    for i, dt in enumerate(months):
        s = sig.loc[dt].dropna()
        if len(s) < 6:
            continue
        s = s.sort_values()
        q = len(s) // 3
        if signal == "momentum":
            longs = list(s.index[-q:])
            shorts = list(s.index[:q])
        else:  # long losers, short winners
            longs = list(s.index[:q])
            shorts = list(s.index[-q:])
        if not longs or not shorts:
            continue
        wl, ws = 0.5 / len(longs), 0.5 / len(shorts)
        W.loc[dt, longs] = wl
        W.loc[dt, shorts] = -ws
    # Weights at month-end t apply to month t+1 return.
    port = (W.shift(1) * m).sum(axis=1).dropna()
    # Slice only the OUTPUT to the requested sample window (signals
    # above were computed on the full panel, so the first months of
    # the window have valid formation history).
    port = port.loc[start:end]
    equity = (1.0 + port).cumprod()
    return equity, port


INDGRAN_MODE_REGISTRY = {}
for _n in (12, 30, 48):
    INDGRAN_MODE_REGISTRY[f"indgran{_n}_mom"] = {
        "label": f"{_n}-industry 6m momentum long-short",
        "n": _n,
        "signal": "momentum",
        "tickers": {"universe": f"french_{_n}_industry"},
        "citation": "Li (2022): coarser classifications → stronger momentum.",
    }
    INDGRAN_MODE_REGISTRY[f"indgran{_n}_rev"] = {
        "label": f"{_n}-industry 1m reversal long-short",
        "n": _n,
        "signal": "reversal",
        "tickers": {"universe": f"french_{_n}_industry"},
        "citation": "Li (2022): finer classifications can flip to reversal.",
    }

MODE_REGISTRY = INDGRAN_MODE_REGISTRY


class IndGran(Algo):
    """Li (2022) industry-granularity momentum/reversal test."""

    def __init__(self, n: int = 48, signal: str = "momentum", mode: str = "indgran48_mom", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.n = n
        self.signal = signal
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IndGran":
        key = mode if mode in INDGRAN_MODE_REGISTRY else mode.lower()
        if key not in INDGRAN_MODE_REGISTRY:
            raise ValueError(f"Unknown indgran mode: {mode}")
        cfg = INDGRAN_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return IndGran(n=cfg["n"], signal=cfg["signal"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        equity, port = run_granularity(self.n, self.signal)
        return {"equity": equity, "returns": port}


__all__ = ["IndGran", "INDGRAN_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() else np.nan
    return cagr, sharpe


if __name__ == "__main__":
    print(f"=== Paper window {START} -> {END} ===")
    mom_s, rev_s = {}, {}
    for mname in INDGRAN_MODE_REGISTRY:
        algo = IndGran.from_registry(mname)
        out = algo.run()
        c, s = _stats(out["equity"])
        cfg = INDGRAN_MODE_REGISTRY[mname]
        (mom_s if cfg["signal"] == "momentum" else rev_s)[cfg["n"]] = s
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}")
    print("\nMomentum Sharpe by granularity (12/30/48):", f"{mom_s[12]:.2f} / {mom_s[30]:.2f} / {mom_s[48]:.2f}")
    print("Reversal Sharpe by granularity (12/30/48):", f"{rev_s[12]:.2f} / {rev_s[30]:.2f} / {rev_s[48]:.2f}")
    mom_ok = mom_s[12] > mom_s[30] > mom_s[48]
    rev_ok = rev_s[48] > rev_s[30] > rev_s[12]
    print(f"\nMomentum declines with fineness: {'SUPPORTS' if mom_ok else 'REJECTS'}")
    print(f"Reversal rises with fineness: {'SUPPORTS' if rev_ok else 'REJECTS'}")

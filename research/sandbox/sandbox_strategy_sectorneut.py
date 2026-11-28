#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Sina Ehsani, Campbell R. Harvey & Feifei Li, "Is Sector
    Neutrality in Factor Investing a Mistake?" (Financial Analysts
    Journal, 2023, 79:95-117). PDF saved at
    docs/literature/sector_neutrality_ehsani_harvey_li_2023.pdf.
    SSRN: https://ssrn.com/abstract=3959116.
  - Status: TESTABLE CLAIM replication (not a standalone strategy).
    The paper's finding: long-short factor portfolios benefit from
    sector neutralization; long-only factor portfolios are hurt by it.
    We test this with a momentum factor.
  - What we implemented:
    Universe: S&P 500 constituents (data/sp500_sectors.csv; current
      constituents — survivorship bias applies equally to all four
      variants, so the COMPARISON is still informative).
    Factor: 12-1 month momentum (total return, 1-month skip), monthly
      rebalance. (Paper tests size/value/profitability/momentum/
      investment; we test momentum as the representative factor with
      clean price data.)
    Construction (quintiles, equal-weight):
      - LS neutralized: within each sector, rank by momentum; long top
        quintile within-sector, short bottom quintile within-sector.
        Sector-neutral by construction.
      - LS unneutralized: rank all stocks cross-sectionally; long top
        quintile, short bottom quintile. Sector bets retained.
      - LO neutralized: within-sector top quintile, long-only.
      - LO unneutralized: cross-sectional top quintile, long-only.
    Execution: month-end signal -> next trading day (T+1). No costs
      (paper reports gross; comparison is relative).
    Window: 2000-01 -> 2026-10 (price data availability).
  - Our deviations / choices:
    (a) D1 momentum only (paper: 5 factors). Momentum is the cleanest
        with price data; the paper's claim is factor-general.
    (b) D2 quintiles (paper uses various weighting schemes; quintile
        sorts are standard).
    (c) D3 current S&P 500 (survivorship bias; affects levels, not the
        neutralized-vs-not comparison).
  - OUR RESULT (2026-10-18): L/S neutralized Sharpe -0.02 vs
    unneutralized 0.02 (neutralized WORSE — rejects paper); L/O
    unneutralized 0.85 vs neutralized 0.86 (unneutralized slightly
    worse — rejects paper). Verdict: INCONCLUSIVE/NEGATIVE. Confounded:
    momentum L/S is flat/negative here (no alpha to neutralize);
    single factor vs paper's five; survivorship bias inflates L/O
    (42% CAGR). The paper's bootstrap spans many factors/decades; our
    narrow test cannot confirm or cleanly refute. Do not cite as a
    replication.
  - Validation: paper's headline numbers — keeping sector bets wins in
    only 20% of long-short trials (i.e. neutralized wins 80%); keeping
    sector bets wins in 78% of long-only trials (i.e. unneutralized wins
    78%). Our test: does LS_neutralized Sharpe > LS_unneutralized
    Sharpe, AND LO_unneutralized Sharpe > LO_neutralized Sharpe?
    See WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  A factor signal has two parts: picking the right SECTORS (across) and
  picking the right STOCKS within sectors (within). For a long-short
  investor, the sector bet is unrewarded noise — neutralize it. For a
  long-only investor, you can't short the bad sectors anyway, so the
  sector tilt is your only way to express the "avoid bad sectors" leg —
  keep it.

WHEN IT WORKS (i.e. when the paper's claim holds):
  Factors where the across-sector component is noise (most factors,
  per the paper's bootstrap).

WHEN IT DOESN'T:
  Factors where sector bets ARE the alpha (e.g. a sector-rotation factor
  by construction). Then neutralizing kills the strategy.

PAPER-UNIQUE ITEMS:
  - The two-risky-asset framing: when to keep a weaker predictor comes
    down to Sharpe-ratio ratio vs correlation — a clean analytic result.
  - The L/S vs L/O asymmetry: same signal, opposite neutralization
    prescription. Most practitioners neutralize both (AQR) or neither
    (Dimensional); the paper says it depends on the vehicle.

DRAWDOWN ANATOMY:
  Not a strategy per se; the four variants will have the usual momentum
  crash episodes (2009, 2020). The comparison of interest is Sharpe
  ratios, not drawdowns.

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (sectorneut entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_sectorneut.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. Monthly
    weights were stamped on the NEXT trading day (W.loc[idx[j0 + 1]])
    and then W.shift(1) was applied -- T+2 in effect, contradicting
    the stated "month-end signal -> next trading day (T+1)". Fixed:
    weights are stamped at the signal close idx[j0]; the single
    W.shift(1) is the only lag. Before -> after (standalone re-run
    2026-10-22, CAGR / Sharpe): ls_neut -0.69%/-0.02 -> -0.55%/-0.01;
    ls_unneut -0.39%/0.03 -> -0.39%/0.03; lo_neut 42.85%/0.86 ->
    42.95%/0.86; lo_unneut 42.30%/0.85 -> 42.43%/0.85. Verdict
    unchanged: both comparisons still REJECT the paper's claim.

MAINTENANCE NOTE FOR AI AGENTS:
  This is a CLAIM TEST, not a tradable strategy. Don't promote it.
  If re-running, keep the four variants identical except for the
  neutralization dimension. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402


def _load_data():
    sec = pd.read_csv(os.path.join(REPO_ROOT, "data", "sp500_sectors.csv"))
    sec = sec.set_index("ticker")["sector"]
    import csv as _csv

    with open(os.path.join(REPO_ROOT, "data", "taa_prices.csv")) as _f:
        _hdr = next(_csv.reader(_f))
    tickers = [t for t in sec.index if t in _hdr]
    sec = sec.loc[tickers]
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan).ffill()
    return sec, px


def _momentum(px: pd.DataFrame, date) -> pd.Series:
    """12-1 month total return as of `date`."""
    hist = px.loc[:date]
    if len(hist) < 273:
        return pd.Series(dtype=float)
    p1 = hist.iloc[-22]  # ~1 month ago (skip)
    p0 = hist.iloc[-273]  # ~12 months before that
    return p1 / p0 - 1.0


def run_variant(sec: pd.Series, px: pd.DataFrame, long_short: bool, neutralized: bool):
    """Monthly quintile momentum, 4 variants."""
    months = px.resample("ME").last().index
    months = months[months >= "2000-01-31"]
    rets = px.pct_change(fill_method=None)
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=list(px.columns))
    sec_map = sec.to_dict()

    for m in months:
        mom = _momentum(px, m).dropna()
        if len(mom) < 50:
            continue
        if neutralized:
            # Within-sector ranks -> quintiles per sector.
            longs, shorts = [], []
            for s in sec.unique():
                sm = [t for t in mom.index if sec_map.get(t) == s]
                if len(sm) < 10:
                    continue
                sm_sorted = mom.loc[sm].sort_values()
                q = len(sm_sorted) // 5
                longs.extend(list(sm_sorted.index[-q:]))
                shorts.extend(list(sm_sorted.index[:q]))
        else:
            # Cross-sectional quintiles.
            ms = mom.sort_values()
            q = len(ms) // 5
            longs = list(ms.index[-q:])
            shorts = list(ms.index[:q])
        if not longs:
            continue
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp at the signal close idx[j0];
        # the W.shift(1) below is the one T+1 lag.
        d = idx[j0]
        if long_short:
            wl = 0.5 / len(longs)
            ws = 0.5 / len(shorts)
            for t in longs:
                W.loc[d, t] = wl
            for t in shorts:
                W.loc[d, t] = -ws
        else:
            wl = 1.0 / len(longs)
            for t in longs:
                W.loc[d, t] = wl

    W = W.replace(0, np.nan).ffill().fillna(0.0)
    nz = W.abs().sum(axis=1)
    if (nz > 0).any():
        W = W.loc[nz[nz > 0].index.min() :]
    Be = W.shift(1).fillna(0.0)
    port = (Be * rets.loc[Be.index].fillna(0.0)).sum(axis=1).fillna(0.0)
    equity = (1.0 + port).cumprod()
    return equity, port


SECTORNEUT_MODE_REGISTRY = {
    "sectorneut_ls_neut": {
        "label": "Momentum long-short, sector-neutralized",
        "long_short": True,
        "neutralized": True,
        "tickers": {"universe": "sp500"},
        "citation": "Ehsani/Harvey/Li (2023): L/S should benefit from neutralizing (wins ~80% of trials).",
    },
    "sectorneut_ls_unneut": {
        "label": "Momentum long-short, NOT neutralized",
        "long_short": True,
        "neutralized": False,
        "tickers": {"universe": "sp500"},
        "citation": "Comparison leg.",
    },
    "sectorneut_lo_neut": {
        "label": "Momentum long-only, sector-neutralized",
        "long_short": False,
        "neutralized": True,
        "tickers": {"universe": "sp500"},
        "citation": "Ehsani/Harvey/Li (2023): L/O should be HURT by neutralizing (unneutralized wins ~78% of trials).",
    },
    "sectorneut_lo_unneut": {
        "label": "Momentum long-only, NOT neutralized",
        "long_short": False,
        "neutralized": False,
        "tickers": {"universe": "sp500"},
        "citation": "Comparison leg.",
    },
}

MODE_REGISTRY = SECTORNEUT_MODE_REGISTRY


class SectorNeut(Algo):
    """Ehsani/Harvey/Li (2023) sector-neutrality claim test."""

    def __init__(self, long_short: bool = True, neutralized: bool = True, mode: str = "sectorneut_ls_neut", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.long_short = long_short
        self.neutralized = neutralized
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorNeut":
        key = mode if mode in SECTORNEUT_MODE_REGISTRY else mode.lower()
        if key not in SECTORNEUT_MODE_REGISTRY:
            raise ValueError(f"Unknown sectorneut mode: {mode}")
        cfg = SECTORNEUT_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return SectorNeut(long_short=cfg["long_short"], neutralized=cfg["neutralized"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        sec, px = _load_data()
        equity, port = run_variant(sec, px, self.long_short, self.neutralized)
        return {"equity": equity, "returns": port}


__all__ = ["SectorNeut", "SECTORNEUT_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    return cagr, sharpe


if __name__ == "__main__":
    res = {}
    for mname in SECTORNEUT_MODE_REGISTRY:
        algo = SectorNeut.from_registry(mname)
        out = algo.run()
        c, s = _stats(out["equity"])
        res[mname] = (c, s)
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}")
    # Verdict.
    ls_n = res["sectorneut_ls_neut"][1]
    ls_u = res["sectorneut_ls_unneut"][1]
    lo_n = res["sectorneut_lo_neut"][1]
    lo_u = res["sectorneut_lo_unneut"][1]
    print(
        f"\nL/S: neutralized {ls_n:.2f} vs unneutralized {ls_u:.2f} -> "
        f"{'SUPPORTS' if ls_n > ls_u else 'REJECTS'} paper (neut better)"
    )
    print(
        f"L/O: unneutralized {lo_u:.2f} vs neutralized {lo_n:.2f} -> "
        f"{'SUPPORTS' if lo_u > lo_n else 'REJECTS'} paper (unneut better)"
    )

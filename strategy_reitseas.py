#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REIT Seasonality Composite.

SOURCE:
  - Saved: docs/literature/web/reitseas-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Article: Quantpedia, "Anomaly-Based Trading Strategies in the Real
    Estate Sector. Can the Market Be Beaten?" (Sona Beluska, Junior
    Quant Analyst; data through December 1, 2025)
    URL: https://quantpedia.com/anomaly-based-trading-strategies-in-the-real-estate-sector-can-the-market-be-beaten/
    Status: rule replication from the published article text.
  - What the article tested: several anomaly-based strategies on the
    real-estate sector, proxied by the RlEst index from the Fama-French
    48 industry portfolios (monthly data, July 1, 1926 -> Dec 1, 2025),
    each combined with cash (BIL) when not invested:
      * trend-following (3m-12m moving averages),
      * momentum (rate of change, 3m-12m),
      * seasonality: at each month-end, check whether the RlEst
        monthly return a specific number of months ago (look-backs
        1..12 months) was positive; if so, invest in RlEst for the
        following month, else hold cash. The 1-month, 2-month and
        12-month look-backs were the most effective, so the article
        combined them into a composite: each month-end, evaluate the
        three lagged signs separately, and give each a 1/3 weight.
        The final "composite + cash" version puts 1/3 in RlEst for
        every positive lagged sign and holds the rest in cash.
  - Validation: article (RlEst, 1926-07 -> 2025-12): adjusted Sharpe
    0.51, adjusted Calmar 0.19 for the composite + cash (their
    "adjusted" ratios = perf/stdev and perf/maxDD, no risk-free
    subtraction). Ours (VNQ/BIL, 2008-05-30 -> 2026-10-13): 4.33%
    CAGR / 0.34 Sharpe / -37.11% MaxDD, avg 60% REIT weight;
    like-for-like perf/stdev = 0.27 and perf/maxDD = 0.12. Weaker than
    the article, as expected: our window is far shorter, starts right
    before the GFC, and uses VNQ (which fell harder than the
    diversified RlEst index) — directionally consistent, magnitude
    lower.
  - What we implemented (mode `reitseas`, the final composite + cash):
      at each month-end T, compute the single-month returns of months
      T (just finished), T-1 and T-11 (i.e. lagged signs for 1-, 2- and
      12-month look-backs relative to the investment month T+1; the
      12-month lag is the same calendar month one year before the
      investment month — the seasonal component). Each positive lag
      contributes 1/3 to the REIT weight for month T+1; the remainder
      sits in BIL. REIT proxy: VNQ. Monthly weights are forward-filled
      to daily; the runner applies Convention A (B.shift(1)).
  - Our deviations:
      (1) RlEst (Fama-French index, 1926+) is not tradable; we use VNQ
          (inception 2004). Our window starts at the BIL common
          start (2007-05-30) — the article's 1926-2025 window cannot be
          replicated with listed ETFs.
      (2) VNQ total-return (auto-adjusted) series vs the article's
          index returns; dividend treatment equivalent in effect.
      (3) We do NOT test the intermediate trend-following/momentum
          variants — only the winning composite (the task's scope).

ALGORITHM INTUITION:
  Bets that REIT returns carry two kinds of short-term persistence
  the article found empirically: (a) very-short-term continuation —
  a positive month tends to be followed by another positive month
  (delayed investor reaction, dividend-cycle and fund-flow effects in
  the slow-moving real estate market); and (b) annual seasonality —
  the same calendar month tends to repeat last year's sign
  (institutional annual rebalancing, property-market cycles).
  Intermediate lags (3-11 months) are noisier/partially mean-reverting
  and are excluded. Only the fraction of confirming lags is invested,
  so conflicting signals de-risk into T-bills.

WHEN IT WORKS:
  Trending real-estate regimes where monthly persistence holds
  (2010-2014 recovery, 2020-2021 rebound): all three lags agree and
  the strategy rides VNQ fully. Sideways markets where the lags
  disagree: the strategy sits mostly in cash and clips the T-bill
  yield.

WHEN IT DOESN'T:
  Abrupt regime breaks (GFC 2008, Mar 2020): the lagged positive
  signs say "invest" right into the crash, and the 12-month seasonal
  leg can keep a 1/3 allocation in VNQ for months after a top.
  Strong sustained REIT bull markets: the cash sleeves drag on
  buy-and-hold.

PAPER-UNIQUE ITEMS:
  - Composite of exactly three lagged-sign seasonality sleeves:
    1-month, 2-month, 12-month look-backs, each weighted 1/3.
  - Signal = sign of the single-month return L months before the
    investment month (not cumulative multi-month return).
  - Cash alternative is the BIL ETF (T-bill), matching the article.
  - Published benchmark for the final composite: adjusted Sharpe 0.51,
    adjusted Calmar 0.19 (defined as perf/stdev, perf/maxDD).

DRAWDOWN ANATOMY (observed, 2008-05-30 -> 2026-10-13, VNQ+BIL):
  - 2008-09-19 -> 2009-03-06: -37.11% max, recovered 2009-09-16.
    GFC: the 1/2/12-month lagged signs were positive going into the
    crash (the 12-month seasonal leg kept a 1/3 allocation in VNQ for
    months after the top), so the strategy rode VNQ most of the way
    down. Mechanism: lagged-sign rules are inherently late at regime
    breaks.
  - 2020-02-21 -> 2020-03-23: -33.01%, recovered 2021-08-05. COVID:
    same mechanism — positive lags into the crash, then slow
    re-risking as the lags turned.
  - 2021-12-31 -> 2024-04-17: -24.83%, NOT recovered by end of window.
    Rate-hike REIT bear: VNQ's duration-like drawdown vs BIL; the
    seasonal legs kept re-entering on dead-cat bounces.
  Lesson: the composite cuts the RlEst buy-and-hold drawdown (the
  article's claim) but cannot dodge fast regime breaks; it is a
  slow-cycle, not a crisis, strategy.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ============================================================
# REIT SEASONALITY MODE REGISTRY
# ============================================================
REITSEAS_MODE_REGISTRY: Dict[str, Dict] = {
    "reitseas": {
        "label": "REIT Seasonality Composite (1/2/12m lagged-sign, 1/3 each)",
        "tickers": {"reit": "VNQ", "cash": "BIL"},
        "lags": (1, 2, 12),  # look-back sleeves, per the article
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ReitSeasonality": ["reitseas"]}


@dataclass
class ReitSeasResults:
    B: pd.DataFrame  # daily weights (signal dates; runner applies Convention A shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class ReitSeasonality(Algo):
    """Composite of the article's three seasonality sleeves: at each
    month-end, invest 1/3 of capital in VNQ per positive lagged single-
    month return (1, 2 and 12 months before the investment month);
    remainder in BIL."""

    def __init__(self, tickers=None, lags=(1, 2, 12), name="ReitSeasonality", **kwargs):
        super().__init__(min_history_months=max(lags) + 1, **kwargs)
        cfg = REITSEAS_MODE_REGISTRY["reitseas"]
        tmap = dict(tickers or cfg["tickers"])
        self.reit = tmap.get("reit", "VNQ")
        self.cash = tmap.get("cash", "BIL")
        self.tickers = [self.reit, self.cash]
        self.lags = tuple(lags or cfg["lags"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "ReitSeasonality":
        key = mode.lower()
        if key not in REITSEAS_MODE_REGISTRY:
            raise ValueError(f"Unknown ReitSeasonality registry mode: {mode}")
        cfg = REITSEAS_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.tickers)

    def run(self, price_df: pd.DataFrame) -> ReitSeasResults:
        cols = [t for t in self.tickers if t in price_df.columns]
        if self.reit not in cols:
            raise ValueError(f"{self.reit} not in price data")
        prices = price_df[[self.reit, self.cash]].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        # Last tradable day of each month = signal dates (must be trading days).
        months = (
            prices[prices.notna().any(axis=1)]
            .groupby(prices[prices.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        mpx = prices[self.reit].loc[months]
        mret = mpx.pct_change()  # single-month returns

        # Signal at month-end i decides the weight for month i+1.
        # Lag L (months before the investment month) -> mret[i + 1 - L].
        n = len(months)
        w_reit = np.zeros(n)
        for i in range(n):
            pos = 0
            valid = True
            for L in self.lags:
                j = i + 1 - L
                if j < 1:  # need mret[j], which needs prices[j-1]
                    valid = False
                    break
                if mret.iloc[j] > 0:
                    pos += 1
            w_reit[i] = pos / len(self.lags) if valid else np.nan

        B_m = pd.DataFrame(0.0, index=months, columns=self.tickers)
        B_m[self.reit] = w_reit
        B_m[self.cash] = 1.0 - w_reit
        B_m = B_m.where(pd.notna(B_m[self.reit]), 0.0)  # warmup -> no weights

        # Forward-fill monthly weights to daily (held all month).
        B = B_m.reindex(prices.index).ffill().fillna(0.0)

        X = prices.pct_change().add(1.0).fillna(1.0)

        # --- trim leading no-position period (never emit pre-data weights) ---
        held = B.abs().sum(axis=1) > 1e-12
        if held.any():
            first = held.idxmax()
            B = B.loc[first:]
            X = X.loc[first:]

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return ReitSeasResults(B=B, X=X, equity=equity)


__all__ = ["ReitSeasonality", "REITSEAS_MODE_REGISTRY", "ReitSeasResults"]


# ============================================================
if __name__ == "__main__":
    import os

    TAA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "taa_prices.csv")
    px = pd.read_csv(TAA, index_col=0, parse_dates=True)
    px = px[px.index.dayofweek < 5]
    for _mode in REITSEAS_MODE_REGISTRY:
        _algo = ReitSeasonality.from_registry(_mode)
        _sub = px[[c for c in _algo.required_tickers() if c in px.columns]]
        _sub = _sub.dropna(axis=0, how="any")
        _res = _algo.run(_sub)
        _rets = (_res.B.shift(1) * (_res.X - 1.0)).sum(axis=1).dropna()
        _eq = (1.0 + _rets).cumprod()
        _n = len(_rets)
        _cagr = float(_eq.iloc[-1] ** (252.0 / _n) - 1.0) if _n else float("nan")
        _sh = float(_rets.mean() / _rets.std() * np.sqrt(252.0)) if _rets.std() > 0 else float("nan")
        _dd = float((_eq / _eq.cummax() - 1.0).min())
        _avgw = float(_res.B[_algo.reit].mean())
        print(
            f"{_mode}: n={_n} CAGR={_cagr:.2%} Sharpe={_sh:.2f} "
            f"MaxDD={_dd:.2%} avg-REIT-wt={_avgw:.1%} "
            f"({_eq.index[0].date()} -> {_eq.index[-1].date()})"
        )

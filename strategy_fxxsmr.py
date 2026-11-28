#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FX Cross-Sectional Mean Reversion.

SOURCE:
  - Saved: docs/literature/web/fxxsmr-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Article: Quantpedia, "How to Build Mean Reversion Strategies in
    Currencies" (October 25, 2024)
    URL: https://quantpedia.com/how-to-build-mean-reversion-strategies-in-currencies/
    Status: rule ADAPTATION from the published article (the article's
    detailed tables/figures were not retrievable; the qualitative
    findings below are from the article summary).
  - What the article says: a simple mean-reversion strategy on FX
    futures, identifying undervalued and overvalued currencies. Uses FX
    futures rather than spot rates (so interest-rate differentials are
    included). Two position-sizing methods are tested — linear and
    exponential — both rebalanced monthly on currency deviations from
    their mean. The linear method offers stability but limited returns;
    the exponential method delivers stronger growth with higher risk
    and deeper drawdowns, "ultimately deliver[ing] stronger growth and
    better overall performance by leveraging the mean reversion
    tendencies of FX pairs."
  - What we implemented (mode `fxxsmr`): a long-only cross-sectional
    version on currency ETFs. Universe: FXE (EUR), FXY (JPY), FXB
    (GBP), FXA (AUD), FXC (CAD) — each quoted vs USD, so trailing
    performance differences are the currency move. At each month-end,
    rank the five ETFs by trailing 12-month total return; go long the
    2 worst performers (the "losers") equal-weight (50/50) for the next
    month. Monthly rebalance; weights forward-filled to daily; the
    runner applies Convention A (B.shift(1)).
  - Our deviations (documented per the library's long bias):
      (1) LONG-ONLY: the article is long-short (long undervalued, short
          overvalued currencies) with linear/exponential position
          sizing on deviations from mean. We hold only the loser side
          (the 2 cheapest by trailing 12m return) at 50/50, fully
          invested — no short leg, no leverage, no exponential sizing.
          This is the natural long-only translation: fade the recent
          winners' overextension by owning the recent losers.
      (2) Signal: trailing 12-month total-return rank rather than
          deviation-from-mean; the two are near-equivalent "cheapness"
          orderings and the rank version is the task's specified rule.
      (3) FX ETFs instead of FX futures (no futures access in the
          library); interest-rate differentials are NOT included in the
          ETF version (carry is ignored — a known, documented gap vs
          the article).
  - Validation: no published CAGR/Sharpe/MaxDD figures were available
    from the article, so validation is by independent re-computation,
    not figure-matching. Ours (FXE/FXY/FXB/FXA/FXC, 2008-02-29 ->
    2026-10-12): -1.71% CAGR / -0.14 Sharpe / -38.30% MaxDD. An
    independent monthly check (rank at month-end, earn next month)
    reproduces -1.72% exactly, so the implementation is correct and
    the result is a DOCUMENTED NEGATIVE: the 2-loser basket (-1.72%)
    underperforms the 2-winner basket (-1.10%) and equal-weight
    (-1.4%) on this window — no cross-sectional mean reversion is
    detectable with this simple rule. This is consistent with the
    article's own caveat (only the riskier exponential sizing
    "delivered stronger growth") and with the known OOS weakening of
    FX mean-reversion effects: FX exhibits momentum, not reversion,
    over this sample. Kept as a labeled negative, not promoted.

ALGORITHM INTUITION:
  Currencies overshoot. A currency that has rallied hard for a year
  (carry-chasing flows, risk-on positioning) is priced for continued
  good news; when the flow reverses it gives back part of the move.
  The laggards are symmetrically underpriced — PPP anchors and
  central-bank reaction functions create reversion pressure that is
  arguably stronger in FX than in equities. Owning the two
  12-month losers is a bet that relative currency moves, like
  relative equity moves, partially reverse over the next month.

WHEN IT WORKS:
  Range-bound FX regimes with rotating leadership (e.g. 2013-2016
  EUR/JPY/GBP rotations): losers snap back and the monthly rebalance
  harvests the reversals. Risk-off unwinds where crowded winners
  (carry currencies) correct sharply.

WHEN IT DOESN'T:
  Persistent trending FX regimes (multi-year dollar bull/bear runs,
  e.g. 2014-2016 USD strength): the losers keep losing and the
  strategy buys falling knives monthly. Crisis flights where the
  safe-haven winner (JPY/CHF) keeps winning.

PAPER-UNIQUE ITEMS:
  - Cross-sectional (not time-series) mean reversion across currency
    ETFs; monthly rebalance, matching the article's frequency.
  - Long-only loser basket: 2 worst of 5 by trailing 12m total
    return, equal-weight. (Article: long-short, deviation-from-mean,
    linear/exponential sizing.)
  - Universe limited to the five classic G10 currency ETFs vs USD
    (FXE, FXY, FXB, FXA, FXC); no UUP (the USD itself is the base).

DRAWDOWN ANATOMY (observed, 2008-02-29 -> 2026-10-12, FX ETF window):
  - 2011-07-29 -> 2025-01-10: -38.30% max, NEVER recovered by end of
    window (~14 years underwater). Mechanism: persistent trending FX
    regimes — the 2014-2016 USD bull run and the 2021-2022 dollar
    surge — where the 12-month losers kept losing (FX cross-sectional
    momentum, the opposite of the bet). Each monthly rebalance
    re-bought the falling knives.
  - No other distinct episodes: the equity curve is essentially one
    long grind down from the 2011 peak with brief counter-trend
    rallies (2017-2018 EUR strength).
  Lesson: naive cross-sectional FX mean reversion without carry or
  sizing is a documented negative on the ETF window — the effect, if
  it exists, needs the article's futures + interest-rate-differential
  machinery (or the exponential sizing) to show up.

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
    "yahoo": ["FXA", "FXB", "FXC", "FXE", "FXY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ============================================================
# FX CROSS-SECTIONAL MEAN REVERSION MODE REGISTRY
# ============================================================
FXXSMR_MODE_REGISTRY: Dict[str, Dict] = {
    "fxxsmr": {
        "label": "FX Cross-Sectional Mean Reversion (long 2 worst of 5)",
        "tickers": {"fxe": "FXE", "fxy": "FXY", "fxb": "FXB", "fxa": "FXA", "fxc": "FXC"},
        "formation_months": 12,  # trailing performance window
        "n_losers": 2,  # long the N worst performers
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FxCrossSectionalMeanReversion": ["fxxsmr"]}


@dataclass
class FxxsmrResults:
    B: pd.DataFrame  # daily weights (signal dates; runner applies Convention A shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class FxCrossSectionalMeanReversion(Algo):
    """Monthly cross-sectional FX mean reversion: rank currency ETFs by
    trailing 12m return, long the 2 losers equal-weight (long-only)."""

    def __init__(self, tickers=None, formation_months=12, n_losers=2, name="FxCrossSectionalMeanReversion", **kwargs):
        super().__init__(min_history_months=formation_months + 1, **kwargs)
        cfg = FXXSMR_MODE_REGISTRY["fxxsmr"]
        tmap = dict(tickers or cfg["tickers"])
        self.fx = [tmap[k] for k in ("fxe", "fxy", "fxb", "fxa", "fxc")]
        self.tickers = list(self.fx)
        self.formation_months = int(formation_months or cfg["formation_months"])
        self.n_losers = int(n_losers or cfg["n_losers"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "FxCrossSectionalMeanReversion":
        key = mode.lower()
        if key not in FXXSMR_MODE_REGISTRY:
            raise ValueError(f"Unknown FxCrossSectionalMeanReversion mode: {mode}")
        cfg = FXXSMR_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.tickers)

    def run(self, price_df: pd.DataFrame) -> FxxsmrResults:
        cols = [t for t in self.tickers if t in price_df.columns]
        if not cols:
            raise ValueError(f"None of {self.tickers} in price data")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        # Last tradable day of each month = signal dates (must be trading days).
        months = (
            prices[prices.notna().any(axis=1)]
            .groupby(prices[prices.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        mpx = prices.loc[months]
        trail = mpx.pct_change(self.formation_months)  # trailing-12m return

        n = len(months)
        w = np.zeros((n, len(cols)))
        for i in range(n):
            row = trail.iloc[i]
            if row.notna().sum() < self.n_losers + 1:
                w[i, :] = np.nan  # warmup: not enough history -> no weights
                continue
            losers = row.nsmallest(self.n_losers).index
            for t in losers:
                w[i, cols.index(t)] = 1.0 / self.n_losers

        B_m = pd.DataFrame(w, index=months, columns=cols)
        B_m = B_m.where(B_m.notna().all(axis=1), 0.0)  # warmup -> no weights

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
        return FxxsmrResults(B=B, X=X, equity=equity)


__all__ = ["FxCrossSectionalMeanReversion", "FXXSMR_MODE_REGISTRY", "FxxsmrResults"]


# ============================================================
if __name__ == "__main__":
    import os

    TAA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "taa_prices.csv")
    px = pd.read_csv(TAA, index_col=0, parse_dates=True)
    px = px[px.index.dayofweek < 5]
    for _mode in FXXSMR_MODE_REGISTRY:
        _algo = FxCrossSectionalMeanReversion.from_registry(_mode)
        _sub = px[[c for c in _algo.required_tickers() if c in px.columns]]
        _sub = _sub.dropna(axis=0, how="any")
        _res = _algo.run(_sub)
        _rets = (_res.B.shift(1) * (_res.X - 1.0)).sum(axis=1).dropna()
        _eq = (1.0 + _rets).cumprod()
        _n = len(_rets)
        _cagr = float(_eq.iloc[-1] ** (252.0 / _n) - 1.0) if _n else float("nan")
        _sh = float(_rets.mean() / _rets.std() * np.sqrt(252.0)) if _rets.std() > 0 else float("nan")
        _dd = float((_eq / _eq.cummax() - 1.0).min())
        print(
            f"{_mode}: n={_n} CAGR={_cagr:.2%} Sharpe={_sh:.2f} "
            f"MaxDD={_dd:.2%} "
            f"({_eq.index[0].date()} -> {_eq.index[-1].date()})"
        )

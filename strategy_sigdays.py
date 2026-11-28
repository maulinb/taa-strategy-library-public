#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Significant-Days SPY Mean-Reversion.

SOURCE:
  - Saved: docs/literature/web/sigdays-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Site/article: Quantpedia, "Automated Trading Edge Analysis"
    (https://quantpedia.com/automated-trading-edge-analysis/?a=6080).
    Status: rule replication from the published article text (the
    article's own tables/figures of risk-return characteristics were
    not retrievable; only the qualitative findings are stated here).
  - What the article says:
      * Empirical finding: after "significant" daily moves, the next
        day shows a tradable mean-reversion edge. The long variant
        ("go long after the days with the lowest returns") definitely
        has a positive trading edge and "a pretty nice and stable
        equity curve". The short variant (after the highest-return
        days) works only during bear markets and its edge is "not so
        straightforward".
      * Trading rule tested: each day, look whether that day's daily
        return belongs to the 25 lowest (or highest) returns of the
        past year (250 trading days). If it does, go long (or short)
        the next day.
  - What we implemented (mode `sigdays`, the long variant only):
      daily rule on SPY. On day t, compute r_t = total return of SPY
      that day. Day t is "significant" if r_t ranks among the 25
      lowest of the trailing 250 daily returns (i.e. r_t is at or
      below the trailing 10th percentile; tie-breaking by count).
      Signal weight on date t: 100% SPY if day t was significant,
      otherwise 100% BIL (T-bill cash). The runner applies Convention A
      (B.shift(1)), so the position is taken for the day after the
      significant day, matching the article's "go long the next day".
      One-day hold: a fresh signal is evaluated every day.
  - Our deviations:
      (1) Long variant only. The library has a long bias and the
          article itself reports the short variant's edge is
          unreliable (works only in bear markets).
      (2) Out-of-market days sit in BIL (T-bill ETF, ~4% risk-free
          carry over our window) rather than idle zero-return cash.
      (3) SPY total-return (auto-adjusted) series from the library
          price cache, rather than the article's price-return series;
          the difference is dividend yield noise relative to the
          bounce edge.
  - Validation: no published CAGR/Sharpe/MaxDD figures were available
    from the article, so validation is qualitative. Ours, SPY+BIL,
    2008-05-27 -> 2026-10-13: 5.69% CAGR / 0.58 Sharpe / -16.89%
    MaxDD, 10.1% of days in SPY (matches the ~25/250 design share).
    Edge check: average next-day return after a significant day is
    +0.18% with a 57.8% hit rate, vs unconditional +0.05% / 54.0% —
    the positive-edge character the article claims is confirmed,
    though no printed figure exists to match against.

ALGORITHM INTUITION:
  Panic days over-extend. When SPY posts one of its worst daily
  returns of the past year, forced selling (margin calls, stop
  cascades, option-hedging flows) pushes the close below what the
  news justifies; the next day the flow normalizes and the index
  snaps back part of the fall. The bet is purely statistical and
  ultra-short-horizon: buy the fear, exit the next day, regardless
  of fundamentals.

WHEN IT WORKS:
  Whipsaw-heavy selloffs with V-shaped recoveries (Mar 2020, Dec
  2018, Aug 2015, the 2022 bear-market rallies): clustered
  significant days each harvest a small bounce. Volatile bull
  markets where pullbacks are bought.

WHEN IT DOESN'T:
  Waterfall crashes: the worst days cluster at the START of a
  multi-week decline (Sep-Oct 2008, Feb-Mar 2020 early phase), so the
  "next day" is another down day and the strategy buys into the
  slide repeatedly. Slow grinding bears with few extreme days leave
  the strategy parked in BIL earning only the T-bill rate.

PAPER-UNIQUE ITEMS:
  - Significance definition: day t's return among the 25 lowest of
    the trailing 250 trading days (~bottom decile of the past year's
    daily returns), not an absolute threshold like -2% or -3%.
  - Single-day holding period: signal at close of day t, long for day
    t+1 only, then re-evaluate. The article tests no multi-day hold.
  - Long variant only; short-after-best-days variant deliberately
    excluded (article: edge not straightforward, works only in bear
    markets).

DRAWDOWN ANATOMY (observed, 2008-05-27 -> 2026-10-13, SPY+BIL):
  - 2021-12-08 -> 2022-10-10: -16.89% max. The 2022 bear: significant
    down days clustered at the START of leg-downs, so the "next day"
    kept falling and the strategy bought into the slide repeatedly.
    Recovery took until 2025-03-14 (subsequent whipsaw episodes
    re-inflicted losses before the edge re-compounded).
  - 2008-09-30 -> 2008-10-10: -16.70%, recovered 2008-10-28.
    Waterfall phase of the GFC: same mechanism, but the V-bounce
    recovery was fast — the classic whipsaw regime where the edge
    works.
  - 2020-02-21 -> 2020-03-12: -16.32%, recovered 2020-03-24.
    COVID crash: bought the early waterfall, then the March 24+
    snap-back repaired it within two weeks.
  Lesson: works in V-shaped whipsaws (fast recovery), fails in
  grinding waterfall declines; drawdowns are structurally bounded
  (~-17%) because exposure is only ~10% of days, the rest in BIL.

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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ============================================================
# SIGNIFICANT-DAYS MODE REGISTRY
# ============================================================
SIGDAYS_MODE_REGISTRY: Dict[str, Dict] = {
    "sigdays": {
        "label": "Significant Days SPY Mean-Reversion (long)",
        "tickers": {"spy": "SPY", "cash": "BIL"},
        "lookback_days": 250,  # trailing trading-day window
        "n_worst": 25,  # day's return among N lowest -> significant
        "hold_days": 1,  # long for one day after the signal
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SignificantDays": ["sigdays"]}


@dataclass
class SigDaysResults:
    B: pd.DataFrame  # daily weights (signal dates; runner applies Convention A shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class SignificantDays(Algo):
    """Long SPY the day after a 'significant' down day (bottom-decile of
    the trailing year's daily returns); BIL otherwise."""

    def __init__(self, tickers=None, lookback_days=250, n_worst=25, hold_days=1, name="SignificantDays", **kwargs):
        super().__init__(min_history_days=lookback_days + 2, **kwargs)
        cfg = SIGDAYS_MODE_REGISTRY["sigdays"]
        tmap = dict(tickers or cfg["tickers"])
        self.spy = tmap.get("spy", "SPY")
        self.cash = tmap.get("cash", "BIL")
        self.tickers = [self.spy, self.cash]
        self.lookback_days = int(lookback_days or cfg["lookback_days"])
        self.n_worst = int(n_worst or cfg["n_worst"])
        self.hold_days = int(hold_days or cfg["hold_days"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "SignificantDays":
        key = mode.lower()
        if key not in SIGDAYS_MODE_REGISTRY:
            raise ValueError(f"Unknown SignificantDays registry mode: {mode}")
        cfg = SIGDAYS_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.tickers)

    def run(self, price_df: pd.DataFrame) -> SigDaysResults:
        cols = [t for t in self.tickers if t in price_df.columns]
        if self.spy not in cols:
            raise ValueError(f"{self.spy} not in price data")
        prices = price_df[[self.spy, self.cash]].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        r = prices[self.spy].pct_change()
        lb, n = self.lookback_days, self.n_worst

        # Significant day: r_t at/below the trailing-lb 10th percentile
        # (25 of 250 => bottom decile), full window required (no lookahead).
        q = r.rolling(lb, min_periods=lb).quantile(n / lb, interpolation="lower")
        significant = (r <= q) & r.notna() & q.notna()

        B = pd.DataFrame(0.0, index=prices.index, columns=self.tickers)
        B.loc[significant, self.spy] = 1.0
        B.loc[~significant, self.cash] = 1.0
        B = B.where(q.notna(), 0.0)  # warmup: no weights before window is full

        X = prices.pct_change().add(1.0).fillna(1.0)

        # --- trim leading no-position period (never emit pre-data weights) ---
        held = B.abs().sum(axis=1) > 1e-12
        if held.any():
            first = held.idxmax()
            B = B.loc[first:]
            X = X.loc[first:]

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)  # runner Convention A:
        # signal at close t -> position for day t+1 (the article's one-day hold)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return SigDaysResults(B=B, X=X, equity=equity)


__all__ = ["SignificantDays", "SIGDAYS_MODE_REGISTRY", "SigDaysResults"]


# ============================================================
if __name__ == "__main__":
    import os

    TAA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "taa_prices.csv")
    px = pd.read_csv(TAA, index_col=0, parse_dates=True)
    px = px[px.index.dayofweek < 5]
    for _mode in SIGDAYS_MODE_REGISTRY:
        _algo = SignificantDays.from_registry(_mode)
        _sub = px[[c for c in _algo.required_tickers() if c in px.columns]]
        _sub = _sub.dropna(axis=0, how="any")
        _res = _algo.run(_sub)
        _rets = (_res.B.shift(1) * (_res.X - 1.0)).sum(axis=1).dropna()
        _eq = (1.0 + _rets).cumprod()
        _n = len(_rets)
        _cagr = float(_eq.iloc[-1] ** (252.0 / _n) - 1.0) if _n else float("nan")
        _sh = float(_rets.mean() / _rets.std() * np.sqrt(252.0)) if _rets.std() > 0 else float("nan")
        _dd = float((_eq / _eq.cummax() - 1.0).min())
        _tim = float((_res.B["SPY"] > 0).mean())
        print(
            f"{_mode}: n={_n} CAGR={_cagr:.2%} Sharpe={_sh:.2f} "
            f"MaxDD={_dd:.2%} time-in-SPY={_tim:.1%} "
            f"({_eq.index[0].date()} -> {_eq.index[-1].date()})"
        )
        _nsig = int((_res.B["SPY"] > 0).sum())
        print(f"  significant days held: {_nsig}")

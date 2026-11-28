#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pre-Peak Momentum -- LOCAL BUILD
=================================

LOCAL RESEARCH BUILD ONLY. Not pushed.

This file implements ONLY Busing, Mohrschladt & Siedhoff,
"Decomposing Momentum: The Forgotten Component" (SSRN 4298538,
2021, rev. 2022; Journal of Banking & Finance 168, 2024). Modes
are variants of one algorithm/paper; other momentum papers live
in separate files (MP structural principle, 2026-10-10).

The paper splits the standard 12-2 momentum formation return
(months t-12 to t-2) at the date of the highest price inside
that formation window. The pre-peak component (formation start
to that intra-window peak) is the paper's "forgotten component"
and, per the abstract, accounts for 84% of overall momentum
profits in month t (see CITATIONS). This file turns that
cross-sectional stock signal into the repo's monthly top-3
cross-asset rotation; every translation choice is labelled in
ASSUMPTIONS.

RULE (both modes share identical machinery; only the score
differs). At each month-end signal date t, for each asset let
  W_start = month-end close 12 months before t  (M[i-12]),
  W_end   = month-end close  2 months before t  (M[i-2]).
The formation window is the set of daily closes with dates in
(W_start, W_end] -- 10 months of daily prices ending 2 months
before t. The window start ANCHOR price is the close at
W_start itself.

  prepeak_top3  (paper signal): peak = argmax of daily closes
                inside the window (never past W_end);
                score = close[peak] / close[W_start] - 1.
  endpoint_top3 (control):      score = close[W_end] /
                close[W_start] - 1, i.e. the plain 12-2
                endpoint momentum over exactly the same window.

Assets are ranked by score descending; the top TOP_N = 3 are
held equal-weighted (1/3 each) for month t+1. If every eligible
score is <= 0, the portfolio holds CASH (BIL) instead (A3).

TIMING (repo convention): monthly signals are computed from
prices through month-end close t and earn from t+1.
run_daily_direct() returns signal-date weights in B; the repo
runner's B.shift(1) turns them into holdings.
SOURCE:
  - Paper/site: Busing, Mohrschladt & Siedhoff — pre-peak momentum
    - Status: needs review (verify citation details against the paper)
    - What we implemented: rank assets by return to their in-window PEAK
      (not the window endpoint), top-3 equal-weight; all-negative ->
      cash; monthly.
    - Our deviations: needs review.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Peak-anchored momentum: measure the formation-window return up to
    the asset's highest close inside the window rather than the endpoint.
    Bets that buying into a still-rising asset beats buying one that
    already peaked and faded.

WHEN IT WORKS:
  When formation-window peaks precede continued drift (trends that
    keep making new highs).

WHEN IT DOESN'T:
  When peaks mark exhaustion — buys the top; choppy windows where
    the peak is noise.

PAPER-UNIQUE ITEMS:
  - Pre-peak score = peak/WindowStart - 1 vs endpoint score =
      end/WindowStart - 1 (two score kinds).
    - Explicit SKIP_MONTHS lag: scores use closes with dates <=
      me[i - SKIP_MONTHS].
    - Top-3 equal-weight; eligible.max() <= 0 -> 100% cash.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from trading_calendar import month_end_rows

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWM",
        "QQQ",
        "SPY",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "Busing_Mohrschladt_Siedhoff_2021": (
        "Busing, P., Mohrschladt, H. & Siedhoff, S., "
        "'Decomposing Momentum: The Forgotten Component', "
        "SSRN 4298538 (posted 19 Jul 2021, last revised "
        "10 Dec 2022), https://papers.ssrn.com/sol3/papers.cfm"
        "?abstract_id=4298538; published version: Journal of "
        "Banking & Finance 168 (2024), DOI "
        "10.1016/j.jbankfin.2024.107292. Rule taken from the "
        "abstract/methodology: the standard momentum return "
        "over months t-12 to t-2 is split at the highest price "
        "within that formation window; the pre-peak return "
        "(formation start to that peak) is the component "
        "studied here, and 84% of overall momentum profits in "
        "month t are attributed to it. Changes from the paper "
        "are listed in ASSUMPTIONS (cross-asset ETF rotation, "
        "top-3 long-only, cash rule, daily-close peak search)."
    ),
}

ASSUMPTIONS = [
    "A1 (cross-asset translation): the paper sorts individual "
    "stocks long-short. Here the signal ranks the repo-standard "
    "cross-asset ETF set (SPY, QQQ, IWM, EFA, EEM, VNQ, GLD, "
    "DBC, TLT, IEF) long-only: top TOP_N=3 equal-weighted. No "
    "short leg, no deciles, no value weighting.",
    "A2 (formation window on daily closes): the paper's 11 "
    "monthly formation returns (t-12 to t-2) are implemented "
    "on daily adjusted closes. W_start is the month-end close "
    "12 months before signal month-end t and W_end the "
    "month-end close 2 months before t; the peak is the argmax "
    "of daily closes with dates in (W_start, W_end], so the "
    "peak date can never lie past the formation end. The "
    "score divides by the close AT W_start. A signal needs 12 "
    "prior month-ends and >= MIN_WINDOW_OBS daily closes in "
    "the window per asset, else that asset is ineligible that "
    "month (this is how late-inception tickers such as DBC "
    "enter only once their window is populated).",
    "A3 (cash rule, translation choice): if all eligible "
    "scores are <= 0 the month is held 100% in BIL (labelled "
    "translation choice; the paper has no cash state). If at "
    "least one score is > 0 the top-3 are held even when the "
    "2nd/3rd scores are <= 0; with fewer than 3 eligible "
    "assets the eligible top-k are held at 1/k each.",
    "A4 (ties and ranking): ranking is by score descending "
    "with the universe order in UNIVERSE as the deterministic "
    "tie-break (stable sort). Equal weights are exactly 1/k.",
    "A5 (prices): input prices are assumed to be total-return "
    "adjusted closes, as supplied by the repo runner. Assets "
    "with insufficient window data are skipped that month "
    "rather than forward-filled into the ranking; BIL is never "
    "ranked (it is the cash asset only).",
]

UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]
CASH = "BIL"
TOP_N = 3
MIN_WINDOW_OBS = 100  # A2: daily closes per window
LOOKBACK_MONTHS = 12  # W_start = M[i-12]
SKIP_MONTHS = 2  # W_end   = M[i-2]

PREPEAK_MODE_REGISTRY = {
    "prepeak_top3": {
        "label": "Pre-peak momentum top-3 (Busing-Mohrschladt-Siedhoff 2021; score=start->intra-window peak)",
        "score": "prepeak",
    },
    "endpoint_top3": {
        "label": "Endpoint 12-2 momentum top-3, same window (control for prepeak_top3)",
        "score": "endpoint",
    },
}

MODE_PARAMS = {k: {"tickers": list(UNIVERSE) + [CASH], "top_n": TOP_N} for k in PREPEAK_MODE_REGISTRY}


def _month_ends(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Last trading day of each month present in px."""
    return month_end_rows(px).index


def _scores_at(px: pd.DataFrame, me: pd.DatetimeIndex, i: int, score_kind: str):
    """Scores for signal at positional month-end i.

    Returns (scores, peak_dates): scores is a Series over
    UNIVERSE (NaN where ineligible), peak_dates maps asset ->
    peak Timestamp for score_kind='prepeak' (None otherwise).
    Uses only closes with dates <= W_end = me[i-SKIP_MONTHS].
    """
    w_start_date = me[i - LOOKBACK_MONTHS]
    w_end_date = me[i - SKIP_MONTHS]
    scores = {}
    peaks = {}
    for asset in UNIVERSE:
        s = px[asset]
        anchor = s.loc[w_start_date]
        window = s.loc[(s.index > w_start_date) & (s.index <= w_end_date)].dropna()
        if pd.isna(anchor) or len(window) < MIN_WINDOW_OBS:
            scores[asset] = np.nan
            peaks[asset] = None
            continue
        if score_kind == "prepeak":
            peak_date = window.idxmax()
            peaks[asset] = peak_date
            scores[asset] = float(window.loc[peak_date] / anchor - 1.0)
        else:  # endpoint: formation end vs window start
            end_close = s.loc[w_end_date]
            peaks[asset] = None
            scores[asset] = float(end_close / anchor - 1.0) if pd.notna(end_close) else np.nan
    return pd.Series(scores, dtype=float), peaks


class PrePeakAlgo(Algo):
    """Busing-Mohrschladt-Siedhoff pre-peak momentum, top-3."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="prepeak_top3", **kwargs):
        super().__init__(**kwargs)
        if mode not in PREPEAK_MODE_REGISTRY:
            raise ValueError(f"Unknown prepeak mode: {mode}")
        self.mode = mode
        self.score_kind = PREPEAK_MODE_REGISTRY[mode]["score"]
        self.top_n = TOP_N
        self.tickers = list(UNIVERSE) + [CASH]
        self.investable = list(UNIVERSE)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="prepeak_top3", **kwargs):
        if mode not in PREPEAK_MODE_REGISTRY:
            raise ValueError(f"Unknown prepeak mode: {mode}. Available: {list(PREPEAK_MODE_REGISTRY)}")
        return cls(mode=mode, **kwargs)

    def _monthly_weights(self, px: pd.DataFrame):
        me = _month_ends(px)
        cols = list(UNIVERSE) + [CASH]
        B_m = pd.DataFrame(0.0, index=me, columns=cols)
        score_rows = {}
        peak_rows = {}
        pick_rows = {}
        for i, date in enumerate(me):
            if i < LOOKBACK_MONTHS:
                continue
            scores, peaks = _scores_at(px, me, i, self.score_kind)
            score_rows[date] = scores
            peak_rows[date] = peaks
            eligible = scores.dropna()
            if eligible.empty or float(eligible.max()) <= 0.0:
                B_m.loc[date, CASH] = 1.0
                pick_rows[date] = [CASH]
                continue
            ranked = eligible.sort_values(ascending=False, kind="mergesort")
            picks = list(ranked.index[: self.top_n])
            w = 1.0 / len(picks)
            for asset in picks:
                B_m.loc[date, asset] = w
            pick_rows[date] = picks
        scores_df = pd.DataFrame(score_rows).T
        scores_df.index.name = None
        return B_m, scores_df, peak_rows, pick_rows

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].sort_index()
        B_m, scores_df, peak_rows, pick_rows = self._monthly_weights(px)
        # Daily signal frame: each day carries the most recent
        # month-end signal (decided at that month-end close).
        B_sig = B_m.reindex(px.index, method="ffill").fillna(0.0)
        active = B_m.sum(axis=1) > 1e-12
        if not active.any():
            raise ValueError("No valid monthly signals (history?)")
        first_sig = active.idxmax()
        B_sig = B_sig.loc[first_sig:]
        X = px.loc[B_sig.index, B_sig.columns].pct_change().add(1.0)
        X = X.fillna(1.0)
        res = AlgoResult(X, B_sig, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.monthly_weights = B_m
        res.monthly_scores = scores_df
        res.monthly_peak_dates = peak_rows
        res.monthly_picks = pick_rows
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Repo runner pattern: algo.run(Close frame) delegates to
        # run_daily_direct; the runner applies B.shift(1).
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: PrePeakAlgo for k in PREPEAK_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PrePeakAlgo": ["prepeak_top3", "endpoint_top3"]}


def main():
    import yfinance as yf

    px = yf.download(list(UNIVERSE) + [CASH], start="2005-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    for mode in PREPEAK_MODE_REGISTRY:
        algo = PrePeakAlgo.from_registry(mode)
        res = algo.run_daily_direct(px.ffill())
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + port).cumprod()
        yrs = len(port) / 252.0
        cagr = equity.iloc[-1] ** (1 / yrs) - 1
        print(f"{mode:14s} CAGR {cagr:6.2%}  {equity.index[0].date()}->{equity.index[-1].date()}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Valeriy Zakamulin, "Industry Rotation Using Market-State Similarity"
    (2026), SSRN 6792618. PDF: docs/literature/zakamulin/
    zakamulin_2026_industry_rotation_market_state_similarity_ssrn6792618.pdf
    or https://ssrn.com/abstract=6792618
  - Status: RESEARCH PROTOTYPE, NOT A PAPER REPLICATION.
  - Paper-level facts currently verified from the abstract/secondary
    description: market state uses current market excess return, 12-month
    market momentum, and change in momentum; historical similar states
    are used to estimate subsequent industry returns.
  - Full-text items still requiring confirmation: exact scaling, distance
    metric, neighbour selection details, forecast horizon, portfolio
    construction, shorting constraints, and trading costs.

ALGORITHM INTUITION:
  Find historical months whose market conditions resemble the current
  month. Average the next-month industry returns following those analogues.
  Buy industries with positive estimated returns and short those with
  negative estimated returns. This is a cross-industry conditional-return
  model, not a per-industry trend rule.

WHEN IT WORKS:
  Potentially when market-level state variables contain information about
  relative industry leadership that is not captured by industry momentum.

WHEN IT DOESN'T:
  Similarity estimates can be noisy when few analogues exist, market
  structure changes, or industry returns are highly correlated. The
  long/short result is sensitive to distance scaling and shorting costs.

PAPER-UNIQUE ITEMS:
  Three-variable state: current market excess return, 12-month momentum,
  and change in 12-month momentum. Prototype assumptions are explicitly
  isolated in constants below and must be reconciled to the full paper.

DRAWDOWN ANATOMY:
  Not yet measured. Do not infer paper drawdowns from this prototype.

WHERE TO FIND RESULTS:
  Run directly: python research/sandbox/sandbox_strategy_zak_state_similarity.py
  Tests: pytest tests/test_zak_state_similarity.py

MAINTENANCE NOTE FOR AI AGENTS:
  Keep this in research/sandbox until full-text rules, data parity, and
  out-of-sample validation are complete. Returned B is decision-date
  indexed; the framework applies the single execution lag.
"""

from __future__ import annotations

import os
import sys
from typing import Dict, Tuple

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw_daily.parquet", "french_mkt_rf_daily.parquet"],
    "csv": [],
}

# These are reported secondary-summary settings / prototype assumptions,
# not yet certified against the full paper.
STATE_LOOKBACK = 120
ANALOGUE_LOOKBACK = 480
EXCLUDE_RECENT = 36
NEIGHBOUR_FRACTION = 0.20
MIN_NEIGHBOURS = 24
MIN_INDUSTRY_HISTORY = 24
PROTOTYPE_DISTANCE = "euclidean_on_rolling_zscores"
PROTOTYPE_WEIGHTING = "equal_weight_long_short_sides"


def _month_end_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Select actual last-trading-day rows, retaining trading-date labels."""
    if frame.empty:
        return frame.copy()
    return frame.groupby(frame.index.to_period("M"), sort=True).tail(1)


def _monthly_compound(daily_returns: pd.DataFrame) -> pd.DataFrame:
    """Compound daily simple returns into months, indexed by last trading day."""
    clean = daily_returns.sort_index()
    month_end = _month_end_rows(clean)
    grouped = (1.0 + clean).groupby(clean.index.to_period("M")).prod(min_count=1) - 1.0
    grouped.index = month_end.index
    return grouped


def _rolling_zscore(frame: pd.DataFrame, window: int) -> pd.DataFrame:
    """Trailing-only z-score; current observation is included in its window."""
    min_periods = window
    mean = frame.rolling(window, min_periods=min_periods).mean()
    std = frame.rolling(window, min_periods=min_periods).std(ddof=1)
    return (frame - mean) / std.replace(0.0, np.nan)


def build_market_state(market_excess: pd.Series) -> pd.DataFrame:
    """
    Build [current excess return, 12m momentum, change in 12m momentum].

    Momentum is compounded over the trailing 12 monthly observations.
    Change in momentum is the first difference of that 12m compounded
    return. No future observations are used.
    """
    x = market_excess.astype(float).sort_index()
    momentum_12m = (1.0 + x).rolling(12, min_periods=12).apply(np.prod, raw=True) - 1.0
    momentum_change = momentum_12m.diff()
    return pd.DataFrame(
        {
            "market_excess_return": x,
            "momentum_12m": momentum_12m,
            "momentum_change": momentum_change,
        },
        index=x.index,
    )


def _candidate_indices(index: pd.Index, current_pos: int) -> np.ndarray:
    """Historical analogue positions, excluding the latest 36 months (the month exactly 36 months back remains eligible)."""
    end = current_pos - EXCLUDE_RECENT + 1
    start = max(0, current_pos - ANALOGUE_LOOKBACK)
    if end <= start:
        return np.array([], dtype=int)
    # A candidate at s is eligible only if its following-month return is
    # already observable by current_pos. The exclusion makes this stricter.
    return np.arange(start, end, dtype=int)


def estimate_industry_forecasts(
    market_excess: pd.Series,
    industry_returns: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[pd.Timestamp, int]]:
    """
    Estimate next-month industry returns using historical state analogues.

    Prototype assumptions:
      * Each state variable is z-scored using its own trailing 120 months.
      * Euclidean distance is measured between z-scored state vectors.
      * The closest 20% of eligible historical states are selected.
      * Forecast is the simple average of the following month's industry
        returns after those analogue states.
      * Only observations with a known following-month industry return
        are eligible.

    Returns a date x industry forecast panel and date -> neighbour count.
    """
    market_excess = market_excess.astype(float).sort_index()
    industry_returns = industry_returns.astype(float).sort_index()
    common = market_excess.index.intersection(industry_returns.index)
    market_excess = market_excess.reindex(common)
    industry_returns = industry_returns.reindex(common)

    raw_state = build_market_state(market_excess)
    zstate = _rolling_zscore(raw_state, STATE_LOOKBACK)
    forecasts = pd.DataFrame(np.nan, index=common, columns=industry_returns.columns)
    neighbour_counts: Dict[pd.Timestamp, int] = {}

    for i, date in enumerate(common):
        current = zstate.iloc[i]
        if not np.isfinite(current.to_numpy(dtype=float)).all():
            continue

        candidates = _candidate_indices(common, i)
        if len(candidates) < MIN_NEIGHBOURS:
            continue

        hist_states = zstate.iloc[candidates]
        # Candidate forward returns are observed at current date or earlier.
        forward_pos = candidates + 1
        valid_forward = forward_pos <= i
        candidates = candidates[valid_forward]
        forward_pos = forward_pos[valid_forward]
        if len(candidates) < MIN_NEIGHBOURS:
            continue

        hist_states = zstate.iloc[candidates]
        valid_rows = np.isfinite(hist_states.to_numpy(dtype=float)).all(axis=1)
        valid_rows &= industry_returns.iloc[forward_pos].notna().any(axis=1).to_numpy()
        candidates = candidates[valid_rows]
        forward_pos = forward_pos[valid_rows]
        hist_states = zstate.iloc[candidates]
        if len(candidates) < MIN_NEIGHBOURS:
            continue

        delta = hist_states.to_numpy(dtype=float) - current.to_numpy(dtype=float)
        distances = np.sqrt(np.square(delta).sum(axis=1))
        k = max(MIN_NEIGHBOURS, int(np.ceil(len(distances) * NEIGHBOUR_FRACTION)))
        k = min(k, len(distances))
        chosen = np.argpartition(distances, k - 1)[:k]
        analogue_forward_returns = industry_returns.iloc[forward_pos[chosen]]
        forecasts.loc[date] = analogue_forward_returns.mean(axis=0, skipna=True)
        neighbour_counts[date] = int(k)

    return forecasts, neighbour_counts


def forecasts_to_weights(forecasts: pd.DataFrame) -> pd.DataFrame:
    """
    Convert forecasts into a transparent equal-weight long/short portfolio.

    Rows with no usable forecasts remain NaN (no decision), not zero weights.

    Prototype sizing: allocate 50% gross to positive-forecast industries and
    50% gross to negative-forecast industries when both sides exist. If only
    one side exists, allocate 100% gross to that side. This is an explicit
    placeholder pending confirmation of the paper's portfolio rule.
    """
    weights = pd.DataFrame(np.nan, index=forecasts.index, columns=forecasts.columns)
    for date, row in forecasts.iterrows():
        valid = row.dropna()
        if valid.empty:
            continue
        weights.loc[date, :] = 0.0
        longs = valid[valid > 0].index
        shorts = valid[valid < 0].index
        if len(longs) and len(shorts):
            weights.loc[date, longs] = 0.5 / len(longs)
            weights.loc[date, shorts] = -0.5 / len(shorts)
        elif len(longs):
            weights.loc[date, longs] = 1.0 / len(longs)
        elif len(shorts):
            weights.loc[date, shorts] = -1.0 / len(shorts)
    return weights


def _load_monthly_inputs() -> Tuple[pd.DataFrame, pd.Series]:
    """Load French value-weighted industries and the French market excess factor."""
    ind_path = ensure_cache("french_48_industry_vw_daily.parquet")
    mkt_path = ensure_cache("french_mkt_rf_daily.parquet")
    daily_ind = pd.read_parquet(ind_path).replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    daily_mkt_rf = pd.read_parquet(mkt_path)
    if isinstance(daily_mkt_rf, pd.DataFrame):
        if "Mkt-RF" not in daily_mkt_rf.columns:
            raise ValueError("french_mkt_rf_daily.parquet must contain Mkt-RF")
        daily_mkt_rf = daily_mkt_rf["Mkt-RF"]
    daily_mkt_rf = daily_mkt_rf.replace([-99.99, -999.0, -99.9], np.nan) / 100.0

    monthly_ind = _monthly_compound(daily_ind)
    # Ken French Mkt-RF is already the daily market excess return. Compound
    # it directly; do not subtract a separately compounded RF series.
    monthly_market_excess = (1.0 + daily_mkt_rf).groupby(daily_mkt_rf.index.to_period("M")).prod(min_count=1) - 1.0
    monthly_market_excess.index = _month_end_rows(daily_mkt_rf.to_frame()).index
    monthly_market_excess = monthly_market_excess.reindex(monthly_ind.index)
    return monthly_ind, monthly_market_excess


class ZakStateSimilarity(Algo):
    """Research prototype for Zakamulin (2026) market-state industry rotation."""

    SELF_LOADING = True

    def __init__(self, mode: str = "state_similarity_ls", **kwargs):
        super().__init__(min_history_days=252, **kwargs)
        self.mode = mode

    @classmethod
    def from_registry(cls, mode: str = "state_similarity_ls", **kwargs):
        if mode != "state_similarity_ls":
            raise ValueError(f"Unknown Zakamulin state-similarity mode: {mode}")
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, price_df: pd.DataFrame):
        """Load the French research panels and return decision-date monthly weights."""
        monthly_ind, market_excess = _load_monthly_inputs()
        forecasts, counts = estimate_industry_forecasts(market_excess, monthly_ind)
        weights = forecasts_to_weights(forecasts)
        # AlgoResult expects price relatives and decision-date weights. The
        # runner applies the sole execution lag; do not shift weights here.
        # Preserve missing source returns; do not manufacture flat returns.
        relatives = (1.0 + monthly_ind).reindex(weights.index)
        result = AlgoResult(relatives, weights)
        result._diag = {
            "neighbour_count": counts,
            "prototype": True,
            "market_input": "Ken_French_daily_Mkt-RF_compounded_to_monthly",
        }
        return result


MODE_REGISTRY = {
    "state_similarity_ls": {
        "label": "Zakamulin market-state industry similarity (research prototype; equal-weight long/short)",
        "kind": "timing",
        "tickers": {"industries": "french_48_industry_vw_daily", "market_excess": "french_mkt_rf_daily"},
        "citation": "Zakamulin (2026), Industry Rotation Using Market-State Similarity, SSRN 6792618.",
    }
}


def _stats(returns: pd.Series) -> Tuple[float, float, float, float]:
    r = returns.dropna()
    if r.empty:
        return np.nan, np.nan, np.nan, np.nan
    years = max((r.index[-1] - r.index[0]).days / 365.25, 1 / 12)
    equity = (1.0 + r).cumprod()
    cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(12))
    sharpe = float(r.mean() / r.std(ddof=1) * np.sqrt(12)) if r.std(ddof=1) else np.nan
    drawdown = float((equity / equity.cummax() - 1.0).min())
    return cagr, vol, sharpe, drawdown


def main():
    """Direct Spyder/terminal entry point; no command-line arguments."""
    monthly_ind, market_excess = _load_monthly_inputs()
    forecasts, counts = estimate_industry_forecasts(market_excess, monthly_ind)
    weights = forecasts_to_weights(forecasts)
    next_returns = monthly_ind.shift(-1)
    portfolio_returns = (weights * next_returns).sum(axis=1, min_count=1).dropna()
    cagr, vol, sharpe, mdd = _stats(portfolio_returns)
    print("Zakamulin Industry Rotation — PROTOTYPE, NOT PAPER REPLICATION")
    print(f"Window: {portfolio_returns.index[0].date()} -> {portfolio_returns.index[-1].date()}")
    print(f"Months: {len(portfolio_returns)} | Mean analogues: {np.mean(list(counts.values())) if counts else np.nan:.1f}")
    print(f"CAGR {cagr:.2%} | Vol {vol:.2%} | Sharpe {sharpe:.2f} | MaxDD {mdd:.2%}")
    print("WARNING: distance metric, neighbour rules and sizing require full-paper verification.")


if __name__ == "__main__":
    main()

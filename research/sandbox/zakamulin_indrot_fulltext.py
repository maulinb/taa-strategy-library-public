#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026) Industry Rotation Using Market-State Similarity — full-text implementation.

SOURCE
  Valeriy Zakamulin (2026), SSRN 6792618, full 34-page PDF:
  docs/literature/zakamulin/zakamulin_2026_industry_rotation_market_state_similarity_ssrn6792618.pdf
  Exact method extracted in research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Data: Kenneth French 48 value-weighted industry monthly returns, French FF5
  monthly FF3 Mkt-RF and RF. 48 industries are the paper's robustness universe;
  the paper's baseline is 30 industries.

ALGORITHM INTUITION
  Match the current three-dimensional market state (current Mkt-RF, 12-month
  average Mkt-RF, and change in that average) to historical states. Forecast
  each industry's next-month excess return from the returns after the nearest
  historical analogues. The paper takes a signed equal-weight position in
  every industry, +1/N for a positive forecast and -1/N otherwise.

WHEN IT WORKS
  When similar market states recur and industry leadership after those states
  is persistent. The paper reports lower volatility and drawdown than passive
  equal-weight industry exposure.

WHEN IT DOESN'T
  Sparse analogues, structural breaks, incomplete histories, and changing
  industry composition can make historical conditional means unstable.
  The 36-month exclusion also makes the method deliberately slow to adapt.

PAPER-UNIQUE ITEMS
  Three state variables; 120-month rolling standardization; winsorization at
  +/-3; 3D Euclidean distance; 480-month candidate window; 36-month exclusion;
  ceil(20% of eligible states); forecasts use subsequent industry excess
  returns; signed equal weights across all industries.

DRAWDOWN ANATOMY
  Not yet independently backtested in this sandbox. Do not copy historical
  metrics from the earlier one-variable reconstruction.

WHERE TO FIND RESULTS
  Paper-reported 30-industry 1990-2025 baseline: mean 9.85%, volatility
  12.17%, Sharpe 0.81, max drawdown 20.92%. This sandbox uses 48 industries,
  so its results are a robustness-universe comparison, not an exact
  replication of the paper's baseline. Local results are printed by main().

MAINTENANCE NOTE
  Keep the state vector, sample boundaries, winsorization, neighbour count,
  excess-return forecast, equal 1/N signed weights, and single execution lag
  aligned with the full paper. Any alternative long-only rule is an extension
  and must remain labeled as such. Do not edit algo.py or result.py.
"""

from __future__ import annotations

import math
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

Z_WINDOW = 120
SIM_WINDOW = 480
EXCLUDE_RECENT = 36
SIMILAR_FRACTION = 0.20
COST_BPS = 0.0  # Paper baseline is gross; apply costs only in a separate sensitivity run.
OOS_START = "1990-01-31"
OOS_END = "2025-12-31"

MODE_REGISTRY = {
    "zakamulin_indrot_paper_longshort": {
        "long_only_extension": False,
        "label": "Zakamulin 6792618 full-text signed 1/N",
    },
    "zakamulin_indrot_longonly_extension": {
        "long_only_extension": True,
        "label": "Zakamulin 6792618 long-only extension",
    },
}


def market_state_features(market_excess: pd.Series) -> pd.DataFrame:
    """Return the paper's three winsorized, trailing-standardized state variables."""
    r = market_excess.astype(float).sort_index()
    momentum = r.rolling(12, min_periods=12).mean()
    delta_momentum = momentum - momentum.shift(1)
    raw = pd.DataFrame(
        {
            "market_excess": r,
            "momentum_12m": momentum,
            "momentum_change": delta_momentum,
        },
        index=r.index,
    )
    mean = raw.rolling(Z_WINDOW, min_periods=Z_WINDOW).mean()
    std = raw.rolling(Z_WINDOW, min_periods=Z_WINDOW).std(ddof=1)
    standardized = (raw - mean) / std.replace(0.0, np.nan)
    return standardized.clip(lower=-3.0, upper=3.0)


def nearest_state_indices(
    states: pd.DataFrame,
    month_pos: int,
    sim_window: int = SIM_WINDOW,
    exclude_recent: int = EXCLUDE_RECENT,
    similar_fraction: float = SIMILAR_FRACTION,
) -> np.ndarray:
    """Return indices of the ceil(f*eligible_count) nearest historical states.

    Paper candidate set: {t-L+1, ..., t-B-1}. The most recent B months and
    current month are not candidates; each selected state's t+1 return is
    observable by the current formation date.
    """
    if not (0.0 < similar_fraction <= 1.0):
        raise ValueError("similar_fraction must be in (0, 1].")
    lo = month_pos - sim_window + 1
    hi = month_pos - exclude_recent - 1
    if lo < 0 or hi < lo or month_pos >= len(states):
        return np.array([], dtype=int)

    candidates = np.arange(lo, hi + 1, dtype=int)
    current = states.iloc[month_pos].to_numpy(dtype=float)
    candidate_values = states.iloc[candidates].to_numpy(dtype=float)
    valid = np.isfinite(candidate_values).all(axis=1)
    candidates = candidates[valid]
    candidate_values = candidate_values[valid]
    if not np.isfinite(current).all() or len(candidates) == 0:
        return np.array([], dtype=int)

    k = int(math.ceil(similar_fraction * len(candidates)))
    distance = np.linalg.norm(candidate_values - current, axis=1)
    order = np.argsort(distance, kind="stable")
    return candidates[order[:k]]


def build_decision_weights(
    industry_excess: pd.DataFrame,
    states: pd.DataFrame,
    mode: str = "zakamulin_indrot_paper_longshort",
) -> pd.DataFrame:
    """Build decision-date weights; AlgoResult applies the one-period execution lag."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    if not industry_excess.index.equals(states.index):
        raise ValueError("Industry and state indexes must match exactly.")

    columns = list(industry_excess.columns)
    n_assets = len(columns)
    if n_assets == 0:
        raise ValueError("Industry panel has no columns.")

    # NaN warm-up is intentional: unavailable forecasts are not flat portfolios.
    weights = pd.DataFrame(np.nan, index=industry_excess.index, columns=columns + ["CASH"])
    long_only = MODE_REGISTRY[mode]["long_only_extension"]
    values = industry_excess.to_numpy(dtype=float)

    for t in range(len(industry_excess)):
        analogues = nearest_state_indices(states, t)
        if len(analogues) == 0:
            continue
        next_month = analogues + 1
        # The exclusion boundary guarantees next_month <= t-EXCLUDE_RECENT.
        if np.any(next_month > t):
            raise AssertionError("Analogue successor return is not yet observable.")
        forecasts = np.nanmean(values[next_month, :], axis=0)
        # The paper fixes N across the selected industry universe. Do not
        # silently renormalize around a missing industry forecast.
        if not np.isfinite(forecasts).all():
            continue

        row = np.zeros(n_assets + 1, dtype=float)
        if long_only:
            positive = forecasts > 0.0
            if positive.any():
                row[np.flatnonzero(positive)] = 1.0 / int(positive.sum())
        else:
            row[:-1] = np.where(forecasts > 0.0, 1.0 / n_assets, -1.0 / n_assets)
        row[-1] = 1.0 - row[:-1].sum()
        weights.iloc[t] = row

    return weights


class ZakamulinIndustryRotationFullText(Algo):
    """Research-sandbox full-text implementation of SSRN 6792618."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = True

    def __init__(self, mode="zakamulin_indrot_paper_longshort", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_inputs():
        """Load the 1926-start French monthly panels through the cache registry.

        Monthly French files carry month-start labels. Convert them to the
        actual final trading date in each month using the daily French RF
        calendar, so signals and returns follow the repository's month-end
        convention without inventing calendar-month-end dates.
        """
        from data.ensure_cache import ensure_cache

        industry_path = ensure_cache("french_48_industry_vw.parquet")
        factor_path = ensure_cache("french_ff3_monthly.parquet")
        rf_daily_path = ensure_cache("french_rf_daily.parquet")

        industries = pd.read_parquet(industry_path).sort_index()
        factors = pd.read_parquet(factor_path).sort_index()
        daily_rf = pd.read_parquet(rf_daily_path)
        if daily_rf.empty:
            raise ValueError("french_rf_daily.parquet is empty; cannot map month-end trading dates.")

        industries.index = industries.index.to_period("M")
        factors.index = factors.index.to_period("M")
        month_end = pd.Series(daily_rf.index, index=daily_rf.index.to_period("M")).groupby(level=0).last()
        common = industries.index.intersection(factors.index).intersection(month_end.index)
        if common.empty:
            raise ValueError("French industry, FF3, and daily RF panels have no common months.")

        industries = industries.loc[common].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        factors = factors.loc[common].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        trading_dates = pd.DatetimeIndex(month_end.loc[common].to_numpy())
        industries.index = trading_dates
        factors.index = trading_dates

        valid = industries.notna().all(axis=1) & factors[["Mkt-RF", "RF"]].notna().all(axis=1)
        valid_positions = np.flatnonzero(valid.to_numpy())
        if len(valid_positions) == 0:
            raise ValueError("No complete month exists across French industry and FF3 inputs.")
        first_valid = int(valid_positions[0])
        if not valid.iloc[first_valid:].all():
            bad_date = valid.index[first_valid:][~valid.iloc[first_valid:].to_numpy()][0]
            raise ValueError(f"French input panel has a missing month after warm-up: {bad_date}.")
        industries = industries.iloc[first_valid:]
        factors = factors.iloc[first_valid:]

        market_excess = factors["Mkt-RF"].astype(float)
        rf = factors["RF"].astype(float)
        return industries, market_excess, rf

    def run_daily_direct(self, prices_daily=None):
        """Base-runner hook; this paper forms and executes signals monthly."""
        industries, market_excess, rf = self.load_inputs()
        states = market_state_features(market_excess)
        industry_excess = industries.sub(rf, axis=0)
        weights = build_decision_weights(industry_excess, states, self.mode)

        # X carries total returns. CASH is the French risk-free return. Decision
        # weights remain at date t; AlgoResult applies exactly one B.shift(1).
        relatives = 1.0 + industries
        relatives["CASH"] = 1.0 + rf
        relatives = relatives.reindex(columns=weights.columns)
        result = AlgoResult(relatives, weights)
        result.fee = COST_BPS
        result.mode = self.mode
        return result


def main():
    """Direct Spyder/script entry point; no command-line arguments required."""
    from taa_common.metrics import monthly_stats_v2

    print("Zakamulin SSRN 6792618 — 48-industry robustness universe; OOS 1990-01 through 2025-12.")
    for mode in MODE_REGISTRY:
        algo = ZakamulinIndustryRotationFullText(mode=mode)
        result = algo.run(None, log_progress=False)
        oos_equity = result.equity.loc[OOS_START:OOS_END]
        stats = monthly_stats_v2(oos_equity)
        print(
            f"{mode:42s} {stats['Start']} -> {stats['End']} "
            f"CAGR={stats['CAGR']:.2%} Vol={stats['Vol']:.2%} "
            f"Sharpe={stats['Sharpe']:.2f} MaxDD={stats['MaxDD']:.2%}"
        )

    industries, _, _ = ZakamulinIndustryRotationFullText.load_inputs()
    passive_equity = (1.0 + industries.mean(axis=1)).cumprod().loc[OOS_START:OOS_END]
    passive = monthly_stats_v2(passive_equity)
    print(
        f"{'passive_equal_weight_industries':42s} {passive['Start']} -> {passive['End']} "
        f"CAGR={passive['CAGR']:.2%} Vol={passive['Vol']:.2%} "
        f"Sharpe={passive['Sharpe']:.2f} MaxDD={passive['MaxDD']:.2%}"
    )


if __name__ == "__main__":
    main()

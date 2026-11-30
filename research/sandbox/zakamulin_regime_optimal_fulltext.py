#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026) — full-text regime-optimal allocation research sandbox.

SOURCE
  Valeriy Zakamulin (2026), "Rethinking Trend Following: Optimal
  Regime-Dependent Allocation", SSRN 6376479. Full PDF:
  docs/literature/zakamulin/zakamulin_2026_rethinking_trend_following_regime_dependent_allocation_ssrn6376479.pdf
  Exact formulas and protocol: research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Inputs: Kenneth French daily 48 value-weighted industry returns, daily Mkt-RF,
  and daily RF. Returns are compounded to actual last-trading-day month labels.
  The 48-industry aggregate is an explicitly labeled investable extension;
  it is not the paper's total-market or 18-characteristic-portfolio experiment.

ALGORITHM INTUITION
  Detect two or four market regimes from trailing cumulative market excess
  returns. In a fixed historical training window, estimate each industry's
  conditional mean excess return m_s and conditional second moment q_s in
  each regime. The paper's optimal score is m_s/q_s, not mean/std. Normalize
  each industry's regime scores by its largest positive score and floor at
  -1. Hold those regime exposures fixed throughout the OOS period. The
  investable 48-industry extension equally scales each industry's exposure
  by 1/48 and funds the residual in the French RF return.

WHEN IT WORKS
  When conditional return means and second moments are stable across the
  training and OOS regimes, and all regimes have adequate training samples.

WHEN IT DOESN'T
  Conditional estimates can be noisy, especially for rare regimes or
  industries with incomplete history. Structural breaks after the fixed
  training window can make the frozen exposures stale. This sandbox does not
  add shrinkage, rolling re-estimation, or a volatility-based fallback.

PAPER-UNIQUE ITEMS
  - Two-state labels: Bull when trailing 12-month cumulative market excess
    return is positive; Bear otherwise.
  - Four-state labels combine the sign of trailing 12-month cumulative
    excess return (slow) and the current month's market excess return (fast):
    Bull (+,+), Correction (+,-), Bear (-,-), Rebound (-,+).
  - Conditional score is m_s/q_s, q_s=E[r^2|s], with normalization by the
    largest positive score and lower clipping at -1.
  - Training estimates are frozen OOS. The U.S. market example uses
    1926-07 through 1968-12 for training and 1969-01 onward OOS.
  - This 48-industry portfolio is an investable research extension, not an
    exact reproduction of the paper's total-market or 18-portfolio results.

DRAWDOWN ANATOMY
  Not yet backtested. Do not report paper headline metrics as results for this
  48-industry extension. The main() function prints measured results when run
  locally with the required French caches.

WHERE TO FIND RESULTS
  Local output is printed by main(). No strategy performance metrics have
  been generated or independently verified yet.

MAINTENANCE NOTE
  Preserve the second-moment denominator, lagged regime-to-next-return
  conditioning, fixed training window, actual last-trading-day monthly labels,
  and one execution lag. Keep this file in research/sandbox until data parity,
  unit tests, and OOS comparisons are complete. Do not alter algo.py or result.py.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

ROOT = Path(__file__).resolve().parents[2]
INDUSTRY_PATH = ROOT / "data" / "french_48_industry_vw_daily.parquet"
MARKET_PATH = ROOT / "data" / "french_mkt_rf_daily.parquet"
RF_PATH = ROOT / "data" / "french_rf_daily.parquet"

TRAIN_START = "1926-07-01"
TRAIN_ENDS = tuple(f"{year}-12-31" for year in range(1968, 2004, 5))
OOS_END = "2025-12-31"
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "french_48_industry_vw_daily.parquet",
        "french_mkt_rf_daily.parquet",
        "french_rf_daily.parquet",
    ],
    "csv": [],
}
REGIME_NAMES = {
    2: ("Bull", "Bear"),
    4: ("Bull", "Correction", "Bear", "Rebound"),
}


def monthly_compound_daily(daily_returns: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Compound daily simple returns and label each month by its final trading day."""
    is_series = isinstance(daily_returns, pd.Series)
    frame = daily_returns.to_frame() if is_series else daily_returns.copy()
    frame = frame.sort_index().astype(float)
    periods = frame.index.to_period("M")
    last_days = frame.groupby(periods, sort=True).tail(1).index
    complete = frame.notna().groupby(periods, sort=True).all()
    monthly = (1.0 + frame).groupby(periods, sort=True).prod(min_count=1) - 1.0
    monthly = monthly.where(complete)
    monthly.index = last_days
    monthly.index.name = frame.index.name
    if is_series:
        out = monthly.iloc[:, 0]
        out.name = daily_returns.name
        return out
    return monthly


def market_regimes(market_excess: pd.Series, n_regimes: int = 2) -> pd.Series:
    """Detect paper-defined regimes using only market excess returns through t."""
    if n_regimes not in REGIME_NAMES:
        raise ValueError("n_regimes must be 2 or 4")
    r = market_excess.astype(float).sort_index()
    # The paper's trailing 12-month cumulative excess-return signal is the
    # arithmetic sum of monthly excess returns (validated against Table 2/5).
    slow = r.rolling(12, min_periods=12).sum()
    fast_positive = r > 0.0
    slow_positive = slow > 0.0
    labels = pd.Series(np.nan, index=r.index, name="regime", dtype=float)
    if n_regimes == 2:
        labels.loc[slow.notna()] = np.where(slow_positive.loc[slow.notna()], 0.0, 1.0)
        return labels
    valid = slow.notna()
    # Bull=(+,+), Correction=(+,-), Bear=(-,-), Rebound=(-,+).
    mapping = np.select(
        [
            slow_positive & fast_positive,
            slow_positive & ~fast_positive,
            ~slow_positive & ~fast_positive,
        ],
        [0.0, 1.0, 2.0],
        default=3.0,
    )
    labels.loc[valid] = mapping[valid]
    return labels


def estimate_regime_exposures(
    asset_excess_returns: pd.DataFrame,
    decision_regimes: pd.Series,
    train_start: str | pd.Timestamp = TRAIN_START,
    train_end: str | pd.Timestamp = "1968-12-31",
    n_regimes: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Estimate fixed per-asset regime weights from lagged regime/return pairs.

    Return at t is conditioned on the regime observed at t-1. The exact
    paper score is mean(excess return) / mean(squared excess return).
    """
    if n_regimes not in REGIME_NAMES:
        raise ValueError("n_regimes must be 2 or 4")
    if not asset_excess_returns.index.equals(decision_regimes.index):
        raise ValueError("Asset returns and regime labels must share an exact index.")
    prior_regime = decision_regimes.shift(1)
    start, end = pd.Timestamp(train_start), pd.Timestamp(train_end)
    train_mask = (asset_excess_returns.index >= start) & (asset_excess_returns.index <= end)
    train_mask &= prior_regime.notna().to_numpy()
    train_returns = asset_excess_returns.loc[train_mask]
    train_states = prior_regime.loc[train_mask].astype(int)

    scores = pd.DataFrame(np.nan, index=asset_excess_returns.columns, columns=range(n_regimes))
    counts = pd.DataFrame(0, index=asset_excess_returns.columns, columns=range(n_regimes), dtype=int)
    for asset in asset_excess_returns.columns:
        series = train_returns[asset]
        for state in range(n_regimes):
            sample = series.loc[train_states.eq(state)].dropna().to_numpy(dtype=float)
            counts.loc[asset, state] = len(sample)
            if len(sample) == 0:
                continue
            second_moment = float(np.mean(np.square(sample)))
            if second_moment <= 0.0 or not np.isfinite(second_moment):
                continue
            scores.loc[asset, state] = float(np.mean(sample) / second_moment)

    exposures = pd.DataFrame(np.nan, index=scores.index, columns=scores.columns)
    for asset in scores.index:
        row = scores.loc[asset]
        finite = row.dropna()
        if len(finite) != n_regimes:
            continue
        positive = finite[finite > 0.0]
        if positive.empty:
            continue
        max_positive_score = float(positive.max())
        exposures.loc[asset, finite.index] = (finite / max_positive_score).clip(lower=-1.0, upper=1.0)
    # An industry is eligible only if its full regime vector can be estimated
    # from the training window. Eligibility is determined at the cutoff, never
    # from OOS returns; counts retain the excluded assets for auditability.
    exposures = exposures.loc[exposures.notna().all(axis=1)]
    if exposures.empty:
        raise ValueError("No industries have complete regime estimates in this training window.")
    return exposures, counts


def build_oos_decision_weights(
    decision_regimes: pd.Series,
    regime_exposures: pd.DataFrame,
    train_end: str | pd.Timestamp = "1968-12-31",
    scale_by_universe: bool = True,
) -> pd.DataFrame:
    """Create decision-date weights; AlgoResult applies the single execution lag."""
    assets = list(regime_exposures.index)
    if not assets:
        raise ValueError("No asset exposures supplied.")
    n_assets = len(assets)
    columns = assets + ["CASH"]
    weights = pd.DataFrame(np.nan, index=decision_regimes.index, columns=columns)
    start_month = pd.Timestamp(train_end).to_period("M")
    eligible = decision_regimes.index.to_period("M") >= start_month
    for date, regime in decision_regimes.loc[eligible].items():
        if pd.isna(regime):
            continue
        state = int(regime)
        if state not in regime_exposures.columns:
            raise ValueError(f"Missing exposure estimates for regime {state}.")
        exposure = regime_exposures[state].reindex(assets)
        if exposure.isna().any():
            raise ValueError(f"Missing OOS regime exposure for state {state}.")
        scale = 1.0 / n_assets if scale_by_universe else 1.0
        row = exposure.to_numpy(dtype=float) * scale
        out = np.empty(n_assets + 1, dtype=float)
        out[:-1] = row
        out[-1] = 1.0 - row.sum()
        weights.loc[date] = out
    return weights


class ZakamulinRegimeOptimalFullText(Algo):
    """Fixed-training full-text regime-optimal allocation research sandbox."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, n_regimes: int = 2, train_end: str = "1968-12-31", **kwargs):
        super().__init__(**kwargs)
        if n_regimes not in REGIME_NAMES:
            raise ValueError("n_regimes must be 2 or 4")
        if pd.Timestamp(train_end) not in [pd.Timestamp(x) for x in TRAIN_ENDS]:
            raise ValueError(f"train_end must be one of {TRAIN_ENDS}")
        self.n_regimes = n_regimes
        self.train_end = train_end
        self.mode = f"zakamulin_regime_optimal_{n_regimes}state_48industry_extension_train{train_end[:4]}"

    @staticmethod
    def load_monthly_inputs() -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        for name in (
            "french_48_industry_vw_daily.parquet",
            "french_mkt_rf_daily.parquet",
            "french_rf_daily.parquet",
        ):
            ensure_cache(name)
        industries = pd.read_parquet(INDUSTRY_PATH).replace([-99.99, -999.0], np.nan) / 100.0
        market = pd.read_parquet(MARKET_PATH)["Mkt-RF"].replace([-99.99, -999.0], np.nan) / 100.0
        rf = pd.read_parquet(RF_PATH)["RF"].replace([-99.99, -999.0], np.nan) / 100.0
        industries_m = monthly_compound_daily(industries)
        market_m = monthly_compound_daily(market)
        rf_m = monthly_compound_daily(rf)
        common = industries_m.index.intersection(market_m.index).intersection(rf_m.index)
        return industries_m.loc[common], market_m.loc[common], rf_m.loc[common]

    def run_monthly_direct(self, initial_wealth: float = 1.0) -> AlgoResult:
        industries, market_excess, rf = self.load_monthly_inputs()
        common = industries.index.intersection(market_excess.index).intersection(rf.index)
        industries = industries.loc[common]
        market_excess = market_excess.loc[common]
        rf = rf.loc[common]
        end = pd.Timestamp(OOS_END)
        keep = common <= end
        industries = industries.loc[keep]
        market_excess = market_excess.loc[keep]
        rf = rf.loc[keep]
        excess = industries.sub(rf, axis=0)
        regimes = market_regimes(market_excess, self.n_regimes)
        exposures, self.training_counts = estimate_regime_exposures(
            excess, regimes, TRAIN_START, self.train_end, self.n_regimes
        )
        self.regime_exposures = exposures
        self.excluded_assets = sorted(set(excess.columns) - set(exposures.index))
        weights = build_oos_decision_weights(regimes, exposures, self.train_end, scale_by_universe=True)
        # Retain only the final training-month decision row as the equity
        # anchor; the first strategy return is the following OOS month.
        start_month = pd.Timestamp(self.train_end).to_period("M")
        keep = weights.index.to_period("M") >= start_month
        weights = weights.loc[keep]
        relatives = 1.0 + industries
        relatives["CASH"] = 1.0 + rf
        relatives = relatives.reindex(columns=weights.columns).loc[weights.index]
        result = AlgoResult(relatives, weights, initial_wealth=initial_wealth)
        result.mode = self.mode
        result.regime_exposures = exposures
        result.training_counts = self.training_counts
        return result

    def run_daily_direct(self, prices_daily=None, initial_wealth: float = 1.0) -> AlgoResult:
        """Self-loading strategy; the runner delegates here and the base lag remains intact."""
        return self.run_monthly_direct(initial_wealth=initial_wealth)


def main():
    """Spyder-friendly entry point with fixed paper training dates."""
    from taa_common.metrics import monthly_stats_v2

    benchmark_industries, _, benchmark_rf = ZakamulinRegimeOptimalFullText.load_monthly_inputs()
    benchmark_returns = benchmark_industries.mean(axis=1)
    for n_regimes in (2, 4):
        for train_end in TRAIN_ENDS:
            algo = ZakamulinRegimeOptimalFullText(n_regimes=n_regimes, train_end=train_end)
            result = algo.run(pd.DataFrame(), log_progress=False)
            train_end_period = pd.Timestamp(train_end).to_period("M")
            equity_periods = result.equity.index.to_period("M")
            baseline_mask = equity_periods >= train_end_period
            oos_equity = result.equity.loc[baseline_mask]
            oos_periods = result.r.index.to_period("M") > train_end_period
            oos_total = result.r.loc[oos_periods] - 1.0
            oos_rf = benchmark_rf.reindex(oos_total.index)
            oos_excess = oos_total - oos_rf
            stats = monthly_stats_v2(oos_equity)
            annualized_mean_excess = float(oos_excess.mean() * 12.0)
            annualized_vol = float(oos_total.std(ddof=1) * np.sqrt(12.0))
            excess_sharpe = annualized_mean_excess / annualized_vol if annualized_vol > 0 else np.nan
            oos_dates = oos_equity.index[oos_equity.index.to_period("M") > train_end_period]
            oos_start = oos_dates[0] if len(oos_dates) else oos_equity.index[-1]
            print(
                f"{algo.mode:72s} OOS {oos_start.date()} -> {stats['End']} "
                f"CAGR={stats['CAGR']:.2%} MeanExcess={annualized_mean_excess:.2%} "
                f"Vol={annualized_vol:.2%} SharpeExcess={excess_sharpe:.2f} "
                f"MaxDD={stats['MaxDD']:.2%}"
            )

            benchmark_oos = benchmark_returns.loc[benchmark_returns.index.to_period("M") > train_end_period]
            benchmark_excess = benchmark_oos - benchmark_rf.reindex(benchmark_oos.index)
            baseline_date = oos_equity.index[oos_equity.index.to_period("M") == train_end_period][-1]
            benchmark_equity = pd.concat(
                [
                    pd.Series([1.0], index=[baseline_date]),
                    (1.0 + benchmark_oos).cumprod(),
                ]
            )
            benchmark_stats = monthly_stats_v2(benchmark_equity)
            benchmark_mean_excess = float(benchmark_excess.mean() * 12.0)
            benchmark_vol = float(benchmark_oos.std(ddof=1) * np.sqrt(12.0))
            benchmark_sharpe = benchmark_mean_excess / benchmark_vol if benchmark_vol > 0 else np.nan
            print(
                f"Passive equal-weight matched-universe benchmark: "
                f"CAGR={benchmark_stats['CAGR']:.2%} "
                f"MeanExcess={benchmark_mean_excess:.2%} "
                f"Vol={benchmark_vol:.2%} "
                f"SharpeExcess={benchmark_sharpe:.2f} "
                f"MaxDD={benchmark_stats['MaxDD']:.2%}"
            )
            print(
                f"Eligible industries: {len(result.regime_exposures)}; "
                f"excluded at training cutoff: {len(algo.excluded_assets)}"
            )
            print("Training regime exposures (rows=industries, columns=regimes):")
            print(result.regime_exposures.round(3).to_string())


if __name__ == "__main__":
    main()

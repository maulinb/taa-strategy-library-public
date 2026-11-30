#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin (2026) Industry Rotation Using Market-State Similarity — full-text implementation.

SOURCE
  Valeriy Zakamulin (2026), SSRN 6792618, full 34-page PDF:
  docs/literature/zakamulin/zakamulin_2026_industry_rotation_market_state_similarity_ssrn6792618.pdf
  Exact method extracted in research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md.
  Data: Kenneth French 30 value-weighted industry monthly returns for the
  paper's baseline and 48 value-weighted industries for robustness, plus
  monthly FF3 Mkt-RF and RF. Month-start source labels are mapped to actual
  last-trading-day dates using the daily French RF calendar.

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
  Both the paper's 30-industry baseline universe and the 48-industry
  robustness universe are backtested by the French-data workflow. The
  long-short signed 1/N rule is the paper baseline; long-only is an extension.

WHERE TO FIND RESULTS
  Run main() directly from Spyder or execute the French-data backtest workflow.
  It reports 1990-01 through 2025-12 CAGR, annualized mean excess return,
  annualized volatility, excess-return Sharpe, and maximum drawdown for both
  universes, with passive equal-weight industry benchmarks.
MAINTENANCE NOTE
  Keep the state vector, sample boundaries, winsorization, neighbour count,
  excess-return forecast, equal 1/N signed weights, and single execution lag
  aligned with the full paper. Any alternative long-only rule is an extension
  and must remain labeled as such. Do not edit algo.py or result.py.
"""

from __future__ import annotations

import math
from pathlib import Path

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


def _max_drawdown_from_returns(
    returns: pd.Series,
    include_initial_capital: bool = True,
) -> tuple[float, str | None, str | None]:
    """Compute peak-to-trough drawdown from monthly returns with explicit start convention."""
    values = pd.to_numeric(returns, errors="coerce").dropna().astype(float)
    if values.empty:
        return float("nan"), None, None
    wealth = (1.0 + values).cumprod()
    if include_initial_capital:
        anchor = values.index[0] - pd.offsets.MonthEnd(1)
        wealth = pd.concat([pd.Series([1.0], index=[anchor]), wealth])
    drawdown = wealth / wealth.cummax() - 1.0
    trough = drawdown.idxmin()
    peak = wealth.loc[:trough].idxmax()
    return float(drawdown.loc[trough]), str(peak.date()), str(trough.date())


def drawdown_convention_audit(
    total_returns: pd.Series,
    risk_free_returns: pd.Series,
    result_equity: pd.Series | None = None,
) -> dict[str, float | str | None]:
    """Compare common drawdown conventions without changing the strategy."""
    total = pd.to_numeric(total_returns, errors="coerce").dropna().astype(float)
    rf = pd.to_numeric(risk_free_returns.reindex(total.index), errors="coerce")
    aligned = pd.concat([total.rename("total"), rf.rename("rf")], axis=1).dropna()
    excess = aligned["total"] - aligned["rf"]
    total_with, peak, trough = _max_drawdown_from_returns(
        aligned["total"], include_initial_capital=True
    )
    total_without, _, _ = _max_drawdown_from_returns(
        aligned["total"], include_initial_capital=False
    )
    excess_with, _, _ = _max_drawdown_from_returns(
        excess, include_initial_capital=True
    )
    excess_without, _, _ = _max_drawdown_from_returns(
        excess, include_initial_capital=False
    )
    equity_maxdd = float("nan")
    if result_equity is not None:
        equity = pd.to_numeric(result_equity, errors="coerce").dropna().astype(float)
        if len(equity) > 1:
            equity_maxdd = float((equity / equity.cummax() - 1.0).min())
    return {
        "total_with_initial_capital": total_with,
        "total_without_initial_capital": total_without,
        "excess_with_initial_capital": excess_with,
        "excess_without_initial_capital": excess_without,
        "result_equity_maxdd": equity_maxdd,
        "total_peak_date": peak,
        "total_trough_date": trough,
        "paper_reported_maxdd": -0.2092,
    }


def oos_equity_window(
    equity: pd.Series,
    oos_start: str = OOS_START,
    oos_end: str = OOS_END,
) -> pd.Series:
    """Keep the pre-OOS anchor month and clip wealth strictly at OOS_END."""
    periods = equity.index.to_period("M")
    anchor_month = pd.Timestamp(oos_start).to_period("M") - 1
    end_month = pd.Timestamp(oos_end).to_period("M")
    return equity.loc[(periods >= anchor_month) & (periods <= end_month)]



def build_oos_path_diagnostic(
    total_returns: pd.Series,
    risk_free_returns: pd.Series,
    equity_window: pd.Series,
    decision_weights: pd.DataFrame,
) -> pd.DataFrame:
    """Align OOS returns, wealth drawdown, and actually executed one-lag weights."""
    total = pd.to_numeric(total_returns, errors="coerce")
    rf = pd.to_numeric(risk_free_returns.reindex(total.index), errors="coerce")
    executed = decision_weights.shift(1).reindex(total.index)
    wealth = pd.to_numeric(equity_window, errors="coerce")
    peak = wealth.cummax()
    drawdown = (wealth / peak - 1.0).reindex(total.index)
    return pd.DataFrame(
        {
            "total_return": total,
            "risk_free_return": rf,
            "excess_return": total - rf,
            "equity": wealth.reindex(total.index),
            "drawdown": drawdown,
            "net_exposure": executed.sum(axis=1),
            "gross_exposure": executed.abs().sum(axis=1),
            "positive_industry_share": (executed > 0.0).mean(axis=1),
            "negative_industry_share": (executed < 0.0).mean(axis=1),
            "cash_residual": 1.0 - executed.sum(axis=1),
        }
    )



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
        selected_returns = values[next_month, :]
        valid_counts = np.isfinite(selected_returns).sum(axis=0)
        valid_sums = np.nansum(selected_returns, axis=0)
        forecasts = np.divide(
            valid_sums,
            valid_counts,
            out=np.full(n_assets, np.nan, dtype=float),
            where=valid_counts > 0,
        )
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


def compound_daily_returns(daily_returns: pd.DataFrame) -> pd.DataFrame:
    """Compound daily simple returns; incomplete months remain missing."""
    frame = daily_returns.sort_index().astype(float)
    periods = frame.index.to_period("M")
    complete = frame.notna().groupby(periods).all()
    monthly = (1.0 + frame).groupby(periods).prod(min_count=1) - 1.0
    monthly = monthly.where(complete)
    last_days = frame.groupby(periods, sort=True).tail(1).index
    monthly.index = last_days
    return monthly



def month_period_index(index: pd.Index) -> pd.PeriodIndex:
    """Normalize DatetimeIndex or PeriodIndex to monthly PeriodIndex."""
    if isinstance(index, pd.PeriodIndex):
        return index.asfreq("M")
    return pd.DatetimeIndex(index).to_period("M")


def align_factor_history_preserve_industries(
    industries: pd.DataFrame,
    factors: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trim only unavailable factor warm-up; preserve industry-specific history.

    French's finer industry classifications can have early missing returns in
    individual portfolios. Requiring every industry to be nonmissing in the
    same month discards decades of otherwise valid market-state history and
    delays the 40-year analogue search. The paper's per-industry analogue
    means can use each industry's available successor observations.
    """
    if not industries.index.equals(factors.index):
        raise ValueError("Industry and factor indexes must match exactly.")
    required = factors[["Mkt-RF", "RF"]]
    factor_valid = required.notna().all(axis=1)
    valid_positions = np.flatnonzero(factor_valid.to_numpy())
    if len(valid_positions) == 0:
        raise ValueError("No complete market-factor month exists.")
    first_valid = int(valid_positions[0])
    if not factor_valid.iloc[first_valid:].all():
        bad_date = factor_valid.index[first_valid:][
            ~factor_valid.iloc[first_valid:].to_numpy()
        ][0]
        raise ValueError(f"Market factors have a missing month after warm-up: {bad_date}.")
    return industries.iloc[first_valid:], factors.iloc[first_valid:]


class ZakamulinIndustryRotationFullText(Algo):
    """Research-sandbox full-text implementation of SSRN 6792618."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = True

    def __init__(self, mode="zakamulin_indrot_paper_longshort", universe="30", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        if universe not in ("30", "48"):
            raise ValueError("universe must be '30' or '48'")
        self.mode = mode
        self.universe = universe

    @staticmethod
    def load_inputs(universe="30"):
        """Load French data for the 30-industry baseline or 48-industry robustness.

        Monthly panels are labeled with the actual last trading date of each
        month. The daily RF calendar supplies that date mapping for the
        month-start monthly industry and FF3 files.
        """
        from data.ensure_cache import ensure_cache

        if universe not in ("30", "48"):
            raise ValueError("universe must be '30' or '48'")
        if universe == "30":
            industry_path = ensure_cache("french_30_industry_vw_monthly.parquet")
        else:
            industry_path = ensure_cache("french_48_industry_vw.parquet")
        industries = pd.read_parquet(industry_path).sort_index()
        industries = industries.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        industries.index = industries.index.to_period("M")

        factor_path = ensure_cache("french_ff3_monthly.parquet")
        rf_daily_path = ensure_cache("french_rf_daily.parquet")
        factors = pd.read_parquet(factor_path).sort_index()
        daily_rf = pd.read_parquet(rf_daily_path)
        if daily_rf.empty:
            raise ValueError("french_rf_daily.parquet is empty; cannot map month-end trading dates.")

        factors.index = factors.index.to_period("M")
        month_end = pd.Series(daily_rf.index, index=daily_rf.index.to_period("M")).groupby(level=0).last()
        industry_periods = month_period_index(industries.index)
        common = industry_periods.intersection(factors.index).intersection(month_end.index)
        if common.empty:
            raise ValueError("French industry, FF3, and daily RF panels have no common months.")

        industries.index = industry_periods
        industries = industries.loc[common]
        factors = factors.loc[common].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
        trading_dates = pd.DatetimeIndex(month_end.loc[common].to_numpy())
        industries.index = trading_dates
        factors.index = trading_dates

        # Keep industry-specific missing history. The 48-industry universe
        # otherwise loses early decades until every single portfolio has a
        # return in the same month, leaving too little lookback for the paper.
        industries, factors = align_factor_history_preserve_industries(
            industries, factors
        )

        market_excess = factors["Mkt-RF"].astype(float)
        rf = factors["RF"].astype(float)
        return industries, market_excess, rf

    def run_daily_direct(self, prices_daily=None):
        """Base-runner hook; this paper forms and executes signals monthly."""
        industries, market_excess, rf = self.load_inputs(self.universe)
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
        result.mode = f"{self.mode}_{self.universe}industry"
        return result


def main():
    """Direct Spyder/script entry point; no command-line arguments required."""
    from taa_common.metrics import monthly_stats_v2

    print("Zakamulin SSRN 6792618 — 30-industry paper baseline and 48-industry robustness; OOS 1990-01 through 2025-12.")
    drawdown_rows = []
    drawdown_path_frames = []
    for universe in ("30", "48"):
        for mode in MODE_REGISTRY:
            algo = ZakamulinIndustryRotationFullText(mode=mode, universe=universe)
            result = algo.run(None, log_progress=False)
            industries, _, rf = algo.load_inputs(universe)
            oos_returns = result.r.loc[OOS_START:OOS_END] - 1.0
            oos_rf = rf.reindex(oos_returns.index)
            excess_returns = oos_returns - oos_rf
            equity_window = oos_equity_window(result.equity)
            stats = monthly_stats_v2(equity_window)
            oos_start = equity_window.index[1] if len(equity_window) > 1 else equity_window.index[0]
            annualized_mean_excess = float(excess_returns.mean() * 12.0)
            annualized_vol = float(oos_returns.std(ddof=1) * np.sqrt(12.0))
            excess_sharpe = annualized_mean_excess / annualized_vol if annualized_vol > 0 else np.nan
            print(
                f"{result.mode:52s} {oos_start.date()} -> {stats['End']} "
                f"CAGR={stats['CAGR']:.2%} MeanExcess={annualized_mean_excess:.2%} "
                f"Vol={annualized_vol:.2%} SharpeExcess={excess_sharpe:.2f} "
                f"MaxDD={stats['MaxDD']:.2%}"
            )
            audit = drawdown_convention_audit(
                oos_returns, oos_rf, result_equity=equity_window
            )
            drawdown_rows.append(
                {"universe": universe, "mode": mode, **audit}
            )
            if mode == "zakamulin_indrot_paper_longshort":
                path = build_oos_path_diagnostic(
                    oos_returns,
                    oos_rf,
                    equity_window,
                    result.B.loc[:OOS_END, industries.columns],
                )
                path.insert(0, "date", path.index)
                path.insert(0, "universe", universe)
                drawdown_path_frames.append(path.reset_index(drop=True))
                executed_weights = (
                    result.B.loc[:OOS_END, industries.columns].shift(1).loc[OOS_START:OOS_END]
                )
                net_exposure = executed_weights.sum(axis=1)
                gross_exposure = executed_weights.abs().sum(axis=1)
                positive_share = (executed_weights > 0.0).mean(axis=1)
                print(
                    f"  signal diagnostics: mean_net={net_exposure.mean():.3f}, "
                    f"mean_gross={gross_exposure.mean():.3f}, "
                    f"mean_positive_industry_share={positive_share.mean():.3f}"
                )

        industries, _, rf = ZakamulinIndustryRotationFullText.load_inputs(universe)
        passive_returns = industries.mean(axis=1).loc[OOS_START:OOS_END]
        passive_excess = passive_returns - rf.reindex(passive_returns.index)
        passive_equity_all = (1.0 + industries.mean(axis=1)).cumprod()
        passive_equity = oos_equity_window(passive_equity_all)
        passive = monthly_stats_v2(passive_equity)
        passive_oos_start = passive_equity.index[1] if len(passive_equity) > 1 else passive_equity.index[0]
        passive_mean_excess = float(passive_excess.mean() * 12.0)
        passive_vol = float(passive_returns.std(ddof=1) * np.sqrt(12.0))
        passive_sharpe = passive_mean_excess / passive_vol if passive_vol > 0 else np.nan
        print(
            f"{'passive_equal_weight_' + universe + 'industries':52s} "
            f"{passive_oos_start.date()} -> {passive['End']} "
            f"CAGR={passive['CAGR']:.2%} MeanExcess={passive_mean_excess:.2%} "
            f"Vol={passive_vol:.2%} SharpeExcess={passive_sharpe:.2f} "
            f"MaxDD={passive['MaxDD']:.2%}"
        )
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(drawdown_rows).to_csv(
        results_dir / "zakamulin_6792618_drawdown_convention_audit.csv", index=False
    )
    if drawdown_path_frames:
        pd.concat(drawdown_path_frames, ignore_index=True).to_csv(
            results_dir / "zakamulin_6792618_oos_drawdown_path.csv", index=False
        )


if __name__ == "__main__":
    main()

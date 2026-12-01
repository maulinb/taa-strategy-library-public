"""Algo wrapper for Ouyang et al. (2026) unified shrinkage portfolios.

This is a sandbox portfolio-construction estimator, not a timing signal.
It follows the paper's rolling-window, next-month execution convention and
4% per-month target-volatility normalization. No production registry is modified.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from algo import Algo
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    rolling_unified_shrinkage_weights,
)
from result import AlgoResult

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "french_ouyang_2026_size_bm_100_monthly.parquet",
        "french_ouyang_2026_size_investment_100_monthly.parquet",
        "french_ff3_monthly.parquet",
    ],
    "csv": [],
}

PAPER_WINDOWS = (60, 120, 180, 240)
PAPER_MAX_WINDOW = max(PAPER_WINDOWS)
PAPER_COSTS_BPS = (0, 10, 20)
PAPER_OOS_START = "1963-07-31"
PAPER_OOS_END = "2025-12-31"
DATASETS = {
    "size_bm": "french_ouyang_2026_size_bm_100_monthly.parquet",
    "size_investment": "french_ouyang_2026_size_investment_100_monthly.parquet",
}
METHODS = (
    "mean",
    "weight",
    "covariance",
    "unified",
    "unified_raw",
    "unified_cov",
    "unified_cov_raw",
)


def _month_end(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out.index = pd.DatetimeIndex(out.index) + pd.offsets.MonthEnd(0)
    out.index.name = "Date"
    return out


def load_returns(dataset: str):
    """Return total portfolio returns, excess returns, and RF in decimals."""
    if dataset not in DATASETS:
        raise ValueError(f"dataset must be one of {sorted(DATASETS)}")
    from data.ensure_cache import ensure_cache

    path = ensure_cache(DATASETS[dataset])
    total = _month_end(pd.read_parquet(path)).astype(float)
    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    ff3 = _month_end(pd.read_parquet(ff3_path))
    if "RF" not in ff3:
        raise ValueError("French FF3 monthly panel is missing RF")
    rf = ff3["RF"].astype(float).replace([-99.99, -999.0], np.nan) / 100.0
    total = total.replace([-99.99, -999.0], np.nan)
    common = total.index.intersection(rf.dropna().index)
    total, rf = total.loc[common], rf.loc[common]
    # Preserve pre-July-1963 history for the 240-month estimation warm-up.
    # The paper's OOS reporting period begins July 1963; datasets with a later
    # archive start (notably Size/Investment) naturally begin OOS later.
    total, rf = total.loc[:PAPER_OOS_END], rf.loc[:PAPER_OOS_END]
    panel = total.join(rf.rename("RF")).dropna(how="any")
    total = panel[total.columns]
    rf = panel["RF"]
    excess = total.sub(rf, axis=0)
    if total.shape[1] != 100:
        raise ValueError(f"expected 100 French portfolios, got {total.shape[1]}")
    return total, excess, rf


def paper_turnover(total_returns, excess_returns, weights, rf):
    """Eq. (35) L1 turnover after drift in total-wealth portfolio weights."""
    aligned = weights.dropna(how="any")
    turnover = pd.Series(index=aligned.index, dtype=float, name="turnover")
    if aligned.empty:
        return turnover
    turnover.iloc[0] = float(aligned.iloc[0].abs().sum())
    for i in range(1, len(aligned)):
        date = aligned.index[i]
        prior = aligned.iloc[i - 1].to_numpy(dtype=float)
        asset_total = total_returns.loc[date].to_numpy(dtype=float)
        prior_excess = excess_returns.loc[date].to_numpy(dtype=float)
        risk_free = float(rf.loc[date])
        gross_portfolio_return = risk_free + float(prior @ prior_excess)
        denominator = 1.0 + gross_portfolio_return
        if not np.isfinite(denominator) or denominator <= 0:
            raise ValueError(f"non-positive portfolio wealth at {date}")
        drifted = prior * (1.0 + asset_total) / denominator
        turnover.iloc[i] = float(np.abs(aligned.iloc[i].to_numpy() - drifted).sum())
    return turnover


def _align_monthly_decisions_to_holding_months(values, return_index):
    """Map month-end decisions to the immediately following month-end."""
    holding_index = values.index + pd.offsets.MonthEnd(1)
    aligned = pd.Series(values.to_numpy(dtype=float), index=holding_index, name=values.name)
    return aligned.reindex(return_index).fillna(0.0)


def _apply_costs(gross_returns, turnover, cost_bps):
    if cost_bps < 0 or not np.isfinite(cost_bps):
        raise ValueError("cost_bps must be finite and non-negative")
    costs = turnover * (cost_bps / 10000.0)
    # Rebalance at decision month-end t; charge that cost to t+1's holding month.
    applied_costs = _align_monthly_decisions_to_holding_months(costs, gross_returns.index)
    net = gross_returns - applied_costs
    return net, costs


def turnover_for_holding_returns(turnover, return_index):
    """Align decision-month L1 turnover with the following holding-month return."""
    return _align_monthly_decisions_to_holding_months(
        turnover.rename("applied_turnover"), return_index
    ).rename("applied_turnover")


class OuyangUnifiedShrinkage2026(Algo):
    """Rolling monthly implementation of Ouyang et al. (2026)."""

    SELF_LOADING = True

    def __init__(
        self,
        dataset="size_bm",
        window=120,
        method="unified_cov",
        transaction_cost_bps=0.0,
        target_volatility=0.04,
        **kwargs,
    ):
        if dataset not in DATASETS:
            raise ValueError(f"Unknown dataset: {dataset}")
        if window not in PAPER_WINDOWS:
            raise ValueError(f"window must be one of {PAPER_WINDOWS}")
        if method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}")
        self.dataset = dataset
        self.window = int(window)
        self.method = method
        self.transaction_cost_bps = float(transaction_cost_bps)
        self.target_volatility = float(target_volatility)
        if self.transaction_cost_bps < 0 or not np.isfinite(self.transaction_cost_bps):
            raise ValueError("transaction_cost_bps must be finite and non-negative")
        if self.target_volatility <= 0 or not np.isfinite(self.target_volatility):
            raise ValueError("target_volatility must be positive and finite")
        super().__init__(min_history_months=PAPER_MAX_WINDOW, **kwargs)

    def run(self, price_df=None):
        total, excess, rf = load_returns(self.dataset)
        weights = rolling_unified_shrinkage_weights(
            excess,
            window=self.window,
            method=self.method,
            target_volatility=self.target_volatility,
            min_history=PAPER_MAX_WINDOW,
        )
        applied = weights.shift(1)
        gross_excess = (applied * excess).sum(axis=1, min_count=1).dropna()
        gross_excess = gross_excess.loc[PAPER_OOS_START:PAPER_OOS_END]
        gross_total = (rf.loc[gross_excess.index] + gross_excess).rename("gross_total")
        turnover = paper_turnover(total, excess, weights, rf)
        applied_turnover = turnover_for_holding_returns(turnover, gross_total.index)
        net_total, costs = _apply_costs(gross_total, turnover, self.transaction_cost_bps)
        net_total = net_total.dropna()
        net_rf = rf.loc[net_total.index]
        net_excess = net_total - net_rf

        first_signal = net_total.index.min() - pd.offsets.MonthEnd(1)
        last_oos_decision = net_total.index.max() - pd.offsets.MonthEnd(1)
        oos_decision_weights = weights.loc[first_signal:last_oos_decision]
        x_index = pd.DatetimeIndex([first_signal]).append(net_total.index)
        x_values = np.r_[1.0, 1.0 + net_total.to_numpy(dtype=float)]
        column = f"OUYANG_{self.dataset}_{self.method}_T{self.window}"
        X = pd.DataFrame({column: x_values}, index=x_index)
        B = pd.DataFrame(1.0, index=x_index, columns=[column])
        result = AlgoResult(X, B, initial_wealth=1.0)
        result.decision_weights = oos_decision_weights
        result.gross_port_ret = gross_total.loc[net_total.index]
        result.port_ret = net_total
        result.excess_ret = net_excess
        result.rf = net_rf
        result.paper_turnover = turnover.loc[first_signal:last_oos_decision]
        result.applied_turnover = applied_turnover.loc[net_total.index]
        result.transaction_costs = costs.shift(1).reindex(net_total.index).fillna(0.0)
        result.transaction_cost_bps = self.transaction_cost_bps
        result.equity_curve = (1.0 + net_total).cumprod()
        result.max_gross_exposure = float(oos_decision_weights.abs().sum(axis=1).max())
        result.max_short_weight = float((-oos_decision_weights.min(axis=1)).clip(lower=0).max())
        self._last_result = result
        return result


if __name__ == "__main__":
    from taa_common.metrics import stats_monthly_excess

    for dataset in DATASETS:
        for window in PAPER_WINDOWS:
            for method in METHODS:
                # The paper leaves mean/weight entries blank when N >= T.
                if method in {"mean", "weight"} and window <= 100:
                    continue
                for cost in PAPER_COSTS_BPS:
                    result = OuyangUnifiedShrinkage2026(
                        dataset=dataset,
                        window=window,
                        method=method,
                        transaction_cost_bps=cost,
                    ).run()
                    stats = stats_monthly_excess(result.port_ret, result.rf)
                    print(
                        f"{dataset} {method} T={window} cost={cost}bps: "
                        f"n={len(result.port_ret)} CAGR={stats['cagr']:.2%} "
                        f"Sharpe={stats['sharpe']:.3f} MaxDD={stats['maxdd']:.2%} "
                        f"turnover={result.applied_turnover.mean():.3f} "
                        f"gross={result.decision_weights.abs().sum(axis=1).mean():.2f}"
                    )

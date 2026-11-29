"""Run the Ouyang et al. (2026) U.S. 100-portfolio replication grid."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
    DATASETS,
    PAPER_COSTS_BPS,
    PAPER_OOS_END,
    PAPER_OOS_START,
    PAPER_WINDOWS,
    _apply_costs,
    load_returns,
    paper_turnover,
    turnover_for_holding_returns,
)
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    rolling_unified_shrinkage_weights,
)

METHODS = (
    "mean",
    "weight",
    "covariance",
    "unified",
    "unified_raw",
    "unified_cov",
    "unified_cov_raw",
)


def available_methods_for_window(window: int, n_assets: int = 100) -> tuple[str, ...]:
    """Return estimators feasible for N assets and the given T-month window."""
    if n_assets < 2:
        raise ValueError("n_assets must be at least 2")
    if window <= n_assets:
        return tuple(method for method in METHODS if method not in {"mean", "weight"})
    return METHODS


def rolling_equal_weight_benchmark(excess_returns, *, window, min_history, target_volatility=0.04):
    """Equal-weight risky portfolio scaled to a trailing ex-ante volatility target."""
    if min_history < window or min_history > len(excess_returns):
        raise ValueError("min_history must be between window and panel length")
    if excess_returns.isna().any().any():
        raise ValueError("excess_returns must be complete")
    n = excess_returns.shape[1]
    equal = np.full(n, 1.0 / n)
    rows = []
    for end in range(min_history - 1, len(excess_returns)):
        sample = excess_returns.iloc[end - window + 1 : end + 1]
        covariance = sample.cov().to_numpy(dtype=float)
        variance = float(equal @ covariance @ equal)
        if not np.isfinite(variance) or variance <= 0:
            raise ValueError(f"invalid equal-weight variance at {excess_returns.index[end]}")
        rows.append(equal * (target_volatility / np.sqrt(variance)))
    return pd.DataFrame(
        rows,
        index=excess_returns.index[min_history - 1 :],
        columns=excess_returns.columns,
    )


def _metrics(total_returns: pd.Series, rf: pd.Series) -> dict[str, float]:
    total_returns = total_returns.dropna()
    rf = rf.reindex(total_returns.index)
    excess = total_returns - rf
    volatility = float(total_returns.std(ddof=1) * np.sqrt(12.0))
    sharpe = float(excess.mean() / excess.std(ddof=1) * np.sqrt(12.0))
    wealth = (1.0 + total_returns).cumprod()
    drawdown = wealth / wealth.cummax() - 1.0
    cagr = float(wealth.iloc[-1] ** (12.0 / len(total_returns)) - 1.0)
    return {
        "observations": int(len(total_returns)),
        "cagr": cagr,
        "annualized_volatility": volatility,
        "annualized_sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
    }


def main(dataset_names: list[str] | None = None) -> int:
    selected_datasets = tuple(DATASETS if dataset_names is None else dataset_names)
    unknown = set(selected_datasets).difference(DATASETS)
    if unknown:
        raise ValueError(f"unknown datasets: {sorted(unknown)}")
    rows = []
    asset_counts = {}
    for dataset in selected_datasets:
        total, excess, rf = load_returns(dataset)
        asset_counts[dataset] = excess.shape[1]
        for window in PAPER_WINDOWS:
            available_methods = available_methods_for_window(window, excess.shape[1])
            candidates = {
                method: rolling_unified_shrinkage_weights(
                    excess,
                    window=window,
                    method=method,
                    target_volatility=0.04,
                    min_history=max(PAPER_WINDOWS),
                )
                for method in available_methods
            }
            candidates["naive_equal_weight"] = rolling_equal_weight_benchmark(
                excess,
                window=window,
                min_history=max(PAPER_WINDOWS),
                target_volatility=0.04,
            )
            for method, weights in candidates.items():
                applied = weights.shift(1)
                gross_excess = (applied * excess).sum(axis=1, min_count=1).dropna()
                gross_excess = gross_excess.loc[PAPER_OOS_START:PAPER_OOS_END]
                gross_total = rf.loc[gross_excess.index] + gross_excess
                turnover = paper_turnover(total, excess, weights, rf)
                applied_turnover = turnover_for_holding_returns(turnover, gross_total.index)
                first_oos_decision = gross_total.index.min() - pd.offsets.MonthEnd(1)
                last_oos_decision = gross_total.index.max() - pd.offsets.MonthEnd(1)
                oos_weights = weights.loc[first_oos_decision:last_oos_decision]
                max_short = float((-oos_weights.min(axis=1)).clip(lower=0.0).max())
                mean_gross = float(oos_weights.abs().sum(axis=1).mean())
                max_gross = float(oos_weights.abs().sum(axis=1).max())
                for cost_bps in PAPER_COSTS_BPS:
                    net, costs = _apply_costs(gross_total, turnover, cost_bps)
                    metrics = _metrics(net, rf)
                    applied_costs = costs.shift(1).reindex(net.index).fillna(0.0)
                    row = {
                        "dataset": dataset,
                        "method": method,
                        "window_months": window,
                        "cost_bps": cost_bps,
                        "oos_start": str(net.index.min().date()),
                        "oos_end": str(net.index.max().date()),
                        **metrics,
                        "mean_l1_turnover": float(applied_turnover.mean()),
                        "annual_l1_turnover": float(applied_turnover.mean() * 12.0),
                        "max_short_weight": max_short,
                        "mean_gross_exposure": mean_gross,
                        "max_gross_exposure": max_gross,
                        "total_cost_fraction": float(applied_costs.sum()),
                    }
                    rows.append(row)
                    print(
                        f"{dataset} {method} T={window} cost={cost_bps}bps "
                        f"Sharpe={metrics['annualized_sharpe']:.3f} "
                        f"CAGR={metrics['cagr']:.2%} "
                        f"MaxDD={metrics['max_drawdown']:.2%} "
                        f"maxShort={max_short:.3f} "
                        f"turnover={row['annual_l1_turnover']:.2f}",
                        flush=True,
                    )

    results = pd.DataFrame(rows)
    expected_cases = sum(
        (len([method for method in METHODS if method not in {"mean", "weight"} or window > asset_counts[_dataset]]) + 1)
        * len(PAPER_COSTS_BPS)
        for _dataset in selected_datasets
        for window in PAPER_WINDOWS
    )
    if len(results) != expected_cases:
        raise RuntimeError(f"expected {expected_cases} backtest cases, produced {len(results)}")
    output = Path(__file__).resolve().parents[1] / "hunts" / "ouyang_2026_unified_shrinkage_us_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output, index=False)
    print(f"Saved {len(results)} rows to {output}", flush=True)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        action="append",
        choices=tuple(DATASETS),
        help="Run only the named dataset; may be supplied more than once.",
    )
    args = parser.parse_args()
    raise SystemExit(main(args.dataset))

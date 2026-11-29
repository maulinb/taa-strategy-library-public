"""Run scale-relative lambda_1 endpoint sensitivity for Unified-Cov."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
    DATASETS,
    PAPER_COSTS_BPS,
    PAPER_MAX_WINDOW,
    PAPER_WINDOWS,
    _apply_costs,
    load_returns,
    paper_turnover,
    turnover_for_holding_returns,
)
from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import _metrics
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    unified_shrinkage_weights,
)

BOUND_DOMAINS = {
    "paper_default_convention": None,
    "narrow_2x_lower_0.5x_upper": (2.0, 0.5),
    "wide_0.1x_lower_10x_upper": (0.1, 10.0),
}


def _rolling_weights_and_diagnostics(excess, window, multipliers):
    weights = []
    diagnostics = []
    for end in range(PAPER_MAX_WINDOW - 1, len(excess)):
        sample = excess.iloc[end - window + 1 : end + 1]
        weight, detail = unified_shrinkage_weights(
            sample,
            method="unified_cov",
            target_volatility=0.04,
            lambda1_bound_multipliers=multipliers,
            return_diagnostics=True,
        )
        weights.append(weight)
        diagnostics.append(detail)
    index = excess.index[PAPER_MAX_WINDOW - 1 :]
    return (
        pd.DataFrame(weights, index=index, columns=excess.columns),
        pd.DataFrame(diagnostics, index=index),
    )


def main(dataset_names: list[str] | None = None) -> int:
    selected_datasets = tuple(DATASETS if dataset_names is None else dataset_names)
    unknown = set(selected_datasets).difference(DATASETS)
    if unknown:
        raise ValueError(f"unknown datasets: {sorted(unknown)}")
    rows = []
    for dataset in selected_datasets:
        total, excess, rf = load_returns(dataset)
        for window in PAPER_WINDOWS:
            for domain, multipliers in BOUND_DOMAINS.items():
                weights, diag = _rolling_weights_and_diagnostics(excess, window, multipliers)
                applied = weights.shift(1)
                gross_excess = (applied * excess).sum(axis=1, min_count=1).dropna()
                gross_total = rf.loc[gross_excess.index] + gross_excess
                turnover = paper_turnover(total, excess, weights, rf)
                applied_turnover = turnover_for_holding_returns(turnover, gross_total.index)
                first_oos_decision = gross_total.index.min() - pd.offsets.MonthEnd(1)
                last_oos_decision = gross_total.index.max() - pd.offsets.MonthEnd(1)
                oos_diag = diag.loc[first_oos_decision:last_oos_decision]
                for cost_bps in PAPER_COSTS_BPS:
                    net, costs = _apply_costs(gross_total, turnover, cost_bps)
                    metrics = _metrics(net, rf)
                    rows.append(
                        {
                            "dataset": dataset,
                            "method": "unified_cov",
                            "window_months": window,
                            "bound_domain": domain,
                            "lower_multiplier": (np.nan if multipliers is None else multipliers[0]),
                            "upper_multiplier": (np.nan if multipliers is None else multipliers[1]),
                            "cost_bps": cost_bps,
                            **metrics,
                            "lambda1_mean": float(oos_diag["lambda_1"].mean()),
                            "lambda1_median": float(oos_diag["lambda_1"].median()),
                            "lambda1_lower_hit_rate": float(oos_diag["lambda_1_at_lower_bound"].mean()),
                            "lambda1_upper_hit_rate": float(oos_diag["lambda_1_at_upper_bound"].mean()),
                            "mean_max_short_weight": float(oos_diag["max_short_weight"].mean()),
                            "mean_gross_exposure": float(oos_diag["gross_exposure"].mean()),
                            "annual_l1_turnover": float(applied_turnover.mean() * 12.0),
                            "total_cost_fraction": float(costs.shift(1).reindex(net.index).fillna(0.0).sum()),
                            "oos_start": str(net.index.min().date()),
                            "oos_end": str(net.index.max().date()),
                        }
                    )
                print(
                    f"{dataset} Unified-Cov T={window} domain={domain}: "
                    f"lambda1 median={diag['lambda_1'].median():.6g}, "
                    f"lower-hit={diag['lambda_1_at_lower_bound'].mean():.1%}, "
                    f"upper-hit={diag['lambda_1_at_upper_bound'].mean():.1%}",
                    flush=True,
                )
    results = pd.DataFrame(rows)
    expected = len(selected_datasets) * len(PAPER_WINDOWS) * len(BOUND_DOMAINS) * len(PAPER_COSTS_BPS)
    if len(results) != expected:
        raise RuntimeError(f"expected {expected} rows, produced {len(results)}")
    output = Path(__file__).resolve().parents[1] / "hunts" / "ouyang_2026_lambda_sensitivity.csv"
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

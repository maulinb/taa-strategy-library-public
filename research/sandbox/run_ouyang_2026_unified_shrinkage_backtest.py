"""Run the Ouyang et al. (2026) U.S. 100-portfolio replication grid."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
    DATASETS,
    PAPER_COSTS_BPS,
    PAPER_WINDOWS,
    _apply_costs,
    load_returns,
    paper_turnover,
)
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    rolling_unified_shrinkage_weights,
)

METHODS = ("covariance", "unified", "unified_cov")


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


def main() -> int:
    rows = []
    for dataset in DATASETS:
        total, excess, rf = load_returns(dataset)
        for window in PAPER_WINDOWS:
            for method in METHODS:
                weights = rolling_unified_shrinkage_weights(
                    excess,
                    window=window,
                    method=method,
                    target_volatility=0.04,
                    min_history=max(PAPER_WINDOWS),
                )
                applied = weights.shift(1)
                gross_excess = (applied * excess).sum(axis=1, min_count=1).dropna()
                gross_total = rf.loc[gross_excess.index] + gross_excess
                turnover = paper_turnover(total, excess, weights, rf)
                max_short = float((-weights.min(axis=1)).clip(lower=0.0).max())
                mean_gross = float(weights.abs().sum(axis=1).mean())
                max_gross = float(weights.abs().sum(axis=1).max())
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
                        "mean_l1_turnover": float(turnover.mean()),
                        "annual_l1_turnover": float(turnover.mean() * 12.0),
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
    output = (
        Path(__file__).resolve().parents[1]
        / "hunts"
        / "ouyang_2026_unified_shrinkage_us_results.csv"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output, index=False)
    print(f"Saved {len(results)} rows to {output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

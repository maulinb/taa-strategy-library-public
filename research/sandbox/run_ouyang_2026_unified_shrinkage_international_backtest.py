"""Run the Ouyang et al. (2026) international 128-portfolio replication grid."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from data.ensure_cache import ensure_cache
from research.sandbox.ouyang_2026_unified_shrinkage_algo import (
    PAPER_COSTS_BPS,
    PAPER_WINDOWS,
    _apply_costs,
    paper_turnover,
    turnover_for_holding_returns,
)
from research.sandbox.run_ouyang_2026_unified_shrinkage_backtest import (
    _metrics,
    available_methods_for_window,
    rolling_equal_weight_benchmark,
)
from research.sandbox.sandbox_strategy_ouyang_2026_unified_shrinkage import (
    rolling_unified_shrinkage_weights,
)

REGIONS = ("europe", "japan", "asia_pacific_ex_japan", "north_america")
CONSTRUCTIONS = ("size_bm_op", "size_op_inv")
FIRST_MONTH = "1990-07-31"
LAST_MONTH = "2025-12-31"


def month_end_index(index):
    """Normalize French YYYYMM timestamps (month-start) to month-end dates."""
    return pd.DatetimeIndex(index) + pd.offsets.MonthEnd(0)


def namespace_regional_panels(panels):
    """Prefix regional portfolio labels so repeated French names stay distinct."""
    namespaced = [panel.add_prefix(f"{region}__") for region, panel in zip(REGIONS, panels, strict=True)]
    combined = pd.concat(namespaced, axis=1, join="inner")
    if combined.shape[1] != 128 or not combined.columns.is_unique:
        raise ValueError("regional panels must produce 128 uniquely named portfolios")
    return combined


def load_international_returns(construction: str):
    """Load and concatenate four regional 32-portfolio panels and align RF."""
    if construction not in CONSTRUCTIONS:
        raise ValueError(f"construction must be one of {CONSTRUCTIONS}")
    panels = []
    for region in REGIONS:
        name = f"french_ouyang_2026_international_{region}_{construction}_32_monthly.parquet"
        path = ensure_cache(name)
        panel = pd.read_parquet(path).astype(float)
        if panel.shape[1] != 32:
            raise ValueError(f"{name}: expected 32 portfolios, got {panel.shape[1]}")
        if panel.index.has_duplicates or not panel.index.is_monotonic_increasing:
            raise ValueError(f"{name}: dates must be unique and increasing")
        if panel.isna().any().any():
            raise ValueError(f"{name}: panel contains missing values")
        panels.append(panel)

    total = namespace_regional_panels(panels)

    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    ff3 = pd.read_parquet(ff3_path)
    if "RF" not in ff3:
        raise ValueError("French FF3 monthly panel is missing RF")
    rf = ff3["RF"].astype(float).replace([-99.99, -999.0], np.nan) / 100.0
    # The shared FF3 parser stores monthly RF on the first calendar day;
    # the portfolio parser stores returns at month-end. Align before joining.
    rf.index = month_end_index(rf.index)
    total = total.loc[FIRST_MONTH:LAST_MONTH]
    rf = rf.loc[FIRST_MONTH:LAST_MONTH]
    common = total.index.intersection(rf.dropna().index)
    panel = total.loc[common].join(rf.rename("RF")).dropna(how="any")
    total = panel[total.columns]
    rf = panel["RF"]
    if total.empty or total.index.min() != pd.Timestamp(FIRST_MONTH):
        raise ValueError(
            f"{construction}: common sample must start {FIRST_MONTH}; "
            f"got {total.index.min() if len(total) else 'empty'}"
        )
    if total.index.max() < pd.Timestamp(LAST_MONTH):
        raise ValueError(f"{construction}: common sample ends {total.index.max()}, before required {LAST_MONTH}")
    return total, total.sub(rf, axis=0), rf


def main() -> int:
    rows = []
    for construction in CONSTRUCTIONS:
        total, excess, rf = load_international_returns(construction)
        for window in PAPER_WINDOWS:
            methods = available_methods_for_window(window, excess.shape[1])
            candidates = {
                method: rolling_unified_shrinkage_weights(
                    excess,
                    window=window,
                    method=method,
                    target_volatility=0.04,
                    min_history=max(PAPER_WINDOWS),
                )
                for method in methods
            }
            candidates["naive_equal_weight"] = rolling_equal_weight_benchmark(
                excess,
                window=window,
                min_history=max(PAPER_WINDOWS),
                target_volatility=0.04,
            )
            for method, weights in candidates.items():
                gross_excess = (weights.shift(1) * excess).sum(axis=1, min_count=1).dropna()
                gross_total = rf.loc[gross_excess.index] + gross_excess
                turnover = paper_turnover(total, excess, weights, rf)
                applied_turnover = turnover_for_holding_returns(turnover, gross_total.index)
                first_oos_decision = gross_total.index.min() - pd.offsets.MonthEnd(1)
                last_oos_decision = gross_total.index.max() - pd.offsets.MonthEnd(1)
                oos_weights = weights.loc[first_oos_decision:last_oos_decision]
                max_short = float((-oos_weights.min(axis=1)).clip(lower=0.0).max())
                for cost_bps in PAPER_COSTS_BPS:
                    net, costs = _apply_costs(gross_total, turnover, cost_bps)
                    metrics = _metrics(net, rf)
                    applied_costs = costs.shift(1).reindex(net.index).fillna(0.0)
                    row = {
                        "dataset": construction,
                        "method": method,
                        "window_months": window,
                        "cost_bps": cost_bps,
                        "oos_start": str(net.index.min().date()),
                        "oos_end": str(net.index.max().date()),
                        **metrics,
                        "mean_l1_turnover": float(applied_turnover.mean()),
                        "annual_l1_turnover": float(applied_turnover.mean() * 12.0),
                        "max_short_weight": max_short,
                        "mean_gross_exposure": float(oos_weights.abs().sum(axis=1).mean()),
                        "max_gross_exposure": float(oos_weights.abs().sum(axis=1).max()),
                        "total_cost_fraction": float(applied_costs.sum()),
                    }
                    rows.append(row)
                    print(
                        f"{construction} {method} T={window} cost={cost_bps}bps "
                        f"Sharpe={metrics['annualized_sharpe']:.3f} "
                        f"CAGR={metrics['cagr']:.2%} "
                        f"MaxDD={metrics['max_drawdown']:.2%} "
                        f"maxShort={max_short:.3f}",
                        flush=True,
                    )

    results = pd.DataFrame(rows)
    expected = sum(
        (len(available_methods_for_window(window, 128)) + 1) * len(PAPER_COSTS_BPS)
        for _ in CONSTRUCTIONS
        for window in PAPER_WINDOWS
    )
    if len(results) != expected or expected != 168:
        raise RuntimeError(f"expected {expected} international cases, produced {len(results)}")
    output = Path(__file__).resolve().parents[1] / "hunts" / "ouyang_2026_unified_shrinkage_international_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output, index=False)
    print(f"Saved {len(results)} rows to {output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

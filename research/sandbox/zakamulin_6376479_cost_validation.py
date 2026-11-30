#!/usr/bin/env python3
"""Cost-aware validation for Zakamulin (2026), SSRN 6376479.

This is an execution-cost overlay on the paper's fixed-training U.S. market
experiment. Published gross excess Sharpe remains reported separately from
net investor CAGR/Sharpe. Costs are charged on one-way risky-weight turnover.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.sandbox.zakamulin_regime_optimal_market import (  # noqa: E402
    TRAIN_ENDS,
    fit_dsm_weights,
    load_us_market_panel,
)
from research.sandbox.zakamulin_regime_optimal_fulltext import (  # noqa: E402
    estimate_regime_exposures,
    market_regimes,
)

DEFAULT_COST_BPS = (0.0, 5.0, 10.0, 25.0, 50.0)


def simulate_cost_aware(
    panel: pd.DataFrame,
    decision_regimes: pd.Series,
    decision_weights: dict[int, float],
    train_end: str | pd.Timestamp,
    cost_bps: float,
) -> dict[str, float]:
    """Simulate monthly total returns with drift-aware one-way turnover.

    The target exposure observed at month t is applied to month t+1. The
    portfolio begins the OOS window in cash; each subsequent rebalance compares
    the new target to the prior holdings after their market/RF returns drift.
    Transaction cost is deducted at the rebalance date as a fraction of
    pre-trade wealth. Cash is the residual weight (1 - risky weight).
    """
    if cost_bps < 0:
        raise ValueError("cost_bps must be non-negative")
    if not panel.index.equals(decision_regimes.index):
        raise ValueError("Panel and regime series must have identical indices.")
    required = {"market_excess", "market_total", "rf"}
    if not required.issubset(panel.columns):
        raise ValueError(f"Panel must contain {sorted(required)}")

    target = decision_regimes.shift(1).map(decision_weights)
    oos_mask = panel.index > pd.Timestamp(train_end)
    oos = panel.loc[oos_mask]
    target = target.loc[oos_mask]
    valid = target.notna() & oos[["market_excess", "market_total", "rf"]].notna().all(axis=1)
    oos = oos.loc[valid]
    target = target.loc[valid].astype(float)
    if oos.empty:
        raise ValueError("No valid OOS observations after the training cutoff.")

    cost_rate = float(cost_bps) / 10_000.0
    prior_risky = 0.0
    prior_cash = 1.0
    prior_market_total = 0.0
    prior_rf = 0.0
    prior_month_exists = False
    net_returns: list[float] = []
    gross_returns: list[float] = []
    excess_net: list[float] = []
    turnovers: list[float] = []

    for date, desired_risky in target.items():
        if prior_month_exists:
            prior_growth = prior_risky * (1.0 + prior_market_total) + prior_cash * (1.0 + prior_rf)
            if not np.isfinite(prior_growth) or prior_growth <= 0:
                raise ValueError("Portfolio wealth became non-positive before a rebalance.")
            drifted_risky = prior_risky * (1.0 + prior_market_total) / prior_growth
        else:
            drifted_risky = 0.0

        turnover = abs(float(desired_risky) - float(drifted_risky))
        row = oos.loc[date]
        gross = float(row["rf"] + desired_risky * row["market_excess"])
        net_factor = (1.0 - cost_rate * turnover) * (1.0 + gross)
        net = net_factor - 1.0
        if net_factor <= 0:
            raise ValueError("Transaction costs and returns caused portfolio ruin.")
        gross_returns.append(gross)
        net_returns.append(net)
        excess_net.append(net - float(row["rf"]))
        turnovers.append(turnover)

        prior_risky = float(desired_risky)
        prior_cash = 1.0 - prior_risky
        prior_market_total = float(row["market_total"])
        prior_rf = float(row["rf"])
        prior_month_exists = True

    gross_s = pd.Series(gross_returns, index=oos.index, dtype=float)
    net_s = pd.Series(net_returns, index=oos.index, dtype=float)
    excess_s = pd.Series(excess_net, index=oos.index, dtype=float)
    wealth = (1.0 + net_s).cumprod()
    years = len(net_s) / 12.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 and wealth.iloc[-1] > 0 else float("nan")
    net_vol = float(net_s.std(ddof=1) * np.sqrt(12.0)) if len(net_s) > 1 else float("nan")
    net_excess_vol = float(excess_s.std(ddof=1) * np.sqrt(12.0)) if len(excess_s) > 1 else float("nan")
    net_sharpe = float(excess_s.mean() * 12.0 / net_excess_vol) if net_excess_vol > 0 else float("nan")
    peak = wealth.cummax()
    max_dd = float((wealth / peak - 1.0).min())
    return {
        "observations": int(len(net_s)),
        "gross_cagr": float((1.0 + gross_s).prod() ** (12.0 / len(gross_s)) - 1.0),
        "net_cagr": cagr,
        "net_volatility": net_vol,
        "net_excess_sharpe": net_sharpe,
        "net_max_drawdown": max_dd,
        "mean_monthly_one_way_turnover": float(np.mean(turnovers)),
        "annualized_one_way_turnover": float(np.mean(turnovers) * 12.0),
        "total_cost_drag_approx": float(cost_rate * np.sum(turnovers)),
    }


def run_cost_grid(
    panel: pd.DataFrame | None = None,
    cost_bps_grid: tuple[float, ...] = DEFAULT_COST_BPS,
) -> pd.DataFrame:
    """Run all paper U.S. training cutoffs, benchmarks and cost assumptions."""
    from research.sandbox.zakamulin_regime_optimal_market import TRAIN_START, SAMPLE_END

    data = load_us_market_panel() if panel is None else panel.copy()
    data = data.sort_index().loc[TRAIN_START:SAMPLE_END]
    regimes = {n: market_regimes(data["market_excess"], n) for n in (2, 4)}
    rows: list[dict[str, object]] = []

    for n_states, benchmark_name in ((2, "TSM"), (4, "DSM")):
        for train_end in TRAIN_ENDS:
            fitted, _ = estimate_regime_exposures(
                data[["market_excess"]], regimes[n_states], TRAIN_START, train_end, n_states
            )
            opt = {int(state): float(fitted.loc["market_excess", state]) for state in range(n_states)}
            benchmark = (
                {0: 1.0, 1: -1.0}
                if n_states == 2
                else fit_dsm_weights(data["market_excess"], data["rf"], regimes[n_states], train_end)
            )
            for strategy, weights in (("OPT", opt), (benchmark_name, benchmark)):
                for cost_bps in cost_bps_grid:
                    metrics = simulate_cost_aware(data, regimes[n_states], weights, train_end, cost_bps)
                    rows.append(
                        {
                            "n_states": n_states,
                            "train_end": str(pd.Timestamp(train_end).date()),
                            "strategy": strategy,
                            "cost_bps_one_way": float(cost_bps),
                            **metrics,
                        }
                    )
    return pd.DataFrame(rows)


def main() -> None:
    results = run_cost_grid()
    out = ROOT / "research" / "sandbox" / "results"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "zakamulin_6376479_cost_validation.csv"
    results.to_csv(path, index=False)
    summary = (
        results.groupby(["n_states", "strategy", "cost_bps_one_way"])
        .agg(
            median_net_cagr=("net_cagr", "median"),
            median_net_sharpe=("net_excess_sharpe", "median"),
            median_max_drawdown=("net_max_drawdown", "median"),
            median_annual_turnover=("annualized_one_way_turnover", "median"),
        )
        .reset_index()
    )
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"Saved full cutoff-level results to {path}")


if __name__ == "__main__":
    main()

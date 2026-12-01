"""Entropy Pooling walk-forward and numerical robustness checks.

The walk-forward windows are chronological evaluation slices of one
pre-specified rolling strategy. Every rebalance uses only its trailing
lookback; no parameters are selected on the evaluation windows. Costs are
zero by default, matching the repository's research convention.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.run_entropy_pooling_backtest import _metric_block, load_prices
from research.sandbox.sandbox_strategy_entropy_pooling import (
    EntropyPooling,
    entropy_pooling_views,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "sandbox" / "results"
FOLDS = {
    "2013-2016": ("2013-01-01", "2016-12-31"),
    "2017-2019": ("2017-01-01", "2019-12-31"),
    "2020-2022": ("2020-01-01", "2022-12-31"),
    "2023-2026": ("2023-01-01", "2026-12-31"),
}


class EqualWeight(EntropyPooling):
    """Daily equal-weight reference, using the inherited Algo.run()."""

    def __init__(self):
        super().__init__(mode="ep_prior", lookback=12)
        self.min_history_months = 0

    def step(self, x, last_b, history):
        return pd.Series(1.0 / len(self.tickers), index=self.tickers)


def walk_forward() -> pd.DataFrame:
    prices = load_prices()
    factories = {
        "EW_monthly": EqualWeight,
        "EP_prior_max_sharpe": lambda: EntropyPooling(mode="ep_prior", lookback=60),
        "EP_momentum_max_sharpe": lambda: EntropyPooling(
            mode="ep_mom", lookback=60, view_strength=0.10, view_confidence=1.0
        ),
        "EP_prior_mean_cvar": lambda: EntropyPooling(
            mode="ep_prior", lookback=60, allocator="mean_cvar", risk_aversion=1.0
        ),
    }
    rows = []
    for name, factory in factories.items():
        algo = factory()
        result = algo.run(prices, log_progress=False)
        result.fee = 0.0
        returns = result.r.dropna().astype(float)
        turnover = result._to_rebalance().abs().sum(axis=1)
        for fold, (start, end) in FOLDS.items():
            sample = returns.loc[start:end]
            if len(sample) < 60:
                continue
            metrics = _metric_block(sample, turnover)
            rows.append(
                {
                    "strategy": name,
                    "fold": fold,
                    "start": str(sample.index[0].date()),
                    "end": str(sample.index[-1].date()),
                    "observations": len(sample),
                    "CAGR": metrics["CAGR"],
                    "Sharpe_rf0": metrics["Sharpe_rf0"],
                    "MaxDD": metrics["MaxDD"],
                    "annualized_one_way_turnover_proxy": metrics[
                        "annualized_one_way_turnover_proxy"
                    ],
                    "fee_bps": 0.0,
                    "lookback_months": getattr(algo, "lookback", None),
                }
            )
    return pd.DataFrame(rows)


def numerical_stress() -> pd.DataFrame:
    """Exercise larger scenario sets, collinearity, and infeasible constraints."""
    rng = np.random.default_rng(20261130)
    rows = []
    for n in (60, 250, 1000, 5000):
        base = rng.normal(size=n)
        correlated = 0.999 * base + np.sqrt(1.0 - 0.999**2) * rng.normal(size=n)
        panel = np.column_stack((base, correlated, rng.normal(size=n)))
        prior = np.full(n, 1.0 / n)
        views = np.column_stack((panel[:, 0], panel[:, 0] + panel[:, 1]))
        lower = np.array([0.35, 0.45])
        started = time.perf_counter()
        posterior, diag = entropy_pooling_views(
            views, prior=prior, lower=lower, upper=np.full(2, np.inf)
        )
        elapsed = time.perf_counter() - started
        rows.append(
            {
                "scenario_count": n,
                "view_count": 2,
                "elapsed_seconds": elapsed,
                "posterior_sum_error": abs(float(posterior.sum()) - 1.0),
                "min_probability": float(posterior.min()),
                "max_probability": float(posterior.max()),
                "effective_scenarios": float(1.0 / np.sum(posterior**2)),
                "kl_divergence": float(diag["kl_divergence"]),
                "max_view_lower_violation": float(
                    max(0.0, np.max(lower - posterior @ views))
                ),
                "success": bool(diag["success"]),
            }
        )

    # A target above the maximum attainable scenario feature is infeasible.
    infeasible_panel = np.linspace(-1.0, 1.0, 100)[:, None]
    infeasible_raised = False
    try:
        entropy_pooling_views(infeasible_panel, lower=np.array([1.01]))
    except ValueError:
        infeasible_raised = True
    rows.append(
        {
            "scenario_count": 100,
            "view_count": 1,
            "elapsed_seconds": np.nan,
            "posterior_sum_error": np.nan,
            "min_probability": np.nan,
            "max_probability": np.nan,
            "effective_scenarios": np.nan,
            "kl_divergence": np.nan,
            "max_view_lower_violation": np.nan,
            "success": infeasible_raised,
            "case": "infeasible_view_rejected",
        }
    )
    if not infeasible_raised:
        raise AssertionError("An infeasible view was not rejected")
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    wf = walk_forward()
    stress = numerical_stress()
    wf.to_csv(OUT / "entropy_pooling_walk_forward.csv", index=False)
    stress.to_csv(OUT / "entropy_pooling_numerical_stress.csv", index=False)
    report = [
        "# Entropy Pooling — walk-forward and numerical robustness",
        "",
        "Costs: 0 bps by default. The four chronological folds are evaluation slices",
        "of the same pre-specified rolling strategy; no fold is used to tune parameters.",
        "A 60-month trailing lookback is retained for the EP strategies.",
        "",
        "## Walk-forward results",
        "",
        wf.to_markdown(index=False, floatfmt=".4f"),
        "",
        "Interpret each fold independently. Short folds are not directly comparable",
        "to the full-history CAGR, and the 2020–2022 fold includes both the pandemic",
        "recovery and the 2022 rates shock.",
        "",
        "## Numerical stress results",
        "",
        stress.to_markdown(index=False, floatfmt=".6g"),
        "",
        "The synthetic stress panel includes 0.999-correlated features and up to",
        "5,000 scenarios. The infeasible-view case must be rejected explicitly.",
        "These are solver stability checks, not financial performance evidence.",
        "",
    ]
    (OUT / "entropy_pooling_robustness.md").write_text("\n".join(report), encoding="utf-8")
    print(wf.to_string(index=False))
    print(stress.to_string(index=False))
    print(f"Saved reports under {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

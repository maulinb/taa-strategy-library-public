"""Entropy Pooling multi-universe walk-forward and numerical robustness checks.

Each fold is evaluated chronologically from one pre-specified rolling strategy.
Portfolio weights drift between month-end rebalances rather than being reset daily.
The strategy may use data strictly before each decision date, including history
prior to the fold start; no fold is used to select parameters. Base costs are
zero. The asset universes are fixed ex ante from the repository's checked-in
ETF panel and are deliberately reported separately.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.run_entropy_pooling_backtest import _metric_block, rebalance_turnover_gross
from research.sandbox.sandbox_strategy_entropy_pooling import (
    EntropyPooling,
    entropy_pooling_views,
)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "research" / "sandbox" / "data"
OUT = ROOT / "research" / "sandbox" / "results"
CSV_COLUMNS = ["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]
FOLDS = {
    "2013-2016": ("2013-01-01", "2016-12-31"),
    "2017-2019": ("2017-01-01", "2019-12-31"),
    "2020-2022": ("2020-01-01", "2022-12-31"),
    "2023-2026": ("2023-01-01", "2026-12-31"),
}
UNIVERSES = {
    "core6": (
        "SPY",
        "QQQ",
        "IEF",
        "GLD",
        "DBC",
        "BIL",
    ),
    "diversified13": (
        "SPY",
        "QQQ",
        "VTI",
        "VEU",
        "VBR",
        "XLE",
        "XLF",
        "IEF",
        "TLT",
        "GLD",
        "SLV",
        "DBC",
        "BIL",
    ),
    "broad_etf17": (
        "SPY",
        "QQQ",
        "DIA",
        "MDY",
        "VTI",
        "VEU",
        "VPL",
        "VBR",
        "XLE",
        "XLF",
        "IEF",
        "TLT",
        "GLD",
        "SLV",
        "DBC",
        "BIL",
        "SHY",
    ),
}


def load_prices(tickers: tuple[str, ...]) -> pd.DataFrame:
    """Load a common adjusted-close panel for a fixed, checked-in ETF universe."""
    columns = []
    for ticker in tickers:
        path = DATA / f"acanto8a_{ticker}_daily.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing checked-in ETF history for {ticker}: {path}")
        frame = pd.read_csv(path, skiprows=3, header=None, names=CSV_COLUMNS, parse_dates=["Date"])
        close = frame.set_index("Date")["Adj Close"].rename(ticker)
        columns.append(close)
    prices = pd.concat(columns, axis=1, join="inner").dropna().sort_index()
    if prices.empty or prices.isna().any().any():
        raise ValueError(f"No complete common adjusted-close panel for {tickers}")
    return prices.astype(float)


class EqualWeight(EntropyPooling):
    """Equal-weight control with explicit daily or month-end rebalance timing."""

    def __init__(self, tickers: tuple[str, ...], *, monthly: bool):
        super().__init__(mode="ep_prior", tickers=tickers, lookback=60)
        self.monthly = monthly
        self.min_history_months = 0

    def step(self, x, last_b, history):
        if self.monthly and history.index[-1] not in self._month_ends:
            return last_b
        return pd.Series(1.0 / len(self.tickers), index=self.tickers)


def walk_forward() -> pd.DataFrame:
    rows = []
    for universe_name, tickers in UNIVERSES.items():
        prices = load_prices(tickers)
        print(
            f"{universe_name}: {len(tickers)} assets, {len(prices)} sessions, "
            f"{prices.index[0].date()} to {prices.index[-1].date()}"
        )
        factories = {
            "EW_daily": lambda tickers=tickers: EqualWeight(tickers, monthly=False),
            "EW_monthly": lambda tickers=tickers: EqualWeight(tickers, monthly=True),
            "EP_prior_max_sharpe": lambda tickers=tickers: EntropyPooling(
                mode="ep_prior", tickers=tickers, lookback=60, max_weight=0.60
            ),
            "EP_momentum_max_sharpe": lambda tickers=tickers: EntropyPooling(
                mode="ep_mom", tickers=tickers, lookback=60, max_weight=0.60, view_strength=0.10, view_confidence=1.0
            ),
            "EP_prior_mean_cvar": lambda tickers=tickers: EntropyPooling(
                mode="ep_prior", tickers=tickers, lookback=60, max_weight=0.60, allocator="mean_cvar", risk_aversion=1.0
            ),
        }
        for strategy_name, factory in factories.items():
            algo = factory()
            result = algo.run(prices, log_progress=False)
            result.fee = 0.0
            returns = result.r.dropna().astype(float)
            turnover = rebalance_turnover_gross(result)
            for fold, (start, end) in FOLDS.items():
                sample = returns.loc[start:end]
                if len(sample) < 60:
                    continue
                metrics = _metric_block(sample, turnover)
                rows.append(
                    {
                        "universe": universe_name,
                        "asset_count": len(tickers),
                        "strategy": strategy_name,
                        "fold": fold,
                        "start": str(sample.index[0].date()),
                        "end": str(sample.index[-1].date()),
                        "observations": len(sample),
                        "CAGR": metrics["CAGR"],
                        "Sharpe_rf0": metrics["Sharpe_rf0"],
                        "MaxDD": metrics["MaxDD"],
                        "annualized_one_way_turnover_proxy": metrics["annualized_one_way_turnover_proxy"],
                        "fee_bps": 0.0,
                        "lookback_months": getattr(algo, "lookback", None),
                    }
                )
    return pd.DataFrame(rows)


def numerical_stress() -> pd.DataFrame:
    """Exercise larger scenario sets, near-collinearity, and infeasible views."""
    rng = np.random.default_rng(20261130)
    rows = []
    for n in (60, 250, 1000, 5000):
        base = rng.normal(size=n)
        correlated = 0.999 * base + np.sqrt(1.0 - 0.999**2) * rng.normal(size=n)
        views = np.column_stack((base, base + correlated))
        prior = np.full(n, 1.0 / n)
        lower = np.array([0.35, 0.45])
        started = time.perf_counter()
        posterior, diag = entropy_pooling_views(views, prior=prior, lower=lower, upper=np.full(2, np.inf))
        elapsed = time.perf_counter() - started
        posterior_views = posterior @ views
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
                    max(0.0, np.max(lower - posterior_views))
                ),
                "success": bool(diag["success"]),
                "case": "near_collinear_feasible",
            }
        )

    # The target is above the largest attainable feature and must be rejected.
    infeasible_raised = False
    try:
        entropy_pooling_views(np.linspace(-1.0, 1.0, 100)[:, None], lower=np.array([1.01]))
    except ValueError:
        infeasible_raised = True
    if not infeasible_raised:
        raise AssertionError("An infeasible view was not rejected")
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
            "success": True,
            "case": "infeasible_view_rejected",
        }
    )
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    wf = walk_forward()
    stress = numerical_stress()
    wf.to_csv(OUT / "entropy_pooling_walk_forward.csv", index=False)
    stress.to_csv(OUT / "entropy_pooling_numerical_stress.csv", index=False)
    report = [
        "# Entropy Pooling — multi-universe walk-forward and numerical robustness",
        "",
        "Costs: 0 bps in the base case. Each fold is a chronological evaluation",
        "slice of the same rolling strategy. The 60-month estimation window is",
        "allowed to use pre-fold history, as it would in a live walk-forward run;",
        "no fold is used to tune parameters. Results are kept separate by universe.",
        "",
        "Universes are fixed from checked-in ETF histories: core6, diversified13,",
        "and broad_etf17. These remain selected ETF samples, not point-in-time",
        "constituent universes; survivorship and instrument-history limitations apply.",
        "",
        "## Walk-forward results",
        "",
        wf.to_markdown(index=False, floatfmt=".4f"),
        "",
        "Compare EP to both daily and monthly equal-weight controls. Fold CAGR,",
        "Sharpe, MaxDD, and turnover are calculated only on the fold's realized",
        "daily returns. Do not infer broad market alpha from this selected ETF panel.",
        "",
        "## Numerical stress results",
        "",
        stress.to_markdown(index=False, floatfmt=".6g"),
        "",
        "The synthetic solver stress includes near-collinear views and up to 5,000",
        "scenarios. An infeasible expectation bound must be rejected explicitly.",
        "These are numerical stability checks, not financial performance evidence.",
        "",
    ]
    (OUT / "entropy_pooling_robustness.md").write_text(
        "\n".join(report), encoding="utf-8"
    )
    print(wf.to_string(index=False))
    print(stress.to_string(index=False))
    print(f"Saved reports under {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

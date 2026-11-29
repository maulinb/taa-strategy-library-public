#!/usr/bin/env python3
"""Full 12-universe empirical runner for Zakamulin (2025), SSRN 5539560.

Paper strategy: 120-month rolling annualized individual Sharpe ratios,
equal-weight prior, theta=25, monthly rebalancing, July 1973-Dec 2024 OOS.
Benchmarks are implemented from the paper's stated formulas. Where the paper
does not specify a scalar, explicit defaults are exposed and documented:
mean-variance lambda=1 and VT/RRT eta=2 (lower end of its cited 2-4 range).
All baseline returns are gross of transaction costs.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "research" / "sandbox" / "results"
FF3_PATH = DATA_DIR / "french_ff3_monthly.parquet"

ROLLING_WINDOW = 120
THETA = 25.0
CALIBRATION_THETAS = (1.0, 10.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0, 110.0)
CALIBRATION_DATASETS = (
    "size_10",
    "book_to_market_10",
    "size_beme_25",
    "size_short_reversal_25",
    "size_long_reversal_25",
    "dividend_yield_10",
)
CALIBRATION_START = "1931-01-31"
CALIBRATION_END = "1963-06-30"
GLOBAL_BOOTSTRAP_REPLICATES = 5000
GLOBAL_BOOTSTRAP_SENSITIVITY_REPLICATES = 1000
GLOBAL_BOOTSTRAP_BLOCK_LENGTHS = (6, 9, 12)
GLOBAL_BOOTSTRAP_SEED = 5539560
MEAN_VARIANCE_LAMBDA = 1.0  # Paper does not report this benchmark's scalar.
VT_RRT_ETA = 2.0  # Paper cites 2-4; use the lower end without tuning to results.
OOS_START = pd.Timestamp("1973-07-31")
OOS_END = pd.Timestamp("2024-12-31")

STRATEGIES = ("Softmax", "Naive", "GMV", "VT", "RRT", "RP", "MeanVar", "MaxDiv")
PAPER_MEDIAN_SHARPE = {
    "Softmax": 0.61,
    "Naive": 0.54,
    "GMV": 0.57,
    "VT": 0.58,
    "RRT": 0.56,
    "RP": 0.55,
    "MeanVar": 0.60,
    "MaxDiv": 0.52,
}
PAPER_AVERAGE_TURNOVER_PCT = {
    "Softmax": 3.65,
    "Naive": 0.81,
    "GMV": 3.24,
    "VT": 1.46,
    "RRT": 1.01,
    "RP": 0.82,
    "MeanVar": 8.85,
    "MaxDiv": 2.70,
}


def _simplex_weights(raw: np.ndarray) -> np.ndarray:
    values = np.asarray(raw, dtype=float)
    values = np.where(np.isfinite(values), np.maximum(values, 0.0), 0.0)
    total = float(values.sum())
    if total <= 0.0:
        raise ValueError("Long-only benchmark has no positive allocation mass.")
    return values / total


def _solve_simplex(
    objective,
    gradient,
    n_assets: int,
    initial_weights: np.ndarray | None = None,
) -> np.ndarray:
    initial = (
        np.full(n_assets, 1.0 / n_assets)
        if initial_weights is None
        else _simplex_weights(np.asarray(initial_weights, dtype=float))
    )
    fit = minimize(
        objective,
        initial,
        method="SLSQP",
        jac=gradient,
        bounds=[(0.0, 1.0)] * n_assets,
        constraints=[{"type": "eq", "fun": lambda weights: float(weights.sum() - 1.0)}],
        options={"maxiter": 2000, "ftol": 1e-11},
    )
    if not fit.success or not np.isfinite(fit.x).all():
        raise RuntimeError(f"Long-only simplex optimization failed: {fit.message}")
    return _simplex_weights(fit.x)


def _weights_for_window(
    window: pd.DataFrame,
    market_window: pd.Series,
    mean_variance_lambda: float = MEAN_VARIANCE_LAMBDA,
    eta: float = VT_RRT_ETA,
    initial_weights: dict[str, np.ndarray] | None = None,
    theta: float = THETA,
) -> dict[str, np.ndarray]:
    """All eight paper strategies using only the supplied trailing window."""
    x = window.to_numpy(dtype=float)
    n_assets = x.shape[1]
    mean = x.mean(axis=0)
    covariance = np.cov(x, rowvar=False, ddof=1)
    covariance = np.atleast_2d(covariance)
    covariance = (covariance + covariance.T) / 2.0 + np.eye(n_assets) * 1e-12
    variance = np.diag(covariance).clip(min=1e-14)
    volatility = np.sqrt(variance)
    inverse_vol = _simplex_weights(1.0 / volatility)
    inverse_variance = 1.0 / variance

    market = market_window.to_numpy(dtype=float)
    market_variance = float(np.var(market, ddof=1))
    if market_variance <= 0.0:
        raise ValueError("Market excess-return variance is zero in a training window.")
    beta = np.asarray(
        [np.cov(x[:, j], market, ddof=1)[0, 1] / market_variance for j in range(n_assets)]
    )
    reward_risk = np.maximum(beta, 0.0) * inverse_variance
    if float(reward_risk.sum()) <= 0.0:
        raise ValueError("All estimated asset market betas are nonpositive.")
    vt = _simplex_weights(inverse_variance**eta)
    rrt = _simplex_weights(reward_risk**eta)

    initial_weights = initial_weights or {}
    gmv = _solve_simplex(
        lambda weights: 0.5 * float(weights @ covariance @ weights),
        lambda weights: covariance @ weights,
        n_assets,
        initial_weights.get("GMV"),
    )
    meanvar = _solve_simplex(
        lambda weights: (
            0.5 * float(weights @ covariance @ weights)
            - mean_variance_lambda * float(weights @ mean)
        ),
        lambda weights: covariance @ weights - mean_variance_lambda * mean,
        n_assets,
        initial_weights.get("MeanVar"),
    )

    def max_diversification_objective(weights: np.ndarray) -> float:
        variance_value = max(float(weights @ covariance @ weights), 1e-16)
        return -float(weights @ volatility) / np.sqrt(variance_value)

    def max_diversification_gradient(weights: np.ndarray) -> np.ndarray:
        variance_value = max(float(weights @ covariance @ weights), 1e-16)
        numerator = float(weights @ volatility)
        return (
            -volatility / np.sqrt(variance_value)
            + numerator * (covariance @ weights) / variance_value**1.5
        )

    max_div = _solve_simplex(
        max_diversification_objective,
        max_diversification_gradient,
        n_assets,
        initial_weights.get("MaxDiv"),
    )

    # Import locally so this runner remains directly executable from the repo.
    from research.sandbox.zakamulin_softmax_sharpe import softmax_sharpe_weights

    individual_sharpes = pd.Series(
        mean / volatility * np.sqrt(12.0), index=window.columns, dtype=float
    )
    softmax = softmax_sharpe_weights(individual_sharpes, theta=theta).to_numpy()
    naive = np.full(n_assets, 1.0 / n_assets)
    return {
        "Softmax": softmax,
        "Naive": naive,
        "GMV": gmv,
        "VT": vt,
        "RRT": rrt,
        "RP": inverse_vol,
        "MeanVar": meanvar,
        "MaxDiv": max_div,
    }


def build_all_decision_weights(
    excess_returns: pd.DataFrame,
    market_excess: pd.Series,
    window: int = ROLLING_WINDOW,
    theta: float = THETA,
) -> dict[str, pd.DataFrame]:
    """Create point-in-time weights; each date uses exactly its trailing window."""
    returns = excess_returns.astype(float).sort_index()
    market = market_excess.reindex(returns.index).astype(float)
    if not returns.index.equals(market.index):
        raise ValueError("Asset and market excess-return indexes must match.")
    result = {
        name: pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
        for name in STRATEGIES
    }
    previous_weights: dict[str, np.ndarray] = {}
    for end in range(window - 1, len(returns)):
        start = end - window + 1
        sample = returns.iloc[start : end + 1]
        market_sample = market.iloc[start : end + 1]
        if not sample.notna().all().all() or not market_sample.notna().all():
            continue
        weights = _weights_for_window(
            sample, market_sample, initial_weights=previous_weights, theta=theta
        )
        date = returns.index[end]
        for name, vector in weights.items():
            result[name].loc[date] = vector
        previous_weights = weights
    return result


def one_way_turnover_for_next_month(
    decision_weights: pd.DataFrame,
    total_returns: pd.DataFrame,
) -> pd.Series:
    """Turnover at t, aligned to the t+1 return that follows the rebalance."""
    decisions = decision_weights.astype(float).sort_index()
    returns = total_returns.reindex(decisions.index).astype(float)
    pretrade_weights = decisions.shift(1)
    pretrade_values = pretrade_weights * (1.0 + returns)
    portfolio_gross = pretrade_values.sum(axis=1, min_count=returns.shape[1])
    drifted = pretrade_values.div(portfolio_gross.replace(0.0, np.nan), axis=0)
    turnover_at_decision = (decisions - drifted).abs().sum(axis=1, min_count=returns.shape[1]) / 2.0
    return turnover_at_decision.shift(1).rename("one_way_turnover")


def _performance_metrics(
    strategy_excess: pd.Series,
    risk_free: pd.Series,
    turnover_for_return: pd.Series,
) -> dict[str, float | int]:
    paired = pd.concat(
        [
            strategy_excess.rename("excess"),
            risk_free.rename("rf"),
            turnover_for_return.rename("turnover"),
        ],
        axis=1,
    ).dropna(subset=["excess", "rf"])
    if len(paired) < 2:
        raise ValueError("Insufficient OOS portfolio returns.")
    total = paired["excess"] + paired["rf"]
    wealth = (1.0 + total).cumprod()
    drawdown = wealth / wealth.cummax() - 1.0
    volatility = float(paired["excess"].std(ddof=1) * np.sqrt(12.0))
    sharpe = (
        float(paired["excess"].mean() * np.sqrt(12.0) / paired["excess"].std(ddof=1))
        if paired["excess"].std(ddof=1) > 0
        else float("nan")
    )
    turnover = float(paired["turnover"].mean() * 100.0)
    cagr = float(wealth.iloc[-1] ** (12.0 / len(wealth)) - 1.0)
    return {
        "observations": int(len(paired)),
        "annualized_mean_excess": float(paired["excess"].mean() * 12.0),
        "annualized_volatility": volatility,
        "annualized_sharpe": sharpe,
        "cagr": cagr,
        "max_drawdown": float(drawdown.min()),
        "average_monthly_one_way_turnover_pct": turnover,
    }


def backtest_dataset(
    total_returns: pd.DataFrame,
    risk_free: pd.Series,
    market_excess: pd.Series,
    dataset_key: str,
    window: int = ROLLING_WINDOW,
    theta: float = THETA,
    evaluation_start: str = OOS_START,
    evaluation_end: str = OOS_END,
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Run all eight allocation rules on one monthly French universe."""
    panel = total_returns.astype(float).sort_index()
    rf = risk_free.reindex(panel.index).astype(float)
    market = market_excess.reindex(panel.index).astype(float)
    excess = panel.sub(rf, axis=0)
    decisions = build_all_decision_weights(excess, market, window=window, theta=theta)
    rows = []
    oos_mask = (panel.index >= evaluation_start) & (panel.index <= evaluation_end)
    for name in STRATEGIES:
        decision_weights = decisions[name]
        held = decision_weights.shift(1)
        portfolio_excess = (held * excess).sum(axis=1, min_count=panel.shape[1])
        turnover_for_return = one_way_turnover_for_next_month(decision_weights, panel)
        metrics = _performance_metrics(
            portfolio_excess.loc[oos_mask],
            rf.loc[oos_mask],
            turnover_for_return.loc[oos_mask],
        )
        rows.append(
            {
                "dataset": dataset_key,
                "strategy": name,
                "theta": theta if name == "Softmax" else np.nan,
                "lambda": MEAN_VARIANCE_LAMBDA if name == "MeanVar" else np.nan,
                "eta": VT_RRT_ETA if name in ("VT", "RRT") else np.nan,
                **metrics,
            }
        )
    return pd.DataFrame(rows), decisions


def load_monthly_inputs() -> tuple[dict[str, pd.DataFrame], pd.Series, pd.Series]:
    """Load all 12 exact monthly French universes and the FF3 RF/market series."""
    from data.ensure_cache import ensure_cache
    from data.pull_french_softmax_monthly import DATASETS

    ensure_cache("french_ff3_monthly.parquet")
    factors = pd.read_parquet(FF3_PATH).copy()
    factors.index = pd.to_datetime(factors.index).to_period("M").to_timestamp("M")
    factors = factors.sort_index()
    risk_free = pd.to_numeric(factors["RF"], errors="coerce") / 100.0
    market_excess = pd.to_numeric(factors["Mkt-RF"], errors="coerce") / 100.0

    panels = {}
    for key, (filename, _, n_assets, start_month) in DATASETS.items():
        frame = pd.read_parquet(DATA_DIR / filename).sort_index()
        if frame.shape[1] != n_assets:
            raise ValueError(f"{key}: expected {n_assets} assets, found {frame.shape[1]}")
        if frame.index[0].strftime("%Y%m") != start_month:
            raise ValueError(f"{key}: expected first month {start_month}, got {frame.index[0]}")
        if frame.index[-1] < OOS_END:
            raise ValueError(f"{key}: history ends at {frame.index[-1]}, before OOS end {OOS_END}")
        panels[key] = frame
    return panels, risk_free, market_excess


def build_softmax_decision_weights(
    excess_returns: pd.DataFrame,
    window: int = ROLLING_WINDOW,
    theta: float = THETA,
) -> pd.DataFrame:
    """Point-in-time softmax weights from each trailing 120-month window."""
    from research.sandbox.zakamulin_softmax_sharpe import softmax_sharpe_weights

    returns = excess_returns.astype(float).sort_index()
    result = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    for end in range(window - 1, len(returns)):
        sample = returns.iloc[end - window + 1 : end + 1]
        if not sample.notna().all().all():
            continue
        means = sample.mean(axis=0)
        volatilities = sample.std(axis=0, ddof=1).clip(lower=1e-12)
        annualized_sharpes = means / volatilities * np.sqrt(12.0)
        result.iloc[end] = softmax_sharpe_weights(
            annualized_sharpes, theta=theta
        ).to_numpy()
    return result


def backtest_softmax_calibration(
    total_returns: pd.DataFrame,
    risk_free: pd.Series,
    theta: float,
    window: int = ROLLING_WINDOW,
    evaluation_start: str = CALIBRATION_START,
    evaluation_end: str = CALIBRATION_END,
) -> dict[str, float | int]:
    """Backtest one calibration universe using only the pre-1963 sample."""
    panel = total_returns.loc[:evaluation_end].astype(float).sort_index()
    rf = risk_free.reindex(panel.index).astype(float)
    excess = panel.sub(rf, axis=0)
    decisions = build_softmax_decision_weights(excess, window=window, theta=theta)
    held = decisions.shift(1)
    portfolio_excess = (held * excess).sum(axis=1, min_count=panel.shape[1])
    turnover = one_way_turnover_for_next_month(decisions, panel)
    mask = (panel.index >= evaluation_start) & (panel.index <= evaluation_end)
    return _performance_metrics(
        portfolio_excess.loc[mask], rf.loc[mask], turnover.loc[mask]
    )


def run_theta_calibration() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Recreate the paper's separate Jan-1931--Jun-1963 theta calibration."""
    panels, risk_free, _ = load_monthly_inputs()
    results = []
    for theta in CALIBRATION_THETAS:
        for key in CALIBRATION_DATASETS:
            metrics = backtest_softmax_calibration(
                panels[key], risk_free, theta=theta
            )
            results.append({"theta": theta, "dataset": key, **metrics})
    detailed = pd.DataFrame(results)
    summary = (
        detailed.groupby("theta")
        .agg(
            average_annualized_sharpe=("annualized_sharpe", "mean"),
            median_annualized_sharpe=("annualized_sharpe", "median"),
            average_monthly_one_way_turnover_pct=(
                "average_monthly_one_way_turnover_pct",
                "mean",
            ),
            average_cagr=("cagr", "mean"),
        )
        .reset_index()
    )
    summary["paper_selected_theta"] = summary["theta"].eq(25.0)
    return detailed, summary


def run_theta_sensitivity() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Recreate Figure 1 over the full July-1973--December-2024 OOS sample."""
    panels, risk_free, _ = load_monthly_inputs()
    rows = []
    for theta in CALIBRATION_THETAS:
        for key, panel in panels.items():
            metrics = backtest_softmax_calibration(
                panel,
                risk_free,
                theta=theta,
                evaluation_start=OOS_START,
                evaluation_end=OOS_END,
            )
            rows.append({"theta": theta, "dataset": key, **metrics})
    detailed = pd.DataFrame(rows)
    summary = (
        detailed.groupby("theta")
        .agg(
            average_annualized_sharpe=("annualized_sharpe", "mean"),
            median_annualized_sharpe=("annualized_sharpe", "median"),
            average_monthly_one_way_turnover_pct=(
                "average_monthly_one_way_turnover_pct",
                "mean",
            ),
        )
        .reset_index()
    )
    summary["paper_selected_theta"] = summary["theta"].eq(25.0)
    return detailed, summary


def run_all_datasets() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    panels, risk_free, market_excess = load_monthly_inputs()
    all_rows = []
    oos_returns: dict[str, pd.DataFrame] = {}
    for key, panel in panels.items():
        rows, decisions = backtest_dataset(panel, risk_free, market_excess, key)
        all_rows.append(rows)
        rf = risk_free.reindex(panel.index).astype(float)
        excess = panel.sub(rf, axis=0)
        mask = (panel.index >= OOS_START) & (panel.index <= OOS_END)
        returns = {}
        for name in STRATEGIES:
            held = decisions[name].shift(1)
            returns[name] = (held * excess).sum(axis=1, min_count=panel.shape[1]).loc[mask]
        oos_returns[key] = pd.DataFrame(returns)
        print(f"completed {key}: {panel.shape}", flush=True)
    results = pd.concat(all_rows, ignore_index=True)
    summary = (
        results.groupby("strategy")
        .agg(
            median_sharpe=("annualized_sharpe", "median"),
            average_monthly_turnover_pct=("average_monthly_one_way_turnover_pct", "mean"),
            median_cagr=("cagr", "median"),
            median_max_drawdown=("max_drawdown", "median"),
        )
        .reset_index()
    )
    summary["paper_median_sharpe"] = summary["strategy"].map(PAPER_MEDIAN_SHARPE)
    summary["paper_average_turnover_pct"] = summary["strategy"].map(PAPER_AVERAGE_TURNOVER_PCT)
    return results, summary, oos_returns


def stationary_bootstrap_indices(
    sample_size: int,
    average_block_length: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Politis-Romano stationary bootstrap with circular continuation."""
    if sample_size < 2 or average_block_length < 1:
        raise ValueError("sample_size must be >=2 and average_block_length >=1.")
    indices = np.empty(sample_size, dtype=int)
    indices[0] = int(rng.integers(0, sample_size))
    restart_probability = 1.0 / average_block_length
    for t in range(1, sample_size):
        if rng.random() < restart_probability:
            indices[t] = int(rng.integers(0, sample_size))
        else:
            indices[t] = (indices[t - 1] + 1) % sample_size
    return indices


def _median_sharpe_differences(sample: np.ndarray) -> np.ndarray:
    """Median annualized Softmax-minus-benchmark Sharpe differences by benchmark."""
    means = sample.mean(axis=0)
    stds = sample.std(axis=0, ddof=1)
    sharpes = means / np.maximum(stds, 1e-12) * np.sqrt(12.0)
    differences = sharpes[:, [0]] - sharpes[:, 1:]
    return np.median(differences, axis=0)


def global_superiority_bootstrap(
    oos_returns: dict[str, pd.DataFrame],
    average_block_length: int,
    replicates: int = GLOBAL_BOOTSTRAP_REPLICATES,
    seed: int = GLOBAL_BOOTSTRAP_SEED,
) -> pd.DataFrame:
    """Synchronous multivariate stationary-bootstrap test from SSRN 5539560."""
    if not oos_returns:
        raise ValueError("At least one dataset of OOS returns is required.")
    dataset_keys = list(oos_returns)
    common_index = oos_returns[dataset_keys[0]].index
    for frame in oos_returns.values():
        common_index = common_index.intersection(frame.index)
    common_index = common_index.sort_values()
    if len(common_index) < 2:
        raise ValueError("Datasets do not share enough OOS months.")
    cube = np.stack(
        [
            frame.reindex(common_index)[list(STRATEGIES)].to_numpy(dtype=float)
            for frame in oos_returns.values()
        ],
        axis=1,
    )
    if not np.isfinite(cube).all():
        raise ValueError("Global bootstrap requires complete, aligned OOS excess returns.")
    observed = _median_sharpe_differences(cube)
    rng = np.random.default_rng(seed)
    bootstrap_medians = np.empty((replicates, len(STRATEGIES) - 1), dtype=float)
    for b in range(replicates):
        indices = stationary_bootstrap_indices(
            len(common_index), average_block_length, rng
        )
        bootstrap_medians[b] = _median_sharpe_differences(cube[indices])
    centered = bootstrap_medians - observed
    p_values = np.mean(centered >= observed[None, :], axis=0)
    return pd.DataFrame(
        {
            "benchmark": STRATEGIES[1:],
            "observed_median_sharpe_difference": observed,
            "p_value_one_sided_recentered": p_values,
            "datasets": len(dataset_keys),
            "observations": len(common_index),
            "average_block_length": average_block_length,
            "bootstrap_replicates": replicates,
            "seed": seed,
        }
    )


def run_global_superiority_tests(
    oos_returns: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Primary ell=T^(1/3) test plus block-length sensitivity."""
    first = next(iter(oos_returns.values()))
    sample_size = len(first.loc[OOS_START:OOS_END])
    primary_length = max(1, int(round(sample_size ** (1.0 / 3.0))))
    primary = global_superiority_bootstrap(
        oos_returns,
        average_block_length=primary_length,
        replicates=GLOBAL_BOOTSTRAP_REPLICATES,
        seed=GLOBAL_BOOTSTRAP_SEED,
    )
    sensitivity = pd.concat(
        [
            global_superiority_bootstrap(
                oos_returns,
                average_block_length=block_length,
                replicates=GLOBAL_BOOTSTRAP_SENSITIVITY_REPLICATES,
                seed=GLOBAL_BOOTSTRAP_SEED + block_length,
            ).assign(block_length_sensitivity=True)
            for block_length in GLOBAL_BOOTSTRAP_BLOCK_LENGTHS
        ],
        ignore_index=True,
    )
    primary["block_length_rule"] = "round(T^(1/3))"
    primary["block_length_sensitivity"] = False
    return primary, sensitivity

def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    calibration, calibration_summary = run_theta_calibration()
    calibration.to_csv(
        RESULTS_DIR / "zakamulin_5539560_theta_calibration.csv", index=False
    )
    calibration_summary.to_csv(
        RESULTS_DIR / "zakamulin_5539560_theta_calibration_summary.csv", index=False
    )
    sensitivity, sensitivity_summary = run_theta_sensitivity()
    sensitivity.to_csv(
        RESULTS_DIR / "zakamulin_5539560_theta_oos_sensitivity.csv", index=False
    )
    sensitivity_summary.to_csv(
        RESULTS_DIR / "zakamulin_5539560_theta_oos_sensitivity_summary.csv", index=False
    )
    print("Separate Jan 1931-Jun 1963 theta calibration on datasets 1-6")
    print(calibration_summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("Full OOS theta sensitivity for Figure 1")
    print(sensitivity_summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    results, summary, oos_returns = run_all_datasets()
    results.to_csv(RESULTS_DIR / "zakamulin_5539560_dataset_results.csv", index=False)
    summary.to_csv(RESULTS_DIR / "zakamulin_5539560_strategy_summary.csv", index=False)
    global_tests, global_sensitivity = run_global_superiority_tests(oos_returns)
    global_tests.to_csv(
        RESULTS_DIR / "zakamulin_5539560_global_superiority_tests.csv", index=False
    )
    global_sensitivity.to_csv(
        RESULTS_DIR / "zakamulin_5539560_global_superiority_sensitivity.csv", index=False
    )
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("Global stationary-bootstrap tests")
    print(global_tests.to_string(index=False, float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()

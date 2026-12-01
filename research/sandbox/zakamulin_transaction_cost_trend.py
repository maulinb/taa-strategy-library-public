#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin & Giner (2023), SSRN 4282126: transaction-cost-aware trend following.

Full-text specification: research/hunts/zakamulin_4282126_transaction_cost_optimal_trend_spec.md.
Uses the exact Ken French value-weighted bottom-size-quintile (Lo 20) daily
portfolio and daily RF. The historical optimization is intentionally labeled
in-sample because the paper selects the short SMA window on the full 1952-2021
sample. A separate chronological robustness split is reported as an extension.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SIZE_FIZ_PATH = ROOT / "data" / "french_4282126_size_vw_fiz_daily.parquet"
SIZE_EW_FIZ_PATH = ROOT / "data" / "french_4282126_size_ew_fiz_daily.parquet"
RF_FIZ_PATH = ROOT / "data" / "french_4282126_rf_fiz_daily.parquet"
SIZE_CURRENT_PATH = ROOT / "data" / "french_7116239_size_vw_daily.parquet"
SIZE_EW_CURRENT_PATH = ROOT / "data" / "french_7116239_size_ew_daily.parquet"
RF_CURRENT_PATH = ROOT / "data" / "french_rf_daily.parquet"
SAMPLE_START = "1952-01-01"
SAMPLE_END = "2021-12-31"
SLOW_WINDOW = 25
FAST_WINDOWS = tuple(range(1, 14))
COST_GRID = tuple(sorted(set(np.round(np.arange(0.0, 0.01001, 0.001), 6).tolist()) | {0.0025, 0.0065, 0.0095}))
TRADING_DAYS_PER_YEAR = 250
THEORETICAL_COST_GRID = (0.0, 0.0025, 0.01)


def sma_position(price: pd.Series, window: int) -> pd.Series:
    """Close-t signal for a price SMA of the stated window length."""
    if not isinstance(window, int) or window < 2:
        raise ValueError("window must be an integer >= 2")
    p = pd.to_numeric(price, errors="coerce").astype(float)
    average = p.rolling(window, min_periods=window).mean()
    return (p > average).astype(float).where(average.notna()).rename("position_signal")


def sma_crossover_position(price: pd.Series, fast: int, slow: int = SLOW_WINDOW) -> pd.Series:
    """Close-t signal for price SMA crossover windows (s,l), 1 <= s < l."""
    if not isinstance(fast, int) or not isinstance(slow, int) or fast < 1 or slow <= fast:
        raise ValueError("Require integer price windows with 1 <= fast < slow.")
    p = pd.to_numeric(price, errors="coerce").astype(float)
    fast_average = p.rolling(fast, min_periods=fast).mean()
    slow_average = p.rolling(slow, min_periods=slow).mean()
    return (fast_average > slow_average).astype(float).where(slow_average.notna()).rename("position_signal")


def build_price_index(total_returns: pd.Series) -> pd.Series:
    """Construct a positive total-return wealth index for the price-based rule."""
    r = pd.to_numeric(total_returns, errors="coerce").astype(float)
    if r.dropna().le(-1.0).any():
        raise ValueError("Returns must be greater than -100%.")
    price = (1.0 + r.fillna(0.0)).cumprod()
    price = price.where(r.notna())
    return price.rename("wealth_index")


def apply_position_and_costs(
    risky_total_returns: pd.Series,
    risk_free_returns: pd.Series,
    close_signal: pd.Series,
    one_way_cost: float = 0.0,
) -> pd.DataFrame:
    """Apply close-t signal to t+1 and subtract tau on each position reversal.

    The paper's Eq. (19)-(20) subtracts the one-way cost tau directly from
    the strategy return on a buy/sell reversal day. Cash trades are free;
    initial entry is not charged, matching the stationary reversal-cost setup.
    """
    if not np.isfinite(one_way_cost) or not 0.0 <= one_way_cost < 1.0:
        raise ValueError("one_way_cost must be in [0, 1).")
    risky = pd.to_numeric(risky_total_returns, errors="coerce").astype(float)
    cash = pd.to_numeric(risk_free_returns, errors="coerce").reindex(risky.index).astype(float)
    signal = pd.to_numeric(close_signal, errors="coerce").reindex(risky.index)
    held = signal.shift(1)
    gross = held * risky + (1.0 - held) * cash
    turnover = held.diff().abs().fillna(0.0)
    cost_fraction = one_way_cost * turnover
    net = gross - cost_fraction
    result = pd.DataFrame(
        {
            "position": held,
            "gross_return": gross,
            "turnover": turnover,
            "cost_fraction": cost_fraction,
            "net_return": net,
        },
        index=risky.index,
    )
    return result


def performance_stats(returns: pd.Series, rf: pd.Series) -> dict[str, float]:
    """Daily performance metrics with the paper's 250 trading days per year."""
    r = pd.to_numeric(returns, errors="coerce").dropna()
    risk_free = pd.to_numeric(rf, errors="coerce").reindex(r.index)
    if r.empty:
        raise ValueError("No valid returns to score.")
    wealth = (1.0 + r).cumprod()
    years = len(r) / TRADING_DAYS_PER_YEAR
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else np.nan
    excess = r - risk_free
    mean_return = float(r.mean() * TRADING_DAYS_PER_YEAR)
    mean_excess = float(excess.mean() * TRADING_DAYS_PER_YEAR)
    vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))
    excess_vol = float(excess.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))
    # Conventional Sharpe uses excess mean divided by total portfolio volatility.
    sharpe = float(mean_excess / vol) if vol > 0 else np.nan
    drawdown = wealth / wealth.cummax() - 1.0
    return {
        "observations": int(len(r)),
        "cagr": cagr,
        "annualized_mean_return": mean_return,
        "annualized_mean_excess": mean_excess,
        "annualized_volatility": vol,
        "annualized_excess_volatility": excess_vol,
        "excess_sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "total_return": float(wealth.iloc[-1] - 1.0),
    }


def load_daily_inputs(vintage: str = "fiz") -> tuple[pd.Series, pd.Series]:
    """Load daily Lo 20 value-weighted returns and RF from a named French vintage.

    FIZ pins the official December-2024 historical archive (CRSP Legacy
    Format); current retains the newer current-library series as a sensitivity.
    The paper result must not silently mix these vintages.
    """
    from data.ensure_cache import ensure_cache

    if vintage == "fiz":
        ensure_cache("french_4282126_size_vw_fiz_daily.parquet")
        ensure_cache("french_4282126_rf_fiz_daily.parquet")
        size_path, rf_path = SIZE_FIZ_PATH, RF_FIZ_PATH
    elif vintage == "current":
        ensure_cache("french_7116239_size_vw_daily.parquet")
        ensure_cache("french_rf_daily.parquet")
        size_path, rf_path = SIZE_CURRENT_PATH, RF_CURRENT_PATH
    else:
        raise ValueError("vintage must be 'fiz' or 'current'")

    size = pd.read_parquet(size_path)
    rf = pd.read_parquet(rf_path)
    if "Lo 20" not in size.columns:
        raise ValueError(f"Expected exact bottom-quintile 'Lo 20' column, got {list(size.columns)}")
    risky = size["Lo 20"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    risk_free = rf["RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    common = risky.index.intersection(risk_free.index)
    risky = risky.loc[common].sort_index()
    risk_free = risk_free.loc[common].sort_index()
    keep = (common >= pd.Timestamp(SAMPLE_START)) & (common <= pd.Timestamp(SAMPLE_END))
    risky = risky.loc[keep]
    risk_free = risk_free.loc[keep]
    if risky.empty or risky.index[0] > pd.Timestamp("1952-01-31"):
        raise ValueError(f"Lo 20 {vintage} daily data do not cover the paper's January 1952 start.")
    return risky, risk_free


def _daily_return_moments_from_daily(returns: pd.Series) -> dict[str, float | int | str]:
    """Annualize daily moments as in the paper's descriptive Table 1."""
    values = pd.to_numeric(returns, errors="coerce").dropna()
    if len(values) < 2:
        raise ValueError("At least two valid daily observations are required.")
    return {
        "observations": int(len(values)),
        "frequency": "daily",
        "sample_start": str(values.index[0].date()),
        "sample_end": str(values.index[-1].date()),
        "annualized_mean_return": float(values.mean() * TRADING_DAYS_PER_YEAR),
        "annualized_volatility": float(values.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)),
        "skewness": float(values.skew()),
        "excess_kurtosis": float(values.kurt()),
    }

def build_input_data_audit(
    risky_value_weighted: pd.Series,
    risk_free: pd.Series,
    vintage: str = "fiz",
) -> pd.DataFrame:
    """Compare VW/EW Lo 20 and RF moments with Table 1 for one data vintage."""
    from data.ensure_cache import ensure_cache

    if vintage == "fiz":
        ensure_cache("french_4282126_size_ew_fiz_daily.parquet")
        equal_weighted = pd.read_parquet(SIZE_EW_FIZ_PATH)
    elif vintage == "current":
        ensure_cache("french_7116239_size_ew_daily.parquet")
        equal_weighted = pd.read_parquet(SIZE_EW_CURRENT_PATH)
    else:
        raise ValueError("vintage must be 'fiz' or 'current'")
    if "Lo 20" not in equal_weighted.columns:
        raise ValueError("French EW size panel has no exact 'Lo 20' column.")
    ew = equal_weighted["Lo 20"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    common = risky_value_weighted.index.intersection(ew.index).intersection(risk_free.index)
    rows = []
    for name, series in (
        ("small_stocks_value_weighted", risky_value_weighted.loc[common]),
        ("small_stocks_equal_weighted", ew.loc[common]),
        ("risk_free", risk_free.loc[common]),
    ):
        row = {"data_vintage": vintage, "series": name, **_daily_return_moments_from_daily(series)}
        if name in ("small_stocks_value_weighted", "small_stocks_equal_weighted"):
            row.update(
                {
                    "paper_annualized_mean_return": 0.1546,
                    "paper_annualized_volatility": 0.2712,
                    "paper_skewness": 0.79,
                    "paper_excess_kurtosis": 1.54,
                }
            )
        else:
            row.update(
                {
                    "paper_annualized_mean_return": 0.0414,
                    "paper_annualized_volatility": 0.0311,
                    "paper_skewness": 0.83,
                    "paper_excess_kurtosis": 0.74,
                }
            )
        rows.append(row)
    return pd.DataFrame(rows)


def ar25_model(kappa: float = 0.35, order: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Paper AR(p) model with linearly declining coefficients (Eqs. 17-18)."""
    if order < 1 or not np.isfinite(kappa) or kappa <= 0.0:
        raise ValueError("order and trend strength must be positive.")
    scale = 2.0 * kappa / (order * (order + 1.0))
    phi = scale * np.arange(order, 0, -1, dtype=float)
    from statsmodels.tsa.arima_process import arma_acf

    acf = np.asarray(
        arma_acf(ar=np.r_[1.0, -phi], ma=np.array([1.0]), lags=order + 1),
        dtype=float,
    )
    return phi, acf


def _indicator_covariance_matrices(
    acf: np.ndarray, n: int, p: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Construct P(n,n), Q(n,n), and P(n,p) from paper Eqs. 16, 25 and 37."""
    rho = np.asarray(acf, dtype=float)
    if n < 1 or p < 1 or len(rho) < max(n, p) + 1:
        raise ValueError("ACF does not cover the requested indicator and AR orders.")
    p_nn = np.fromfunction(
        lambda i, j: rho[np.abs(i - j).astype(int)], (n, n), dtype=int
    )
    q_nn = np.fromfunction(
        lambda i, j: rho[np.abs(i - j - 1).astype(int)], (n, n), dtype=int
    )
    p_np = np.fromfunction(
        lambda i, j: rho[np.abs(i - j).astype(int)], (n, p), dtype=int
    )
    return p_nn, q_nn, p_np


def theoretical_trend_metrics(
    weights: np.ndarray,
    phi: np.ndarray,
    acf: np.ndarray,
    tau: float,
    annual_mean: float = 0.155,
    annual_volatility: float = 0.27,
    annual_risk_free: float = 0.04,
) -> dict[str, float]:
    """Paper Eqs. 13-16, 21-26 and 36-45 (Cov(R,TC) approximated as zero)."""
    theta = np.asarray(weights, dtype=float)
    ar = np.asarray(phi, dtype=float)
    n, p = len(theta), len(ar)
    if not np.isfinite(theta).all() or not np.isclose(theta.sum(), 1.0, atol=1e-7):
        raise ValueError("Theoretical weights must be finite and sum to one.")
    if not 0.0 <= tau < 1.0:
        raise ValueError("tau must be in [0, 1).")
    p_nn, q_nn, p_np = _indicator_covariance_matrices(acf, n, p)
    mu = annual_mean / TRADING_DAYS_PER_YEAR
    sigma = annual_volatility / np.sqrt(TRADING_DAYS_PER_YEAR)
    rf = annual_risk_free / TRADING_DAYS_PER_YEAR
    p_var = float(theta @ p_nn @ theta)
    if p_var <= 0.0:
        raise ValueError("Indicator variance must be positive.")
    m = mu * float(theta.sum())
    v = sigma * np.sqrt(p_var)
    gamma1 = float(theta @ q_nn @ theta / p_var)
    gamma1 = float(np.clip(gamma1, -1.0, 1.0))
    correlation = float(theta @ p_np @ ar / np.sqrt(p_var))
    d = -m / v
    g = sigma * correlation * float(norm.pdf(d))
    cdf_down = float(norm.cdf(-d))
    cdf_up = float(norm.cdf(d))
    mean_no_cost = (mu - rf) * cdf_down + rf + g
    variance_no_cost = (
        (mu**2 + sigma**2) * cdf_down
        + g * (2.0 * mu + sigma * correlation * d)
        + rf**2 * cdf_up
        - mean_no_cost**2
    )
    p_reversal = float(0.5 - np.arcsin(gamma1) / np.pi)
    expected_cost = tau * p_reversal
    variance_cost = tau**2 * p_reversal * (1.0 - p_reversal)
    mean_with_cost = mean_no_cost - expected_cost
    variance_with_cost = variance_no_cost + variance_cost
    sharpe = (
        (mean_with_cost - rf) / np.sqrt(variance_with_cost)
        if variance_with_cost > 0.0
        else float("nan")
    )
    return {
        "expected_return_no_cost": float(mean_no_cost * TRADING_DAYS_PER_YEAR),
        "variance_no_cost_annualized": float(variance_no_cost * TRADING_DAYS_PER_YEAR),
        "indicator_autocorrelation": gamma1,
        "return_indicator_correlation": correlation,
        "reversal_probability": p_reversal,
        "expected_cost_annualized": float(expected_cost * TRADING_DAYS_PER_YEAR),
        "variance_cost_annualized": float(variance_cost * TRADING_DAYS_PER_YEAR),
        "expected_return_after_cost_annualized": float(mean_with_cost * TRADING_DAYS_PER_YEAR),
        "sharpe_after_cost": float(sharpe * np.sqrt(TRADING_DAYS_PER_YEAR)),
    }


def smac_return_weights(fast: int, slow: int = 25) -> np.ndarray:
    """Return weights for price-window SMAC(s,l), using n-1 return lags.

    A standard price SMA(n), which includes today's price, corresponds to
    the paper's I_SMA(n-1) return indicator. Hence SMAC(1,25) is exactly
    the 25-day SMA rule and uses 24 return lags.
    """
    if not 1 <= fast < slow:
        raise ValueError("Require 1 <= fast < slow.")
    n_slow = slow - 1
    n_fast = fast - 1
    lags = np.arange(n_slow, dtype=float)
    weights = (n_slow - lags) / (n_slow + 1.0)
    if n_fast > 0:
        weights[:n_fast] -= (n_fast - lags[:n_fast]) / (n_fast + 1.0)
    return weights / weights.sum()


def theoretical_smac_grid(
    costs: tuple[float, ...] = THEORETICAL_COST_GRID,
) -> pd.DataFrame:
    """Fast paper optimization: choose price window s=1..13 by theoretical Sharpe."""
    phi, acf = ar25_model()
    rows = []
    for tau in costs:
        candidates = []
        for fast in range(1, 14):
            metrics = theoretical_trend_metrics(
                smac_return_weights(fast, 25), phi, acf, tau
            )
            candidates.append((metrics["sharpe_after_cost"], fast, metrics))
        _, selected, _ = max(candidates, key=lambda item: item[0])
        for _, fast, metrics in candidates:
            rows.append(
                {
                    "cost": tau,
                    "fast_price_window": fast,
                    "is_optimal": fast == selected,
                    **metrics,
                }
            )
    return pd.DataFrame(rows)


def optimize_theoretical_weights(
    tau: float,
    objective: str = "sharpe",
    order: int = 25,
) -> tuple[np.ndarray, dict[str, float]]:
    """Direct constrained optimizer for paper Eqs. (46)-(47)."""
    if objective not in {"sharpe", "expected_return"}:
        raise ValueError("objective must be 'sharpe' or 'expected_return'.")
    phi, acf = ar25_model(order=order)
    starts = [
        phi / phi.sum(),
        np.sin(np.pi * np.arange(1, order + 1) / (order + 1)),
        np.pad(smac_return_weights(order // 2, order), (0, 1)),
        np.pad(smac_return_weights(1, order), (0, 1)),
    ]
    starts = [np.asarray(x, dtype=float) / np.sum(x) for x in starts]
    best = None
    for initial in starts:
        def loss(theta: np.ndarray) -> float:
            try:
                metrics = theoretical_trend_metrics(theta, phi, acf, tau)
            except (ValueError, FloatingPointError):
                return 1e6
            score = (
                metrics["sharpe_after_cost"]
                if objective == "sharpe"
                else metrics["expected_return_after_cost_annualized"]
            )
            return -score if np.isfinite(score) else 1e6

        fit = minimize(
            loss,
            initial,
            method="SLSQP",
            constraints=[{"type": "eq", "fun": lambda theta: float(theta.sum() - 1.0)}],
            options={"maxiter": 3000, "ftol": 1e-12},
        )
        if fit.success and (best is None or fit.fun < best.fun):
            best = fit
    if best is None:
        raise RuntimeError("Paper's direct AR(25) weight optimization did not converge.")
    weights = np.asarray(best.x, dtype=float)
    return weights, theoretical_trend_metrics(weights, phi, acf, tau)


def theoretical_direct_optimization_grid() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return direct-optimum weights and metrics for paper costs 0%, 0.25%, 1%."""
    weight_rows = []
    metric_rows = []
    for tau in THEORETICAL_COST_GRID:
        for objective in ("expected_return", "sharpe"):
            weights, metrics = optimize_theoretical_weights(tau, objective)
            metric_rows.append({"cost": tau, "objective": objective, **metrics})
            for lag, weight in enumerate(weights):
                weight_rows.append(
                    {"cost": tau, "objective": objective, "lag": lag, "weight": float(weight)}
                )
    return pd.DataFrame(metric_rows), pd.DataFrame(weight_rows)


def run_backtest_grid(
    risky: pd.Series,
    rf: pd.Series,
    costs: tuple[float, ...] = COST_GRID,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report the paper's full-sample search and a separate chronological holdout."""
    price = build_price_index(risky)
    signals = {
        "buy_hold": pd.Series(1.0, index=risky.index),
        "sma_25": sma_position(price, SLOW_WINDOW),
    }
    for fast in FAST_WINDOWS:
        signals[f"sma_crossover_{fast}_25"] = sma_crossover_position(price, fast, SLOW_WINDOW)

    full_rows = []
    holdout_rows = []
    train_end = pd.Timestamp("1986-12-31")
    test_start = pd.Timestamp("1987-01-01")
    for tau in costs:
        full_candidates = []
        training_candidates = []
        for fast in FAST_WINDOWS:
            result = apply_position_and_costs(
                risky, rf, signals[f"sma_crossover_{fast}_25"], tau
            )
            full_stats = performance_stats(result["net_return"], rf)
            full_candidates.append((full_stats["excess_sharpe"], fast))

            training = result.loc[:train_end, "net_return"]
            training_stats = performance_stats(training, rf.reindex(training.index))
            training_candidates.append((training_stats["excess_sharpe"], fast))

        # Paper-style historical optimization: select s in 1..13 on the
        # entire 1952-2021 sample, then report the full-sample result.
        selected_full_fast = max(full_candidates, key=lambda item: item[0])[1]
        full_names = [
            "buy_hold",
            "sma_25",
            f"sma_crossover_{selected_full_fast}_25",
        ]
        for name in full_names:
            result = apply_position_and_costs(risky, rf, signals[name], tau)
            stats = performance_stats(result["net_return"], rf)
            full_rows.append(
                {
                    "cost": tau,
                    "strategy": name,
                    "selected_fast_window": (
                        selected_full_fast if name.startswith("sma_crossover") else np.nan
                    ),
                    "selection_sample": (
                        "full_1952_2021" if name.startswith("sma_crossover") else "not_applicable"
                    ),
                    **stats,
                    "average_daily_turnover": float(result["turnover"].mean()),
                    "cumulative_cost_drag": float(result["cost_fraction"].sum()),
                }
            )

        # Separate chronological robustness: choose s on 1952-1986 only,
        # freeze it, and evaluate 1987-2021 without re-optimizing.
        selected_training_fast = max(training_candidates, key=lambda item: item[0])[1]
        holdout = apply_position_and_costs(
            risky, rf, signals[f"sma_crossover_{selected_training_fast}_25"], tau
        ).loc[test_start:]
        holdout_rows.append(
            {
                "cost": tau,
                "strategy": "chronological_holdout_crossover",
                "training_selected_fast_window": selected_training_fast,
                "selection_sample": "1952_1986",
                **performance_stats(holdout["net_return"], rf.loc[holdout.index]),
                "average_daily_turnover": float(holdout["turnover"].mean()),
                "cumulative_cost_drag": float(holdout["cost_fraction"].sum()),
            }
        )
    return pd.DataFrame(full_rows), pd.DataFrame(holdout_rows)


def main() -> None:
    out_dir = ROOT / "research" / "sandbox" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    full_frames = []
    holdout_frames = []
    audit_frames = []
    for vintage in ("fiz", "current"):
        risky, rf = load_daily_inputs(vintage=vintage)
        full, holdout = run_backtest_grid(risky, rf)
        full.insert(0, "data_vintage", vintage)
        holdout.insert(0, "data_vintage", vintage)
        full_frames.append(full)
        holdout_frames.append(holdout)
        audit_frames.append(build_input_data_audit(risky, rf, vintage=vintage))
        print(
            f"Lo 20 / RF ({vintage}): {risky.index[0].date()} -> "
            f"{risky.index[-1].date()}, {len(risky)} daily observations"
        )
    full_all = pd.concat(full_frames, ignore_index=True)
    holdout_all = pd.concat(holdout_frames, ignore_index=True)
    input_audit = pd.concat(audit_frames, ignore_index=True)
    full_all.to_csv(out_dir / "zakamulin_4282126_full_sample.csv", index=False)
    holdout_all.to_csv(out_dir / "zakamulin_4282126_holdout.csv", index=False)
    theory_smac = theoretical_smac_grid()
    theory_smac.to_csv(out_dir / "zakamulin_4282126_theoretical_smac_grid.csv", index=False)
    theory_metrics, theory_weights = theoretical_direct_optimization_grid()
    theory_metrics.to_csv(out_dir / "zakamulin_4282126_theoretical_direct_metrics.csv", index=False)
    theory_weights.to_csv(out_dir / "zakamulin_4282126_theoretical_direct_weights.csv", index=False)
    input_audit.to_csv(out_dir / "zakamulin_4282126_input_data_audit.csv", index=False)
    print("INPUT SOURCE PARITY (paper Table 1 vs French VW/EW blocks)")
    print(input_audit.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("FULL-SAMPLE PAPER-STYLE SEARCH (in-sample s selection)")
    print(full_all.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("CHRONOLOGICAL ROBUSTNESS (s selected on 1952-1986, held 1987-2021)")
    print(holdout_all.to_string(index=False, float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()

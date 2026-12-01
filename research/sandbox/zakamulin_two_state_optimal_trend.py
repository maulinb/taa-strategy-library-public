#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin & Giner (2023), SSRN 4217513: two-state optimal trend weights.

This module reproduces the paper's theoretical MSM / ESMSM construction and
the numerical Sharpe / CAPM-alpha weight optimization. It deliberately does
not claim the international empirical replication: the paper's U.S. training
sample starts in 1875 and the repository still needs the Schwert 1875-1925
monthly return and historical risk-free inputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


@dataclass(frozen=True)
class RegimeParameters:
    annual_bull_mean: float = 0.25
    annual_bear_mean: float = -0.25
    annual_state_volatility: float = 0.18
    annual_risk_free: float = 0.04
    mean_bull_duration_months: float = 28.0
    mean_bear_duration_months: float = 14.0
    annual_bull_volatility: float | None = None
    annual_bear_volatility: float | None = None

# Empirical US calibration from Tables 2 and 3 (1875-1974). For NB(4),
# the MLE mean duration is q/p; state-specific volatilities are retained
# rather than averaged into one artificial common volatility.
PAPER_EMPIRICAL_NB4_PARAMETERS = RegimeParameters(
    annual_bull_mean=0.2511,
    annual_bear_mean=-0.2400,
    annual_state_volatility=0.18,
    annual_risk_free=0.0414,
    mean_bull_duration_months=4.0 / 0.143,
    mean_bear_duration_months=4.0 / 0.192,
    annual_bull_volatility=0.1627,
    annual_bear_volatility=0.1786,
)


def expanded_state_transition_matrix(
    q: int,
    s: int | None = None,
    mean_bull_duration: float = 28.0,
    mean_bear_duration: float = 14.0,
) -> np.ndarray:
    """Build the paper's ESMSM transition matrix with NB(q) and NB(s) durations."""
    s = q if s is None else s
    if not isinstance(q, int) or not isinstance(s, int) or q < 1 or s < 1:
        raise ValueError("q and s must be positive integers.")
    if mean_bull_duration <= 0.0 or mean_bear_duration <= 0.0:
        raise ValueError("Mean state durations must be positive.")
    alpha = 1.0 / float(mean_bull_duration)
    beta = 1.0 / float(mean_bear_duration)
    if q * alpha >= 1.0 or s * beta >= 1.0:
        raise ValueError("Require q / mean_bull_duration < 1 and s / mean_bear_duration < 1.")

    n = q + s
    matrix = np.zeros((n, n), dtype=float)
    for i in range(q):
        matrix[i, i] = 1.0 - q * alpha
        matrix[i, i + 1 if i + 1 < q else q] = q * alpha
    for j in range(s):
        row = q + j
        matrix[row, row] = 1.0 - s * beta
        matrix[row, row + 1 if j + 1 < s else 0] = s * beta
    return matrix


def stationary_distribution(transition: np.ndarray) -> np.ndarray:
    """Return the normalized stationary distribution of a row-stochastic matrix."""
    p = np.asarray(transition, dtype=float)
    if p.ndim != 2 or p.shape[0] != p.shape[1]:
        raise ValueError("Transition matrix must be square.")
    if not np.allclose(p.sum(axis=1), 1.0, atol=1e-10):
        raise ValueError("Transition matrix rows must sum to one.")
    values, vectors = np.linalg.eig(p.T)
    index = int(np.argmin(np.abs(values - 1.0)))
    vector = np.real(vectors[:, index])
    if vector.sum() < 0.0:
        vector = -vector
    vector = np.maximum(vector, 0.0)
    return vector / vector.sum()


def macro_transition_probabilities(
    transition: np.ndarray, q: int, s: int, lag: int
) -> tuple[float, float]:
    """Compute p_AB(k), p_BA(k) using the paper's average block probabilities."""
    if lag < 1:
        raise ValueError("lag must be >= 1.")
    p = np.linalg.matrix_power(np.asarray(transition, dtype=float), lag)
    p_ab = float(p[:q, q:].sum() / q)
    p_ba = float(p[q:, :q].sum() / s)
    return p_ab, p_ba


def regime_return_autocorrelations(
    q: int,
    s: int | None = None,
    n_lags: int = 100,
    parameters: RegimeParameters = RegimeParameters(),
) -> tuple[np.ndarray, np.ndarray]:
    """Return rho[0..n_lags] and the transition matrix implied by the paper."""
    s = q if s is None else s
    if n_lags < 1:
        raise ValueError("n_lags must be >= 1.")
    p = expanded_state_transition_matrix(
        q, s,
        parameters.mean_bull_duration_months,
        parameters.mean_bear_duration_months,
    )
    stationary = stationary_distribution(p)
    pi_a = float(stationary[:q].sum())
    pi_b = float(stationary[q:].sum())
    mu_a = parameters.annual_bull_mean / 12.0
    mu_b = parameters.annual_bear_mean / 12.0
    annual_sigma_a = (
        parameters.annual_bull_volatility
        if parameters.annual_bull_volatility is not None
        else parameters.annual_state_volatility
    )
    annual_sigma_b = (
        parameters.annual_bear_volatility
        if parameters.annual_bear_volatility is not None
        else parameters.annual_state_volatility
    )
    sigma_a = annual_sigma_a / np.sqrt(12.0)
    sigma_b = annual_sigma_b / np.sqrt(12.0)
    variance = (
        pi_a * sigma_a**2
        + pi_b * sigma_b**2
        + pi_a * pi_b * (mu_a - mu_b) ** 2
    )
    correlations = np.empty(n_lags + 1, dtype=float)
    correlations[0] = 1.0
    for lag in range(1, n_lags + 1):
        p_ab, p_ba = macro_transition_probabilities(p, q, s, lag)
        numerator = (
            pi_a * pi_b * (mu_a - mu_b) ** 2
            - (mu_a - mu_b) * (pi_a * p_ab * mu_a - pi_b * p_ba * mu_b)
        )
        correlations[lag] = numerator / variance
    return correlations, p


def first_order_aggregated_return_autocorrelation(
    autocorrelations: np.ndarray, aggregation_months: int
) -> float:
    """Paper 3997837 Eq. (3): AC1(k) for overlapping k-period log returns."""
    rho = np.asarray(autocorrelations, dtype=float)
    k = int(aggregation_months)
    if k < 1 or len(rho) < 2 * k:
        raise ValueError("Need rho[0] through rho[2k-1] for a positive aggregation horizon.")
    if not np.isfinite(rho[: 2 * k]).all():
        raise ValueError("Autocorrelations must be finite.")
    r_matrix = np.fromfunction(
        lambda i, j: rho[np.abs(i - j).astype(int)],
        (k, k),
        dtype=int,
    )
    u_matrix = np.fromfunction(
        lambda i, j: rho[(k - i + j).astype(int)],
        (k, k),
        dtype=int,
    )
    denominator = float(r_matrix.sum())
    if abs(denominator) < 1e-14:
        raise ValueError("Variance of aggregated returns is numerically zero.")
    return float(u_matrix.sum() / denominator)


def yule_walker_ar_coefficients(
    autocorrelations: np.ndarray, order: int = 100
) -> np.ndarray:
    """Recover AR(order) coefficients from rho[1..order] via paper equations (15)-(17)."""
    rho = np.asarray(autocorrelations, dtype=float)
    if order < 1 or len(rho) < order + 1:
        raise ValueError("Need autocorrelations rho[0] through rho[order].")
    toeplitz = np.fromfunction(
        lambda i, j: rho[np.abs(i - j).astype(int)],
        (order, order),
        dtype=int,
    )
    return np.linalg.solve(toeplitz, rho[1 : order + 1])


def _indicator_moments(
    weights: np.ndarray,
    ar_coefficients: np.ndarray,
    autocorrelations: np.ndarray,
    mean_return: float,
    return_variance: float,
) -> tuple[float, float, float]:
    n = len(weights)
    p = len(ar_coefficients)
    r_nn = np.fromfunction(
        lambda i, j: autocorrelations[np.abs(i - j).astype(int)],
        (n, n),
        dtype=int,
    )
    r_np = np.fromfunction(
        lambda i, j: autocorrelations[np.abs(i - j).astype(int)],
        (n, p),
        dtype=int,
    )
    indicator_variance = float(weights @ r_nn @ weights)
    if indicator_variance <= 0.0:
        return np.nan, np.nan, np.nan
    correlation = float(weights @ r_np @ ar_coefficients / np.sqrt(indicator_variance))
    indicator_mean = float(mean_return * weights.sum())
    indicator_sd = float(np.sqrt(return_variance * indicator_variance))
    d = -indicator_mean / indicator_sd
    return correlation, indicator_mean, d


def trend_following_performance(
    weights: np.ndarray,
    ar_coefficients: np.ndarray,
    autocorrelations: np.ndarray,
    parameters: RegimeParameters = RegimeParameters(),
) -> dict[str, float]:
    """Paper's normal-innovation closed forms for strategy Sharpe and CAPM alpha."""
    pi_a = parameters.mean_bull_duration_months / (
        parameters.mean_bull_duration_months + parameters.mean_bear_duration_months
    )
    pi_b = 1.0 - pi_a
    mu_a = parameters.annual_bull_mean / 12.0
    mu_b = parameters.annual_bear_mean / 12.0
    sigma_a = (
        parameters.annual_bull_volatility
        if parameters.annual_bull_volatility is not None
        else parameters.annual_state_volatility
    ) / np.sqrt(12.0)
    sigma_b = (
        parameters.annual_bear_volatility
        if parameters.annual_bear_volatility is not None
        else parameters.annual_state_volatility
    ) / np.sqrt(12.0)
    mu = pi_a * mu_a + pi_b * mu_b
    variance = (
        pi_a * sigma_a**2
        + pi_b * sigma_b**2
        + pi_a * pi_b * (mu_a - mu_b) ** 2
    )
    sigma = np.sqrt(variance)
    rf = parameters.annual_risk_free / 12.0
    correlation, _, d = _indicator_moments(
        np.asarray(weights, dtype=float),
        np.asarray(ar_coefficients, dtype=float),
        np.asarray(autocorrelations, dtype=float),
        mu,
        variance,
    )
    if not np.isfinite(correlation) or not np.isfinite(d):
        return {"sharpe": np.nan, "alpha": np.nan, "mean_return": np.nan, "variance": np.nan}
    g = sigma * correlation * norm.pdf(d)
    mean = (mu - rf) * norm.cdf(-d) + rf + g
    variance = (
        (mu**2 + sigma**2) * norm.cdf(-d)
        + g * (2.0 * mu + sigma * correlation * d)
        + rf**2 * norm.cdf(d)
        - mean**2
    )
    alpha = g * (1.0 - ((mu - rf) * (mu - rf + sigma * correlation * d) / sigma**2))
    sharpe = (mean - rf) / np.sqrt(variance) if variance > 0.0 else np.nan
    return {
        "sharpe": float(sharpe),
        "alpha": float(alpha),
        "mean_return": float(mean),
        "variance": float(variance),
        "indicator_correlation": float(correlation),
    }


def optimize_trend_weights(
    ar_coefficients: np.ndarray,
    autocorrelations: np.ndarray,
    n_weights: int = 100,
    objective: str = "sharpe",
    parameters: RegimeParameters = RegimeParameters(),
    max_iterations: int = 1000,
) -> tuple[np.ndarray, dict[str, float]]:
    """Solve the paper's constrained sum(theta)=1 optimization."""
    if objective not in {"sharpe", "alpha"}:
        raise ValueError("objective must be 'sharpe' or 'alpha'.")
    phi = np.asarray(ar_coefficients, dtype=float)
    if n_weights < 1 or len(phi) < n_weights:
        raise ValueError("AR coefficient vector must cover n_weights.")
    initial = phi[:n_weights].copy()
    if not np.isfinite(initial).all() or abs(initial.sum()) < 1e-12:
        initial = np.full(n_weights, 1.0 / n_weights)
    else:
        initial /= initial.sum()

    def loss(theta: np.ndarray) -> float:
        score = trend_following_performance(
            theta, phi, autocorrelations, parameters
        )[objective]
        return -score if np.isfinite(score) else 1e6

    fit = minimize(
        loss,
        initial,
        method="SLSQP",
        constraints=[{"type": "eq", "fun": lambda theta: float(theta.sum() - 1.0)}],
        options={"maxiter": max_iterations, "ftol": 1e-12},
    )
    if not fit.success:
        raise RuntimeError(f"{objective} optimization failed: {fit.message}")
    weights = np.asarray(fit.x, dtype=float)
    return weights, trend_following_performance(weights, phi, autocorrelations, parameters)


def sample_autocorrelations(returns: pd.Series, n_lags: int = 100) -> np.ndarray:
    """Biased sample ACF with calendar-contiguous lag pairs and missing months skipped."""
    values = pd.to_numeric(returns, errors="coerce").astype(float)
    if n_lags < 1 or values.notna().sum() <= n_lags:
        raise ValueError("Need more observed returns than requested autocorrelation lags.")
    mean = float(values.mean())
    demeaned = values - mean
    denominator = float((demeaned**2).sum())
    if denominator <= 0.0:
        raise ValueError("Returns must have positive variance.")
    correlations = np.empty(n_lags + 1, dtype=float)
    correlations[0] = 1.0
    for lag in range(1, n_lags + 1):
        paired = pd.concat(
            [demeaned.rename("current"), demeaned.shift(lag).rename("lagged")],
            axis=1,
        ).dropna()
        correlations[lag] = float(
            (paired["current"] * paired["lagged"]).sum() / denominator
        )
    return correlations


def empirical_trend_performance(
    weights: np.ndarray,
    ar_coefficients: np.ndarray,
    autocorrelations: np.ndarray,
    mean_return: float,
    return_sd: float,
    risk_free: float,
) -> dict[str, float]:
    """Paper equations (41)-(49) using sample unconditional market moments."""
    correlation, _, d = _indicator_moments(
        np.asarray(weights, dtype=float),
        np.asarray(ar_coefficients, dtype=float),
        np.asarray(autocorrelations, dtype=float),
        mean_return,
        return_sd**2,
    )
    if not np.isfinite(correlation) or not np.isfinite(d) or return_sd <= 0.0:
        return {"sharpe": np.nan, "alpha": np.nan, "mean_return": np.nan, "variance": np.nan}
    g = return_sd * correlation * norm.pdf(d)
    mean = (mean_return - risk_free) * norm.cdf(-d) + risk_free + g
    variance = (
        (mean_return**2 + return_sd**2) * norm.cdf(-d)
        + g * (2.0 * mean_return + return_sd * correlation * d)
        + risk_free**2 * norm.cdf(d)
        - mean**2
    )
    alpha = g * (
        1.0
        - (
            (mean_return - risk_free)
            * (mean_return - risk_free + return_sd * correlation * d)
            / return_sd**2
        )
    )
    sharpe = (mean - risk_free) / np.sqrt(variance) if variance > 0.0 else np.nan
    return {
        "sharpe": float(sharpe),
        "alpha": float(alpha),
        "mean_return": float(mean),
        "variance": float(variance),
        "indicator_correlation": float(correlation),
    }


def optimize_empirical_trend_weights(
    train_returns: pd.Series,
    train_rf: pd.Series,
    n_lags: int = 100,
    objective: str = "sharpe",
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    """Estimate 100-lag US AR weights on the paper's fixed training sample."""
    if objective not in {"sharpe", "alpha"}:
        raise ValueError("objective must be 'sharpe' or 'alpha'.")
    paired = pd.concat(
        [
            pd.to_numeric(train_returns, errors="coerce").rename("market"),
            pd.to_numeric(train_rf, errors="coerce").rename("rf"),
        ],
        axis=1,
    ).dropna()
    if len(paired) < 12 * 40:
        raise ValueError("The 1875-1974 training window has too few monthly observations.")
    mu = float(paired["market"].mean())
    sigma = float(paired["market"].std(ddof=1))
    rf = float(paired["rf"].mean())
    rho = sample_autocorrelations(train_returns, n_lags=n_lags)
    phi = yule_walker_ar_coefficients(rho, order=n_lags)
    initial = phi.copy()
    if not np.isfinite(initial).all() or abs(initial.sum()) < 1e-12:
        initial = np.full(n_lags, 1.0 / n_lags)
    else:
        initial /= initial.sum()

    def loss(theta: np.ndarray) -> float:
        score = empirical_trend_performance(theta, phi, rho, mu, sigma, rf)[objective]
        return -score if np.isfinite(score) else 1e6

    fit = minimize(
        loss,
        initial,
        method="SLSQP",
        constraints=[{"type": "eq", "fun": lambda theta: float(theta.sum() - 1.0)}],
        options={"maxiter": 1500, "ftol": 1e-12},
    )
    if not fit.success:
        raise RuntimeError(f"Empirical {objective} optimization failed: {fit.message}")
    weights = np.asarray(fit.x, dtype=float)
    stats = empirical_trend_performance(weights, phi, rho, mu, sigma, rf)
    return weights, phi, rho, stats


def load_us_monthly_market_history() -> pd.DataFrame:
    """Combine local Schwert 1875-1925 and French CRSP-based monthly market/RF data."""
    from data.ensure_cache import ensure_cache

    ensure_cache("schwert_monthly_private.parquet")
    ensure_cache("historical_us_rf_monthly.parquet")
    ensure_cache("french_ff3_monthly.parquet")
    schwert = pd.read_parquet(
        Path(__file__).resolve().parents[2] / "data" / "schwert_monthly_private.parquet"
    )
    historical_rf = pd.read_parquet(
        Path(__file__).resolve().parents[2] / "data" / "historical_us_rf_monthly.parquet"
    )
    french = pd.read_parquet(
        Path(__file__).resolve().parents[2] / "data" / "french_ff3_monthly.parquet"
    )
    french.index = pd.to_datetime(french.index).to_period("M").to_timestamp("M")
    french = french.sort_index()
    pre = pd.DataFrame(
        {
            "market_return": schwert["market_return"],
            "risk_free_return": historical_rf["risk_free_return"].reindex(schwert.index),
        }
    )
    post = pd.DataFrame(
        {
            "market_return": (french["Mkt-RF"] + french["RF"]) / 100.0,
            "risk_free_return": french["RF"] / 100.0,
        }
    )
    panel = pd.concat([pre, post]).sort_index()
    panel = panel.loc["1875-01-31":"2020-12-31"]
    if panel.index.has_duplicates:
        raise ValueError("Historical U.S. market panel contains duplicate months.")
    # Ken French's public factor file starts in July 1926; retain the six-month
    # gap as missing instead of treating December 1925 and July 1926 as adjacent.
    return panel


def apply_monthly_weight_rule(
    market_returns: pd.Series, risk_free_returns: pd.Series, weights: np.ndarray
) -> pd.Series:
    """Apply a weighted-return indicator at t to the risky return at t+1."""
    r = pd.to_numeric(market_returns, errors="coerce").astype(float)
    rf = pd.to_numeric(risk_free_returns, errors="coerce").reindex(r.index)
    weight_array = np.asarray(weights, dtype=float)
    if weight_array.ndim != 1 or len(weight_array) == 0 or not np.isfinite(weight_array).all():
        raise ValueError("weights must be a nonempty finite one-dimensional array.")
    lagged_returns = pd.concat(
        [r.shift(lag).rename(str(lag)) for lag in range(len(weight_array))],
        axis=1,
    )
    # Require a complete monthly lookback. Never turn the documented 1914
    # market closure into artificial zero returns.
    complete_history = lagged_returns.notna().all(axis=1)
    indicator = lagged_returns.mul(weight_array, axis=1).sum(axis=1, min_count=len(weight_array))
    indicator = indicator.where(complete_history)
    position = (indicator > 0.0).astype(float).where(indicator.notna()).shift(1)
    return (position * r + (1.0 - position) * rf).rename("optimal_trend_following")


def monthly_performance_stats(returns: pd.Series, rf: pd.Series) -> dict[str, float]:
    """Monthly CAGR, annualized volatility, excess Sharpe and maximum drawdown."""
    paired = pd.concat(
        [
            pd.to_numeric(returns, errors="coerce").rename("strategy"),
            pd.to_numeric(rf, errors="coerce").rename("rf"),
        ],
        axis=1,
    ).dropna()
    r = paired["strategy"]
    wealth = (1.0 + r).cumprod()
    years = len(r) / 12.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0)
    excess = r - paired["rf"]
    vol = float(r.std(ddof=1) * np.sqrt(12.0))
    excess_vol = float(excess.std(ddof=1) * np.sqrt(12.0))
    # Paper equation (37): excess mean divided by total strategy-return SD.
    sharpe = float(excess.mean() * 12.0 / vol) if vol > 0.0 else np.nan
    maxdd = float((wealth / wealth.cummax() - 1.0).min())
    return {
        "observations": int(len(r)),
        "cagr": cagr,
        "annualized_volatility": vol,
        "excess_sharpe": sharpe,
        "max_drawdown": maxdd,
    }


def run_us_empirical_oos() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on U.S. 1875-1974 and compare frozen weights with 10M SMA / 12M MOM."""
    panel = load_us_monthly_market_history()
    train = panel.loc["1875-01-31":"1974-12-31"]
    oos = panel.loc["1975-01-31":"2020-12-31"]
    weights_by_objective = {}
    weight_rows = []
    for objective in ("sharpe", "alpha"):
        weights, phi, rho, fit_stats = optimize_empirical_trend_weights(
            train["market_return"], train["risk_free_return"], 100, objective
        )
        weights_by_objective[objective] = weights[:30]
        for lag, weight in enumerate(weights[:30]):
            weight_rows.append(
                {
                    "objective": objective,
                    "lag": lag,
                    "optimal_weight": float(weight),
                    "ar_coefficient": float(phi[lag]),
                    "training_sharpe": fit_stats["sharpe"],
                    "training_alpha": fit_stats["alpha"],
                }
            )

    market = oos["market_return"]
    rf = oos["risk_free_return"]
    price = (1.0 + panel["market_return"].fillna(0.0)).cumprod()
    sma_signal = (price > price.rolling(10, min_periods=10).mean()).astype(float)
    mom_signal = (price / price.shift(12) - 1.0 > 0.0).astype(float)
    strategies = {
        "buy_hold": market,
        "10_month_SMA": (
            sma_signal.shift(1).reindex(oos.index) * market
            + (1.0 - sma_signal.shift(1).reindex(oos.index)) * rf
        ),
        "12_month_momentum": (
            mom_signal.shift(1).reindex(oos.index) * market
            + (1.0 - mom_signal.shift(1).reindex(oos.index)) * rf
        ),
    }
    for objective, weights in weights_by_objective.items():
        strategies[f"optimal_{objective}"] = apply_monthly_weight_rule(
            panel["market_return"], panel["risk_free_return"], weights
        ).reindex(oos.index)
    rows = [
        {"strategy": name, **monthly_performance_stats(values, rf)}
        for name, values in strategies.items()
    ]
    return pd.DataFrame(rows), pd.DataFrame(weight_rows)


def _enforce_turn_alternation(turns: list[tuple[int, str]], values: np.ndarray) -> list[tuple[int, str]]:
    """Keep alternating extrema, retaining the most extreme of adjacent same types."""
    result: list[tuple[int, str]] = []
    for turn in turns:
        if not result or result[-1][1] != turn[1]:
            result.append(turn)
            continue
        previous = result[-1]
        better = (
            values[turn[0]] > values[previous[0]]
            if turn[1] == "peak"
            else values[turn[0]] < values[previous[0]]
        )
        if better:
            result[-1] = turn
    return result


def _phase_amplitude_exceeds_threshold(
    log_prices: np.ndarray,
    left_position: int,
    right_position: int,
    threshold: float,
) -> bool:
    """P&S short-phase exception uses total turning-point-to-turning-point move."""
    amplitude = abs(np.expm1(log_prices[right_position] - log_prices[left_position]))
    return bool(amplitude >= threshold)


def pagan_sossounov_turning_points(
    price: pd.Series,
    window: int = 8,
    endpoint_censor: int = 6,
    minimum_cycle: int = 16,
    minimum_phase: int = 4,
    exceptional_monthly_move: float = 0.20,
) -> pd.DataFrame:
    """Pagan-Sossounov monthly peak/trough dating (Bry-Boschan adaptation).

    Uses unsmoothed log prices, an eight-month symmetric local-extreme window,
    alternating turns, six-month endpoint censoring, a 16-month minimum cycle,
    and the four-month minimum phase except when the total phase amplitude
    from one turning point to the next reaches 20%.
    This is a retrospective training-sample dating method, not a live signal.
    """
    series = pd.to_numeric(price, errors="coerce").dropna().astype(float)
    if len(series) < 2 * window + 2 * endpoint_censor + 2:
        raise ValueError("Insufficient contiguous monthly observations for dating.")
    values = np.log(series.to_numpy())
    returns = np.diff(values)
    candidates: list[tuple[int, str]] = []
    for i in range(window, len(values) - window):
        neighbors = np.r_[values[i - window : i], values[i + 1 : i + window + 1]]
        if values[i] >= neighbors.max() and np.any(values[i] > neighbors):
            candidates.append((i, "peak"))
        elif values[i] <= neighbors.min() and np.any(values[i] < neighbors):
            candidates.append((i, "trough"))
    turns = _enforce_turn_alternation(candidates, values)
    turns = [
        turn for turn in turns
        if endpoint_censor <= turn[0] < len(values) - endpoint_censor
    ]
    # P&S Appendix B: discard an endpoint peak/trough if it is less
    # extreme than the next/previous same-type turning point.
    if len(turns) >= 3:
        first, next_same = turns[0], turns[2]
        if first[1] == "peak" and values[first[0]] < values[next_same[0]]:
            turns.pop(0)
        elif first[1] == "trough" and values[first[0]] > values[next_same[0]]:
            turns.pop(0)
    if len(turns) >= 3:
        previous_same, last = turns[-3], turns[-1]
        if last[1] == "peak" and values[last[0]] < values[previous_same[0]]:
            turns.pop()
        elif last[1] == "trough" and values[last[0]] > values[previous_same[0]]:
            turns.pop()

    changed = True
    while changed and len(turns) >= 3:
        changed = False
        # A complete cycle is peak-to-peak or trough-to-trough.
        for i in range(len(turns) - 2):
            first, middle, last = turns[i : i + 3]
            if first[1] == last[1] and last[0] - first[0] < minimum_cycle:
                if first[1] == "peak":
                    remove = i if values[first[0]] < values[last[0]] else i + 2
                else:
                    remove = i if values[first[0]] > values[last[0]] else i + 2
                turns.pop(remove)
                turns = _enforce_turn_alternation(turns, values)
                changed = True
                break
        if changed:
            continue
        # A phase shorter than four months is removed unless one monthly
        # price move within that phase exceeds the 20% exception.
        for i in range(len(turns) - 1):
            left, right = turns[i], turns[i + 1]
            if right[0] - left[0] >= minimum_phase:
                continue
            if _phase_amplitude_exceeds_threshold(
                values, left[0], right[0], exceptional_monthly_move
            ):
                continue
            turns.pop(i + 1)
            turns = _enforce_turn_alternation(turns, values)
            changed = True
            break

    return pd.DataFrame(
        [
            {
                "position": position,
                "date": series.index[position],
                "turn": turn,
                "price_index": float(series.iloc[position]),
            }
            for position, turn in turns
        ],
        columns=["position", "date", "turn", "price_index"],
    )


def fit_negative_binomial_durations(durations: list[int] | np.ndarray) -> pd.DataFrame:
    """MLE for the paper's NB(q,p) count-of-failures duration parameterization.

    Observed phase duration n follows C(n+q-1,n) p**q (1-p)**n, n>=0.
    The fitted phase-duration mean is q*(1-p)/p; the expanded Markov chain's
    total sojourn including q state advances has mean q/p.
    """
    values = np.asarray(durations, dtype=int)
    values = values[values > 0]
    if len(values) == 0:
        raise ValueError("At least one positive duration is required.")
    mean_observed_duration = float(values.mean())
    rows = []
    for q in range(1, 7):
        p = float(q / (q + mean_observed_duration))
        if not 0.0 < p < 1.0:
            continue
        log_likelihood = np.sum(
            gammaln(values + q)
            - gammaln(q)
            - gammaln(values + 1)
            + q * np.log(p)
            + values * np.log1p(-p)
        )
        rows.append(
            {
                "q": q,
                "p": p,
                "log_likelihood": float(log_likelihood),
                "mean_duration_implied": float(q * (1.0 - p) / p),
                "markov_mean_duration": float(q / p),
                "observed_mean_duration": mean_observed_duration,
                "is_best": False,
            }
        )
    result = pd.DataFrame(rows)
    if result.empty:
        raise ValueError("No feasible NB(q) duration model could be fitted.")
    result.loc[result["log_likelihood"].idxmax(), "is_best"] = True
    return result


def _contiguous_monthly_segments(panel: pd.DataFrame) -> list[pd.DataFrame]:
    """Split a monthly panel at missing calendar months; never bridge data gaps."""
    ordered = panel.sort_index()
    month_ordinals = ordered.index.to_period("M").astype(int).to_numpy()
    breaks = (np.flatnonzero(np.diff(month_ordinals) != 1) + 1).tolist()
    boundaries = [0, *breaks, len(ordered)]
    return [
        ordered.iloc[left:right].copy()
        for left, right in zip(boundaries[:-1], boundaries[1:], strict=True)
        if right > left
    ]


def load_us_monthly_price_index() -> pd.Series:
    """Load the P&S-source-aligned Schwert/NBER/Shiller monthly price index.

    The Schwert portion is local-only and is never uploaded by CI. The NBER
    series is the Cowles/S&P monthly index through 1956; Shiller P extends the
    S&P price-only series through the paper's 1997 source endpoint.
    """
    from data.ensure_cache import ensure_cache

    path = ensure_cache("zakamulin_4217513_price_index_private.parquet")
    frame = pd.read_parquet(path)
    if "price_index" not in frame.columns:
        raise ValueError("Composite P&S price cache must contain price_index.")
    price = pd.to_numeric(frame["price_index"], errors="coerce").dropna().astype(float)
    price.index = pd.to_datetime(price.index).to_period("M").to_timestamp("M")
    price = price.sort_index()
    expected = pd.date_range("1835-01-31", "1997-05-31", freq="ME")
    if not price.index.equals(expected) or price.index.has_duplicates or (price <= 0.0).any():
        raise ValueError("Composite P&S price index is incomplete, duplicated, or nonpositive.")
    price.attrs["source"] = "Schwert 1835-1870 + NBER 1871-1956 + Shiller P 1957-1997"
    # The price-level splice dates have no directly observed cross-source
    # monthly return; exclude them from price-return moment diagnostics.
    price.attrs["splice_dates"] = ["1871-01-31", "1957-01-31"]
    return price


def estimate_pagan_sossounov_calibration(
    panel: pd.DataFrame,
    start: str = "1875-01-31",
    end: str = "1974-12-31",
    price_index: pd.Series | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Date phases on continuous price history; align returns only afterward.

    This distinction matters when the return panel has missing months: a
    missing return must not create a fictitious price-series boundary or cause
    the retrospective turning-point algorithm to be re-run on a shorter
    sample. Phase durations therefore come from price dates, while conditional
    return moments use whatever observed market returns fall inside each phase.
    """
    has_risk_free = "risk_free_return" in panel.columns
    sample_columns = ["market_return"] + (["risk_free_return"] if has_risk_free else [])
    sample = panel.loc[start:end, sample_columns].copy()
    sample["market_return"] = pd.to_numeric(sample["market_return"], errors="coerce")
    if has_risk_free:
        sample["risk_free_return"] = pd.to_numeric(
            sample["risk_free_return"], errors="coerce"
        )
    if price_index is None:
        dating_source = "compounded total-return proxy (fallback only)"
        dating_parts = [
            (1.0 + segment["market_return"].astype(float)).cumprod()
            for segment in _contiguous_monthly_segments(sample.dropna())
        ]
        dating = pd.concat(dating_parts).sort_index()
        dating.name = "price_index"
    else:
        dating_source = str(price_index.attrs.get(
            "source", "user-supplied price-only index proxy"
        ))
        dating = pd.to_numeric(price_index, errors="coerce").dropna().astype(float)
        dating.index = pd.to_datetime(dating.index).to_period("M").to_timestamp("M")
        # Retain the full historical source (1835-1997) as context for both
        # endpoint censoring and the symmetric P&S dating window. Only complete
        # phases wholly inside the requested calibration window are scored.
        dating = dating.sort_index()
        if dating.index.has_duplicates or (dating <= 0.0).any():
            raise ValueError("Price-only dating index has duplicate dates or nonpositive values.")

    phase_rows: list[dict[str, object]] = []
    full_phase_rows: list[dict[str, object]] = []
    return_rows: list[dict[str, object]] = []
    excess_return_rows: list[dict[str, object]] = []
    price_return_rows: list[dict[str, object]] = []
    price_returns = (
        dating.pct_change() if price_index is not None else pd.Series(dtype=float)
    )
    splice_dates = {
        pd.Timestamp(value) for value in getattr(price_index, "attrs", {}).get("splice_dates", [])
    }
    if splice_dates and not price_returns.empty:
        price_returns.loc[price_returns.index.intersection(splice_dates)] = np.nan
    dating_frame = pd.DataFrame({"price_index": dating})
    for segment_id, price_segment in enumerate(_contiguous_monthly_segments(dating_frame)):
        price = price_segment["price_index"].astype(float)
        turns = pagan_sossounov_turning_points(price)
        for phase_id, (left, right) in enumerate(zip(
            turns.to_dict("records")[:-1],
            turns.to_dict("records")[1:],
            strict=True,
        )):
            left_pos = int(left["position"])
            right_pos = int(right["position"])
            left_date = price.index[left_pos]
            right_date = price.index[right_pos]
            duration = right_pos - left_pos
            state = "bear" if left["turn"] == "peak" else "bull"
            # Table 3's NB duration distribution is estimated on the complete
            # 1835-1997 P&S chronology, whereas Table 2's state moments are
            # reported for the narrower 1875-1974 calibration window.
            full_phase_rows.append(
                {
                    "segment": segment_id,
                    "phase_id": phase_id,
                    "state": state,
                    "start_date": left_date,
                    "end_date": right_date,
                    "duration": duration,
                    "dating_price_source": dating_source,
                }
            )
            # Table 2 only scores phases wholly contained in Jan-1875..Dec-1974.
            if left_date < pd.Timestamp(start) or right_date > pd.Timestamp(end):
                continue
            phase_dates = price.index[left_pos + 1 : right_pos + 1]
            phase_rows.append(
                {
                    "segment": segment_id,
                    "phase_id": phase_id,
                    "state": state,
                    "start_date": price.index[left_pos],
                    "end_date": price.index[right_pos],
                    "duration": duration,
                    "dating_price_source": dating_source,
                }
            )
            observed_returns = sample["market_return"].reindex(phase_dates).dropna()
            for date, value in observed_returns.items():
                return_rows.append(
                    {
                        "segment": segment_id,
                        "phase_id": phase_id,
                        "state": state,
                        "date": date,
                        "return": float(value),
                        "duration": duration,
                        "dating_price_source": dating_source,
                    }
                )
            if has_risk_free:
                phase_rf = sample["risk_free_return"].reindex(phase_dates).dropna()
                observed_excess = observed_returns.reindex(phase_rf.index) - phase_rf
                for date, value in observed_excess.items():
                    excess_return_rows.append(
                        {
                            "segment": segment_id,
                            "phase_id": phase_id,
                            "state": state,
                            "date": date,
                            "return": float(value),
                            "duration": duration,
                            "dating_price_source": dating_source,
                        }
                    )
            observed_price_returns = price_returns.reindex(phase_dates).dropna()
            for date, value in observed_price_returns.items():
                price_return_rows.append(
                    {
                        "segment": segment_id,
                        "phase_id": phase_id,
                        "state": state,
                        "date": date,
                        "return": float(value),
                        "duration": duration,
                        "dating_price_source": dating_source,
                    }
                )
    phases = pd.DataFrame(phase_rows)
    full_phases = pd.DataFrame(full_phase_rows)
    observed = pd.DataFrame(return_rows)
    observed_excess = pd.DataFrame(excess_return_rows)
    observed_price = pd.DataFrame(price_return_rows)
    if phases.empty:
        raise ValueError("No completed Pagan-Sossounov phases were identified.")
    summary_rows = []
    nb_rows = []
    for state in ("bull", "bear"):
        state_phases = phases.loc[phases["state"].eq(state)]
        durations = state_phases["duration"].astype(int).to_numpy()
        state_returns = observed.loc[observed["state"].eq(state), "return"].astype(float)
        state_excess_returns = (
            observed_excess.loc[observed_excess["state"].eq(state), "return"].astype(float)
            if not observed_excess.empty else pd.Series(dtype=float)
        )
        state_price_returns = (
            observed_price.loc[observed_price["state"].eq(state), "return"].astype(float)
            if not observed_price.empty else pd.Series(dtype=float)
        )
        if state_returns.empty:
            raise ValueError(f"No observed market returns are available for {state} phases.")
        summary_rows.append(
            {
                "state": state,
                "dating_price_source": dating_source,
                "number_of_states": int(len(durations)),
                "minimum_duration": int(durations.min()),
                "mean_duration": float(durations.mean()),
                "maximum_duration": int(durations.max()),
                "annualized_mean_return": float(state_returns.mean() * 12.0),
                "annualized_volatility": float(state_returns.std(ddof=1) * np.sqrt(12.0)),
                "observed_return_months": int(len(state_returns)),
                "excess_annualized_mean_return": (
                    float(state_excess_returns.mean() * 12.0)
                    if len(state_excess_returns) else np.nan
                ),
                "excess_annualized_volatility": (
                    float(state_excess_returns.std(ddof=1) * np.sqrt(12.0))
                    if len(state_excess_returns) > 1 else np.nan
                ),
                "excess_observed_return_months": int(len(state_excess_returns)),
                "price_only_annualized_mean_return": (
                    float(state_price_returns.mean() * 12.0) if len(state_price_returns) else np.nan
                ),
                "price_only_annualized_volatility": (
                    float(state_price_returns.std(ddof=1) * np.sqrt(12.0))
                    if len(state_price_returns) > 1 else np.nan
                ),
                "price_only_observed_return_months": int(len(state_price_returns)),
                "paper_number_of_states": 29 if state == "bull" else 30,
                "paper_mean_duration": 23.56 if state == "bull" else 16.07,
                "paper_annualized_mean_return": 0.2511 if state == "bull" else -0.2400,
                "paper_annualized_volatility": 0.1627 if state == "bull" else 0.1786,
            }
        )
        for scope_name, scope_phases in (
            ("table2_1875_1974", phases),
            ("full_price_history_1835_1997", full_phases),
        ):
            nb_durations = (
                scope_phases.loc[scope_phases["state"].eq(state), "duration"]
                .astype(int).to_numpy()
            )
            fitted = fit_negative_binomial_durations(nb_durations)
            for row in fitted.to_dict("records"):
                nb_rows.append(
                    {
                        "state": state,
                        "nb_fit_scope": scope_name,
                        "nb_fit_scope_start": str(scope_phases["start_date"].min().date()),
                        "nb_fit_scope_end": str(scope_phases["end_date"].max().date()),
                        "nb_fit_number_of_states": int(len(nb_durations)),
                        "nb_fit_minimum_duration": int(nb_durations.min()),
                        "nb_fit_mean_duration": float(nb_durations.mean()),
                        "nb_fit_maximum_duration": int(nb_durations.max()),
                        **row,
                    }
                )
    return pd.DataFrame(summary_rows), pd.DataFrame(nb_rows)


def build_empirical_nb4_weights(
    ar_order: int = 100,
    n_weights: int = 30,
    parameters: RegimeParameters = PAPER_EMPIRICAL_NB4_PARAMETERS,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    """Build the empirical NB(4) rule from model-implied AR weights.

    The paper computes 100 theoretical AR coefficients but implements the
    trading indicator with the first 30 return lags. It reports only marginal
    differences between the numerically optimized weights and AR coefficients,
    and uses the AR-coefficient shape as the practical optimal rule. The
    numerical optimizer remains available separately via optimize_trend_weights.
    """
    if n_weights < 1 or n_weights > ar_order:
        raise ValueError("n_weights must be between 1 and ar_order.")
    rho, _ = regime_return_autocorrelations(4, 4, ar_order, parameters)
    phi = yule_walker_ar_coefficients(rho, ar_order)
    weights = phi[:n_weights].copy()
    total = float(weights.sum())
    if not np.isfinite(total) or abs(total) < 1e-12:
        raise ValueError("The first n_weights model-implied AR coefficients cannot be normalized.")
    weights /= total
    stats = trend_following_performance(
        weights, phi, rho, parameters
    )
    return weights, phi, rho, stats


def run_us_paper_nb4_oos() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Apply paper-table-calibrated NB(4) weights, frozen over U.S. 1975-2020 OOS."""
    panel = load_us_monthly_market_history()
    oos = panel.loc["1975-01-31":"2020-12-31"]
    weight_rows = []
    strategies = {
        "buy_hold": oos["market_return"],
    }
    price = (1.0 + panel["market_return"].fillna(0.0)).cumprod()
    sma_signal = (price > price.rolling(10, min_periods=10).mean()).astype(float)
    mom_signal = (price / price.shift(12) - 1.0 > 0.0).astype(float)
    strategies["10_month_SMA"] = (
        sma_signal.shift(1).reindex(oos.index) * oos["market_return"]
        + (1.0 - sma_signal.shift(1).reindex(oos.index)) * oos["risk_free_return"]
    )
    strategies["12_month_momentum"] = (
        mom_signal.shift(1).reindex(oos.index) * oos["market_return"]
        + (1.0 - mom_signal.shift(1).reindex(oos.index)) * oos["risk_free_return"]
    )

    weights, phi, _, fit_stats = build_empirical_nb4_weights()
    # The paper's empirical NB(4) indicator uses the first 30 implied AR
    # coefficients. Positive scaling does not change the long/cash sign rule.
    scale = float(phi[0] / weights[0]) if abs(weights[0]) > 1e-14 else 1.0
    normalized_weights = weights * scale
    strategies["NB4_optimal"] = apply_monthly_weight_rule(
        panel["market_return"], panel["risk_free_return"], normalized_weights[:30]
    ).reindex(oos.index)
    for lag, (weight, coefficient) in enumerate(
        zip(normalized_weights[:30], phi[:30], strict=True)
    ):
        weight_rows.append(
            {
                "objective": "model_implied_AR",
                "lag": lag,
                "optimal_weight": float(weight),
                "ar_coefficient": float(coefficient),
                "normalization_scale": scale,
                "theoretical_training_sharpe": fit_stats["sharpe"],
                "theoretical_training_alpha": fit_stats["alpha"],
                "parameter_source": "paper_tables_2_and_3",
            }
        )

    returns_frame = pd.DataFrame(strategies).reindex(oos.index)
    rows = [
        {"strategy": name, **monthly_performance_stats(values, oos["risk_free_return"])}
        for name, values in strategies.items()
    ]
    return pd.DataFrame(rows), pd.DataFrame(weight_rows), returns_frame


def build_paper_variants(
    parameters: RegimeParameters = RegimeParameters(),
    ar_order: int = 100,
    practical_lags: int = 30,
) -> pd.DataFrame:
    """Build NB(1)..NB(4) Sharpe/alpha optimal weights and report leading lags."""
    rows = []
    for q in (1, 2, 3, 4):
        rho, _ = regime_return_autocorrelations(q, q, ar_order, parameters)
        phi = yule_walker_ar_coefficients(rho, ar_order)
        for objective in ("sharpe", "alpha"):
            weights, stats = optimize_trend_weights(
                phi, rho, n_weights=ar_order, objective=objective, parameters=parameters
            )
            for lag, (ar_weight, optimal_weight) in enumerate(
                zip(phi[:practical_lags], weights[:practical_lags], strict=True)
            ):
                rows.append(
                    {
                        "q": q,
                        "objective": objective,
                        "lag": lag,
                        "ar_weight": float(ar_weight),
                        "optimal_weight": float(optimal_weight),
                        "sharpe": stats["sharpe"],
                        "alpha": stats["alpha"],
                        "indicator_correlation": stats["indicator_correlation"],
                    }
                )
    return pd.DataFrame(rows)


def jobson_korkie_memmel_test(
    strategy_returns: pd.Series,
    benchmark_returns: pd.Series,
    risk_free: pd.Series,
) -> dict[str, float | int]:
    """One-sided Jobson-Korkie Sharpe test with Memmel correction."""
    from scipy.stats import norm

    paired = pd.concat(
        [
            strategy_returns.rename("strategy"),
            benchmark_returns.rename("benchmark"),
            risk_free.rename("rf"),
        ],
        axis=1,
    ).dropna()
    n = len(paired)
    if n < 3:
        raise ValueError("At least three paired monthly returns are required.")
    s1 = float((paired["strategy"] - paired["rf"]).mean() / paired["strategy"].std(ddof=1))
    s2 = float((paired["benchmark"] - paired["rf"]).mean() / paired["benchmark"].std(ddof=1))
    rho = float(paired["strategy"].corr(paired["benchmark"]))
    variance = (
        2.0 * (1.0 - rho)
        + 0.5 * (s1**2 + s2**2 - 2.0 * rho**2 * s1 * s2)
    ) / n
    z_stat = (s1 - s2) / np.sqrt(variance) if variance > 0 else float("nan")
    return {
        "observations": n,
        "strategy_monthly_sharpe": s1,
        "benchmark_monthly_sharpe": s2,
        "return_correlation": rho,
        "z_statistic": float(z_stat),
        "one_sided_p_value": float(norm.sf(z_stat)),
    }


def run_us_paper_nb4_sharpe_tests(
    strategy_returns: pd.DataFrame,
    risk_free: pd.Series,
) -> pd.DataFrame:
    """Reproduce the U.S. individual/pairwise Sharpe tests in Tables 5-6."""
    comparisons = [
        ("NB4_optimal", "buy_hold"),
        ("10_month_SMA", "buy_hold"),
        ("12_month_momentum", "buy_hold"),
        ("NB4_optimal", "12_month_momentum"),
        ("NB4_optimal", "10_month_SMA"),
        ("10_month_SMA", "12_month_momentum"),
    ]
    rows = []
    for strategy, benchmark in comparisons:
        rows.append(
            {
                "strategy": strategy,
                "benchmark": benchmark,
                **jobson_korkie_memmel_test(
                    strategy_returns[strategy],
                    strategy_returns[benchmark],
                    risk_free,
                ),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    """Run theoretical variants and the frozen-weight U.S. empirical OOS test."""
    output = build_paper_variants()
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    output.to_csv(results_dir / "zakamulin_4217513_theoretical_weights.csv", index=False)
    summary = output.groupby(["q", "objective"]).agg(
        sharpe=("sharpe", "first"),
        alpha=("alpha", "first"),
        indicator_correlation=("indicator_correlation", "first"),
    )
    print("SSRN 4217513 theoretical MSM/ESMSM weight optimization")
    print(summary.to_string(float_format=lambda value: f"{value:.6f}"))

    historical_panel = load_us_monthly_market_history()
    dating_price_index = load_us_monthly_price_index()
    calibration_summary, calibration_nb = estimate_pagan_sossounov_calibration(
        historical_panel, price_index=dating_price_index
    )
    calibration_summary.to_csv(
        results_dir / "zakamulin_4217513_pagan_sossounov_summary.csv", index=False
    )
    calibration_nb.to_csv(
        results_dir / "zakamulin_4217513_pagan_sossounov_nb_fits.csv", index=False
    )
    print("Pagan-Sossounov independently dated 1875-1974 state calibration")
    print(calibration_summary.to_string(index=False, float_format=lambda value: f"{value:.6f}"))
    print(calibration_nb.to_string(index=False, float_format=lambda value: f"{value:.6f}"))

    acf_scores, acf_weights = run_us_empirical_oos()
    acf_scores.to_csv(results_dir / "zakamulin_4217513_us_acf_diagnostic.csv", index=False)
    acf_weights.to_csv(results_dir / "zakamulin_4217513_us_acf_diagnostic_weights.csv", index=False)

    us_scores, us_weights, us_returns = run_us_paper_nb4_oos()
    us_scores.to_csv(results_dir / "zakamulin_4217513_us_oos.csv", index=False)
    us_weights.to_csv(results_dir / "zakamulin_4217513_us_oos_weights.csv", index=False)
    us_returns.to_csv(results_dir / "zakamulin_4217513_us_oos_returns.csv", index_label="Date")
    rf_oos = load_us_monthly_market_history().loc[us_returns.index, "risk_free_return"]
    sharpe_tests = run_us_paper_nb4_sharpe_tests(us_returns, rf_oos)
    sharpe_tests.to_csv(results_dir / "zakamulin_4217513_us_oos_sharpe_tests.csv", index=False)
    print("U.S. paper-table NB(4) reconstruction: fixed Table 2/3 parameters, frozen OOS 1975-2020")
    print(us_scores.to_string(index=False, float_format=lambda value: f"{value:.6f}"))
    print("Raw empirical-ACF optimizer retained as a diagnostic, not the paper's NB(4) model")
    print(acf_scores.to_string(index=False, float_format=lambda value: f"{value:.6f}"))
    print(
        "Data note: Schwert's 1875-1925 return cache is local-only and git-ignored; "
        "the public French factor file begins in July 1926, so Jan-Jun 1926 are "
        "preserved as a missing gap rather than imputed."
    )


if __name__ == "__main__":
    main()

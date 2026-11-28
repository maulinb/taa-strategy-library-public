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

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm


@dataclass(frozen=True)
class RegimeParameters:
    annual_bull_mean: float = 0.25
    annual_bear_mean: float = -0.25
    annual_state_volatility: float = 0.18
    annual_risk_free: float = 0.04
    mean_bull_duration_months: float = 28.0
    mean_bear_duration_months: float = 14.0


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
    sigma_a = parameters.annual_state_volatility / np.sqrt(12.0)
    sigma_b = parameters.annual_state_volatility / np.sqrt(12.0)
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
    state_variance = (parameters.annual_state_volatility / np.sqrt(12.0)) ** 2
    mu = pi_a * mu_a + pi_b * mu_b
    variance = (
        state_variance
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


def main() -> None:
    """Spyder-friendly theoretical reproduction; does not require market data."""
    output = build_paper_variants()
    destination = (
        Path(__file__).resolve().parent / "results" / "zakamulin_4217513_theoretical_weights.csv"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(destination, index=False)
    summary = output.groupby(["q", "objective"]).agg(
        sharpe=("sharpe", "first"),
        alpha=("alpha", "first"),
        indicator_correlation=("indicator_correlation", "first"),
    )
    print("SSRN 4217513 theoretical MSM/ESMSM weight optimization")
    print(summary.to_string(float_format=lambda value: f"{value:.6f}"))
    print(
        "Empirical OOS replication remains blocked until the Schwert 1875-1925 "
        "U.S. monthly returns and historical RF series are sourced."
    )


if __name__ == "__main__":
    main()

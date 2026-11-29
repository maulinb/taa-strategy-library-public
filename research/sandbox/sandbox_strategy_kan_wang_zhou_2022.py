"""Sandbox implementation of Kan, Wang & Zhou (2022), risky-only RO2F rule.

The paper's optimal risky-only two-fund portfolio combines the sample GMV
portfolio with a sample zero-investment portfolio. This module implements
that construction and the published finite-sample kappa_2 * h_2 coefficient.

Important: psi_a_sq is an explicit required input. It is the paper's
finite-sample-adjusted signal-strength statistic; this module does not
replace it with the ordinary plug-in psi-hat squared. The primary article
text is still needed to encode its exact adjustment as a local estimator.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def _as_vector(x, name):
    out = np.asarray(x, dtype=float).reshape(-1)
    if out.size == 0 or not np.isfinite(out).all():
        raise ValueError(f"{name} must be a non-empty finite vector")
    return out


def _as_covariance(cov, n_assets):
    sigma = np.asarray(cov, dtype=float)
    if sigma.shape != (n_assets, n_assets):
        raise ValueError("covariance shape must match the number of assets")
    if not np.isfinite(sigma).all():
        raise ValueError("covariance must be finite")
    sigma = (sigma + sigma.T) / 2.0
    if np.linalg.eigvalsh(sigma).min() <= 0:
        raise ValueError("covariance matrix must be positive definite")
    return sigma


def optimal_combining_coefficient(sample_size, n_assets, risk_aversion, psi_a_sq):
    """Paper coefficient c_hat = kappa_2 * h_2(psi_a^2)."""
    t, n = int(sample_size), int(n_assets)
    gamma, psi = float(risk_aversion), float(psi_a_sq)
    if n < 2:
        raise ValueError("at least two risky assets are required")
    if t <= n + 3:
        raise ValueError("paper coefficient requires T > N + 3")
    if gamma <= 0 or not np.isfinite(gamma):
        raise ValueError("risk_aversion must be finite and positive")
    if psi < 0 or not np.isfinite(psi):
        raise ValueError("psi_a_sq must be finite and non-negative")
    kappa2 = ((t - n) * (t - n - 3)) / (gamma * t * (t - 2))
    h2 = psi / (psi + (n - 1) / t) if psi > 0 else 0.0
    return float(kappa2 * h2)


def risky_only_two_fund_weights(mean_returns, covariance, risk_aversion,
                                psi_a_sq, sample_size=None):
    """Compute w_RO2F = w_GMV + c_hat * w_zero-investment."""
    mu = _as_vector(mean_returns, "mean_returns")
    sigma = _as_covariance(covariance, mu.size)
    t = int(sample_size if sample_size is not None else 0)
    if t <= 0:
        raise ValueError("sample_size is required")
    ones = np.ones(mu.size, dtype=float)
    inv_one = np.linalg.solve(sigma, ones)
    denom = float(ones @ inv_one)
    if not np.isfinite(denom) or denom <= 0:
        raise ValueError("invalid GMV normalization")
    w_g = inv_one / denom
    mu_g = float(w_g @ mu)
    w_z = np.linalg.solve(sigma, mu - mu_g * ones)
    w_z = w_z - w_g * float(ones @ w_z)
    c_hat = optimal_combining_coefficient(t, mu.size, risk_aversion, psi_a_sq)
    return pd.Series(w_g + c_hat * w_z, index=range(mu.size), name="weight")


def rolling_ro2f_weights(returns, psi_a_sq, window=120, risk_aversion=3.0):
    """Trailing-window weights; psi_a_sq[t] must be adjusted using data <= t-1."""
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise TypeError("returns must be a non-empty DataFrame")
    if not returns.columns.is_unique or not returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if not returns.index.equals(psi_a_sq.index):
        raise ValueError("psi_a_sq must share the returns index")
    if window <= returns.shape[1] + 3:
        raise ValueError("window must exceed N + 3 for the paper coefficient")
    values = returns.astype(float)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("returns must be complete and finite; align data before calling")
    out = np.full(values.shape, np.nan, dtype=float)
    for i in range(window, len(values)):
        train = values.iloc[i-window:i]
        w = risky_only_two_fund_weights(
            train.mean().to_numpy(), train.cov().to_numpy(),
            risk_aversion=risk_aversion, psi_a_sq=float(psi_a_sq.iloc[i]),
            sample_size=window,
        )
        out[i, :] = w.to_numpy()
    return pd.DataFrame(out, index=values.index, columns=values.columns)


def apply_next_period_weights(returns, weights):
    """Apply weights formed at t to returns at t+1."""
    if not returns.index.equals(weights.index) or not returns.columns.equals(weights.columns):
        raise ValueError("returns and weights must have identical axes")
    return (weights.shift(1) * returns).sum(axis=1, min_count=returns.shape[1]).rename("ro2f_return")

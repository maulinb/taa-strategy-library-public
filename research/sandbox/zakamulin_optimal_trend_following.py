"""Zakamulin & Giner (2024), SSRN 4217513: optimal trend-following rules.

Implements the paper's theoretical NB(q) expanded-state Markov construction,
autocorrelation-to-AR conversion, and AR-coefficient return-weight rule.
The module is deliberately data-independent: empirical turning-point dating
(Pagan-Sossounov) and cross-market replication are separate validation stages.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

import numpy as np
from scipy.special import gammaln


@dataclass(frozen=True)
class NegativeBinomialFit:
    """MLE for the NB count-of-failures duration parameterization."""

    q: int
    p: float
    log_likelihood: float
    observations: int
    mean_duration: float

    @property
    def markov_mean_duration(self) -> float:
        """Expected expanded-chain sojourn including q transition steps."""
        return float(self.q / self.p)


def fit_negative_binomial_duration(
    durations: np.ndarray | list[int], max_q: int = 6
) -> NegativeBinomialFit:
    """Fit the paper's NB(q) law to observed *total* state durations.

    The source paper defines duration d >= q as the trial on which the q-th
    success occurs:
        f(d;q,p)=C(d-1,q-1) p**q (1-p)**(d-q).
    Here p is the Bernoulli success probability (the sub-state advance
    probability is q*alpha=p). For fixed integer q, the MLE is
    p_hat=q/mean(d). The implied expanded-chain mean sojourn is q/p_hat,
    equal to the sample mean total duration.
    """
    raw = np.asarray(durations)
    if raw.ndim != 1 or len(raw) < 2 or not np.isfinite(raw.astype(float)).all():
        raise ValueError("durations must contain at least two finite observations")
    if not np.equal(raw.astype(float), np.floor(raw.astype(float))).all():
        raise ValueError("durations must be integer month counts")
    values = raw.astype(int)
    if np.any(values < 1):
        raise ValueError("durations must be positive integer month counts")
    if max_q < 1:
        raise ValueError("max_q must be positive")
    best: NegativeBinomialFit | None = None
    mean_duration = float(values.mean())
    for q in range(1, max_q + 1):
        if np.any(values < q):
            continue
        p = q / mean_duration
        if not 0.0 < p <= 1.0:
            continue
        failures = values - q
        log_choose = gammaln(values) - gammaln(q) - gammaln(failures + 1)
        if p == 1.0:
            if np.any(failures):
                continue
            log_likelihood = 0.0
        else:
            log_likelihood = float(
                np.sum(log_choose + q * np.log(p) + failures * np.log1p(-p))
            )
        candidate = NegativeBinomialFit(
            q=q,
            p=float(p),
            log_likelihood=log_likelihood,
            observations=len(values),
            mean_duration=mean_duration,
        )
        if best is None or candidate.log_likelihood > best.log_likelihood:
            best = candidate
    if best is None:
        raise ValueError("No valid NB(q,p) fit for the supplied total durations.")
    return best


def expanded_state_transition_matrix(
    q: int, s: int, alpha: float, beta: float
) -> np.ndarray:
    """Build the paper's (q+s)-state expanded Markov transition matrix.

    Bull states A1..Aq have self-transition 1-q*alpha and advance probability
    q*alpha; Aq advances to bear B1. Bear states B1..Bs analogously use
    1-s*beta and s*beta, with Bs returning to bull A1.
    """
    if q < 1 or s < 1:
        raise ValueError("q and s must be positive integers")
    if not 0.0 < q * alpha < 1.0 or not 0.0 < s * beta < 1.0:
        raise ValueError("Require 0 < q*alpha < 1 and 0 < s*beta < 1")
    size = q + s
    matrix = np.zeros((size, size), dtype=float)
    for i in range(q):
        matrix[i, i] = 1.0 - q * alpha
        matrix[i, i + 1 if i < q - 1 else q] = q * alpha
    for j in range(s):
        row = q + j
        matrix[row, row] = 1.0 - s * beta
        matrix[row, row + 1 if j < s - 1 else 0] = s * beta
    if not np.allclose(matrix.sum(axis=1), 1.0):
        raise ArithmeticError("Expanded-state transition rows must sum to one")
    return matrix


def macro_transition_probabilities(
    transition: np.ndarray, q: int, s: int, max_lag: int
) -> tuple[np.ndarray, np.ndarray]:
    """Return p_AB(k), p_BA(k) by averaging expanded-state blocks (paper eq. 36)."""
    matrix = np.asarray(transition, dtype=float)
    if matrix.shape != (q + s, q + s) or max_lag < 1:
        raise ValueError("Transition matrix dimensions or max_lag are invalid")
    if not np.allclose(matrix.sum(axis=1), 1.0):
        raise ValueError("Transition matrix must be row-stochastic")
    bull_to_bear = np.empty(max_lag, dtype=float)
    bear_to_bull = np.empty(max_lag, dtype=float)
    power = np.eye(q + s)
    for lag in range(1, max_lag + 1):
        power = power @ matrix
        bull_to_bear[lag - 1] = power[:q, q:].sum() / q
        bear_to_bull[lag - 1] = power[q:, :q].sum() / s
    return bull_to_bear, bear_to_bull


def regime_return_autocorrelations(
    bull_to_bear: np.ndarray,
    bear_to_bull: np.ndarray,
    alpha: float,
    beta: float,
    bull_mean: float,
    bear_mean: float,
    bull_std: float,
    bear_std: float,
) -> np.ndarray:
    """Compute lagged return correlations from paper equation (14)."""
    p_ab = np.asarray(bull_to_bear, dtype=float)
    p_ba = np.asarray(bear_to_bull, dtype=float)
    if p_ab.ndim != 1 or p_ba.shape != p_ab.shape or len(p_ab) == 0:
        raise ValueError("Transition-probability arrays must be nonempty and equal length")
    if alpha <= 0.0 or beta <= 0.0 or bull_std <= 0.0 or bear_std <= 0.0:
        raise ValueError("State transition parameters and standard deviations must be positive")
    pi_bull = beta / (alpha + beta)
    pi_bear = alpha / (alpha + beta)
    delta_mean = bull_mean - bear_mean
    variance = (
        pi_bull * bull_std**2
        + pi_bear * bear_std**2
        + pi_bull * pi_bear * delta_mean**2
    )
    numerator = (
        pi_bull * pi_bear * delta_mean**2
        - delta_mean
        * (pi_bull * p_ab * bull_mean - pi_bear * p_ba * bear_mean)
    )
    return numerator / variance


def ar_coefficients_from_autocorrelations(
    autocorrelations: np.ndarray, order: int | None = None
) -> np.ndarray:
    """Solve the Yule-Walker equations for the AR coefficients (paper eq. 17)."""
    rho = np.asarray(autocorrelations, dtype=float)
    if rho.ndim != 1 or len(rho) == 0 or not np.isfinite(rho).all():
        raise ValueError("autocorrelations must be a nonempty finite vector")
    p = len(rho) if order is None else int(order)
    if p < 1 or p > len(rho):
        raise ValueError("order must be between one and the available autocorrelation count")
    lags = np.concatenate([[1.0], rho[: p - 1]])
    matrix = np.empty((p, p), dtype=float)
    for i in range(p):
        for j in range(p):
            matrix[i, j] = 1.0 if i == j else lags[abs(i - j)]
    try:
        return np.linalg.solve(matrix, rho[:p])
    except np.linalg.LinAlgError as exc:
        raise ValueError("Yule-Walker correlation matrix is singular") from exc


def normalized_ar_return_weights(
    ar_coefficients: np.ndarray, n_weights: int = 30
) -> np.ndarray:
    """Return the paper's practical optimal indicator weights, normalized to sum one."""
    phi = np.asarray(ar_coefficients, dtype=float)
    if phi.ndim != 1 or len(phi) == 0 or not np.isfinite(phi).all():
        raise ValueError("AR coefficients must be a nonempty finite vector")
    if not 1 <= n_weights <= len(phi):
        raise ValueError("n_weights must be between one and the number of AR coefficients")
    weights = phi[:n_weights].copy()
    total = float(weights.sum())
    if abs(total) < 1e-12:
        raise ValueError("Selected AR coefficients have near-zero sum; cannot normalize")
    return weights / total



def fit_semi_markov_optimal_weights(
    bull_durations: np.ndarray | list[int],
    bear_durations: np.ndarray | list[int],
    bull_mean: float,
    bear_mean: float,
    bull_std: float,
    bear_std: float,
    *,
    max_duration_shape: int = 6,
    ar_order: int = 100,
    n_weights: int = 30,
) -> dict[str, object]:
    """Fit both NB duration models and construct the paper's ESMSM return weights."""
    bull_fit = fit_negative_binomial_duration(bull_durations, max_duration_shape)
    bear_fit = fit_negative_binomial_duration(bear_durations, max_duration_shape)
    alpha = bull_fit.p / bull_fit.q
    beta = bear_fit.p / bear_fit.q
    transition = expanded_state_transition_matrix(
        bull_fit.q, bear_fit.q, alpha, beta
    )
    p_ab, p_ba = macro_transition_probabilities(
        transition, bull_fit.q, bear_fit.q, ar_order
    )
    rho = regime_return_autocorrelations(
        p_ab, p_ba, alpha, beta,
        bull_mean, bear_mean, bull_std, bear_std,
    )
    phi = ar_coefficients_from_autocorrelations(rho, order=ar_order)
    weights = normalized_ar_return_weights(phi, n_weights=n_weights)
    return {
        "bull_duration_fit": bull_fit,
        "bear_duration_fit": bear_fit,
        "alpha": float(alpha),
        "beta": float(beta),
        "transition_matrix": transition,
        "autocorrelations": rho,
        "ar_coefficients": phi,
        "return_weights": weights,
    }


def markov_ema_parameters(
    alpha: float,
    beta: float,
    bull_mean: float,
    bear_mean: float,
    bull_std: float,
    bear_std: float,
) -> dict[str, float]:
    """Closed-form Markov-model EMA parameters from paper equations (30)-(33).

    Returns ARMA persistence phi, invertible MA coefficient theta, EMA decay
    lambda=theta, and the equivalent SMA average-lag window n=(1+theta)/(1-theta).
    """
    if alpha <= 0 or beta <= 0 or alpha >= 1 or beta >= 1 or alpha + beta >= 1:
        raise ValueError("Require positive Markov transition probabilities with alpha+beta<1")
    if bull_std <= 0 or bear_std <= 0:
        raise ValueError("State standard deviations must be positive")
    phi = 1.0 - alpha - beta
    if abs(phi) < 1e-12:
        raise ValueError("Degenerate Markov persistence; EMA decay is not identified")
    pi_a = beta / (alpha + beta)
    pi_b = alpha / (alpha + beta)
    delta = bull_mean - bear_mean
    variance = pi_a * bull_std**2 + pi_b * bear_std**2 + pi_a * pi_b * delta**2
    c = pi_a * pi_b * delta**2 / variance
    if c >= 1.0:
        raise ValueError("Degenerate between-state variance")
    d = (1.0 + phi**2 * (1.0 - 2.0 * c)) / (2.0 * phi * (1.0 - c))
    discriminant = d**2 - 1.0
    if discriminant < 0.0:
        raise ValueError("No real invertible ARMA(1,1) solution for these parameters")
    theta = d - np.sign(d) * sqrt(discriminant)
    if not 0.0 < theta < 1.0:
        raise ValueError("Derived MA coefficient is outside the invertible EMA range")
    return {
        "ar_persistence": float(phi),
        "ema_decay": float(theta),
        "ema_equivalent_window": float((1.0 + theta) / (1.0 - theta)),
    }


def return_weight_indicator(returns: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Compute the current indicator using current and prior returns only."""
    r = np.asarray(returns, dtype=float)
    theta = np.asarray(weights, dtype=float)
    if r.ndim != 1 or theta.ndim != 1 or len(theta) == 0:
        raise ValueError("returns and weights must be one-dimensional")
    if not np.isfinite(theta).all():
        raise ValueError("weights must be finite")
    out = np.full(len(r), np.nan, dtype=float)
    for t in range(len(theta) - 1, len(r)):
        window = r[t - len(theta) + 1 : t + 1][::-1]
        if np.isfinite(window).all():
            out[t] = float(theta @ window)
    return out


def long_cash_strategy_returns(
    asset_returns: np.ndarray,
    risk_free_returns: np.ndarray,
    indicator: np.ndarray,
) -> np.ndarray:
    """Apply signal at t-1 to asset/cash return at t, as paper equation (38)."""
    risky = np.asarray(asset_returns, dtype=float)
    cash = np.asarray(risk_free_returns, dtype=float)
    signal = np.asarray(indicator, dtype=float)
    if risky.shape != cash.shape or risky.shape != signal.shape or risky.ndim != 1:
        raise ValueError("asset returns, risk-free returns, and indicator must align")
    out = np.full(len(risky), np.nan, dtype=float)
    held_long = signal[:-1] > 0.0
    valid = np.isfinite(risky[1:]) & np.isfinite(cash[1:]) & np.isfinite(signal[:-1])
    out[1:][valid] = np.where(held_long[valid], risky[1:][valid], cash[1:][valid])
    return out

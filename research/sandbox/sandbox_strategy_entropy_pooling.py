"""Meucci (2008) Fully Flexible Views / Entropy Pooling — sandbox.

PAPER METHOD:
  Keep the joint scenario panel fixed and change only its probabilities.
  The full-confidence posterior minimizes discrete KL divergence from the
  prior subject to lower/upper bounds on arbitrary scenario-view functions.
  The dual optimizer has dimension proportional to the number of active
  views, not the number of scenarios. Confidence and multiple-user opinions
  are combined by probability pooling.

STRATEGY WRAPPER:
  ep_prior is the no-view control. ep_mom is an illustrative, researcher-
  specified 12-minus-1 momentum view; Meucci does not prescribe momentum.
  The posterior distribution feeds a separate long-only max-Sharpe or
  mean-CVaR allocator. Allocation is a research choice, not part of EP.

LIMITATIONS:
  Generic nonlinear scenario features and expectation bounds are supported.
  Helpers cover quantile, ranking, volatility, correlation-moment, and tail-
  mass views; full parametric copula/marginal fitting remains unimplemented.
  The method is not inherently a crash filter or return predictor.

TIMING:
  Decisions are formed from actual month-end closes; weights take effect on
  the next trading day through the repository Algo execution convention.
  See research/sandbox/ENTROPY_POOLING_REBUILD_NOTES.md for scope and tests.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from tqdm import tqdm

from algo import Algo

DATA_SOURCES = {
    "yahoo": ["SPY", "QQQ", "IEF", "GLD", "DBC", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_TICKERS = ("SPY", "QQQ", "IEF", "GLD", "DBC", "BIL")


def entropy_pooling_views(
    scenario_views,
    *,
    prior=None,
    lower=None,
    upper=None,
    confidence=1.0,
    maxiter=2000,
    tol=1e-10,
):
    """Meucci discrete EP via a dual problem with dimension tied to views.

    scenario_views is J-by-K and contains arbitrary functions of joint
    scenarios. The posterior minimizes KL subject to lower/upper bounds on
    their expectations. Infinite bounds omit a side of a view.
    """
    from scipy.special import logsumexp

    v = np.asarray(scenario_views, dtype=float)
    if v.ndim == 1:
        v = v.reshape(-1, 1)
    if v.ndim != 2 or v.shape[0] < 2 or v.shape[1] < 1 or not np.isfinite(v).all():
        raise ValueError("scenario_views must be a finite J-by-K array")
    j, k = v.shape
    p0 = np.full(j, 1.0 / j) if prior is None else np.asarray(prior, dtype=float)
    if p0.shape != (j,) or not np.isfinite(p0).all() or np.any(p0 <= 0):
        raise ValueError("prior must contain J strictly positive probabilities")
    p0 = p0 / p0.sum()
    lo = np.full(k, -np.inf) if lower is None else np.asarray(lower, dtype=float)
    hi = np.full(k, np.inf) if upper is None else np.asarray(upper, dtype=float)
    if lo.shape != (k,) or hi.shape != (k,) or np.isnan(lo).any() or np.isnan(hi).any():
        raise ValueError("bounds must have one non-NaN value per view")
    if np.any(lo > hi) or np.any(~np.isfinite(lo) & ~np.isfinite(hi)):
        raise ValueError("each view requires valid lower or upper bounds")
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be in [0, 1]")

    prior_values = p0 @ v
    if confidence == 0.0:
        return p0.copy(), {
            "kl_divergence": 0.0,
            "view_values": prior_values,
            "full_confidence_view_values": prior_values,
            "lower": lo,
            "upper": hi,
            "prior_view_values": prior_values,
            "success": True,
            "message": "Zero confidence: prior retained.",
            "dual_dimension": 0,
        }

    # Scale the view features. Dual variables are nonnegative multipliers
    # for lower and upper inequalities, so the solve is at most 2*K dimensional.
    scale = np.std(v, axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    z = (v - prior_values) / scale
    lz = (lo - prior_values) / scale
    uz = (hi - prior_values) / scale
    has_l, has_u = np.isfinite(lz), np.isfinite(uz)
    bounds = [(0.0, None) if flag else (0.0, 0.0) for flag in np.r_[has_l, has_u]]

    def dual(theta):
        lam, mu = theta[:k], theta[k:]
        logits = np.log(p0) + z @ (lam - mu)
        log_z = logsumexp(logits)
        q = np.exp(logits - log_z)
        mean_z = q @ z
        value = log_z - np.dot(lam[has_l], lz[has_l]) + np.dot(mu[has_u], uz[has_u])
        grad = np.r_[
            mean_z - np.where(has_l, lz, 0.0),
            np.where(has_u, uz, 0.0) - mean_z,
        ]
        return float(value), grad

    result = minimize(
        dual,
        np.zeros(2 * k),
        jac=True,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": maxiter, "ftol": tol, "gtol": 1e-8, "maxls": 50},
    )
    if not result.success and np.linalg.norm(result.jac, ord=np.inf) > 2e-5:
        raise ValueError(f"entropy-pooling dual optimization failed: {result.message}")
    lam, mu = result.x[:k], result.x[k:]
    logits = np.log(p0) + z @ (lam - mu)
    p_full = np.exp(logits - logsumexp(logits))
    full_values = p_full @ v
    if np.any(full_values < lo - 2e-6) or np.any(full_values > hi + 2e-6):
        raise ValueError("entropy-pooling dual solution violates requested views")
    p = (1.0 - confidence) * p0 + confidence * p_full
    eps = np.finfo(float).tiny
    kl = float(np.sum(p_full * np.log(np.maximum(p_full, eps) / p0)))
    return p, {
        "kl_divergence": kl,
        "view_values": p @ v,
        "full_confidence_view_values": full_values,
        "lower": lo.copy(),
        "upper": hi.copy(),
        "prior_view_values": prior_values,
        "full_confidence_probabilities": p_full,
        "dual_variables": result.x.copy(),
        "dual_dimension": int(np.sum(np.r_[has_l, has_u])),
        "success": True,
        "message": str(result.message),
    }


def entropy_pooling(
    scenarios,
    *,
    prior=None,
    view_matrix=None,
    view_lower=None,
    view_upper=None,
    confidence=1.0,
    maxiter=2000,
    tol=1e-10,
):
    """Compatibility wrapper for linear views on scenario-factor returns."""
    x = np.asarray(scenarios, dtype=float)
    if x.ndim != 2 or x.shape[0] < 3 or x.shape[1] < 1 or not np.isfinite(x).all():
        raise ValueError("scenarios must be a finite J-by-N array with J>=3")
    if view_matrix is None:
        if view_lower is not None or view_upper is not None:
            raise ValueError("view bounds require view_matrix")
        p = np.full(len(x), 1.0 / len(x)) if prior is None else np.asarray(prior, dtype=float)
        if p.shape != (len(x),) or not np.isfinite(p).all() or np.any(p <= 0) or p.sum() <= 0:
            raise ValueError("prior must contain J finite, strictly positive probabilities")
        p = p / p.sum()
        return p.copy(), {
            "kl_divergence": 0.0,
            "view_values": np.array([]),
            "lower": np.array([]),
            "upper": np.array([]),
            "prior_view_values": np.array([]),
            "success": True,
            "message": "No views: posterior equals prior.",
        }
    a = np.asarray(view_matrix, dtype=float)
    if a.ndim == 1:
        a = a.reshape(1, -1)
    if a.ndim != 2 or a.shape[1] != x.shape[1]:
        raise ValueError("view_matrix must have shape (n_views, n_assets)")
    lo = np.full(a.shape[0], -np.inf) if view_lower is None else np.asarray(view_lower, dtype=float)
    hi = np.full(a.shape[0], np.inf) if view_upper is None else np.asarray(view_upper, dtype=float)
    return entropy_pooling_views(
        x @ a.T,
        prior=prior,
        lower=lo,
        upper=hi,
        confidence=confidence,
        maxiter=maxiter,
        tol=tol,
    )


def pool_confidence(prior, full_confidence_posterior, confidence):
    """Meucci opinion pooling: (1-c)*prior + c*full-confidence posterior."""
    p0 = np.asarray(prior, dtype=float)
    p1 = np.asarray(full_confidence_posterior, dtype=float)
    if p0.shape != p1.shape or not 0 <= confidence <= 1:
        raise ValueError("probability shapes must match and confidence must be in [0, 1]")
    if np.any(p0 < 0) or np.any(p1 < 0) or not np.isclose(p0.sum(), 1) or not np.isclose(p1.sum(), 1):
        raise ValueError("probabilities must be nonnegative and sum to one")
    return (1.0 - confidence) * p0 + confidence * p1


def quantile_threshold_view(values, threshold, *, quantile=0.5, direction="above"):
    """Encode a posterior quantile-vs-threshold statement as a mass view.

    direction='above' constrains P(V < threshold) <= quantile; direction
    'below' constrains P(V <= threshold) >= quantile. This is the discrete
    probability-mass construction used for median/quantile views in Meucci's
    worked example.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("values must be a finite one-dimensional scenario vector")
    if not 0.0 < quantile < 1.0 or direction not in {"above", "below"}:
        raise ValueError("quantile must be in (0, 1) and direction above or below")
    if direction == "above":
        indicator = (x < threshold).astype(float)
        return indicator, -np.inf, float(quantile)
    indicator = (x <= threshold).astype(float)
    return indicator, float(quantile), np.inf


def ranking_view(values_left, values_right):
    """Return the scenario feature and lower bound for E[V_left] >= E[V_right]."""
    left = np.asarray(values_left, dtype=float)
    right = np.asarray(values_right, dtype=float)
    if left.shape != right.shape or left.ndim != 1 or not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("ranking views require finite, matching scenario vectors")
    return left - right, 0.0, np.inf


def volatility_moment_view(
    values,
    target_volatility,
    *,
    direction="above",
    reference_mean=None,
):
    """Meucci's second-moment representation of a volatility view.

    The paper translates a volatility bound into a bound on E[V**2] using
    the prior sample mean: E_tilde[V**2] >=/< m_prior**2 + sigma_target**2.
    This is the paper's linear moment constraint, not a nonlinear re-estimate
    of posterior standard deviation when the posterior mean also moves.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all() or target_volatility < 0:
        raise ValueError("values must be finite and target_volatility nonnegative")
    if direction not in {"above", "below"}:
        raise ValueError("direction must be above or below")
    mean = float(np.mean(x) if reference_mean is None else reference_mean)
    second_moment = mean**2 + float(target_volatility) ** 2
    feature = x**2
    if direction == "above":
        return feature, second_moment, np.inf
    return feature, -np.inf, second_moment


def correlation_moment_view(
    values_left,
    values_right,
    target_correlation,
    *,
    direction="equal",
):
    """Meucci's cross-moment encoding for a correlation stress view."""
    left = np.asarray(values_left, dtype=float)
    right = np.asarray(values_right, dtype=float)
    if left.ndim != 1 or left.shape != right.shape or not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError("correlation view inputs must be finite matching vectors")
    if not -1.0 <= target_correlation <= 1.0:
        raise ValueError("target_correlation must be in [-1, 1]")
    if direction not in {"above", "below", "equal"}:
        raise ValueError("direction must be above, below, or equal")
    target_cross_moment = np.mean(left) * np.mean(right) + target_correlation * np.std(left) * np.std(right)
    feature = left * right
    if direction == "above":
        return feature, target_cross_moment, np.inf
    if direction == "below":
        return feature, -np.inf, target_cross_moment
    return feature, target_cross_moment, target_cross_moment


def tail_dependence_view(rank_panel, thresholds, target_probability, *, direction="above"):
    """Constrain empirical copula tail mass using scenario rank uniforms."""
    ranks = np.asarray(rank_panel, dtype=float)
    thresholds = np.asarray(thresholds, dtype=float)
    if ranks.ndim != 2 or thresholds.shape != (ranks.shape[1],):
        raise ValueError("rank_panel must be J-by-K and thresholds must be length K")
    if not np.isfinite(ranks).all() or np.any((ranks < 0) | (ranks > 1)):
        raise ValueError("rank_panel must contain finite pseudo-observations in [0, 1]")
    if np.any((thresholds < 0) | (thresholds > 1)):
        raise ValueError("thresholds must be in [0, 1]")
    if not 0.0 <= target_probability <= 1.0 or direction not in {"above", "below"}:
        raise ValueError("invalid target probability or direction")
    event = np.all(ranks <= thresholds, axis=1).astype(float)
    if direction == "above":
        return event, float(target_probability), np.inf
    return event, -np.inf, float(target_probability)


def entropy_pooling_multiuser(prior, view_sets, confidence_weights):
    """Pool independent full-confidence user posteriors as in Meucci (2008).

    Each view_sets item is a dict with scenario_views and optional lower/upper
    bounds. Confidence weights are assigned to each user's posterior; any
    unallocated confidence remains on the reference prior.
    """
    p0 = np.asarray(prior, dtype=float)
    weights = np.asarray(confidence_weights, dtype=float)
    if p0.ndim != 1 or np.any(p0 <= 0) or not np.isfinite(p0).all():
        raise ValueError("prior must be a strictly positive probability vector")
    p0 = p0 / p0.sum()
    if weights.shape != (len(view_sets),) or np.any(weights < 0) or not np.isfinite(weights).all():
        raise ValueError("one nonnegative confidence weight is required per user")
    if weights.sum() > 1.0 + 1e-12:
        raise ValueError("user confidence weights cannot sum above one")
    posterior = (1.0 - weights.sum()) * p0
    diagnostics = []
    for view_set, confidence in zip(view_sets, weights, strict=True):
        q, diag = entropy_pooling_views(
            view_set["scenario_views"],
            prior=p0,
            lower=view_set.get("lower"),
            upper=view_set.get("upper"),
            confidence=1.0,
        )
        posterior += confidence * q
        diagnostics.append(diag)
    return posterior / posterior.sum(), {
        "user_diagnostics": diagnostics,
        "confidence_weights": weights.copy(),
        "prior_confidence": float(1.0 - weights.sum()),
    }


def normal_linear_mean_posterior(mean, covariance, view_matrix, target_mean):
    """Meucci's closed-form normal-prior posterior for linear mean views.

    Implements the paper's analytical result:
    mu_tilde = mu + Sigma Q.T (Q Sigma Q.T)^-1 (target - Q mu).
    This is useful as an independent benchmark for the scenario-based solver.
    """
    mu = np.asarray(mean, dtype=float)
    sigma = np.asarray(covariance, dtype=float)
    q = np.asarray(view_matrix, dtype=float)
    target = np.asarray(target_mean, dtype=float)
    if q.ndim == 1:
        q = q.reshape(1, -1)
    if (
        mu.ndim != 1
        or sigma.shape != (len(mu), len(mu))
        or q.ndim != 2
        or q.shape[1] != len(mu)
        or target.shape != (q.shape[0],)
        or not np.isfinite(mu).all()
        or not np.isfinite(sigma).all()
        or not np.isfinite(q).all()
        or not np.isfinite(target).all()
    ):
        raise ValueError("incompatible or non-finite normal-prior view inputs")
    projected_cov = q @ sigma @ q.T
    adjustment = sigma @ q.T @ np.linalg.solve(projected_cov, target - q @ mu)
    return mu + adjustment, sigma.copy()


def normal_linear_covariance_posterior(covariance, view_matrix, target_covariance):
    """Meucci's closed-form Gaussian-prior posterior for linear covariance views."""
    sigma = np.asarray(covariance, dtype=float)
    g = np.asarray(view_matrix, dtype=float)
    target = np.asarray(target_covariance, dtype=float)
    if g.ndim == 1:
        g = g.reshape(1, -1)
    if (
        sigma.ndim != 2
        or sigma.shape[0] != sigma.shape[1]
        or g.ndim != 2
        or g.shape[1] != sigma.shape[0]
        or target.shape != (g.shape[0], g.shape[0])
        or not np.isfinite(sigma).all()
        or not np.isfinite(g).all()
        or not np.isfinite(target).all()
    ):
        raise ValueError("incompatible or non-finite covariance-view inputs")
    projected = g @ sigma @ g.T
    inv_projected = np.linalg.inv(projected)
    adjusted = sigma + sigma @ g.T @ inv_projected @ (target - projected) @ inv_projected @ g @ sigma
    adjusted = (adjusted + adjusted.T) / 2.0
    if np.linalg.eigvalsh(adjusted).min() <= 0:
        raise ValueError("target covariance produces a non-positive-definite posterior")
    return adjusted


def posterior_moments(scenarios: np.ndarray, probabilities: np.ndarray):
    x = np.asarray(scenarios, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    if x.ndim != 2 or p.shape != (len(x),) or np.any(p < 0) or not np.isclose(p.sum(), 1.0):
        raise ValueError("invalid scenarios or posterior probabilities")
    mu = p @ x
    centered = x - mu
    cov = (centered * p[:, None]).T @ centered
    cov = (cov + cov.T) / 2.0
    return mu, cov


def max_sharpe_weights(
    mean: np.ndarray,
    covariance: np.ndarray,
    *,
    risk_free: float = 0.0,
    max_weight: float = 0.60,
) -> np.ndarray:
    """Long-only fully-invested max-Sharpe portfolio with a per-asset cap."""
    mu = np.asarray(mean, dtype=float)
    cov = np.asarray(covariance, dtype=float)
    n = len(mu)
    if cov.shape != (n, n) or not np.isfinite(mu).all() or not np.isfinite(cov).all():
        raise ValueError("mean/covariance dimensions or values are invalid")
    if not 1.0 / n <= max_weight <= 1.0:
        raise ValueError("max_weight must be in [1/N, 1]")
    cov = (cov + cov.T) / 2.0
    # Small ridge makes the optimizer robust to collinearity without changing
    # the reported posterior moments.
    ridge = max(float(np.trace(cov) / n) * 1e-8, 1e-12)
    cov_opt = cov + ridge * np.eye(n)

    def neg_sharpe(w):
        variance = float(w @ cov_opt @ w)
        if variance <= 1e-20:
            return 1e6
        excess = float(w @ mu - risk_free)
        return -excess / np.sqrt(variance)

    def neg_sharpe_gradient(w):
        variance = float(w @ cov_opt @ w)
        if variance <= 1e-20:
            return np.zeros_like(w)
        excess = float(w @ mu - risk_free)
        return -mu / np.sqrt(variance) + excess * (cov_opt @ w) / variance**1.5

    constraints = [
        {
            "type": "eq",
            "fun": lambda w: w.sum() - 1.0,
            "jac": lambda w: np.ones_like(w),
        }
    ]
    starts = [np.full(n, 1.0 / n)]
    # Multiple feasible starts reduce sensitivity to flat/ill-conditioned
    # Sharpe surfaces and SLSQP's line-search termination criteria.
    best_asset = int(np.argmax(mu - risk_free))
    concentrated = np.full(n, (1.0 - max_weight) / (n - 1))
    concentrated[best_asset] = max_weight
    starts.append(concentrated)
    starts.extend(np.eye(n)[i] * max_weight + (1.0 - max_weight) / (n - 1) * (1.0 - np.eye(n)[i]) for i in range(n))
    candidates = []
    for start in starts:
        res = minimize(
            neg_sharpe,
            start,
            jac=neg_sharpe_gradient,
            method="SLSQP",
            bounds=[(0.0, max_weight)] * n,
            constraints=constraints,
            options={"maxiter": 2000, "ftol": 1e-11},
        )
        candidate = np.asarray(res.x, dtype=float)
        feasible = (
            candidate.shape == (n,)
            and np.isfinite(candidate).all()
            and np.all(candidate >= -1e-7)
            and np.all(candidate <= max_weight + 1e-7)
            and abs(float(candidate.sum()) - 1.0) <= 1e-6
        )
        if feasible and np.isfinite(neg_sharpe(candidate)):
            candidates.append(candidate)
    if not candidates:
        raise ValueError("maximum-Sharpe optimization failed to find a feasible solution")
    w = min(candidates, key=neg_sharpe)
    w = np.clip(w, 0.0, max_weight)
    w /= w.sum()
    return w


def entropy_pooling_view_confidence(
    prior,
    scenario_views,
    lower,
    upper,
    confidences,
    *,
    max_views=10,
):
    """Meucci A.4.2 confidence pooling for individually weighted views.

    A confidence c_k is the probability that view k is correct. The method
    assigns probabilities to subsets of simultaneously correct views using
    the paper's inclusion-exclusion construction, solves EP for each subset
    with positive mass, and mixes those posteriors with the reference prior.
    Complexity is exponential in the number of views, so max_views is guarded.
    """
    from itertools import combinations

    v = np.asarray(scenario_views, dtype=float)
    if v.ndim == 1:
        v = v.reshape(-1, 1)
    if v.ndim != 2 or not np.isfinite(v).all():
        raise ValueError("scenario_views must be a finite J-by-K array")
    j, k = v.shape
    p0 = np.asarray(prior, dtype=float)
    if p0.shape != (j,) or not np.isfinite(p0).all() or np.any(p0 <= 0) or p0.sum() <= 0:
        raise ValueError("prior must contain J finite, strictly positive probabilities")
    p0 = p0 / p0.sum()
    lo = np.asarray(lower, dtype=float)
    hi = np.asarray(upper, dtype=float)
    confidence = np.asarray(confidences, dtype=float)
    if p0.shape != (j,) or np.any(p0 <= 0) or not np.isfinite(p0).all():
        raise ValueError("prior must contain J strictly positive probabilities")
    if lo.shape != (k,) or hi.shape != (k,) or np.isnan(lo).any() or np.isnan(hi).any() or np.any(lo > hi):
        raise ValueError("lower and upper bounds must have one valid value per view")
    if confidence.shape != (k,) or not np.isfinite(confidence).all() or np.any((confidence < 0) | (confidence > 1)):
        raise ValueError("confidences must be K finite values in [0, 1]")
    if k > max_views:
        raise ValueError(f"{k} views exceed max_views={max_views}; subset pooling is exponential")

    subsets = [subset for size in range(k, 0, -1) for subset in combinations(range(k), size)]
    masses = {}
    for subset in subsets:
        supersets_mass = sum(mass for superset, mass in masses.items() if set(subset) < set(superset))
        masses[subset] = float(np.min(confidence[list(subset)]) - supersets_mass)
        if masses[subset] < -1e-10:
            raise ValueError("view confidences imply negative subset probability mass")
        masses[subset] = max(0.0, masses[subset])
    empty_mass = 1.0 - sum(masses.values())
    if empty_mass < -1e-10:
        raise ValueError("view confidences imply total subset probability above one")
    empty_mass = max(0.0, empty_mass)

    posterior = empty_mass * p0
    subset_diagnostics = {}
    for subset, mass in masses.items():
        if mass <= 1e-12:
            continue
        idx = list(subset)
        q, diag = entropy_pooling_views(v[:, idx], prior=p0, lower=lo[idx], upper=hi[idx])
        posterior += mass * q
        subset_diagnostics[subset] = diag
    posterior /= posterior.sum()
    return posterior, {
        "subset_confidences": {**masses, tuple(): empty_mass},
        "prior_confidence": empty_mass,
        "subset_diagnostics": subset_diagnostics,
        "success": True,
    }


def entropy_pooling_multiuser_view_confidence(prior, user_view_sets, *, max_views=10):
    """Meucci A.4.4/A.4.5: multiple users with view-specific confidences.

    Each user entry contains scenario_views, lower, upper, overall_confidence,
    and optional view_confidences. Effective view confidence is the product
    of user-level and within-user confidence, then the general subset-pooling
    construction is applied to all views jointly.
    """
    panels, lowers, uppers, confidences = [], [], [], []
    n_scenarios = len(np.asarray(prior))
    for user in user_view_sets:
        panel = np.asarray(user["scenario_views"], dtype=float)
        if panel.ndim == 1:
            panel = panel.reshape(-1, 1)
        if panel.ndim != 2 or panel.shape[0] != n_scenarios:
            raise ValueError("all users must supply scenario panels with the same J rows")
        k = panel.shape[1]
        lower = np.asarray(user["lower"], dtype=float)
        upper = np.asarray(user["upper"], dtype=float)
        relative = np.asarray(user.get("view_confidences", np.ones(k)), dtype=float)
        overall = float(user["overall_confidence"])
        if (
            lower.shape != (k,)
            or upper.shape != (k,)
            or relative.shape != (k,)
            or not 0.0 <= overall <= 1.0
            or np.any((relative < 0) | (relative > 1))
        ):
            raise ValueError("invalid user view bounds or confidence settings")
        panels.append(panel)
        lowers.append(lower)
        uppers.append(upper)
        confidences.append(overall * relative)
    if not panels:
        p0 = np.asarray(prior, dtype=float)
        if p0.ndim != 1 or not np.isfinite(p0).all() or np.any(p0 <= 0) or p0.sum() <= 0:
            raise ValueError("prior must contain finite, strictly positive probabilities")
        p0 = p0 / p0.sum()
        return p0, {"effective_view_confidences": np.array([]), "success": True}
    effective = np.concatenate(confidences)
    posterior, diag = entropy_pooling_view_confidence(
        prior,
        np.column_stack(panels),
        np.concatenate(lowers),
        np.concatenate(uppers),
        effective,
        max_views=max_views,
    )
    diag["effective_view_confidences"] = effective
    return posterior, diag


def mean_cvar_weights(
    scenarios,
    probabilities,
    *,
    risk_aversion=1.0,
    alpha=0.95,
    max_weight=0.60,
):
    """Long-only mean-CVaR allocation via the Rockafellar-Uryasev LP."""
    from scipy.optimize import linprog

    x = np.asarray(scenarios, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    if x.ndim != 2 or p.shape != (len(x),) or not np.isfinite(x).all():
        raise ValueError("scenarios and probabilities have incompatible dimensions")
    if np.any(p < 0) or not np.isclose(p.sum(), 1.0):
        raise ValueError("probabilities must be nonnegative and sum to one")
    if risk_aversion <= 0 or not 0 < alpha < 1:
        raise ValueError("risk_aversion must be positive and alpha must be in (0, 1)")
    n_assets = x.shape[1]
    if not 1.0 / n_assets <= max_weight <= 1.0:
        raise ValueError("max_weight must be in [1/N, 1]")
    n_scenarios = x.shape[0]
    objective = np.r_[-(p @ x), risk_aversion, risk_aversion * p / (1.0 - alpha)]
    a_ub = np.zeros((n_scenarios, n_assets + 1 + n_scenarios))
    a_ub[:, :n_assets] = -x
    a_ub[:, n_assets] = -1.0
    a_ub[:, n_assets + 1 :] = -np.eye(n_scenarios)
    a_eq = np.zeros((1, n_assets + 1 + n_scenarios))
    a_eq[0, :n_assets] = 1.0
    bounds = [(0.0, max_weight)] * n_assets + [(None, None)] + [(0.0, None)] * n_scenarios
    result = linprog(
        objective,
        A_ub=a_ub,
        b_ub=np.zeros(n_scenarios),
        A_eq=a_eq,
        b_eq=np.array([1.0]),
        bounds=bounds,
        method="highs",
    )
    if not result.success:
        raise ValueError(f"mean-CVaR allocation failed: {result.message}")
    return result.x[:n_assets]


def _momentum_view(monthly_prices: pd.DataFrame, scenarios: np.ndarray, strength: float):
    """Build one causal cross-sectional 12-minus-1 momentum-spread view."""
    if len(monthly_prices) < 13:
        raise ValueError("at least 13 month-end prices are required for 12-1 momentum")
    mom = (monthly_prices.iloc[-2] / monthly_prices.iloc[-13] - 1.0).to_numpy(float)
    mom = mom - mom.mean()
    norm = float(np.linalg.norm(mom))
    if norm < 1e-12:
        return None, None
    q = mom / norm
    spread_scenarios = scenarios @ q
    scale = float(np.std(spread_scenarios, ddof=1))
    if not np.isfinite(scale) or scale < 1e-12:
        return None, None
    # The threshold is deliberately conservative and explicitly a
    # reconstruction choice, not a Meucci-specified parameter.
    return q.reshape(1, -1), np.array([strength * scale])


class EntropyPooling(Algo):
    """Discrete-scenario Meucci entropy pooling with prior and momentum modes."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self,
        mode="ep_mom",
        lookback=60,
        max_weight=0.60,
        view_strength=0.10,
        risk_free_monthly=0.0,
        view_confidence=1.0,
        allocator="max_sharpe",
        risk_aversion=1.0,
        cvar_alpha=0.95,
        tickers=None,
        **kwargs,
    ):
        if mode not in {"ep_prior", "ep_mom"}:
            raise ValueError("mode must be ep_prior or ep_mom")
        if lookback < 12 or max_weight <= 0 or view_strength < 0:
            raise ValueError("invalid lookback, max_weight, or view_strength")
        super().__init__(min_history_months=lookback + 1, **kwargs)
        self.mode = mode
        self.lookback = int(lookback)
        self.max_weight = float(max_weight)
        self.view_strength = float(view_strength)
        self.risk_free_monthly = float(risk_free_monthly)
        self.view_confidence = float(view_confidence)
        if allocator not in {"max_sharpe", "mean_cvar"}:
            raise ValueError("allocator must be max_sharpe or mean_cvar")
        self.allocator = allocator
        self.risk_aversion = float(risk_aversion)
        self.cvar_alpha = float(cvar_alpha)
        if not 0.0 <= self.view_confidence <= 1.0:
            raise ValueError("view_confidence must be in [0, 1]")
        self.tickers = list(tickers or DEFAULT_TICKERS)
        self._month_ends = set()
        self.diagnostics_history = []

    @classmethod
    def from_registry(cls, mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"unknown Entropy Pooling mode: {mode}")
        cfg = dict(MODE_REGISTRY[mode])
        cfg.update(kwargs)
        return cls(mode=mode, **cfg)

    def required_tickers(self):
        return list(self.tickers)

    def weights(self, X, min_history=None, log_progress=True):
        """Record close-t decisions on row t for AlgoResult's B.shift(1) path.

        AlgoResult interprets B[t] as the close-t target held over (t, t+1].
        Therefore this strategy writes the result of step() onto B[t] after
        computing it from history through t. The inherited Algo.run() remains
        in use; this small weights override avoids a second one-session lag
        from writing last_b before calling step().
        """
        self.compute_validity_dates(X)
        if self.min_history_offset_date is None:
            raise ValueError("No date with valid (non-NaN) data for all tickers; cannot compute weights.")
        B = X.copy() * 0.0
        last_b = self.init_weights(X.columns)
        if isinstance(last_b, np.ndarray):
            last_b = pd.Series(last_b, index=X.columns)
        self.init_step(X)
        iterator = tqdm(
            X.iterrows(),
            total=len(X),
            desc=f"{self.__class__.__name__} Progress",
            disable=not log_progress,
            file=sys.stdout,
            ascii=True,
        )
        for t, (date, x) in enumerate(iterator):
            # B stores actual post-close portfolio weights, not a static target
            # repeated every day. Between scheduled rebalances, let holdings
            # drift with realized close-to-close asset returns. AlgoResult then
            # applies B[t-1] to day-t returns and its turnover calculation sees
            # trades only when a new target differs from drifted holdings.
            if t > 0 and float(last_b.abs().sum()) > 0.0:
                previous_prices = X.iloc[t - 1]
                current_prices = X.iloc[t]
                relatives = current_prices.div(previous_prices.replace(0.0, np.nan))
                relatives = relatives.replace([np.inf, -np.inf], np.nan).fillna(1.0)
                drifted = last_b.mul(relatives)
                portfolio_gross = float(drifted.sum())
                if np.isfinite(portfolio_gross) and portfolio_gross > 0.0:
                    last_b = drifted / portfolio_gross

            if date < self.min_history_offset_date or date < self.warmup_offset_date:
                B.iloc[t] = last_b
                continue
            if t % self.frequency != 0:
                B.iloc[t] = last_b
                continue
            history = X.loc[:date]
            last_b = self.step(x, last_b, history)
            B.iloc[t] = last_b
            if self.first_allocation_date is None and float(last_b.abs().sum()) > 0.0:
                self.first_allocation_date = date
        return B

    def init_step(self, X):
        idx = pd.DatetimeIndex(X.index)
        month_ends = pd.Series(idx, index=idx).groupby(idx.to_period("M")).last()
        self._month_ends = set(month_ends.to_list())

    def step(self, x, last_b, history):
        date = history.index[-1]
        if date not in self._month_ends:
            return last_b
        prices = history.loc[:date, self.tickers].dropna(how="any")
        monthly_prices = prices.resample("ME").last().dropna(how="any")
        monthly_returns = monthly_prices.pct_change().dropna(how="any")
        if len(monthly_returns) < max(self.lookback, 12):
            return last_b
        scenarios = monthly_returns.iloc[-self.lookback :].to_numpy(float)
        prior = np.full(len(scenarios), 1.0 / len(scenarios))
        view_matrix = view_lower = None
        if self.mode == "ep_mom":
            view_matrix, view_lower = _momentum_view(monthly_prices, scenarios, self.view_strength)
        posterior, diag = entropy_pooling(
            scenarios,
            prior=prior,
            view_matrix=view_matrix,
            view_lower=view_lower,
            confidence=self.view_confidence,
        )
        mean, covariance = posterior_moments(scenarios, posterior)
        if self.allocator == "mean_cvar":
            weights = mean_cvar_weights(
                scenarios,
                posterior,
                risk_aversion=self.risk_aversion,
                alpha=self.cvar_alpha,
                max_weight=self.max_weight,
            )
        else:
            weights = max_sharpe_weights(
                mean,
                covariance,
                risk_free=self.risk_free_monthly,
                max_weight=self.max_weight,
            )
        self.last_diagnostics = {
            **diag,
            "posterior_mean": mean,
            "posterior_covariance": covariance,
            "posterior_probabilities": posterior,
            "prior_probabilities": prior,
            "weights": weights,
            "view_confidence": self.view_confidence,
            "allocator": self.allocator,
            "date": date,
        }
        full_posterior = np.asarray(diag.get("full_confidence_probabilities", posterior), dtype=float)
        eps = np.finfo(float).tiny
        actual_kl = float(np.sum(posterior * np.log(np.maximum(posterior, eps) / prior)))
        self.diagnostics_history.append(
            {
                "date": date,
                "actual_kl": actual_kl,
                "full_confidence_kl": float(diag.get("kl_divergence", actual_kl)),
                "effective_scenarios": float(1.0 / np.sum(posterior**2)),
                "full_confidence_effective_scenarios": float(1.0 / np.sum(full_posterior**2)),
                "max_scenario_probability": float(posterior.max()),
                "full_confidence_max_probability": float(full_posterior.max()),
                "prior_view_values": np.asarray(diag.get("prior_view_values", np.array([])), dtype=float).copy(),
                "full_confidence_view_values": np.asarray(
                    diag.get("full_confidence_view_values", np.array([])), dtype=float
                ).copy(),
                "lower": np.asarray(diag.get("lower", np.array([])), dtype=float).copy(),
                "upper": np.asarray(diag.get("upper", np.array([])), dtype=float).copy(),
            }
        )
        return pd.Series(weights, index=self.tickers)


MODE_REGISTRY = {
    "ep_prior": {
        "label": "Meucci Entropy Pooling — Prior (no views)",
        "tickers": DEFAULT_TICKERS,
        "lookback": 60,
        "max_weight": 0.60,
    },
    "ep_mom": {
        "label": "Meucci Entropy Pooling — Momentum view",
        "tickers": DEFAULT_TICKERS,
        "lookback": 60,
        "max_weight": 0.60,
        "view_strength": 0.10,
    },
}

#!/usr/bin/env python3
"""Braga-Riso-Zoia (2026) kurtosis-allocation optimizer primitives.

This is a research helper, not a production Algo.  The caller supplies
a trailing, point-in-time return matrix.  No look-ahead, execution, data
loading, or transaction costs are handled here (costs default to zero).

Definitions: m4(w)=E[((r-E[r])@w)^4], q4=m4**(1/4),
sigma=sqrt(w'Cov(r)w), and Rmix=lambda*sigma+(1-lambda)*q4.
Euler contributions are w_i*dR/dw_i.  Standard PGP is implemented from
the paper equation; modified risk-parity PGP remains deferred pending a
notation audit of its component-risk definitions.
"""
from __future__ import annotations
import numpy as np
from scipy.optimize import minimize

_EPS = 1e-14


def _prepare_returns(returns):
    x = np.asarray(returns, dtype=float)
    if x.ndim != 2 or x.shape[0] < 8 or x.shape[1] < 2:
        raise ValueError("returns must be T x N with T>=8 and N>=2")
    if not np.isfinite(x).all():
        raise ValueError("returns must contain only finite values")
    x = x - x.mean(axis=0, keepdims=True)
    scale = float(np.sqrt(np.mean(x * x)))
    if not np.isfinite(scale) or scale <= _EPS:
        raise ValueError("returns have zero or invalid dispersion")
    # Common positive scaling leaves optimal weights and normalized RCs unchanged.
    return x / scale


def portfolio_risk(returns, weights, lam=0.5):
    """Return risk measures and their Euler contributions."""
    x = _prepare_returns(returns)
    w = np.asarray(weights, dtype=float)
    if w.shape != (x.shape[1],) or not np.isfinite(w).all():
        raise ValueError("weights must be a finite vector matching N assets")
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be in [0, 1]")
    p = x @ w
    m4 = max(float(np.mean(p**4)), _EPS)
    q4 = m4**0.25
    cov = np.cov(x, rowvar=False, ddof=1)
    sigma = max(float(w @ cov @ w), _EPS)**0.5
    # d(m4**(1/4))/dw = E[x * p**3] / m4**(3/4)
    grad_q4 = np.mean(x * (p**3)[:, None], axis=0) / m4**0.75
    grad_sigma = (cov @ w) / sigma
    rc_q4, rc_sigma = w * grad_q4, w * grad_sigma
    grad_mix = lam * grad_sigma + (1.0 - lam) * grad_q4
    return {
        "volatility": sigma,
        "fourth_root_moment": q4,
        "mixed_risk": lam * sigma + (1.0 - lam) * q4,
        "rc_volatility": rc_sigma,
        "rc_fourth_root": rc_q4,
        "rc_mixed": w * grad_mix,
    }


def _constraints(n):
    return [{"type": "eq", "fun": lambda w: float(w.sum() - 1.0),
             "jac": lambda w: np.ones(n, dtype=float)}]


def _starts(n, n_random, seed):
    rng = np.random.default_rng(seed)
    return [np.full(n, 1.0/n)] + [
        rng.dirichlet(np.ones(n)) for _ in range(n_random)
    ]


def minimum_risk_weights(returns, risk="fourth", lam=0.5,
                         n_random_starts=11, seed=1729, maxiter=1500):
    """Minimize fourth-root moment, volatility, or mixed risk on simplex."""
    x = _prepare_returns(returns)
    n = x.shape[1]
    if risk not in ("fourth", "volatility", "mixed"):
        raise ValueError("risk must be fourth, volatility, or mixed")
    if not 0 <= lam <= 1:
        raise ValueError("lam must be in [0, 1]")

    def objective(w):
        m = portfolio_risk(x, w, lam)
        return {"fourth": m["fourth_root_moment"],
                "volatility": m["volatility"],
                "mixed": m["mixed_risk"]}[risk]

    best = None
    for x0 in _starts(n, n_random_starts, seed):
        res = minimize(objective, x0, method="SLSQP",
                       bounds=[(0.0, 1.0)] * n,
                       constraints=_constraints(n),
                       options={"maxiter": maxiter, "ftol": 1e-12})
        if res.success and np.isfinite(res.fun) and (
            best is None or res.fun < best.fun
        ):
            best = res
    if best is None:
        raise RuntimeError(f"{risk} minimum-risk optimizer failed from all starts")
    w = np.clip(best.x, 0.0, 1.0)
    return w / w.sum()


def risk_parity_weights(returns, risk="fourth", lam=0.5,
                        n_random_starts=11, seed=1729, maxiter=1500):
    """Equalize Euler contributions using deterministic multi-start SLSQP."""
    x = _prepare_returns(returns)
    n = x.shape[1]
    if risk not in ("fourth", "volatility", "mixed"):
        raise ValueError("risk must be fourth, volatility, or mixed")
    if not 0 <= lam <= 1:
        raise ValueError("lam must be in [0, 1]")
    rc_key = {"fourth": "rc_fourth_root",
              "volatility": "rc_volatility", "mixed": "rc_mixed"}[risk]
    total_key = {"fourth": "fourth_root_moment",
                 "volatility": "volatility", "mixed": "mixed_risk"}[risk]

    def objective(w):
        m = portfolio_risk(x, w, lam)
        rc = m[rc_key] / max(m[total_key], _EPS)
        return float(np.sum((rc - 1.0/n)**2))

    best = None
    for x0 in _starts(n, n_random_starts, seed):
        res = minimize(objective, x0, method="SLSQP",
                       bounds=[(1e-10, 1.0)] * n,
                       constraints=_constraints(n),
                       options={"maxiter": maxiter, "ftol": 1e-13})
        if res.success and np.isfinite(res.fun) and (
            best is None or res.fun < best.fun
        ):
            best = res
    if best is None:
        raise RuntimeError(f"{risk} risk-parity optimizer failed from all starts")
    w = np.clip(best.x, 0.0, 1.0)
    return w / w.sum()


def risk_contribution_error(returns, weights, risk="fourth", lam=0.5):
    """RMS distance between normalized Euler RCs and the equal 1/N target."""
    m = portfolio_risk(returns, weights, lam)
    key = {"fourth": "rc_fourth_root",
           "volatility": "rc_volatility",
           "mixed": "rc_mixed"}.get(risk)
    if key is None:
        raise ValueError("risk must be fourth, volatility, or mixed")
    rc = m[key]
    total = float(rc.sum())
    if total <= _EPS:
        raise ValueError("total risk contribution is not positive")
    return float(np.sqrt(np.mean((rc/total - 1.0/len(rc))**2)))

def standard_pgp_weights(returns, lam=0.5, n_random_starts=11,
                         seed=1729, maxiter=2000):
    """Standard Braga-Riso-Zoia PGP using ideal volatility and fourth moment.

    The ideal targets are obtained from separate long-only minimum-volatility
    and minimum-fourth-moment problems. The joint objective is
      (|sigma(w)-sigma_0|/sigma_0)**lam
      + (|m4(w)-m4_0|/m4_0)**(1-lam).
    This is the paper's standard PGP construction; it is not the paper's
    separate modified risk-contribution PGP.
    """
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be in [0, 1]")
    x = _prepare_returns(returns)
    n = x.shape[1]
    w_sigma = minimum_risk_weights(
        x, risk="volatility", n_random_starts=n_random_starts,
        seed=seed, maxiter=maxiter
    )
    w_fourth = minimum_risk_weights(
        x, risk="fourth", n_random_starts=n_random_starts,
        seed=seed, maxiter=maxiter
    )
    ideal_sigma = portfolio_risk(x, w_sigma)["volatility"]
    ideal_m4 = portfolio_risk(x, w_fourth)["fourth_root_moment"] ** 4
    ideal_sigma = max(float(ideal_sigma), _EPS)
    ideal_m4 = max(float(ideal_m4), _EPS)

    def objective(w):
        measures = portfolio_risk(x, w)
        sigma = measures["volatility"]
        m4 = measures["fourth_root_moment"] ** 4
        d_sigma = max(0.0, (sigma - ideal_sigma) / ideal_sigma)
        d_m4 = max(0.0, (m4 - ideal_m4) / ideal_m4)
        # Define endpoint preferences continuously and without 0**0.
        vol_term = 0.0 if lam == 0.0 else d_sigma ** lam
        fourth_term = 0.0 if lam == 1.0 else d_m4 ** (1.0 - lam)
        return float(vol_term + fourth_term)

    starts = [w_sigma, w_fourth, np.full(n, 1.0 / n)]
    starts.extend(_starts(n, n_random_starts, seed + 1))
    best = None
    for x0 in starts:
        res = minimize(
            objective, x0, method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints=_constraints(n),
            options={"maxiter": maxiter, "ftol": 1e-12},
        )
        if res.success and np.isfinite(res.fun) and (
            best is None or res.fun < best.fun
        ):
            best = res
    if best is None:
        raise RuntimeError("standard PGP optimizer failed from all starts")
    weights = np.clip(best.x, 0.0, 1.0)
    return weights / weights.sum()


def modified_pgp_weights(returns, lam=0.5, n_random_starts=11,
                         seed=1729, maxiter=2000):
    """Modified PGP (Braga-Riso-Zoia, eq. 21) targeting equal risk contributions.

    First obtain ideal contribution vectors from separate volatility- and
    fourth-root-moment risk-parity portfolios. Then minimize weighted
    Minkowski distances from both target contribution vectors, normalized
    by each target vector's Euclidean norm. lam is the volatility preference.
    """
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be in [0, 1]")
    x = _prepare_returns(returns)
    n = x.shape[1]

    w_sigma = risk_parity_weights(
        x, risk="volatility", n_random_starts=n_random_starts,
        seed=seed, maxiter=maxiter
    )
    w_fourth = risk_parity_weights(
        x, risk="fourth", n_random_starts=n_random_starts,
        seed=seed, maxiter=maxiter
    )
    target_sigma = portfolio_risk(x, w_sigma)["rc_volatility"]
    target_fourth = portfolio_risk(x, w_fourth)["rc_fourth_root"]
    norm_sigma = max(float(np.linalg.norm(target_sigma)), _EPS)
    norm_fourth = max(float(np.linalg.norm(target_fourth)), _EPS)

    def objective(w):
        measures = portfolio_risk(x, w)
        d_sigma = float(np.linalg.norm(measures["rc_volatility"] - target_sigma))
        d_fourth = float(np.linalg.norm(measures["rc_fourth_root"] - target_fourth))
        vol_term = 0.0 if lam == 0.0 else (d_sigma / norm_sigma) ** lam
        fourth_term = 0.0 if lam == 1.0 else (d_fourth / norm_fourth) ** (1.0 - lam)
        return float(vol_term + fourth_term)

    starts = [w_sigma, w_fourth, np.full(n, 1.0 / n)]
    starts.extend(_starts(n, n_random_starts, seed + 1))
    best = None
    for x0 in starts:
        res = minimize(
            objective, x0, method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints=_constraints(n),
            options={"maxiter": maxiter, "ftol": 1e-12},
        )
        if res.success and np.isfinite(res.fun) and (
            best is None or res.fun < best.fun
        ):
            best = res
    if best is None:
        raise RuntimeError("modified PGP optimizer failed from all starts")
    weights = np.clip(best.x, 0.0, 1.0)
    return weights / weights.sum()

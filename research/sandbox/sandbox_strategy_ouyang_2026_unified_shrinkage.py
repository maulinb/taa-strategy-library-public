"""Ouyang et al. (2026) unified shrinkage portfolio construction.

Paper: "Unified Shrinkage for High-Dimensional Portfolio Choice", SSRN 6959079.
Implements the one-channel mean/weight rules (Eqs. 23 and 25) and the feasible
covariance, Unified, and Unified-Cov rules in Sections 5.1-5.3. These are
monthly mean-variance portfolio estimators, not market-timing signals.
Returns passed to the estimator must be excess returns. The returned risky
weights are scaled to the paper's 4% per-month target volatility by default
(Eq. 7.1; monthly covariance, not annualized).

Numerical convention: the paper requires a compact positive lambda_1 domain
but does not prescribe finite empirical endpoints. We use a log-grid from
max(0.01 times average variance, 0.001) when N>=T, or max(1e-7 times average
variance, 1e-6) when N<T, up to 0.01 (expanded if needed). This convention is
exposed in diagnostics and is not claimed to be paper-specified.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


def _validate_returns(sample_returns: pd.DataFrame | np.ndarray) -> np.ndarray:
    x = np.asarray(sample_returns, dtype=float)
    if x.ndim != 2 or x.shape[0] < 3 or x.shape[1] < 2:
        raise ValueError("sample_returns must be a 2D T-by-N array with T>=3 and N>=2")
    if not np.isfinite(x).all():
        raise ValueError("sample_returns must contain only finite excess returns")
    return x


def _sample_moments(sample_returns: pd.DataFrame | np.ndarray):
    x = _validate_returns(sample_returns)
    mu = x.mean(axis=0)
    centered = x - mu
    sigma = centered.T @ centered / (len(x) - 1)
    sigma = (sigma + sigma.T) / 2.0
    return x, mu, sigma


def _lambda_components(mu: np.ndarray, sigma: np.ndarray, lam: float, t: int):
    """Return the paper's m-hat and K-hat matrices at a fixed lambda_1."""
    n = len(mu)
    if not np.isfinite(lam) or lam <= 0:
        raise ValueError("covariance shrinkage lambda must be positive")
    a = sigma + lam * np.eye(n)
    try:
        inv_mu = np.linalg.solve(a, mu)
        inv_one = np.linalg.solve(a, np.ones(n))
    except np.linalg.LinAlgError as exc:
        raise ValueError("regularized covariance solve failed") from exc

    zeta = float(np.trace(np.linalg.solve(a, sigma)) / t)
    if not np.isfinite(zeta) or zeta >= 1.0:
        raise ValueError("invalid finite-sample zeta; increase covariance shrinkage")
    correction = 1.0 - zeta
    s_inv_mu = sigma @ inv_mu
    s_inv_one = sigma @ inv_one
    inv_s_inv_mu = np.linalg.solve(a, s_inv_mu)
    inv_s_inv_one = np.linalg.solve(a, s_inv_one)
    one = np.ones(n)

    m = np.array(
        [
            float(mu @ inv_mu - zeta / correction),
            float(one @ inv_mu),
            float(one @ mu / n),
        ]
    )
    k11 = float(mu @ inv_s_inv_mu) / correction**2
    k12 = float(one @ inv_s_inv_mu) / correction**2
    k22 = float(one @ inv_s_inv_one) / correction**2
    k13 = float(one @ s_inv_mu) / (n * correction)
    k23 = float(one @ s_inv_one) / (n * correction)
    k33 = float(one @ sigma @ one) / n**2
    k = np.array(
        [
            [k11, k12, k13],
            [k12, k22, k23],
            [k13, k23, k33],
        ]
    )
    k = (k + k.T) / 2.0
    return m, k, zeta


def _covariance_objective(mu: np.ndarray, sigma: np.ndarray, lam: float, t: int):
    n = len(mu)
    a = sigma + lam * np.eye(n)
    inv_mu = np.linalg.solve(a, mu)
    zeta = float(np.trace(np.linalg.solve(a, sigma)) / t)
    if not np.isfinite(zeta) or zeta >= 1.0:
        return -np.inf
    correction = 1.0 - zeta
    numerator = float(mu @ inv_mu - zeta / correction)
    variance = float(inv_mu @ sigma @ inv_mu) / correction**2
    if variance <= 0.0 or not np.isfinite(variance):
        return -np.inf
    return numerator / np.sqrt(variance)


def _lambda_search_bounds(
    scale: float,
    n: int,
    t: int,
    override: tuple[float, float] | None = None,
    multipliers: tuple[float, float] | None = None,
) -> tuple[float, float]:
    """Return the compact domain, with absolute or scale-relative sensitivity."""
    if override is not None and multipliers is not None:
        raise ValueError("use lambda1_bounds or lambda1_bound_multipliers, not both")
    if override is not None:
        if len(override) != 2:
            raise ValueError("lambda1_bounds must contain exactly (lower, upper)")
        lower, upper = map(float, override)
        if not np.isfinite([lower, upper]).all() or lower <= 0 or upper <= lower:
            raise ValueError("lambda1_bounds must be finite, positive, and increasing")
        return lower, upper
    lower = max(scale * 1e-2, 1e-3) if n >= t else max(scale * 1e-7, 1e-6)
    upper = 1e-2
    if lower >= upper:
        upper = lower * 10.0
    if multipliers is not None:
        if len(multipliers) != 2:
            raise ValueError("lambda1_bound_multipliers must contain exactly two values")
        low_mult, high_mult = map(float, multipliers)
        if (
            not np.isfinite([low_mult, high_mult]).all()
            or low_mult <= 0
            or high_mult <= 0
        ):
            raise ValueError(
                "lambda1_bound_multipliers must be finite and positive"
            )
        lower *= low_mult
        upper *= high_mult
        if lower >= upper:
            raise ValueError(
                "lambda1_bound_multipliers produce a collapsed search interval"
            )
    return lower, upper


def _select_covariance_lambda(
    mu, sigma, t, grid_size=121, lambda1_bounds=None, lambda1_bound_multipliers=None
):
    """Maximize Eq. (28); diagonalize Sigma once for a fast scalar search."""
    scale = float(np.trace(sigma) / len(mu))
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("sample covariance has non-positive average variance")
    eigenvalues, eigenvectors = np.linalg.eigh(sigma)
    eigenvalues = np.maximum(eigenvalues, 0.0)
    projected_mean = eigenvectors.T @ mu

    def objective(log_lambda):
        lam = float(np.exp(log_lambda))
        denominator = eigenvalues + lam
        zeta = float(np.sum(eigenvalues / denominator) / t)
        if not np.isfinite(zeta) or zeta >= 1.0:
            return -np.inf
        correction = 1.0 - zeta
        numerator = float(np.sum(projected_mean**2 / denominator) - zeta / correction)
        variance = (
            float(np.sum(eigenvalues * projected_mean**2 / denominator**2))
            / correction**2
        )
        if variance <= 0.0 or not np.isfinite(variance):
            return -np.inf
        return numerator / np.sqrt(variance)

    lower, upper = _lambda_search_bounds(
        scale, len(mu), t, lambda1_bounds, lambda1_bound_multipliers
    )
    log_grid = np.linspace(np.log(lower), np.log(upper), grid_size)
    values = np.array([objective(value) for value in log_grid])
    if not np.isfinite(values).any():
        raise ValueError("no finite covariance-shrinkage objective on search grid")
    best = int(np.nanargmax(values))
    lo = float(log_grid[max(0, best - 1)])
    hi = float(log_grid[min(grid_size - 1, best + 1)])
    if lo == hi:
        log_lambda = float(log_grid[best])
    else:
        result = minimize_scalar(
            lambda value: -objective(value),
            bounds=(lo, hi),
            method="bounded",
            options={"xatol": 1e-8, "maxiter": 200},
        )
        log_lambda = float(result.x) if result.success else float(log_grid[best])
    lam = float(np.exp(log_lambda))
    return lam, objective(log_lambda)


def unified_shrinkage_weights(
    sample_returns: pd.DataFrame | np.ndarray,
    *,
    method: str = "unified_cov",
    target_volatility: float | None = 0.04,
    covariance_grid_size: int = 121,
    lambda1_bounds: tuple[float, float] | None = None,
    lambda1_bound_multipliers: tuple[float, float] | None = None,
    return_diagnostics: bool = False,
):
    """Estimate paper portfolio weights from a trailing window of excess returns.

    "mean" and "weight" are the closed-form one-channel rules (Eqs. 23 and 25)
    and require T>N. Covariance, Unified, and Unified-Cov support N>=T through
    positive covariance regularization.
    """
    x, mu, sigma = _sample_moments(sample_returns)
    t, n = x.shape
    method = method.lower()
    allowed = {
        "mean", "weight", "covariance", "unified", "unified_raw",
        "unified_cov", "unified_cov_raw",
    }
    if method not in allowed:
        raise ValueError(f"method must be one of {sorted(allowed)}")
    if target_volatility is not None and (
        not np.isfinite(target_volatility) or target_volatility <= 0
    ):
        raise ValueError("target_volatility must be positive or None")

    eta = n / t
    scale = float(np.trace(sigma) / n)
    resolved_lambda_bounds = (
        _lambda_search_bounds(
            scale, n, t, lambda1_bounds, lambda1_bound_multipliers
        )
        if method not in {"mean", "weight"}
        else (0.0, 0.0)
    )
    lam1 = 0.0
    lam2 = 0.0
    lam3 = 0.0
    covariance_score = np.nan
    zeta = np.nan
    mean_psi_squared = np.nan
    weight_theta_squared = np.nan

    if method in {"mean", "weight"}:
        if t <= n:
            raise ValueError(
                f"{method} shrinkage requires N < T because it uses the "
                "unregularized sample covariance"
            )
        one = np.ones(n)
        try:
            inv_mu = np.linalg.solve(sigma, mu)
            inv_one = np.linalg.solve(sigma, one)
        except np.linalg.LinAlgError as exc:
            raise ValueError(
                "sample covariance is singular for one-channel shrinkage"
            ) from exc

        if method == "mean":
            mu_g = float(one @ inv_mu) / float(one @ inv_one)
            demeaned = mu - mu_g * one
            mean_psi_squared = float(
                (1.0 - eta) * (demeaned @ np.linalg.solve(sigma, demeaned)) - eta
            )
            if abs(mean_psi_squared) < 1e-12:
                raise ValueError("mean-shrinkage psi estimate is too close to zero")
            lam2 = float(eta * mu_g / mean_psi_squared)
            weights = inv_mu + lam2 * inv_one
        else:
            weight_theta_squared = float((1.0 - eta) * (mu @ inv_mu) - eta)
            denominator = float(
                (1.0 - eta) * weight_theta_squared * (one @ sigma @ one)
                - (one @ mu) ** 2
            )
            if abs(denominator) < 1e-12:
                raise ValueError("weight-shrinkage denominator is too close to zero")
            one_mu = float(one @ mu)
            lam3 = float(
                n * eta * (weight_theta_squared * one_mu + one_mu) / denominator
            )
            weights = inv_mu + lam3 / n
    else:
        if method in {"covariance", "unified_cov", "unified_cov_raw"}:
            lam1, covariance_score = _select_covariance_lambda(
                mu,
                sigma,
                t,
                grid_size=covariance_grid_size,
                lambda1_bounds=lambda1_bounds,
                lambda1_bound_multipliers=lambda1_bound_multipliers,
            )
        if method == "covariance":
            zeta = _lambda_components(mu, sigma, lam1, t)[2]
            weights = np.linalg.solve(sigma + lam1 * np.eye(n), mu)
        else:
            if method in {"unified", "unified_raw"}:
                # Eq. (29): choose lambda_1 by maximizing m' K^{-1} m.
                lower, upper = resolved_lambda_bounds
                log_grid = np.linspace(
                    np.log(lower), np.log(upper), covariance_grid_size
                )
                scores = []
                for log_lam in log_grid:
                    try:
                        m, k, _ = _lambda_components(
                            mu, sigma, float(np.exp(log_lam)), t
                        )
                        scores.append(float(m @ np.linalg.solve(k, m)))
                    except (ValueError, np.linalg.LinAlgError):
                        scores.append(-np.inf)
                if not np.isfinite(scores).any():
                    raise ValueError("unified shrinkage objective is not finite")
                best = int(np.nanargmax(scores))
                lo = float(log_grid[max(0, best - 1)])
                hi = float(log_grid[min(len(log_grid) - 1, best + 1)])
                if lo < hi:
                    result = minimize_scalar(
                        lambda z: -_unified_score(mu, sigma, float(np.exp(z)), t),
                        bounds=(lo, hi),
                        method="bounded",
                        options={"xatol": 1e-8, "maxiter": 200},
                    )
                    lam1 = (
                        float(np.exp(result.x))
                        if result.success
                        else float(np.exp(log_grid[best]))
                    )
                else:
                    lam1 = float(np.exp(log_grid[best]))
                # Keep the covariance-only diagnostic tied to the lambda_1
                # actually selected by the full Unified objective.
                covariance_score = _covariance_objective(mu, sigma, lam1, t)
            # Unified-Cov uses the covariance-only lambda selected by Eq. (28).
            m, k, zeta = _lambda_components(mu, sigma, lam1, t)
            try:
                u = np.linalg.solve(k, m)
            except np.linalg.LinAlgError as exc:
                raise ValueError(
                    "unified component-combination matrix is singular"
                ) from exc
            if not np.isfinite(u).all() or abs(float(u[0])) < 1e-12:
                raise ValueError("unified first component is too close to zero")
            lam2 = float(u[1] / u[0])
            lam3 = float(u[2] / u[0])
            if method in {"unified", "unified_cov"}:
                lam2 = max(lam2, 0.0)
                lam3 = max(lam3, 0.0)
            weights = (
                np.linalg.solve(sigma + lam1 * np.eye(n), mu + lam2 * np.ones(n))
                + lam3 / n
            )

    variance = float(weights @ sigma @ weights)
    if not np.isfinite(variance) or variance <= 1e-16:
        raise ValueError("estimated portfolio has non-positive or invalid variance")
    scale_factor = (
        1.0
        if target_volatility is None
        else float(target_volatility / np.sqrt(variance))
    )
    weights = weights * scale_factor
    columns = (
        sample_returns.columns if isinstance(sample_returns, pd.DataFrame) else range(n)
    )
    result = pd.Series(weights, index=columns, dtype=float)
    lambda_lower_bound, lambda_upper_bound = (0.0, 0.0)
    if method not in {"mean", "weight"}:
        lambda_lower_bound, lambda_upper_bound = resolved_lambda_bounds
    diagnostics = {
        "method": method,
        "lambda_1": lam1,
        "lambda_1_lower_bound": lambda_lower_bound,
        "lambda_1_upper_bound": lambda_upper_bound,
        "lambda_1_at_lower_bound": bool(
            lambda_lower_bound > 0 and lam1 <= lambda_lower_bound * 1.01
        ),
        "lambda_1_at_upper_bound": bool(
            lambda_upper_bound > 0 and lam1 >= lambda_upper_bound * 0.99
        ),
        "lambda_2": lam2,
        "lambda_3": lam3,
        "mean_psi_squared": mean_psi_squared,
        "weight_theta_squared": weight_theta_squared,
        "covariance_objective": covariance_score,
        "zeta": zeta,
        "sample_size": t,
        "n_assets": n,
        "n_over_t": eta,
        "target_volatility": target_volatility,
        "estimated_volatility": float(
            np.sqrt(result.to_numpy() @ sigma @ result.to_numpy())
        ),
        "gross_exposure": float(np.abs(result).sum()),
        "net_risky_exposure": float(result.sum()),
        "max_short_weight": float(max(0.0, -result.min())),
    }
    return (result, diagnostics) if return_diagnostics else result


def _unified_score(mu, sigma, lam, t):
    try:
        m, k, _ = _lambda_components(mu, sigma, lam, t)
        return float(m @ np.linalg.solve(k, m))
    except (ValueError, np.linalg.LinAlgError):
        return -np.inf


def rolling_unified_shrinkage_weights(
    excess_returns: pd.DataFrame,
    *,
    window: int = 120,
    method: str = "unified_cov",
    target_volatility: float | None = 0.04,
    min_history: int | None = None,
    lambda1_bounds: tuple[float, float] | None = None,
    lambda1_bound_multipliers: tuple[float, float] | None = None,
):
    """Month-end decision weights from trailing data, with no forward inputs.

    min_history enforces a common initial warm-up. Lambda bounds may be set
    absolutely or scaled relative to each window's average variance.
    """
    if not isinstance(excess_returns, pd.DataFrame):
        raise TypeError("excess_returns must be a DataFrame")
    if window < 3 or len(excess_returns) < window:
        raise ValueError("window must be >=3 and no longer than the return panel")
    if min_history is None:
        min_history = window
    if min_history < window or min_history > len(excess_returns):
        raise ValueError("min_history must be between window and panel length")
    if excess_returns.isna().any().any():
        raise ValueError(
            "excess_returns must be complete; align/drop missing rows first"
        )
    rows = []
    first_end = min_history - 1
    for end in range(first_end, len(excess_returns)):
        sample = excess_returns.iloc[end - window + 1 : end + 1]
        rows.append(
            unified_shrinkage_weights(
                sample,
                method=method,
                target_volatility=target_volatility,
                lambda1_bounds=lambda1_bounds,
                lambda1_bound_multipliers=lambda1_bound_multipliers,
            )
        )
    out = pd.DataFrame(
        rows, index=excess_returns.index[first_end:], columns=excess_returns.columns
    )
    out.index.name = excess_returns.index.name
    return out

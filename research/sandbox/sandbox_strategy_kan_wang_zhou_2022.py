"""Paper-faithful sandbox for Kan, Wang & Zhou (2022), no-risk-free-asset case.

The implementable rule is the risky-only two-fund portfolio
    w_t = w_g,t + (c_tilde,t / gamma) * w_z,t,
where w_g is sample GMV, w_z is the sample zero-investment portfolio, and
c_tilde,t uses the Kan-Zhou adjusted estimator of psi^2 (Eq. 23).

Returns are excess monthly returns. There is no cash sleeve, no long-only
constraint, and no post-hoc normalization of the risky weights.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar
from scipy.special import betainc, betaln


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


def sample_psi_squared(mean_returns, covariance):
    """Plug-in squared slope of the ex-ante minimum-variance frontier."""
    mu = _as_vector(mean_returns, "mean_returns")
    sigma = _as_covariance(covariance, mu.size)
    ones = np.ones(mu.size, dtype=float)
    inv_one = np.linalg.solve(sigma, ones)
    inv_mu = np.linalg.solve(sigma, mu)
    denom = float(ones @ inv_one)
    if not np.isfinite(denom) or denom <= 0:
        raise ValueError("invalid GMV normalization")
    mu_g = float(ones @ inv_mu) / denom
    signal = mu - mu_g * ones
    psi_sq = float(signal @ np.linalg.solve(sigma, signal))
    return max(0.0, psi_sq)


def ledoit_wolf_2004_covariance(sample_returns, sample_covariance=None):
    """Ledoit-Wolf (2004) linear shrinkage used in KWZ Eqs. (33)-(34).

    Target is nu*I, where nu is the mean sample eigenvalue. The intensity is
    the paper's plug-in ratio of average squared outer-product estimation
    error to squared distance from the target, capped at one.
    """
    x = np.asarray(sample_returns, dtype=float)
    if x.ndim != 2 or x.shape[0] < 2 or not np.isfinite(x).all():
        raise ValueError("sample_returns must be a finite 2D array with at least two rows")
    t, n = x.shape
    centered = x - x.mean(axis=0, keepdims=True)
    sigma = (centered.T @ centered) / t if sample_covariance is None else _as_covariance(sample_covariance, n)
    sigma = (sigma + sigma.T) / 2.0
    nu = float(np.trace(sigma) / n)
    target = nu * np.eye(n)
    distance_sq = float(np.sum((sigma - target) ** 2))
    if distance_sq <= np.finfo(float).eps:
        return sigma.copy(), 0.0
    errors = np.einsum("ti,tj->tij", centered, centered) - sigma
    numerator = float(np.sum(errors ** 2) / (t * t))
    intensity = float(np.clip(numerator / distance_sq, 0.0, 1.0))
    shrunk = (1.0 - intensity) * sigma + intensity * target
    return (shrunk + shrunk.T) / 2.0, intensity


def _pav_non_decreasing(values):
    """Equal-weight pool-adjacent-violators projection onto nondecreasing values."""
    block_means = []
    block_counts = []
    for value in np.asarray(values, dtype=float):
        block_means.append(float(value))
        block_counts.append(1)
        while len(block_means) > 1 and block_means[-2] > block_means[-1]:
            count = block_counts[-2] + block_counts[-1]
            mean = (
                block_means[-2] * block_counts[-2]
                + block_means[-1] * block_counts[-1]
            ) / count
            block_means[-2:] = [mean]
            block_counts[-2:] = [count]
    return np.concatenate(
        [np.full(count, mean, dtype=float) for mean, count in zip(block_means, block_counts, strict=True)]
    )


def ledoit_wolf_2017_covariance(sample_returns):
    """Ledoit-Wolf (2017) direct nonlinear shrinkage covariance estimator.

    Implements the semicircle-kernel density and Hilbert-transform estimates
    in Eqs. (5.2)-(5.4), the nonlinear eigenvalue formula in Eq. (4.3), and
    the order-preserving PAV step in Eqs. (4.5)-(4.6). The KWZ samples have
    T>N, so the nonsingular p<=n case is the relevant one.
    """
    x = np.asarray(sample_returns, dtype=float)
    if x.ndim != 2 or x.shape[0] < 8 or x.shape[1] < 1:
        raise ValueError("sample_returns must be 2D with at least eight rows")
    if not np.isfinite(x).all():
        raise ValueError("sample_returns must be finite")
    t, n = x.shape
    if n >= t:
        raise ValueError("Ledoit-Wolf 2017 nonsingular estimator requires T > N")

    centered = x - x.mean(axis=0, keepdims=True)
    sample_cov = (centered.T @ centered) / t
    sample_cov = (sample_cov + sample_cov.T) / 2.0
    eigenvalues, eigenvectors = np.linalg.eigh(sample_cov)
    order = np.argsort(eigenvalues)
    eigenvalues = eigenvalues[order]
    eigenvectors = eigenvectors[:, order]

    scale = max(float(eigenvalues[-1]), np.finfo(float).tiny)
    eigenvalues = np.maximum(eigenvalues, np.finfo(float).eps * scale)
    bandwidth = t ** (-0.35)
    concentration = n / t

    lambda_i = eigenvalues[:, None]
    lambda_j = eigenvalues[None, :]
    difference = lambda_i - lambda_j
    denominator = 2.0 * np.pi * (lambda_j ** 2) * (bandwidth ** 2)

    density_terms = np.sqrt(
        np.maximum(4.0 * (lambda_j ** 2) * (bandwidth ** 2) - difference ** 2, 0.0)
    ) / denominator
    density = density_terms.mean(axis=1)

    hilbert_terms = (
        np.sign(difference)
        * np.sqrt(
            np.maximum(difference ** 2 - 4.0 * (lambda_j ** 2) * (bandwidth ** 2), 0.0)
        )
        - difference
    ) / denominator
    hilbert = hilbert_terms.mean(axis=1)

    nonlinear_denominator = (
        np.pi * concentration * eigenvalues * density
    ) ** 2 + (
        1.0 - concentration - np.pi * concentration * eigenvalues * hilbert
    ) ** 2
    if not np.isfinite(nonlinear_denominator).all() or np.any(nonlinear_denominator <= 0.0):
        raise ValueError("nonlinear shrinkage produced an invalid eigenvalue denominator")
    shrunk_eigenvalues = eigenvalues / nonlinear_denominator
    shrunk_eigenvalues = _pav_non_decreasing(shrunk_eigenvalues)
    covariance = (eigenvectors * shrunk_eigenvalues) @ eigenvectors.T
    return (covariance + covariance.T) / 2.0


def mackinlay_pastor_mle(sample_returns):
    """Semi-analytical MacKinlay-Pastor (2000) MLE from Tu-Zhou (2011), App. C.

    The covariance structure is Sigma = sigma2 * I + a * mu * mu'. The
    one-dimensional c minimization nests the unique phi root from Eqs. (32)-(35).
    """
    x = np.asarray(sample_returns, dtype=float)
    if x.ndim != 2 or x.shape[0] <= x.shape[1] + 1:
        raise ValueError("sample_returns must be 2D with T > N + 1")
    if not np.isfinite(x).all():
        raise ValueError("sample_returns must be finite")
    t, n = x.shape
    sample_mean = x.mean(axis=0)
    centered = x - sample_mean
    sample_cov = (centered.T @ centered) / t
    second_moment = sample_cov + np.outer(sample_mean, sample_mean)

    eigenvalues, eigenvectors = np.linalg.eigh(second_moment)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[order]
    eigenvectors = eigenvectors[:, order]
    z = eigenvectors.T @ sample_mean
    gap = float(eigenvalues[0] - eigenvalues[-1])
    if not np.isfinite(gap) or gap <= 0.0:
        raise ValueError("MP MLE requires a non-degenerate second-moment spectrum")

    def solve_phi(c_value):
        delta = eigenvalues - c_value
        if delta[0] <= 0.0 or delta[-1] >= 0.0:
            raise ValueError("MP c must lie strictly between extreme eigenvalues")
        u_n = 1.0 / delta[-1]
        u_1 = 1.0 / delta[0]
        span = u_1 - u_n
        eps = 1e-9 * max(1.0, abs(u_n), abs(u_1), abs(span))
        lower, upper = u_n + eps, u_1 - eps

        def p_value(phi):
            denominator = 1.0 - phi * delta
            return float(np.sum(delta * z**2 / denominator**2))

        p_lower = p_value(lower)
        p_upper = p_value(upper)
        if not (np.isfinite(p_lower) and np.isfinite(p_upper) and p_lower <= 0.0 <= p_upper):
            grid = np.linspace(lower, upper, 201)
            values = np.array([p_value(phi) for phi in grid])
            crossings = np.flatnonzero(values[:-1] * values[1:] <= 0.0)
            if crossings.size == 0:
                raise ValueError("could not bracket the MP phi root")
            k = int(crossings[0])
            lower, upper = float(grid[k]), float(grid[k + 1])
        return brentq(
            p_value, lower, upper, xtol=1e-12, rtol=1e-10, maxiter=1000
        )

    def objective(c_value):
        try:
            phi = solve_phi(c_value)
            denominator = 1.0 - phi * (eigenvalues - c_value)
            first = c_value - np.sum(z**2 / denominator)
            second = eigenvalues.sum() - c_value
            if first <= 0.0 or second <= 0.0 or not np.isfinite(first + second):
                return np.inf
            return float(np.log(first) + (n - 1) * np.log(second))
        except (ValueError, FloatingPointError, ZeroDivisionError):
            return np.inf

    edge = max(
        gap * 1e-8,
        np.finfo(float).eps * max(abs(float(eigenvalues[0])), 1e-12) * 100.0,
    )
    lower_c = float(eigenvalues[-1] + edge)
    upper_c = float(eigenvalues[0] - edge)
    if lower_c >= upper_c:
        raise ValueError("MP MLE eigenvalue interval is numerically degenerate")
    result = minimize_scalar(
        objective,
        bounds=(lower_c, upper_c),
        method="bounded",
        options={"xatol": 1e-10, "maxiter": 500},
    )
    if not result.success or not np.isfinite(result.fun):
        grid = np.linspace(lower_c, upper_c, 101)
        grid_values = np.array([objective(value) for value in grid])
        best = int(np.argmin(grid_values))
        if not np.isfinite(grid_values[best]):
            raise ValueError("MP likelihood minimization failed")
        lo = float(grid[max(0, best - 1)])
        hi = float(grid[min(len(grid) - 1, best + 1)])
        result = minimize_scalar(
            objective,
            bounds=(lo, hi),
            method="bounded",
            options={"xatol": 1e-10, "maxiter": 500},
        )
    if not result.success or not np.isfinite(result.fun):
        raise ValueError("MP likelihood minimization failed")

    c_star = float(result.x)
    phi_star = solve_phi(c_star)
    denominator = 1.0 - phi_star * (eigenvalues - c_star)
    mu_mp = eigenvectors @ (z / denominator)
    sigma2_mp = float((eigenvalues.sum() - c_star) / (n - 1))
    mu_norm_sq = float(mu_mp @ mu_mp)
    if mu_norm_sq <= 0.0 or sigma2_mp <= 0.0:
        raise ValueError("MP MLE produced a non-positive variance or mean norm")
    a_mp = float((c_star - sigma2_mp) / mu_norm_sq - 1.0)
    if a_mp <= 0.0:
        raise ValueError("MP MLE violates the paper's positive-a restriction")
    covariance = sigma2_mp * np.eye(n) + a_mp * np.outer(mu_mp, mu_mp)
    if np.linalg.eigvalsh(covariance).min() <= 0.0:
        raise ValueError("MP covariance estimate is not positive definite")
    return {
        "mean": mu_mp,
        "sigma2": sigma2_mp,
        "a": a_mp,
        "covariance": covariance,
        "c_star": c_star,
        "phi_star": float(phi_star),
    }


def rolling_ro2f_weights_mp(returns, window=120, risk_aversion=3.0):
    """Causal KWZ optimal-combining rule with the MP single-factor covariance."""
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise TypeError("returns must be a non-empty DataFrame")
    if not returns.columns.is_unique or not returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if window <= returns.shape[1] + 3:
        raise ValueError("window must exceed N + 3 for the paper coefficient")
    if risk_aversion <= 0.0:
        raise ValueError("risk_aversion must be positive")
    values = returns.astype(float)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("returns must be complete and finite; align data before calling")
    n_assets = values.shape[1]
    ones = np.ones(n_assets)
    out = np.full(values.shape, np.nan, dtype=float)
    for i in range(window - 1, len(values)):
        sample = values.iloc[i - window + 1 : i + 1].to_numpy(dtype=float)
        sample_mean = sample.mean(axis=0)
        centered = sample - sample_mean
        sample_cov = (centered.T @ centered) / window
        psi_hat_sq = sample_psi_squared(sample_mean, sample_cov)
        psi_adjusted_sq = adjusted_psi_squared(
            psi_hat_sq, window, n_assets
        )
        combining = optimal_combining_coefficient(
            window, n_assets, risk_aversion, psi_adjusted_sq
        )
        mp = mackinlay_pastor_mle(sample)
        mu_mp = mp["mean"]
        sigma2_mp = mp["sigma2"]
        a_mp = mp["a"]
        mu_norm_sq = float(mu_mp @ mu_mp)
        mu_sum = float(mu_mp.sum())
        denominator = (
            n_assets * (sigma2_mp + a_mp * mu_norm_sq) - a_mp * mu_sum**2
        )
        if not np.isfinite(denominator) or denominator <= 0.0:
            raise ValueError("MP two-fund denominator is non-positive")
        gmv = (
            (sigma2_mp + a_mp * mu_norm_sq) * ones - a_mp * mu_sum * mu_mp
        ) / denominator
        zero_investment = (n_assets * mu_mp - mu_sum * ones) / denominator
                # optimal_combining_coefficient already returns c_tilde / gamma;
        # applying risk_aversion again would shrink the risky tilt twice.
        weights = gmv + combining * zero_investment
        if not np.isfinite(weights).all() or not np.isclose(weights.sum(), 1.0, atol=1e-8):
            raise ValueError("MP optimal-combining weights are invalid")
        out[i, :] = weights
    return pd.DataFrame(out, index=values.index, columns=values.columns)


def rolling_ro2f_weights_lw2017(returns, window=120, risk_aversion=3.0):
    """Causal rolling KWZ optimal-combining rule with LW(2017) covariance."""
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise TypeError("returns must be a non-empty DataFrame")
    if not returns.columns.is_unique or not returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if window <= returns.shape[1] + 3:
        raise ValueError("window must exceed N + 3 for the paper coefficient")
    values = returns.astype(float)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("returns must be complete and finite; align data before calling")
    out = np.full(values.shape, np.nan, dtype=float)
    for i in range(window - 1, len(values)):
        sample = values.iloc[i - window + 1 : i + 1].to_numpy(dtype=float)
        mu = sample.mean(axis=0)
        cov = np.cov(sample, rowvar=False, ddof=0)
        shrunk = ledoit_wolf_2017_covariance(sample)
        out[i, :] = risky_only_two_fund_weights_with_covariance(
            mu, cov, shrunk, risk_aversion=risk_aversion,
            sample_size=window
        ).to_numpy()
    return pd.DataFrame(out, index=values.index, columns=values.columns)


def risky_only_two_fund_weights_with_covariance(mean_returns, sample_covariance,
                                                 portfolio_covariance,
                                                 risk_aversion=3.0,
                                                 sample_size=None):
    """KWZ optimal-combining weights using a supplied covariance estimator.

    The combining coefficient is still estimated from the sample covariance
    as specified in KWZ Eq. (43); only the GMV and zero-investment directions
    use the Ledoit-Wolf covariance estimate.
    """
    mu = _as_vector(mean_returns, "mean_returns")
    sample_sigma = _as_covariance(sample_covariance, mu.size)
    sigma = _as_covariance(portfolio_covariance, mu.size)
    t = int(sample_size if sample_size is not None else 0)
    if t <= mu.size + 3:
        raise ValueError("sample_size must satisfy T > N + 3")
    ones = np.ones(mu.size, dtype=float)
    inv_one = np.linalg.solve(sigma, ones)
    denom = float(ones @ inv_one)
    if denom <= 0 or not np.isfinite(denom):
        raise ValueError("invalid GMV normalization")
    w_g = inv_one / denom
    mu_g = float(w_g @ mu)
    inv_signal = np.linalg.solve(sigma, mu - mu_g * ones)
    w_z = inv_signal - w_g * float(ones @ inv_signal)
    psi_hat_sq = sample_psi_squared(mu, sample_sigma)
    psi_a_sq = adjusted_psi_squared(psi_hat_sq, t, mu.size)
    scale = optimal_combining_coefficient(t, mu.size, risk_aversion, psi_a_sq)
    return pd.Series(w_g + scale * w_z, index=range(mu.size), name="weight")


def rolling_ro2f_weights_lw2004(returns, window=120, risk_aversion=3.0):
    """Causal rolling KWZ optimal-combining rule with LW(2004) covariance."""
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise TypeError("returns must be a non-empty DataFrame")
    if not returns.columns.is_unique or not returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if window <= returns.shape[1] + 3:
        raise ValueError("window must exceed N + 3 for the paper coefficient")
    values = returns.astype(float)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("returns must be complete and finite; align data before calling")
    out = np.full(values.shape, np.nan, dtype=float)
    for i in range(window - 1, len(values)):
        sample = values.iloc[i - window + 1 : i + 1].to_numpy(dtype=float)
        mu = sample.mean(axis=0)
        cov = np.cov(sample, rowvar=False, ddof=0)
        shrunk, _ = ledoit_wolf_2004_covariance(sample, cov)
        out[i, :] = risky_only_two_fund_weights_with_covariance(
            mu, cov, shrunk, risk_aversion=risk_aversion,
            sample_size=window
        ).to_numpy()
    return pd.DataFrame(out, index=values.index, columns=values.columns)


def adjusted_psi_squared(psi_hat_sq, sample_size, n_assets):
    """Kan-Zhou adjusted estimator of psi^2 (paper Eq. 23).

    The incomplete beta term is evaluated through SciPy's regularized
    incomplete beta and log-beta functions to avoid direct underflow.
    """
    t, n = int(sample_size), int(n_assets)
    psi = float(psi_hat_sq)
    if n < 2:
        raise ValueError("at least two risky assets are required")
    if t <= n + 3:
        raise ValueError("adjusted psi estimator requires T > N + 3")
    if not np.isfinite(psi) or psi < -1e-12:
        raise ValueError("psi_hat_sq must be finite and non-negative")
    psi = max(0.0, psi)
    if psi == 0.0:
        return 0.0

    a = (n - 1.0) / 2.0
    b = (t - n + 1.0) / 2.0
    x = psi / (1.0 + psi)
    regularized = float(betainc(a, b, x))
    if regularized > 0.0:
        log_incomplete_beta = float(betaln(a, b)) + np.log(regularized)
    else:
        # Leading small-x expansion: B_x(a,b) ~ x**a / a.
        log_incomplete_beta = a * np.log(x) - np.log(a)

    log_adjustment = (
        np.log(2.0)
        + a * np.log(psi)
        - ((t - 2.0) / 2.0) * np.log1p(psi)
        - np.log(float(t))
        - log_incomplete_beta
    )
    adjustment = float(np.exp(log_adjustment))
    unbiased_part = ((t - n - 1.0) * psi - (n - 1.0)) / t
    return max(0.0, float(unbiased_part + adjustment))


def optimal_combining_coefficient(sample_size, n_assets, risk_aversion, psi_a_sq):
    """Return c_tilde/gamma, the multiplier applied directly to w_z.

    Paper Eqs. (20)-(23): c_tilde = kappa * psi_a^2 /
    (psi_a^2 + (N-1)/T), with kappa=(T-N)(T-N-3)/(T(T-2)).
    The portfolio in Eq. (11) multiplies w_z by c_tilde/gamma.
    """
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
    kappa = ((t - n) * (t - n - 3)) / (t * (t - 2))
    shrink = psi / (psi + (n - 1.0) / t) if psi > 0 else 0.0
    return float((kappa / gamma) * shrink)


def risky_only_two_fund_weights(mean_returns, covariance, risk_aversion=3.0,
                                sample_size=None):
    """Compute the paper's implementable risky-only optimal two-fund weights."""
    mu = _as_vector(mean_returns, "mean_returns")
    sigma = _as_covariance(covariance, mu.size)
    t = int(sample_size if sample_size is not None else 0)
    if t <= mu.size + 3:
        raise ValueError("sample_size must satisfy T > N + 3")

    ones = np.ones(mu.size, dtype=float)
    inv_one = np.linalg.solve(sigma, ones)
    denom = float(ones @ inv_one)
    if not np.isfinite(denom) or denom <= 0:
        raise ValueError("invalid GMV normalization")
    w_g = inv_one / denom
    mu_g = float(w_g @ mu)
    inv_signal = np.linalg.solve(sigma, mu - mu_g * ones)
    # The zero-investment identity is exact analytically; remove only
    # floating-point residue, not a material budget imbalance.
    w_z = inv_signal - w_g * float(ones @ inv_signal)
    psi_hat_sq = sample_psi_squared(mu, sigma)
    psi_a_sq = adjusted_psi_squared(psi_hat_sq, t, mu.size)
    scale = optimal_combining_coefficient(t, mu.size, risk_aversion, psi_a_sq)
    return pd.Series(w_g + scale * w_z, index=range(mu.size), name="weight")


def rolling_ro2f_weights(returns, window=120, risk_aversion=3.0):
    """Trailing-window signals at t, using returns through t, for execution at t+1.

    The sample covariance uses denominator T, matching the paper's MLE
    covariance convention (h * Sigma_hat has Wishart h-1 degrees of freedom).
    """
    if not isinstance(returns, pd.DataFrame) or returns.empty:
        raise TypeError("returns must be a non-empty DataFrame")
    if not returns.columns.is_unique or not returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if window <= returns.shape[1] + 3:
        raise ValueError("window must exceed N + 3 for the paper coefficient")
    values = returns.astype(float)
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("returns must be complete and finite; align data before calling")

    out = np.full(values.shape, np.nan, dtype=float)
    for i in range(window - 1, len(values)):
        train = values.iloc[i - window + 1 : i + 1]
        sample = train.to_numpy(dtype=float)
        mu = sample.mean(axis=0)
        cov = np.cov(sample, rowvar=False, ddof=0)
        w = risky_only_two_fund_weights(
            mu, cov, risk_aversion=risk_aversion, sample_size=window
        )
        out[i, :] = w.to_numpy()
    return pd.DataFrame(out, index=values.index, columns=values.columns)


def apply_next_period_weights(returns, weights):
    """Apply weights formed at month-end t to the following month's returns."""
    if not returns.index.equals(weights.index) or not returns.columns.equals(weights.columns):
        raise ValueError("returns and weights must have identical axes")
    return (weights.shift(1) * returns).sum(axis=1, min_count=returns.shape[1]).rename("ro2f_return")


def paper_rebalance_turnover(total_returns, weights):
    """KWZ Eq. (60) turnover using total risky-asset returns.

    Prior risky holdings drift with their realized total returns, then are
    normalized by total portfolio wealth before comparison with the new
    month-end target. The final target is omitted because it would rebalance
    beyond the evaluation sample.
    """
    if not total_returns.index.equals(weights.index) or not total_returns.columns.equals(weights.columns):
        raise ValueError("returns and weights must have identical axes")
    if not np.isfinite(total_returns.to_numpy(dtype=float)).all():
        raise ValueError("total_returns must be complete and finite")

    prior = weights.shift(1)
    drifted = prior * (1.0 + total_returns)
    denominator = drifted.sum(axis=1, min_count=total_returns.shape[1])
    valid = denominator.notna()
    if (denominator.loc[valid] <= 0.0).any():
        raise ValueError("non-positive total gross return in turnover calculation")
    drifted = drifted.div(denominator, axis=0)
    turnover = (weights - drifted).abs().sum(axis=1, min_count=total_returns.shape[1])
    turnover = turnover.dropna()
    if len(turnover) <= 1:
        return turnover.iloc[0:0].rename("turnover")
    return turnover.iloc[:-1].rename("turnover")

def rolling_conditional_moments(excess_returns, window=120):
    """Rolling Gaussian MLE conditional means/variances, using T observations.

    At signal month t, the window includes returns through t; the resulting
    weights are applied to t+1. The variance denominator is T (MLE convention).
    """
    if not isinstance(excess_returns, pd.DataFrame) or excess_returns.empty:
        raise TypeError("excess_returns must be a non-empty DataFrame")
    if not excess_returns.columns.is_unique or not excess_returns.index.is_unique:
        raise ValueError("returns must have unique columns and index")
    if not excess_returns.index.is_monotonic_increasing:
        raise ValueError("returns index must be chronological")
    if int(window) != window or window < 2 or window > len(excess_returns):
        raise ValueError("window must be an integer between 2 and sample length")
    values = excess_returns.astype(float).to_numpy()
    if not np.isfinite(values).all():
        raise ValueError("excess_returns must be complete and finite")
    means = np.full(values.shape, np.nan, dtype=float)
    variances = np.full(values.shape, np.nan, dtype=float)
    for i in range(window - 1, len(values)):
        sample = values[i - window + 1 : i + 1]
        mean = sample.mean(axis=0)
        means[i] = mean
        variances[i] = np.mean((sample - mean) ** 2, axis=0)
    return (
        pd.DataFrame(means, index=excess_returns.index, columns=excess_returns.columns),
        pd.DataFrame(variances, index=excess_returns.index, columns=excess_returns.columns),
    )


def rolling_carhart_betas(excess_returns, factor_returns, window=120):
    """Rolling Carhart four-factor OLS betas, with an intercept.

    Returns four aligned beta DataFrames in factor order
    Mkt-RF, SMB, HML, Mom. A signal at t uses only the trailing window ending
    at t, and is intended for execution at t+1.
    """
    required = ["Mkt-RF", "SMB", "HML", "Mom"]
    if not isinstance(excess_returns, pd.DataFrame) or excess_returns.empty:
        raise TypeError("excess_returns must be a non-empty DataFrame")
    if not isinstance(factor_returns, pd.DataFrame):
        raise TypeError("factor_returns must be a DataFrame")
    if not excess_returns.index.equals(factor_returns.index):
        raise ValueError("asset and factor returns must have identical indexes")
    if not excess_returns.index.is_unique or not excess_returns.columns.is_unique:
        raise ValueError("asset return axes must be unique")
    if not excess_returns.index.is_monotonic_increasing:
        raise ValueError("asset and factor return indexes must be chronological")
    if not factor_returns.columns.is_unique or not set(required).issubset(factor_returns.columns):
        raise ValueError("factor_returns must contain unique Carhart factor columns")
    if int(window) != window or window <= len(required) + 1 or window > len(excess_returns):
        raise ValueError("window must exceed five and not exceed sample length")
    y = excess_returns.to_numpy(dtype=float)
    factors = factor_returns[required].to_numpy(dtype=float)
    if not np.isfinite(y).all() or not np.isfinite(factors).all():
        raise ValueError("asset and factor returns must be complete and finite")
    n_obs, n_assets = y.shape
    beta_values = np.full((len(required), n_obs, n_assets), np.nan, dtype=float)
    for i in range(window - 1, n_obs):
        factor_window = factors[i - window + 1 : i + 1]
        design = np.column_stack([np.ones(window), factor_window])
        if np.linalg.matrix_rank(design) < design.shape[1]:
            raise ValueError("Carhart factor design is rank deficient")
        coefficients, _, _, _ = np.linalg.lstsq(
            design, y[i - window + 1 : i + 1], rcond=None
        )
        beta_values[:, i, :] = coefficients[1:, :]
    return tuple(
        pd.DataFrame(
            beta_values[k],
            index=excess_returns.index,
            columns=excess_returns.columns,
        )
        for k in range(len(required))
    )


def volatility_timing_weights(conditional_variance, eta=1.0):
    """Kirby-Ostdiek KOVT weights, KWZ Eq. (55)-(56)."""
    variance = _as_vector(conditional_variance, "conditional_variance")
    power = float(eta)
    if not np.isfinite(power) or power < 0.0:
        raise ValueError("eta must be finite and non-negative")
    if np.any(variance <= 0.0):
        raise ValueError("conditional variances must be positive")
    inverse_variance = 1.0 / variance
    scores = np.ones_like(inverse_variance) if power == 0.0 else inverse_variance**power
    total = float(scores.sum())
    if not np.isfinite(total) or total <= 0.0:
        raise ValueError("KOVT scores must have a positive finite sum")
    weights = scores / total
    return pd.Series(weights) if isinstance(conditional_variance, pd.Series) else weights


def panel_volatility_timing_weights(conditional_variance, eta=1.0):
    """Vectorized KOVT weights for aligned monthly conditional-variance panels."""
    if not isinstance(conditional_variance, pd.DataFrame) or conditional_variance.empty:
        raise TypeError("conditional_variance must be a non-empty DataFrame")
    if not conditional_variance.index.is_unique or not conditional_variance.columns.is_unique:
        raise ValueError("conditional-variance axes must be unique")
    values = conditional_variance.to_numpy(dtype=float)
    valid = np.isfinite(values).all(axis=1)
    partial = np.isfinite(values).any(axis=1) & ~valid
    if partial.any():
        raise ValueError("each conditional-variance row must be fully finite or fully missing")
    weights = np.full(values.shape, np.nan, dtype=float)
    for i in np.flatnonzero(valid):
        weights[i] = volatility_timing_weights(values[i], eta=eta)
    return pd.DataFrame(
        weights,
        index=conditional_variance.index,
        columns=conditional_variance.columns,
    )


def reward_to_risk_timing_weights(conditional_mean, conditional_variance, eta=1.0):
    """Kirby-Ostdiek KORT weights, KWZ Eq. (57)-(58).

    Inputs are same-date conditional mean and variance estimates for each
    risky asset. Positive means only are retained; weights are normalized
    positive reward-to-risk scores raised to eta.
    """
    mean = _as_vector(conditional_mean, "conditional_mean")
    variance = _as_vector(conditional_variance, "conditional_variance")
    power = float(eta)
    if mean.size != variance.size:
        raise ValueError("conditional mean and variance lengths must match")
    if not np.isfinite(power) or power < 0.0:
        raise ValueError("eta must be finite and non-negative")
    if np.any(variance <= 0.0):
        raise ValueError("conditional variances must be positive")
    ratio = np.maximum(mean, 0.0) / variance
    scores = np.ones_like(ratio) if power == 0.0 else ratio**power
    total = float(scores.sum())
    if not np.isfinite(total) or total <= 0.0:
        raise ValueError("KORT is undefined when every positive-mean score is zero")
    weights = scores / total
    return pd.Series(weights) if isinstance(conditional_mean, pd.Series) else weights


def factor_reward_to_risk_timing_weights(
    factor_betas, conditional_variance, eta=1.0
):
    """Kirby-Ostdiek KOBT weights, KWZ Eq. (59).

    factor_betas is a sequence of K same-index/same-column DataFrames, one
    per factor (the paper uses the Carhart four-factor model). The conditional
    expected-return proxy is the cross-factor average beta, clipped at zero.
    """
    if not isinstance(factor_betas, (list, tuple)) or not factor_betas:
        raise TypeError("factor_betas must be a non-empty sequence of DataFrames")
    first = factor_betas[0]
    if not isinstance(first, pd.DataFrame) or first.empty:
        raise TypeError("each factor beta input must be a non-empty DataFrame")
    if not isinstance(conditional_variance, pd.DataFrame):
        raise TypeError("conditional_variance must be a DataFrame")
    for beta in factor_betas:
        if not isinstance(beta, pd.DataFrame):
            raise TypeError("each factor beta input must be a DataFrame")
        if not beta.index.equals(first.index) or not beta.columns.equals(first.columns):
            raise ValueError("all factor beta panels must have identical axes")
    if not conditional_variance.index.equals(first.index) or not conditional_variance.columns.equals(first.columns):
        raise ValueError("factor betas and conditional variance must have identical axes")
    if not first.index.is_unique or not first.columns.is_unique:
        raise ValueError("factor beta axes must be unique")
    beta_values = np.stack(
        [beta.to_numpy(dtype=float) for beta in factor_betas], axis=0
    )
    variance = conditional_variance.to_numpy(dtype=float)
    valid = np.isfinite(beta_values).all(axis=(0, 2)) & np.isfinite(variance).all(axis=1)
    any_values = np.isfinite(beta_values).any(axis=(0, 2)) | np.isfinite(variance).any(axis=1)
    if np.any(any_values & ~valid):
        raise ValueError("each KOBT row must be fully finite or fully missing")
    if np.any(variance[valid] <= 0.0):
        raise ValueError("conditional variances must be positive")
    power = float(eta)
    if not np.isfinite(power) or power < 0.0:
        raise ValueError("eta must be finite and non-negative")
    weights = np.full(variance.shape, np.nan, dtype=float)
    average_beta = beta_values.mean(axis=0)
    for i in np.flatnonzero(valid):
        ratio = np.maximum(average_beta[i], 0.0) / variance[i]
        scores = np.ones_like(ratio) if power == 0.0 else ratio**power
        total = float(scores.sum())
        if not np.isfinite(total) or total <= 0.0:
            raise ValueError("KOBT is undefined when every positive-beta score is zero")
        weights[i] = scores / total
    return pd.DataFrame(weights, index=first.index, columns=first.columns)


def panel_reward_to_risk_timing_weights(
    conditional_mean, conditional_variance, eta=1.0
):
    """Vectorized KORT weights for aligned monthly conditional-moment panels."""
    if not isinstance(conditional_mean, pd.DataFrame) or not isinstance(
        conditional_variance, pd.DataFrame
    ):
        raise TypeError("conditional mean and variance must be DataFrames")
    if not conditional_mean.index.equals(conditional_variance.index) or not conditional_mean.columns.equals(conditional_variance.columns):
        raise ValueError("conditional mean and variance panels must have identical axes")
    if not conditional_mean.index.is_unique or not conditional_mean.columns.is_unique:
        raise ValueError("conditional-moment axes must be unique")
    mean_values = conditional_mean.to_numpy(dtype=float)
    variance_values = conditional_variance.to_numpy(dtype=float)
    valid = np.isfinite(mean_values).all(axis=1) & np.isfinite(variance_values).all(axis=1)
    any_values = np.isfinite(mean_values).any(axis=1) | np.isfinite(variance_values).any(axis=1)
    if np.any(any_values & ~valid):
        raise ValueError("each KORT row must be fully finite or fully missing")
    weights = np.full(mean_values.shape, np.nan, dtype=float)
    for i in np.flatnonzero(valid):
        weights[i] = reward_to_risk_timing_weights(
            mean_values[i], variance_values[i], eta=eta
        )
    return pd.DataFrame(
        weights, index=conditional_mean.index, columns=conditional_mean.columns
    )


def apply_transaction_costs(portfolio_returns, turnover, cost_bps):
    """Deduct bps-per-dollar-traded costs at the next month's rebalance.

    Eq. (60) turnover is the full L1 traded-weight amount. A cost of 10 bps
    therefore deducts 0.001 * turnover from the return in the following month.
    """
    bps = float(cost_bps)
    if not np.isfinite(bps) or bps < 0.0:
        raise ValueError("cost_bps must be finite and non-negative")
    if not isinstance(portfolio_returns, pd.Series):
        raise TypeError("portfolio_returns must be a Series")
    if not portfolio_returns.index.is_unique or not turnover.index.is_unique:
        raise ValueError("return and turnover indexes must be unique")
    cost = turnover.reindex(portfolio_returns.index).shift(1).fillna(0.0)
    cost = cost * (bps / 10000.0)
    net = portfolio_returns.astype(float) - cost
    net.name = portfolio_returns.name
    return net

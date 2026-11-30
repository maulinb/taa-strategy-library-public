"""Pure mathematical core for the BCZ Wasserstein DRO sandbox.

No cache loading or repository runtime side effects occur on import.
"""
import numpy as np
from scipy.optimize import minimize


def solve_bcz_weights(mean: np.ndarray, covariance: np.ndarray, delta: float,
                      alpha_bar: float, initial: np.ndarray | None = None) -> np.ndarray:
    """Solve BCZ Theorem 1 (p=2) with long-only simplex constraints.

    Raises RuntimeError on solver failure or infeasible robust target.
    No optimizer fallback or silent constraint relaxation is permitted.
    """
    mu = np.asarray(mean, dtype=float)
    cov = np.asarray(covariance, dtype=float)
    n = len(mu)
    if cov.shape != (n, n) or not np.isfinite(mu).all() or not np.isfinite(cov).all():
        raise ValueError("mean/covariance dimensions or values are invalid")
    if delta < 0:
        raise ValueError("delta must be non-negative")
    cov = (cov + cov.T) / 2.0
    eig_min = float(np.linalg.eigvalsh(cov).min())
    if eig_min < -1e-8:
        raise ValueError(f"empirical covariance is not PSD (min eigenvalue={eig_min:g})")
    cov += np.eye(n) * max(0.0, -eig_min)
    root_delta = float(np.sqrt(delta))
    x0 = np.full(n, 1.0 / n) if initial is None else np.asarray(initial, dtype=float)

    def objective(w):
        variance = max(float(w @ cov @ w), 1e-16)
        return np.sqrt(variance) + root_delta * np.linalg.norm(w, 2)

    constraints = [
        {"type": "eq", "fun": lambda w: float(w.sum() - 1.0)},
        {"type": "ineq", "fun": lambda w: float(mu @ w - alpha_bar - root_delta * np.linalg.norm(w, 2))},
    ]
    result = minimize(
        objective, x0, method="SLSQP", bounds=[(0.0, 1.0)] * n,
        constraints=constraints,
        options={"maxiter": 1000, "ftol": 1e-12, "disp": False},
    )
    if not result.success:
        raise RuntimeError(f"BCZ optimizer failed: {result.message}")
    w = np.asarray(result.x, dtype=float)
    robust_slack = float(mu @ w - alpha_bar - root_delta * np.linalg.norm(w, 2))
    if (w.min() < -1e-7 or abs(w.sum() - 1.0) > 1e-6 or robust_slack < -1e-7):
        raise RuntimeError(
            f"BCZ optimizer returned infeasible weights: min={w.min():.3g}, "
            f"sum={w.sum():.9f}, robust_slack={robust_slack:.3g}"
        )
    w = np.clip(w, 0.0, 1.0)
    return w / w.sum()




def _newey_west_cov(values: np.ndarray, max_lag: int | None = None) -> np.ndarray:
    """Bartlett-kernel HAC covariance for a weakly dependent return series."""
    x = np.asarray(values, dtype=float)
    x = x - x.mean(axis=0, keepdims=True)
    n, d = x.shape
    if max_lag is None:
        max_lag = int(4 * (n / 100.0) ** (2.0 / 9.0))
    max_lag = max(0, min(int(max_lag), n - 1))
    out = (x.T @ x) / n
    for lag in range(1, max_lag + 1):
        weight = 1.0 - lag / (max_lag + 1.0)
        gamma = (x[lag:].T @ x[:-lag]) / n
        out += weight * (gamma + gamma.T)
    return (out + out.T) / 2.0


def solve_classical_target_weights(
    returns: np.ndarray, target_return: float, long_only: bool = True
) -> tuple[np.ndarray, float]:
    """Solve the classical minimum-second-moment target-return problem.

    Returns (weights, lambda_1), where lambda_1 is the equality-constraint
    multiplier in 2 E[RR']w = lambda_1 E[R] + lambda_2 1.
    Long-only is an explicit library extension; the BCZ paper's baseline
    formulation itself does not impose it.
    """
    r = np.asarray(returns, dtype=float)
    if r.ndim != 2 or not np.isfinite(r).all():
        raise ValueError("returns must be a finite 2-D matrix")
    n, d = r.shape
    if n <= d:
        raise ValueError("RWPI calibration requires more observations than assets")
    mu = r.mean(axis=0)
    second = (r.T @ r) / n
    x0 = np.full(d, 1.0 / d)
    constraints = [
        {"type": "eq", "fun": lambda w: float(w.sum() - 1.0)},
        {"type": "eq", "fun": lambda w: float(mu @ w - target_return)},
    ]
    bounds = [(0.0, 1.0)] * d if long_only else None
    result = minimize(
        lambda w: float(w @ second @ w), x0, method="SLSQP",
        bounds=bounds, constraints=constraints,
        options={"maxiter": 1500, "ftol": 1e-12, "disp": False},
    )
    if not result.success:
        raise RuntimeError(f"classical target-return problem infeasible: {result.message}")
    w = np.asarray(result.x, dtype=float)
    if abs(w.sum() - 1.0) > 1e-6 or abs(mu @ w - target_return) > 1e-6:
        raise RuntimeError("classical target-return optimizer returned infeasible weights")

    # Recover the target-return multiplier from stationarity on free assets.
    free = np.ones(d, dtype=bool) if not long_only else (w > 1e-7) & (w < 1.0 - 1e-7)
    if int(free.sum()) < 2:
        raise RuntimeError("RWPI KKT multiplier is unidentified: fewer than two free assets")
    design = np.column_stack([mu[free], np.ones(int(free.sum()))])
    multipliers, *_ = np.linalg.lstsq(design, 2.0 * (second @ w)[free], rcond=None)
    lambda_1 = float(multipliers[0])
    stationarity_error = np.linalg.norm(
        design @ multipliers - 2.0 * (second @ w)[free]
    )
    if abs(lambda_1) <= 1e-10 or stationarity_error > 1e-5:
        raise RuntimeError(
            f"RWPI KKT multiplier unstable (lambda_1={lambda_1:g}, "
            f"stationarity_error={stationarity_error:g})"
        )
    return w, lambda_1


def calibrate_bcz_rwpi(
    returns: np.ndarray,
    target_return: float = 0.10 / 12.0,
    confidence: float = 0.95,
    simulations: int = 20000,
    seed: int = 20261130,
    long_only: bool = True,
) -> dict:
    """Plug-in asymptotic RWPI calibration for BCZ p=2.

    Implements the paper's Theorem 2 / Proposition 1 plug-in recipe:
      delta = q_(confidence)(L0) / n,
      L0 = ||Z||_2^2 / (4 * (1 - mu' Sigma^{-1} mu)),
      Z ~ N(0, Y_g),
      alpha_bar = rho - sqrt(delta)||w||_2 * max(v0', v0'').

    HAC covariance is used for the stationary time-series adaptation.
    The paper's derivation is asymptotic; this is not an exact finite-sample
    guarantee. Long-only is a library extension to its unconstrained Q(P_n).
    """
    from statistics import NormalDist

    r = np.asarray(returns, dtype=float)
    if r.ndim != 2 or not np.isfinite(r).all():
        raise ValueError("returns must be a finite 2-D matrix")
    n, d = r.shape
    if n <= d + 5:
        raise ValueError("RWPI calibration window is too short for the asset dimension")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be strictly between 0 and 1")
    if simulations < 1000:
        raise ValueError("simulations must be >= 1000")

    w, lambda_1 = solve_classical_target_weights(r, target_return, long_only=long_only)
    mu = r.mean(axis=0)
    second = (r.T @ r) / n
    inv_second = np.linalg.pinv(second, rcond=1e-10)
    denominator = float(1.0 - mu @ inv_second @ mu)
    if denominator <= 1e-10:
        raise RuntimeError(f"RWPI limiting denominator is non-positive: {denominator:g}")

    portfolio_sample = r @ w
    projected = portfolio_sample
    g = r + (
        2.0 * projected[:, None] * r
        - (projected ** 2)[:, None] * np.ones((1, d))
    ) / lambda_1
    y_g = _newey_west_cov(g)
    eigvals, eigvecs = np.linalg.eigh(y_g)
    eigvals = np.clip(eigvals, 0.0, None)
    if not np.any(eigvals > 1e-14):
        raise RuntimeError("RWPI plug-in covariance is degenerate")
    rng = np.random.default_rng(seed)
    z0 = rng.standard_normal((simulations, d))
    z = z0 @ (eigvecs * np.sqrt(eigvals)).T
    l0 = np.sum(z * z, axis=1) / (4.0 * denominator)
    delta = float(np.quantile(l0, confidence, method="higher") / n)
    if not np.isfinite(delta) or delta <= 0.0:
        raise RuntimeError("RWPI produced a non-positive Wasserstein radius")

    y_phi = float(_newey_west_cov(portfolio_sample[:, None])[0, 0] / (np.linalg.norm(w, 2) ** 2))
    z_conf = NormalDist().inv_cdf(confidence)
    root_delta_norm = np.sqrt(delta) * np.linalg.norm(w, 2)
    v0_prime = 1.0 + z_conf * np.sqrt(max(y_phi, 0.0)) / (np.sqrt(n * delta))
    v0_double_prime = (
        target_return - float(w @ mu) + root_delta_norm
    ) / root_delta_norm
    v0 = max(v0_prime, v0_double_prime)
    alpha_bar = float(target_return - root_delta_norm * v0)
    return {
        "delta": delta,
        "alpha_bar": alpha_bar,
        "target_return": float(target_return),
        "confidence": float(confidence),
        "classical_weights": w,
        "lambda_1": lambda_1,
        "v0_prime": float(v0_prime),
        "v0_double_prime": float(v0_double_prime),
        "v0": float(v0),
        "rwpi_quantile": float(np.quantile(l0, confidence, method="higher")),
        "rwpi_denominator": denominator,
    }


def select_top_momentum_assets(
    monthly_prices, decision_position: int, top_n: int, lookback_months: int = 12
) -> list[str]:
    """Select top trailing-momentum assets using data strictly before a decision.

    decision_position is the current month row; the signal ends at position - 1
    and starts at position - lookback_months - 1, so the current month's close
    is never used.
    """
    if top_n < 1 or lookback_months < 1:
        raise ValueError("top_n and lookback_months must be positive")
    start_position = decision_position - lookback_months - 1
    end_position = decision_position - 1
    if start_position < 0:
        return []
    start_prices = monthly_prices.iloc[start_position]
    end_prices = monthly_prices.iloc[end_position]
    momentum = (end_prices / start_prices) - 1.0
    return momentum.dropna().nlargest(top_n).index.tolist()

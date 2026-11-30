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


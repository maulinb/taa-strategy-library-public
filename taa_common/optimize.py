"""Minimum-variance portfolio construction shared by strategy files.

Dedupe #30 (2026-11-14): byte-identical copy from strategy_aaacashfilter.py
and strategy_adaptiveaa.py. Body is a verbatim move; strategies import it
under the original name.
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def _min_variance_weights(cov: pd.DataFrame) -> np.ndarray:
    """Long-only, fully-invested minimum-variance weights via SLSQP."""
    n = cov.shape[0]
    sigma = cov.values

    def obj(w):
        return float(w @ sigma @ w)

    cons = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
    bounds = [(0.0, 1.0)] * n
    x0 = np.full(n, 1.0 / n)

    res = minimize(obj, x0, method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 1000, "ftol": 1e-12})
    if not res.success:
        raise RuntimeError(f"Min-variance optimization failed: {res.message}")
    w = np.clip(res.x, 0.0, 1.0)
    return w / w.sum()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Jose Blanchet, Lin Chen & Xun Yu Zhou (2022), "Distributionally
    Robust Mean-Variance Portfolio Selection with Wasserstein Distances",
    Management Science 68(9), 6382-6410, DOI 10.1287/mnsc.2021.4155.
    Author PDF: https://www.columbia.edu/~xz2574/download/BCZ-final.pdf
  - Exact core result: Theorem 1, equation (3). Under an order-2
    Wasserstein ambiguity set with squared norm transport cost, the
    distributionally robust mean-variance problem is equivalent to
    minimizing empirical portfolio standard deviation plus
    sqrt(delta)*||w||_p, subject to full investment and a robust
    expected-return floor mu'w >= alpha_bar + sqrt(delta)*||w||_p.
  - This file implements that finite-dimensional theorem for p=2.
    Long-only weights are an additional implementation constraint;
    the paper's unconstrained feasible set is not long-only by default.
    Rolling monthly use is the paper's stated heuristic for a dynamic
    market, not a multi-period theorem.

ALGORITHM INTUITION:
  Estimate the recent return distribution, then choose the portfolio
  that minimizes volatility plus a Wasserstein-induced norm penalty.
  The same penalty tightens the return floor: the estimated portfolio
  return must clear the target by an uncertainty buffer. Larger delta
  makes the solution more conservative and usually more diversified.

WHEN IT WORKS:
  Most useful when sample means/covariances are noisy and the asset
  universe is small relative to the estimation window. The paper
  motivates this with reduced sensitivity to estimation error.

WHEN IT DOESN'T:
  The theorem's inference calibration assumes stationary/ergodic data
  and finite fourth moments. Abrupt regime changes violate the spirit
  of a rolling stationary estimate. A target return that is too high,
  or delta too large, can make the robust target constraint infeasible;
  this implementation fails loudly rather than silently relaxing it.

PAPER-UNIQUE ITEMS:
  - Wasserstein order 2, squared transport cost; p=2 norm and dual
    regularization exactly as Theorem 1, equation (3).
  - Objective is sqrt(w' Cov w) + sqrt(delta)*||w||_2, NOT a
    worst-case mean shift along volatility and NOT covariance inflation.
  - Robust return constraint: mean'w >= alpha_bar + sqrt(delta)*||w||_2.
  - Daily closes are sampled at each month's last available trading day;
    estimation uses 120 trailing monthly simple returns (10 years), matching the paper's rolling estimation horizon. This is
    a practical rolling-horizon adaptation, not the paper's S&P 500
    single-stock empirical design.
  - Long-only and fully invested are additional library constraints.
  - Delta and alpha_bar are explicit sensitivity parameters in this
    first implementation. The paper's RWPI / asymptotic data-driven
    calibration of delta and alpha_bar is not yet implemented; fixed
    values must not be described as paper-calibrated.

DRAWDOWN ANATOMY:
  - Needs review: no historical run has yet been executed for this
    public-repository implementation. Do not infer episodes from
    the source paper's different S&P 500 experiment.

WHERE TO FIND RESULTS:
  - Source PDF: docs/literature/ (to be added after source archival).
  - Strategy: research/sandbox/sandbox_strategy_wassdro_bcz.py
  - Validation: research/sandbox/validate_wassdro_bcz.py (planned).
  - Results: not yet measured; no CAGR, Sharpe, or MaxDD claim is made.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult
from data.ensure_cache import ensure_cache

ensure_cache("taa_prices.csv")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

WASSDRO_BCZ_MODE_REGISTRY = {
    "bcz_l2_control": {
        "label": "BCZ Theorem 1 control (delta=0)",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 0.0, "alpha_bar": 0.02},
    },
    "bcz_l2_delta_1e4": {
        "label": "BCZ Theorem 1, p=2, delta=1e-4",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 1e-4, "alpha_bar": 0.02},
    },
    "bcz_l2_delta_4e4": {
        "label": "BCZ Theorem 1, p=2, delta=4e-4",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 4e-4, "alpha_bar": 0.02},
    },
}

MODE_REGISTRY = WASSDRO_BCZ_MODE_REGISTRY
MODES = {"WassersteinBCZ": list(WASSDRO_BCZ_MODE_REGISTRY)}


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


class WassersteinBCZ(Algo):
    """Rolling BCZ (2022) Wasserstein DRO mean-variance portfolio."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "WassersteinBCZ":
        key = mode.lower()
        if key not in WASSDRO_BCZ_MODE_REGISTRY:
            raise ValueError(f"Unknown Wasserstein BCZ mode: {mode}")
        cfg = WASSDRO_BCZ_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["params"].update(kwargs)
        return WassersteinBCZ(mode=key, tickers=cfg["tickers"], **cfg["params"])

    def __init__(self, mode, tickers, lookback_months=120, delta=1e-4,
                 alpha_bar=0.02, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.universe = list(tickers["universe"])
        self.lookback_months = int(lookback_months)
        self.delta = float(delta)
        self.alpha_bar = float(alpha_bar)
        if self.lookback_months < 2:
            raise ValueError("lookback_months must be >= 2")

    def _monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.universe].dropna(how="all")
        monthly_px = px.groupby(px.index.to_period("M")).tail(1).ffill()
        monthly_returns = monthly_px.pct_change(fill_method=None)
        B = pd.DataFrame(np.nan, index=monthly_returns.index, columns=self.universe)
        for i in range(self.lookback_months, len(monthly_returns)):
            sample = monthly_returns.iloc[i - self.lookback_months:i].dropna(how="any")
            if len(sample) < self.lookback_months:
                continue
            mu = sample.mean().to_numpy(dtype=float) * 12.0
            # P_n uses the empirical (1/n) covariance, not pandas' n-1 sample covariance.\n            cov = np.cov(sample.to_numpy(dtype=float), rowvar=False, ddof=0) * 12.0
            B.iloc[i] = solve_bcz_weights(mu, cov, self.delta, self.alpha_bar)
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[self.universe].sort_index()
        monthly_B = self._monthly_weights(px)
        valid = monthly_B.notna().all(axis=1)
        if not valid.any():
            raise ValueError("No feasible BCZ allocation in the supplied history/window")
        first = valid[valid].index[0]
        px = px.loc[first:]
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Month-end decisions are forward-filled to daily dates without an
        # inner shift. The engine applies the sole Convention-A T+1 lag.
        idx = monthly_B.index.union(px.index).sort_values()
        B = monthly_B.reindex(idx).ffill().reindex(px.index)
        B = B.reindex(columns=self.universe)
        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.universe])
        return self.run_daily_direct(S_clean)


def main():
    prices = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    for mode in WASSDRO_BCZ_MODE_REGISTRY:
        result = WassersteinBCZ.from_registry(mode).run(prices)
        print(mode, "decisions", int(result.B.notna().all(axis=1).sum()))


if __name__ == "__main__":
    main()

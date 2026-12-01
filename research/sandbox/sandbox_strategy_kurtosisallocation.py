#!/usr/bin/env python3
"""Walk-forward adapter for Braga-Riso-Zoia (2026) kurtosis allocation.

Input is an absolute-price DataFrame. Signals are estimated at period close
from trailing returns only; weights at date t are held over (t, t+1], in
accordance with AlgoResult's Convention A. Monthly and weekly modes follow
the paper's 60-month/3-month and 52-week/4-week schedules respectively.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from research.sandbox.kurtosis_allocation import (
    minimum_risk_weights,
    risk_parity_weights,
    standard_pgp_weights,
    modified_pgp_weights,
)

METHODS = ("min_fourth", "kurtosis_rp", "mixed_min", "mixed_rp", "pgp",
           "min_volatility", "volatility_rp", "modified_pgp")
FREQUENCIES = {
    "monthly": {"period": "M", "window": 60, "step": 3},
    "weekly": {"period": "W-FRI", "window": 52, "step": 4},
}
DEFAULT_COST_BPS = 0.0


def _optimize(window_returns, method, lam):
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    if method == "min_fourth":
        return minimum_risk_weights(window_returns, risk="fourth")
    if method == "kurtosis_rp":
        return risk_parity_weights(window_returns, risk="fourth")
    if method == "mixed_min":
        return minimum_risk_weights(window_returns, risk="mixed", lam=lam)
    if method == "mixed_rp":
        return risk_parity_weights(window_returns, risk="mixed", lam=lam)
    if method == "pgp":
        return standard_pgp_weights(window_returns, lam=lam)
    if method == "modified_pgp":
        return modified_pgp_weights(window_returns, lam=lam)
    if method == "min_volatility":
        return minimum_risk_weights(window_returns, risk="volatility")
    return risk_parity_weights(window_returns, risk="volatility")


def walk_forward_weights(returns, frequency="monthly", method="mixed_rp",
                         lam=0.5, window=None, rebalance_every=None):
    """Return close-dated, fully-invested weights from trailing returns.

    The current period's return is observable at its close and may enter the
    estimation window for the next period. The returned B[t] is therefore a
    decision made at close t and is not applied to return[t].
    """
    if frequency not in FREQUENCIES:
        raise ValueError("frequency must be 'monthly' or 'weekly'")
    cfg = FREQUENCIES[frequency]
    window = cfg["window"] if window is None else int(window)
    rebalance_every = cfg["step"] if rebalance_every is None else int(rebalance_every)
    if window < 8 or rebalance_every < 1:
        raise ValueError("window must be >=8 and rebalance_every >=1")
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lam must be in [0, 1]")
    r = pd.DataFrame(returns).astype(float).sort_index()
    if r.empty or r.isna().any().any() or not np.isfinite(r.to_numpy()).all():
        raise ValueError("returns must be a non-empty, finite, complete panel")
    if r.shape[1] < 2:
        raise ValueError("at least two assets are required")
    B = pd.DataFrame(0.0, index=r.index, columns=r.columns)
    last_weights = None
    for i, date in enumerate(r.index):
        if i + 1 < window:
            continue
        if (i + 1 - window) % rebalance_every == 0:
            # Current row is observable at its close. AlgoResult shifts B
            # by one period, so these weights earn only the next return.
            hist = r.iloc[i-window+1:i+1]
            last_weights = _optimize(hist.to_numpy(), method, lam)
        if last_weights is not None:
            B.iloc[i] = last_weights
    return B


class BragaRisoZoiaAllocation(Algo):
    """Research-only Algo adapter; not registered for production runs."""

    PRICE_TYPE = "absolute"
    SELF_LOADING = False

    def __init__(self, frequency="monthly", method="mixed_rp", lam=0.5,
                 cost_bps=DEFAULT_COST_BPS, **kwargs):
        super().__init__(**kwargs)
        if frequency not in FREQUENCIES:
            raise ValueError("frequency must be 'monthly' or 'weekly'")
        if method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}")
        if not np.isfinite(cost_bps) or cost_bps < 0:
            raise ValueError("cost_bps must be finite and non-negative")
        self.frequency = frequency
        self.method = method
        self.lam = float(lam)
        self.cost_bps = float(cost_bps)
        self.mode = f"brz_{frequency}_{method}_lam{self.lam:g}"

    def run(self, S, n_jobs=1, log_progress=True):
        prices = pd.DataFrame(S).sort_index()
        if prices.empty or prices.isna().any().any():
            raise ValueError("price panel must be non-empty and complete")
        if not np.isfinite(prices.to_numpy(dtype=float)).all() or (prices <= 0).any().any():
            raise ValueError("prices must be finite and strictly positive")
        period = FREQUENCIES[self.frequency]["period"]
        sampled = prices.groupby(prices.index.to_period(period)).tail(1)
        returns = sampled.pct_change(fill_method=None).dropna(how="any")
        if len(returns) <= FREQUENCIES[self.frequency]["window"]:
            raise ValueError("insufficient history for the paper's estimation window")
        # Current period return is known at its close; AlgoResult's B.shift(1)
        # applies the resulting decision to the next period only.
        B = walk_forward_weights(
            returns, frequency=self.frequency, method=self.method, lam=self.lam
        )
        X = returns.add(1.0)
        B = B.reindex(X.index).fillna(0.0)
        res = AlgoResult(X, B, initial_wealth=1.0)
        res.mode = self.mode
        res.fee = self.cost_bps / 10000.0
        res.cost_bps = self.cost_bps
        return res

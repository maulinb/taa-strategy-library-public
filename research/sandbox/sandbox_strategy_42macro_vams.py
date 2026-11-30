#!/usr/bin/env python3
"""Independent VAMS-style exposure overlay for 42 Macro research.

This is NOT the proprietary 42 Macro VAMS calculation. Publicly disclosed
100% / 50% / 0% bullish-neutral-bearish multipliers are applied to a
transparent risk-adjusted momentum + trend state. The macro GRID layer is
intentionally excluded so this can be tested as a standalone overlay.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

VAMS_REGISTRY = {
    "vams_42macro_public_proxy": {
        "tickers": ["VT", "GLDM", "BTC-USD", "USFR"],
        "risk_assets": ["VT", "GLDM", "BTC-USD"],
        "base_weights": {"VT": 0.60, "GLDM": 0.30, "BTC-USD": 0.10},
        "cash": "USFR",
        "momentum_months": 6,
        "trend_months": 10,
        "volatility_days": 126,
        "risk_adjusted_momentum_threshold": 0.5,
    }
}


def classify_vams_state(
    momentum, annualized_vol, above_trend, threshold=0.5
):
    """Classify volatility-adjusted momentum using an explicit proxy threshold."""
    if (
        not np.isfinite(momentum)
        or not np.isfinite(annualized_vol)
        or annualized_vol <= 0
    ):
        return None
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("risk-adjusted momentum threshold must be positive")
    score = momentum / annualized_vol
    if score >= threshold and above_trend:
        return "BULLISH"
    if score <= -threshold and not above_trend:
        return "BEARISH"
    return "NEUTRAL"


def vams_multiplier(state):
    return {"BULLISH": 1.0, "NEUTRAL": 0.5, "BEARISH": 0.0}.get(state, 0.0)


class VAMSIndependentProxy(Algo):
    """Monthly exposure scaler with residual capital in the configured cash asset."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="vams_42macro_public_proxy", **kwargs):
        if mode not in VAMS_REGISTRY:
            raise ValueError(f"Unknown VAMS proxy mode: {mode}")
        cfg = VAMS_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg)

    def __init__(self, config=None, **kwargs):
        cfg = dict(config or {})
        cfg.update(kwargs)
        super().__init__(min_history_months=10)
        self.config = cfg
        self.universe = list(cfg["tickers"])
        self.risk_assets = list(cfg["risk_assets"])
        self.base_weights = dict(cfg["base_weights"])
        self.cash = str(cfg["cash"])
        self.momentum_months = int(cfg.get("momentum_months", 6))
        self.trend_months = int(cfg.get("trend_months", 10))
        self.volatility_days = int(cfg.get("volatility_days", 126))
        self.score_threshold = float(
            cfg.get("risk_adjusted_momentum_threshold", 0.5)
        )
        if not np.isfinite(self.score_threshold) or self.score_threshold <= 0:
            raise ValueError("risk-adjusted momentum threshold must be positive")
        if set(self.risk_assets) != set(self.base_weights):
            raise ValueError("Every VAMS risk asset must have exactly one base weight")
        if sum(self.base_weights.values()) > 1.0 + 1e-12:
            raise ValueError("VAMS base weights cannot sum above 100%")

    def init_weights(self):
        return None

    def _state(self, prices, dt, asset):
        hist = prices.loc[:dt, asset].dropna()
        month_ends = hist.groupby(hist.index.to_period("M")).tail(1)
        if len(month_ends) < max(self.momentum_months + 1, self.trend_months):
            return None
        momentum = float(month_ends.iloc[-1] / month_ends.iloc[-1-self.momentum_months] - 1)
        trend = float(month_ends.iloc[-self.trend_months:].mean())
        returns = hist.pct_change().dropna().tail(self.volatility_days)
        if len(returns) < min(63, self.volatility_days):
            return None
        vol = float(returns.std(ddof=1) * np.sqrt(252))
        return classify_vams_state(
            momentum,
            vol,
            float(hist.iloc[-1]) > trend,
            threshold=self.score_threshold,
        )

    def run(self, S):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"VAMS proxy has no common price history for {self.universe}")
        S = S.loc[valid.index[0]:]
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0
        month_ends = set(S.groupby(S.index.to_period("M")).tail(1).index)
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        for dt in S.index:
            states = None
            if dt in month_ends:
                states = {a: self._state(S.loc[:dt], dt, a) for a in self.risk_assets}
                if all(v is not None for v in states.values()):
                    target = pd.Series(0.0, index=self.universe)
                    for asset, base in self.base_weights.items():
                        target[asset] = base * vams_multiplier(states[asset])
                    target[self.cash] = 1.0 - float(target.sum())
                    current = target
            B.loc[dt] = current
        return AlgoResult(X.fillna(1.0), B)

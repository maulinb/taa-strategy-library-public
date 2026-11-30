#!/usr/bin/env python3
"""Independent Dr. Mo-inspired asset-level risk overlay proxy.

42 Macro publicly describes Dr. Mo as a discretionary risk-management overlay
for opportunities across global markets, sectors, and style factors. Public
sample reports show asset-level VAMS states and Probable Range boundaries.
The proprietary rules are not disclosed. This module is an independently
specified, long-only proxy: volatility-adjusted trend states set asset weights,
and an empirical lower-tail 5-session return boundary halves exposure after
an unusually adverse move. It is not the vendor's model or investment advice.

All signals use information through close t. The shared execution convention
holds B.shift(1) over the next close-to-close return.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

DRMO_REGISTRY = {
    "drmo_asset_overlay_proxy": {
        "tickers": ["SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP", "USFR"],
        "risk_assets": ["SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP"],
        "cash": "USFR",
        "momentum_days": 126,
        "trend_days": 200,
        "volatility_days": 126,
        "momentum_vol_threshold": 0.5,
        "range_days": 252,
        "range_horizon_days": 5,
        "lower_tail_quantile": 0.05,
        "downside_exposure_scale": 0.5,
    }
}


def empirical_lower_range(returns, lookback=252, horizon=5, quantile=0.05):
    """Trailing empirical lower quantile of compounded horizon-day returns.

    The current observation is excluded from the calibration window. The
    returned value is a historical lower-tail boundary, not a forecast.
    """
    r = pd.Series(returns, dtype=float)
    horizon_returns = (1.0 + r).rolling(horizon, min_periods=horizon).apply(
        np.prod, raw=True
    ) - 1.0
    out = pd.Series(np.nan, index=r.index, name="lower_range")
    for i in range(len(r)):
        history = horizon_returns.iloc[max(0, i - lookback):i].dropna()
        if len(history) >= lookback:
            out.iloc[i] = float(history.quantile(quantile))
    return out


class DrMoIndependentProxy(Algo):
    """Asset-level trend/risk overlay with an empirical downside-range filter."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="drmo_asset_overlay_proxy", **kwargs):
        if mode not in DRMO_REGISTRY:
            raise ValueError(f"Unknown Dr. Mo proxy mode: {mode}")
        cfg = DRMO_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg)

    def __init__(self, config=None, **kwargs):
        cfg = dict(config or {})
        cfg.update(kwargs)
        super().__init__(min_history_months=1)
        self.config = cfg
        self.universe = list(cfg["tickers"])
        self.risk_assets = list(cfg["risk_assets"])
        self.cash = str(cfg["cash"])
        self.momentum_days = int(cfg.get("momentum_days", 126))
        self.trend_days = int(cfg.get("trend_days", 200))
        self.volatility_days = int(cfg.get("volatility_days", 126))
        self.threshold = float(cfg.get("momentum_vol_threshold", 0.5))
        self.range_days = int(cfg.get("range_days", 252))
        self.range_horizon = int(cfg.get("range_horizon_days", 5))
        self.lower_quantile = float(cfg.get("lower_tail_quantile", 0.05))
        self.downside_scale = float(cfg.get("downside_exposure_scale", 0.5))
        if self.cash not in self.universe or set(self.risk_assets) - set(self.universe):
            raise ValueError("Risk assets and cash must be present in tickers")
        if self.cash in self.risk_assets or not self.risk_assets:
            raise ValueError("Cash cannot be a risk asset and risk_assets cannot be empty")
        if self.threshold <= 0 or self.range_days < 20 or self.range_horizon < 1:
            raise ValueError("Invalid momentum threshold or range lookback")
        if not 0.0 < self.lower_quantile < 0.5:
            raise ValueError("lower_tail_quantile must be between 0 and 0.5")
        if not 0.0 <= self.downside_scale <= 1.0:
            raise ValueError("downside_exposure_scale must be between 0 and 1")

    def init_weights(self):
        return None

    def run(self, S):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Dr. Mo proxy has no common prices for {self.universe}")
        S = S.loc[valid.index[0]:]
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0
        daily_returns = S.pct_change()

        momentum = S[self.risk_assets].pct_change(self.momentum_days)
        volatility = daily_returns[self.risk_assets].rolling(
            self.volatility_days, min_periods=self.volatility_days
        ).std() * np.sqrt(252.0)
        trend = S[self.risk_assets].rolling(
            self.trend_days, min_periods=self.trend_days
        ).mean()
        states = pd.DataFrame("UNAVAILABLE", index=S.index, columns=self.risk_assets)
        multipliers = pd.DataFrame(0.0, index=S.index, columns=self.risk_assets)
        for asset in self.risk_assets:
            score = momentum[asset] / volatility[asset].replace(0.0, np.nan)
            valid_state = score.notna() & trend[asset].notna() & momentum[asset].notna()
            states.loc[valid_state, asset] = "NEUTRAL"
            multipliers.loc[valid_state, asset] = 0.5
            bull = valid_state & (score >= self.threshold) & (S[asset] > trend[asset])
            bear = valid_state & (score <= -self.threshold) & (S[asset] < trend[asset])
            states.loc[bull, asset] = "BULLISH"
            states.loc[bear, asset] = "BEARISH"
            multipliers.loc[bull, asset] = 1.0
            multipliers.loc[bear, asset] = 0.0

        lower_ranges = pd.DataFrame(index=S.index, columns=self.risk_assets, dtype=float)
        downside_events = pd.DataFrame(False, index=S.index, columns=self.risk_assets)
        for asset in self.risk_assets:
            lower = empirical_lower_range(
                daily_returns[asset],
                lookback=self.range_days,
                horizon=self.range_horizon,
                quantile=self.lower_quantile,
            )
            lower_ranges[asset] = lower
            horizon_return = (1.0 + daily_returns[asset]).rolling(
                self.range_horizon, min_periods=self.range_horizon
            ).apply(np.prod, raw=True) - 1.0
            downside_events[asset] = horizon_return < lower

        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        base = 1.0 / len(self.risk_assets)
        for dt in S.index:
            target = pd.Series(0.0, index=self.universe)
            for asset in self.risk_assets:
                scale = float(multipliers.at[dt, asset])
                if bool(downside_events.at[dt, asset]):
                    scale *= self.downside_scale
                target[asset] = base * scale
            invested = float(target.sum())
            target[self.cash] = 1.0 - invested
            B.loc[dt] = target

        self.vams_states_ = states
        self.vams_multipliers_ = multipliers
        self.lower_ranges_ = lower_ranges
        self.downside_events_ = downside_events
        return AlgoResult(X.fillna(1.0), B)

#!/usr/bin/env python3
"""Independent cross-asset dispersion proxy inspired by 42 Macro public education.

42 Macro publicly says its Dispersion Model tracks extremes in cross-asset
performance alongside fund flows and survey data. The proprietary inputs and
formula are not public. This candidate isolates the observable cross-asset
price-dispersion component; it is NOT the vendor model.

At each close, compute the cross-sectional standard deviation of trailing
21-session asset returns, then its expanding 252-session percentile. When
dispersion is above a configurable percentile threshold, scale the equal-
weighted risky sleeve down and hold the residual in cash. The signal is
close-timestamped; the shared execution engine must apply the next-session
shift.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

DISPERSION_REGISTRY = {
    "42macro_dispersion_proxy": {
        "tickers": ["VT", "HYG", "TLT", "GLDM", "DBC", "UUP", "BTC-USD", "USFR"],
        "risk_assets": ["VT", "HYG", "TLT", "GLDM", "DBC", "UUP", "BTC-USD"],
        "cash": "USFR",
        "return_days": 21,
        "percentile_days": 252,
        "high_dispersion_percentile": 0.90,
        "risk_scale_high_dispersion": 0.50,
    }
}


def cross_asset_dispersion(prices, return_days=21):
    """Cross-sectional std. dev. of trailing simple returns at each date."""
    prices = pd.DataFrame(prices).astype(float)
    returns = prices.pct_change(return_days)
    return returns.std(axis=1, ddof=1, skipna=False).rename("dispersion")


def expanding_percentile_rank(series, lookback=252, min_periods=None):
    """Trailing percentile rank; excludes the current observation from history."""
    values = pd.Series(series, dtype=float)
    minimum = int(min_periods or lookback)
    out = pd.Series(np.nan, index=values.index, name="dispersion_percentile")
    for i in range(len(values)):
        current = values.iloc[i]
        history = values.iloc[max(0, i - lookback):i].dropna()
        if pd.notna(current) and len(history) >= minimum:
            out.iloc[i] = float((history <= current).mean())
    return out


class CrossAssetDispersionProxy(Algo):
    """Risk-sleeve scaler based on extreme cross-asset return dispersion."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="42macro_dispersion_proxy", **kwargs):
        if mode not in DISPERSION_REGISTRY:
            raise ValueError(f"Unknown 42 Macro dispersion mode: {mode}")
        cfg = DISPERSION_REGISTRY[mode].copy()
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
        self.return_days = int(cfg.get("return_days", 21))
        self.percentile_days = int(cfg.get("percentile_days", 252))
        self.high_threshold = float(cfg.get("high_dispersion_percentile", 0.90))
        self.high_scale = float(cfg.get("risk_scale_high_dispersion", 0.50))
        if self.cash not in self.universe or set(self.risk_assets) - set(self.universe):
            raise ValueError("Risk assets and cash must be present in the universe")
        if self.cash in self.risk_assets or not self.risk_assets:
            raise ValueError("Cash cannot be a risk asset and risk_assets cannot be empty")
        if not 0.0 < self.high_threshold < 1.0:
            raise ValueError("high_dispersion_percentile must be between 0 and 1")
        if not 0.0 <= self.high_scale <= 1.0:
            raise ValueError("risk_scale_high_dispersion must be between 0 and 1")

    def init_weights(self):
        return None

    def run(self, S):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Dispersion proxy has no common prices for {self.universe}")
        S = S.loc[valid.index[0]:]
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0

        dispersion = cross_asset_dispersion(S[self.risk_assets], self.return_days)
        percentile = expanding_percentile_rank(
            dispersion, lookback=self.percentile_days, min_periods=self.percentile_days
        )
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        base = 1.0 / len(self.risk_assets)

        for dt in S.index:
            rank = percentile.loc[dt]
            if pd.notna(rank):
                scale = self.high_scale if rank >= self.high_threshold else 1.0
                target = pd.Series(0.0, index=self.universe)
                target.loc[self.risk_assets] = base * scale
                target[self.cash] = 1.0 - float(target.sum())
                current = target
            B.loc[dt] = current

        self.dispersion_ = dispersion
        self.dispersion_percentile_ = percentile
        return AlgoResult(X.fillna(1.0), B)

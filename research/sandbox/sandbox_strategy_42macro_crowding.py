#!/usr/bin/env python3
"""Independent price-based consensus/crowding proxy inspired by 42 Macro.

The vendor's proprietary crowding inputs and formula are not public. This
candidate uses only observable cross-asset price behavior: unusually high
breadth (share of assets with positive 63-session returns) coincident with
unusually high average pairwise 63-session return correlation. This is a
transparent consensus proxy, not a reconstruction of proprietary fund-flow
or survey inputs.

The close-dated signal scales the risky sleeve to a configurable fraction
when both breadth and correlation exceed their prior-history thresholds.
Downstream execution must apply the signal on the next session.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

CROWDING_REGISTRY = {
    "42macro_crowding_proxy": {
        "tickers": ["VT", "SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP", "USFR"],
        "risk_assets": ["VT", "SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP"],
        "cash": "USFR",
        "signal_days": 63,
        "history_days": 252,
        "breadth_threshold": 0.85,
        "correlation_percentile": 0.75,
        "risk_scale_crowded": 0.50,
    }
}


def cross_asset_consensus(prices, signal_days=63):
    """Return breadth and mean pairwise correlation at each timestamp."""
    prices = pd.DataFrame(prices).astype(float)
    returns = prices.pct_change(signal_days)
    breadth = (returns > 0).mean(axis=1).rename("breadth")
    daily = prices.pct_change()
    correlations = daily.rolling(signal_days, min_periods=signal_days).corr()
    dates = prices.index
    mean_corr = pd.Series(np.nan, index=dates, name="mean_correlation")
    cols = list(prices.columns)
    for i, dt in enumerate(dates):
        if i + 1 < signal_days:
            continue
        matrix = correlations.loc[dt]
        values = matrix.to_numpy(dtype=float)
        upper = values[np.triu_indices(len(cols), k=1)]
        finite = upper[np.isfinite(upper)]
        if len(finite):
            mean_corr.loc[dt] = float(finite.mean())
    return pd.concat([breadth, mean_corr], axis=1)


def prior_percentile_rank(series, lookback=252, min_periods=None):
    """Trailing percentile rank, comparing today's value only with prior data."""
    values = pd.Series(series, dtype=float)
    minimum = int(min_periods or lookback)
    out = pd.Series(np.nan, index=values.index, name=f"{values.name}_percentile")
    for i, current in enumerate(values):
        history = values.iloc[max(0, i - lookback):i].dropna()
        if pd.notna(current) and len(history) >= minimum:
            out.iloc[i] = float((history <= current).mean())
    return out


class CrossAssetCrowdingProxy(Algo):
    """Reduce risk when cross-asset breadth and correlation imply consensus."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="42macro_crowding_proxy", **kwargs):
        if mode not in CROWDING_REGISTRY:
            raise ValueError(f"Unknown 42 Macro crowding mode: {mode}")
        cfg = CROWDING_REGISTRY[mode].copy()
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
        self.signal_days = int(cfg.get("signal_days", 63))
        self.history_days = int(cfg.get("history_days", 252))
        self.breadth_threshold = float(cfg.get("breadth_threshold", 0.85))
        self.correlation_threshold = float(cfg.get("correlation_percentile", 0.75))
        self.crowded_scale = float(cfg.get("risk_scale_crowded", 0.50))
        if self.cash not in self.universe or set(self.risk_assets) - set(self.universe):
            raise ValueError("Risk assets and cash must be present in the universe")
        if self.cash in self.risk_assets or len(self.risk_assets) < 3:
            raise ValueError("Cash must be excluded and at least three risk assets required")
        if not 0 < self.breadth_threshold <= 1:
            raise ValueError("breadth_threshold must be in (0, 1]")
        if not 0 < self.correlation_threshold < 1:
            raise ValueError("correlation_percentile must be in (0, 1)")
        if not 0 <= self.crowded_scale <= 1:
            raise ValueError("risk_scale_crowded must be in [0, 1]")

    def init_weights(self):
        return None

    def run(self, S):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Crowding proxy has no common prices for {self.universe}")
        S = S.loc[valid.index[0]:]
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0

        consensus = cross_asset_consensus(S[self.risk_assets], self.signal_days)
        corr_rank = prior_percentile_rank(
            consensus["mean_correlation"],
            lookback=self.history_days,
            min_periods=self.history_days,
        )
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        base = 1.0 / len(self.risk_assets)

        for dt in S.index:
            breadth = consensus.at[dt, "breadth"]
            rank = corr_rank.loc[dt]
            if pd.notna(breadth) and pd.notna(rank):
                crowded = breadth >= self.breadth_threshold and rank >= self.correlation_threshold
                scale = self.crowded_scale if crowded else 1.0
                target = pd.Series(0.0, index=self.universe)
                target.loc[self.risk_assets] = base * scale
                target[self.cash] = 1.0 - float(target.sum())
                current = target
            B.loc[dt] = current

        self.consensus_ = consensus
        self.correlation_percentile_ = corr_rank
        return AlgoResult(X.fillna(1.0), B)

#!/usr/bin/env python3
"""Independent 42 Macro-inspired market-positioning proxy.

42 Macro publicly describes a 14-index Positioning Model that compares inputs
with their own histories. The proprietary index definitions, polarities,
thresholds, and aggregation are not fully public. This independent proxy
therefore constructs 14 transparent public-data market/sentiment features and
uses prior-only rolling z-scores to estimate crowded optimism.

Positive composite values indicate unusually optimistic/crowded conditions
and reduce risk exposure; negative extremes indicate washed-out conditions
and increase exposure. This is a public-data research proxy, not a vendor
replication. Signals are close-dated and must be held from the next session.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

POSITIONING_REGISTRY = {
    "42macro_positioning_proxy": {
        "tickers": ["SPY", "QQQ", "USFR"],
        "risk_assets": ["SPY", "QQQ"],
        "cash": "USFR",
        "lookback_days": 756,
        "min_history_days": 252,
        "min_indicators": 7,
        "crowded_z": 1.0,
        "washed_out_z": -1.0,
        "crowded_exposure": 0.25,
        "neutral_exposure": 0.65,
        "washed_out_exposure": 1.0,
    }
}


def build_positioning_indicators(prices, aaii_sentiment=None):
    """Build 14 signed market-optimism features from public price/survey data.

    AAII spread is forward-filled only after its publication date. The
    supplied AAII file uses survey-week dates; this adapter shifts those
    dates one business day to represent Thursday publication.
    """
    prices = pd.DataFrame(prices, dtype=float).sort_index().ffill()
    required = [
        "VT", "SPY", "QQQ", "HYG", "DBC", "GLDM", "TLT", "UUP",
        "VIXY", "BTC-USD", "USFR",
    ]
    missing = sorted(set(required) - set(prices.columns))
    if missing:
        raise ValueError(f"Positioning feature prices missing columns: {missing}")

    mom = prices[required].pct_change(63)
    # Positive values consistently mean stronger risk appetite / optimism.
    polarity = {
        "VT": 1.0, "SPY": 1.0, "QQQ": 1.0, "HYG": 1.0, "DBC": 1.0,
        "GLDM": -1.0, "TLT": -1.0, "UUP": -1.0, "VIXY": -1.0,
        "BTC-USD": 1.0, "USFR": -1.0,
    }
    features = mom.rename(columns={c: f"mom_{c}" for c in required})
    features = features.mul(pd.Series(polarity).rename(index=lambda x: f"mom_{x}"), axis=1)

    features["spy_trend_gap"] = prices["SPY"] / prices["SPY"].rolling(200, min_periods=200).mean() - 1.0
    features["qqq_trend_gap"] = prices["QQQ"] / prices["QQQ"].rolling(200, min_periods=200).mean() - 1.0
    spy_vol = prices["SPY"].pct_change().rolling(63, min_periods=63).std() * np.sqrt(252.0)
    features["low_vol_optimism"] = -spy_vol

    # 11 momentum + 2 trend + 1 volatility = 14 public market indicators.
    if features.shape[1] != 14:
        raise RuntimeError(f"Expected 14 positioning features, got {features.shape[1]}")

    if aaii_sentiment is not None:
        sentiment = pd.DataFrame(aaii_sentiment).copy()
        if "spread" not in sentiment.columns:
            if {"bullish", "bearish"}.issubset(sentiment.columns):
                sentiment["spread"] = sentiment["bullish"] - sentiment["bearish"]
            else:
                raise ValueError("AAII data requires spread or bullish/bearish columns")
        if "release_date" in sentiment.columns:
            dates = pd.to_datetime(sentiment["release_date"])
        else:
            dates = pd.to_datetime(sentiment["date"]) + pd.offsets.BDay(1)
        spread = pd.Series(
            pd.to_numeric(sentiment["spread"], errors="coerce").to_numpy(),
            index=dates,
            name="aaii_bull_bear_spread",
        ).sort_index()
        spread = spread[~spread.index.duplicated(keep="last")]
        features["aaii_bull_bear_spread"] = spread.reindex(features.index).ffill()
    return features


def prior_rolling_zscore(indicators, lookback=756, min_periods=252):
    """Standardize each current observation against prior observations only."""
    values = pd.DataFrame(indicators, dtype=float)
    prior = values.shift(1)
    mean = prior.rolling(lookback, min_periods=min_periods).mean()
    std = prior.rolling(lookback, min_periods=min_periods).std(ddof=1)
    return (values - mean) / std.replace(0.0, np.nan)


class PositioningIndependentProxy(Algo):
    """Long-only contrarian exposure overlay on SPY/QQQ with USFR residual."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="42macro_positioning_proxy", **kwargs):
        if mode not in POSITIONING_REGISTRY:
            raise ValueError(f"Unknown 42 Macro positioning mode: {mode}")
        cfg = POSITIONING_REGISTRY[mode].copy()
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
        self.lookback = int(cfg.get("lookback_days", 756))
        self.min_history = int(cfg.get("min_history_days", 252))
        self.min_indicators = int(cfg.get("min_indicators", 7))
        self.crowded_z = float(cfg.get("crowded_z", 1.0))
        self.washed_z = float(cfg.get("washed_out_z", -1.0))
        self.crowded_exposure = float(cfg.get("crowded_exposure", 0.25))
        self.neutral_exposure = float(cfg.get("neutral_exposure", 0.65))
        self.washed_exposure = float(cfg.get("washed_out_exposure", 1.0))
        self.indicators = cfg.get("positioning_data")
        if self.cash not in self.universe or set(self.risk_assets) - set(self.universe):
            raise ValueError("Risk assets and cash must be present in tickers")
        if self.cash in self.risk_assets or not self.risk_assets:
            raise ValueError("Cash cannot be a risk asset")
        if self.lookback < self.min_history or self.min_history < 20:
            raise ValueError("Invalid positioning history windows")
        if not 1 <= self.min_indicators:
            raise ValueError("min_indicators must be positive")
        for exposure in (self.crowded_exposure, self.neutral_exposure, self.washed_exposure):
            if not 0.0 <= exposure <= 1.0:
                raise ValueError("Positioning exposures must be in [0, 1]")
        if self.washed_z >= self.crowded_z:
            raise ValueError("washed_out_z must be below crowded_z")

    def init_weights(self):
        return None

    def run(self, S, positioning_data=None):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Positioning proxy has no common prices for {self.universe}")
        S = S.loc[valid.index[0]:]
        indicators = positioning_data if positioning_data is not None else self.indicators
        if indicators is None:
            raise ValueError("Positioning proxy requires a dated indicator DataFrame")
        indicators = pd.DataFrame(indicators, dtype=float).sort_index()
        indicators = indicators.reindex(S.index).ffill()
        zscores = prior_rolling_zscore(
            indicators, lookback=self.lookback, min_periods=self.min_history
        )
        counts = zscores.notna().sum(axis=1)
        score = zscores.mean(axis=1, skipna=True).where(counts >= self.min_indicators)

        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        for dt in S.index:
            value = score.loc[dt]
            if pd.notna(value):
                if value >= self.crowded_z:
                    exposure = self.crowded_exposure
                elif value <= self.washed_z:
                    exposure = self.washed_exposure
                else:
                    exposure = self.neutral_exposure
                target = pd.Series(0.0, index=self.universe)
                target.loc[self.risk_assets] = exposure / len(self.risk_assets)
                target[self.cash] = 1.0 - exposure
                current = target
            B.loc[dt] = current

        self.indicator_zscores_ = zscores
        self.positioning_score_ = score
        self.indicator_count_ = counts
        return AlgoResult(X.fillna(1.0), B)

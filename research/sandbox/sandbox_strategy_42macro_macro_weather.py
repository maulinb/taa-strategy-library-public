#!/usr/bin/env python3
"""Independent public-data 42 Macro Macro Weather proxy.

42 Macro publicly describes a three-month asset-class outlook based on ten
real- and financial-economy components. The proprietary indicators, PCA
loadings, forecast equations, and thresholds are not fully public. This
implementation is an independently specified proxy, not a vendor replica.

Signals are formed only after conservative fixed publication lags, use
prior-only trailing z-scores, update monthly, and are held from the next
session. The default strategy embeds no transaction costs.
"""
import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

MACRO_WEATHER_REGISTRY = {
    "42macro_macro_weather_proxy": {
        "tickers": ["SPY", "TLT", "UUP", "DBC", "BTC-USD", "USFR"],
        "asset_classes": {
            "stocks": "SPY",
            "bonds": "TLT",
            "dollar": "UUP",
            "commodities": "DBC",
            "bitcoin": "BTC-USD",
        },
        "base_weights": {
            "stocks": 0.20,
            "bonds": 0.20,
            "dollar": 0.20,
            "commodities": 0.20,
            "bitcoin": 0.20,
        },
        "cash": "USFR",
        "lookback_years": 10,
        "minimum_history_fraction": 0.50,
        "minimum_components": 7,
        "outlook_threshold": 0.50,
        "neutral_multiplier": 0.50,
        "rebalance_frequency": "M",
    }
}

# Each input is transformed into a trailing three-month change, then
# standardized against its own prior ten-year history. Signs are oriented
# so positive component scores mean stronger / more expansionary conditions.
SERIES_CONFIG = {
    "INDPRO": {"component": "growth", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "RSAFS": {"component": "growth", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "CPIAUCSL": {"component": "inflation", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "PCEPI": {"component": "inflation", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "UNRATE": {"component": "unemployment", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "diff", "sign": -1.0},
    "PAYEMS": {"component": "unemployment", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "CPATAX": {"component": "profits", "frequency": "quarterly", "lag_days": 120, "periods": 1, "kind": "pct", "sign": 1.0},
    "A466RD3Q052SBEA": {"component": "profits", "frequency": "quarterly", "lag_days": 120, "periods": 1, "kind": "pct", "sign": 1.0},
    "FGEXPND": {"component": "fiscal", "frequency": "quarterly", "lag_days": 120, "periods": 1, "kind": "pct", "sign": 1.0},
    "FGRECPT": {"component": "fiscal", "frequency": "quarterly", "lag_days": 120, "periods": 1, "kind": "pct", "sign": -1.0},
    "WALCL": {"component": "liquidity", "frequency": "weekly", "lag_days": 7, "periods": 13, "kind": "pct", "sign": 1.0},
    "M2SL": {"component": "liquidity", "frequency": "monthly", "lag_days": 45, "periods": 3, "kind": "pct", "sign": 1.0},
    "BAMLH0A0HYM2": {"component": "credit", "frequency": "daily", "lag_days": 1, "periods": 63, "kind": "diff", "sign": -1.0},
    "NFCI": {"component": "credit", "frequency": "weekly", "lag_days": 7, "periods": 13, "kind": "diff", "sign": -1.0},
    "DGS10": {"component": "interest_rates", "frequency": "daily", "lag_days": 1, "periods": 63, "kind": "diff", "sign": -1.0},
    "T10Y2Y": {"component": "interest_rates", "frequency": "daily", "lag_days": 1, "periods": 63, "kind": "diff", "sign": 1.0},
    "VIXCLS": {"component": "fear", "frequency": "daily", "lag_days": 1, "periods": 63, "kind": "diff", "sign": -1.0},
    "STLFSI4": {"component": "fear", "frequency": "weekly", "lag_days": 7, "periods": 13, "kind": "diff", "sign": -1.0},
}

COMPONENTS = [
    "growth", "inflation", "unemployment", "profits", "fiscal",
    "liquidity", "credit", "interest_rates", "fear", "greed",
]

# Transparent research loadings. Positive/negative signs express the
# hypothesized directional relationship, not estimated proprietary PCA weights.
ASSET_LOADINGS = {
    "stocks": {
        "growth": 1.0, "inflation": -0.75, "unemployment": 0.75,
        "profits": 1.0, "fiscal": 0.25, "liquidity": 0.75,
        "credit": 0.75, "interest_rates": -0.75, "fear": -1.0, "greed": 0.5,
    },
    "bonds": {
        "growth": -0.5, "inflation": -1.0, "unemployment": -0.25,
        "profits": -0.25, "fiscal": -0.5, "liquidity": 0.25,
        "credit": 0.75, "interest_rates": -0.75, "fear": 0.75, "greed": -0.25,
    },
    "dollar": {
        "growth": 0.25, "inflation": 0.25, "unemployment": -0.25,
        "profits": 0.25, "fiscal": -0.75, "liquidity": -0.75,
        "credit": 0.5, "interest_rates": 0.75, "fear": 0.75, "greed": -0.25,
    },
    "commodities": {
        "growth": 0.75, "inflation": 1.0, "unemployment": -0.25,
        "profits": 0.5, "fiscal": 0.5, "liquidity": 0.75,
        "credit": 0.25, "interest_rates": -0.25, "fear": -0.25, "greed": 0.25,
    },
    "bitcoin": {
        "growth": 0.5, "inflation": 0.25, "unemployment": -0.25,
        "profits": 0.25, "fiscal": -0.25, "liquidity": 1.0,
        "credit": -0.5, "interest_rates": -0.75, "fear": -0.75, "greed": 1.0,
    },
}


def _rolling_zscore(values, window, min_periods):
    """Prior-only rolling z-score; current observation is excluded."""
    prior = values.shift(1)
    mean = prior.rolling(window, min_periods=min_periods).mean()
    std = prior.rolling(window, min_periods=min_periods).std(ddof=1)
    return (values - mean) / std.replace(0.0, np.nan)


def _frequency_windows(frequency, lookback_years):
    scale = {"daily": 252, "weekly": 52, "monthly": 12, "quarterly": 4}[frequency]
    window = int(scale * lookback_years)
    return window, max(20, int(window * 0.50))


def build_macro_weather_components(macro_data, prices, aaii_sentiment=None,
                                    lookback_years=10, minimum_history_fraction=0.50):
    """Create ten dated component scores using lagged public economic data.

    Monthly observations are made available 45 calendar days after the
    observation month starts; quarterly observations after 120 days; weekly
    observations after 7 days; daily observations after 1 day. These fixed
    conservative lags are proxies for publication timing, not exact release
    calendars. Current-vintage FRED revisions remain a known limitation.
    """
    macro = pd.DataFrame(macro_data).copy()
    macro.index = pd.to_datetime(macro.index)
    target_index = pd.DatetimeIndex(prices.index).sort_values()
    feature_series = {}
    for series_id, spec in SERIES_CONFIG.items():
        if series_id not in macro.columns:
            continue
        raw = pd.to_numeric(macro[series_id], errors="coerce").dropna().sort_index()
        if raw.empty:
            continue
        periods = int(spec["periods"])
        if spec["kind"] == "pct":
            change = raw.pct_change(periods=periods, fill_method=None)
        else:
            change = raw.diff(periods=periods)
        window, minimum = _frequency_windows(spec["frequency"], lookback_years)
        minimum = max(10, int(window * minimum_history_fraction))
        z = _rolling_zscore(change, window, minimum) * float(spec["sign"])
        release_dates = z.index + pd.Timedelta(days=int(spec["lag_days"]))
        z.index = release_dates
        z = z[~z.index.duplicated(keep="last")].sort_index()
        combined_index = z.index.union(target_index)
        feature_series[series_id] = z.reindex(combined_index).sort_index().ffill().reindex(target_index)

    # Greed is represented by market momentum and, when available, AAII survey
    # spread. Market momentum is observable at the close and executed next day.
    if "SPY" in prices.columns:
        spy = pd.to_numeric(prices["SPY"], errors="coerce")
        greed_momentum = spy.pct_change(63, fill_method=None)
        window = 252 * lookback_years
        minimum = int(window * minimum_history_fraction)
        feature_series["GREED_SPY_MOMENTUM"] = _rolling_zscore(
            greed_momentum, window, minimum
        ).reindex(target_index)
    if aaii_sentiment is not None:
        survey = pd.DataFrame(aaii_sentiment).copy()
        if "spread" not in survey.columns:
            if {"bullish", "bearish"}.issubset(survey.columns):
                survey["spread"] = (
                    pd.to_numeric(survey["bullish"], errors="coerce")
                    - pd.to_numeric(survey["bearish"], errors="coerce")
                )
            else:
                raise ValueError("AAII sentiment requires spread or bullish/bearish")
        if "release_date" in survey.columns:
            dates = pd.to_datetime(survey["release_date"])
        else:
            dates = pd.to_datetime(survey["date"]) + pd.offsets.BDay(1)
        sentiment = pd.Series(
            pd.to_numeric(survey["spread"], errors="coerce").to_numpy(),
            index=dates,
        ).dropna().sort_index()
        sentiment = sentiment[~sentiment.index.duplicated(keep="last")]
        z = _rolling_zscore(sentiment, 520, 260)
        combined_index = z.index.union(target_index)
        feature_series["GREED_AAII"] = (
            z.reindex(combined_index).sort_index().ffill().reindex(target_index)
        )

    features = pd.DataFrame(feature_series, index=target_index)
    component_features = {
        "growth": ["INDPRO", "RSAFS"],
        "inflation": ["CPIAUCSL", "PCEPI"],
        "unemployment": ["UNRATE", "PAYEMS"],
        "profits": ["CPATAX", "A466RD3Q052SBEA"],
        "fiscal": ["FGEXPND", "FGRECPT"],
        "liquidity": ["WALCL", "M2SL"],
        "credit": ["BAMLH0A0HYM2", "NFCI"],
        "interest_rates": ["DGS10", "T10Y2Y"],
        "fear": ["VIXCLS", "STLFSI4"],
        "greed": ["GREED_SPY_MOMENTUM", "GREED_AAII"],
    }
    components = pd.DataFrame(index=target_index)
    for component, columns in component_features.items():
        available = [column for column in columns if column in features.columns]
        if available:
            components[component] = features[available].mean(axis=1, skipna=True)
        else:
            components[component] = np.nan
    return components


def score_asset_classes(components, minimum_components=7):
    """Translate component momentum into five asset-class three-month scores."""
    scores = pd.DataFrame(index=components.index)
    for asset_class, loadings in ASSET_LOADINGS.items():
        values = components.reindex(columns=list(loadings))
        weights = pd.Series(loadings, dtype=float)
        valid = values.notna()
        numerator = values.mul(weights, axis=1).sum(axis=1, min_count=1)
        denominator = valid.mul(weights.abs(), axis=1).sum(axis=1)
        count = valid.sum(axis=1)
        scores[asset_class] = (numerator / denominator).where(
            count >= int(minimum_components)
        )
    return scores


class MacroWeatherIndependentProxy(Algo):
    """Monthly asset-class outlook proxy with USFR residual cash."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="42macro_macro_weather_proxy", **kwargs):
        if mode not in MACRO_WEATHER_REGISTRY:
            raise ValueError(f"Unknown Macro Weather mode: {mode}")
        cfg = MACRO_WEATHER_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg)

    def __init__(self, config=None, **kwargs):
        cfg = dict(config or {})
        cfg.update(kwargs)
        super().__init__(min_history_months=1)
        self.config = cfg
        self.universe = list(cfg["tickers"])
        self.asset_classes = dict(cfg["asset_classes"])
        self.base_weights = dict(cfg["base_weights"])
        self.cash = str(cfg["cash"])
        self.minimum_components = int(cfg.get("minimum_components", 7))
        self.threshold = float(cfg.get("outlook_threshold", 0.5))
        self.neutral_multiplier = float(cfg.get("neutral_multiplier", 0.5))
        self.rebalance_frequency = str(cfg.get("rebalance_frequency", "M"))
        self.components = cfg.get("macro_weather_components")
        if set(self.asset_classes.values()) - set(self.universe) or self.cash not in self.universe:
            raise ValueError("Every asset-class ticker and cash must be in the universe")
        if set(self.asset_classes) != set(self.base_weights):
            raise ValueError("Base weights must match the asset-class keys")
        if any(not 0.0 <= float(value) <= 1.0 for value in self.base_weights.values()):
            raise ValueError("Base asset-class weights must be in [0, 1]")
        if sum(self.base_weights.values()) > 1.0 + 1e-12:
            raise ValueError("Base asset-class weights cannot exceed 100%")
        if self.threshold <= 0 or not 0.0 <= self.neutral_multiplier <= 1.0:
            raise ValueError("Invalid outlook threshold or neutral multiplier")

    def init_weights(self):
        return None

    def run(self, S, macro_weather_components=None):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Macro Weather proxy has no common prices for {self.universe}")
        S = S.loc[valid.index[0]:]
        components = (
            macro_weather_components
            if macro_weather_components is not None
            else self.components
        )
        if components is None:
            raise ValueError("Macro Weather proxy requires dated component scores")
        components = pd.DataFrame(components, dtype=float).reindex(S.index).ffill()
        scores = score_asset_classes(components, self.minimum_components)
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        period_ends = set(S.groupby(S.index.to_period(self.rebalance_frequency)).tail(1).index)
        states = pd.DataFrame("UNAVAILABLE", index=S.index, columns=list(self.asset_classes))
        for dt in S.index:
            if dt in period_ends:
                target = pd.Series(0.0, index=self.universe)
                risky_total = 0.0
                for asset_class, ticker in self.asset_classes.items():
                    score = scores.at[dt, asset_class]
                    if not np.isfinite(score):
                        continue
                    if score >= self.threshold:
                        multiplier, state = 1.0, "BULLISH"
                    elif score <= -self.threshold:
                        multiplier, state = 0.0, "BEARISH"
                    else:
                        multiplier, state = self.neutral_multiplier, "NEUTRAL"
                    allocation = float(self.base_weights[asset_class]) * multiplier
                    target[ticker] = allocation
                    risky_total += allocation
                    states.at[dt, asset_class] = state
                target[self.cash] = max(0.0, 1.0 - risky_total)
                current = target
            B.loc[dt] = current
        self.components_ = components
        self.asset_scores_ = scores
        self.asset_states_ = states
        return AlgoResult(X.fillna(1.0), B)

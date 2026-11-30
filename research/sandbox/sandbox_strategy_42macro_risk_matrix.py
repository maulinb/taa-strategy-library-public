#!/usr/bin/env python3
"""Independent Bayesian-style Global Macro Risk Matrix proxy.

42 Macro publicly describes its proprietary matrix as a daily Bayesian
inference process across dozens of markets, with each market assessed using
VAMS and each GRID regime receiving a confirming-market score. Its exact
indicator universe, likelihoods, priors, and signal transformations are not
public. This file is a deliberately transparent 8-market reconstruction,
not the vendor model.
"""
import numpy as np
import pandas as pd

from algo import Algo
from research.sandbox.sandbox_strategy_42macro_kiss import target_allocations
from result import AlgoResult

RISK_MATRIX_REGISTRY = {
    "42macro_risk_matrix_proxy": {
        "tickers": ["VT", "GLDM", "BTC-USD", "USFR", "HYG", "DBC", "TLT", "UUP", "VIXY"],
        "market_indicators": ["VT", "HYG", "DBC", "GLDM", "TLT", "UUP", "BTC-USD", "VIXY"],
        "risk_assets": ["VT", "GLDM", "BTC-USD"],
        "cash": "USFR",
        "momentum_days": 126,
        "trend_days": 200,
        "volatility_days": 126,
        "match_probability": 0.65,
        "risk_adjusted_momentum_threshold": 0.5,
        "state_confirmation_days": 1,
    }
}

# Independent expected-direction map. +1 means bullish VAMS confirms the
# regime; -1 means bearish VAMS confirms it. These are explicit proxy
# assumptions, not a transcription of 42 Macro's unpublished 42-market map.
REGIME_EXPECTATIONS = {
    "GOLDILOCKS": {"VT": 1, "HYG": 1, "DBC": -1, "GLDM": 1, "TLT": 1, "UUP": -1, "BTC-USD": 1, "VIXY": -1},
    "REFLATION":  {"VT": 1, "HYG": 1, "DBC": 1,  "GLDM": -1,"TLT": -1,"UUP": -1, "BTC-USD": 1, "VIXY": -1},
    "INFLATION":  {"VT": -1,"HYG": -1,"DBC": 1,  "GLDM": 1, "TLT": -1,"UUP": 1,  "BTC-USD": -1,"VIXY": 1},
    "DEFLATION":  {"VT": -1,"HYG": -1,"DBC": -1, "GLDM": 1, "TLT": 1, "UUP": 1,  "BTC-USD": -1,"VIXY": 1},
}
REGIME_ORDER = ["GOLDILOCKS", "REFLATION", "INFLATION", "DEFLATION"]


def update_confirmed_state(
    asset,
    raw_state,
    candidate_states,
    candidate_counts,
    confirmed_states,
    confirmation_days=1,
):
    """Accept a VAMS state only after it persists for N consecutive observations."""
    if int(confirmation_days) < 1:
        raise ValueError("confirmation_days must be at least 1")
    if raw_state is None:
        candidate_states.pop(asset, None)
        candidate_counts.pop(asset, None)
        return confirmed_states.get(asset)
    if raw_state == candidate_states.get(asset):
        candidate_counts[asset] = candidate_counts.get(asset, 0) + 1
    else:
        candidate_states[asset] = raw_state
        candidate_counts[asset] = 1
    if candidate_counts[asset] >= int(confirmation_days):
        confirmed_states[asset] = raw_state
    return confirmed_states.get(asset)


def vams_state_from_history(
    history,
    momentum_days=126,
    trend_days=200,
    volatility_days=126,
    score_threshold=0.5,
):
    """Transparent VAMS proxy: volatility-adjusted momentum plus trend."""
    if not np.isfinite(score_threshold) or score_threshold <= 0:
        raise ValueError("score_threshold must be positive")
    prices = pd.Series(history).dropna()
    if len(prices) < max(momentum_days + 1, trend_days, min(63, volatility_days) + 1):
        return None
    momentum = float(prices.iloc[-1] / prices.iloc[-1-momentum_days] - 1.0)
    returns = prices.pct_change().dropna().tail(volatility_days)
    vol = float(returns.std(ddof=1) * np.sqrt(252.0))
    trend = float(prices.tail(trend_days).mean())
    if not np.isfinite(vol) or vol <= 0:
        return None
    score = momentum / vol
    above = float(prices.iloc[-1]) > trend
    if score >= score_threshold and above:
        return "BULLISH"
    if score <= -score_threshold and not above:
        return "BEARISH"
    return "NEUTRAL"


def bayesian_regime_probabilities(states, match_probability=0.65):
    """Posterior GRID probabilities from independent per-market VAMS evidence."""
    if not 0.5 < match_probability < 1.0:
        raise ValueError("match_probability must be strictly between 0.5 and 1.0")
    usable = {k: v for k, v in states.items() if v in {"BULLISH", "BEARISH"}}
    if not usable:
        return {r: 0.25 for r in REGIME_ORDER}
    log_likelihood = {}
    p_match = float(match_probability)
    for regime in REGIME_ORDER:
        score = 0.0
        for market, state in usable.items():
            expected = REGIME_EXPECTATIONS[regime].get(market)
            observed = 1 if state == "BULLISH" else -1
            if expected is None:
                continue
            score += np.log(p_match if observed == expected else (1.0-p_match))
        log_likelihood[regime] = score
    maximum = max(log_likelihood.values())
    weights = {r: float(np.exp(log_likelihood[r] - maximum)) for r in REGIME_ORDER}
    total = sum(weights.values())
    return {r: weights[r] / total for r in REGIME_ORDER}


class GlobalMacroRiskMatrixProxy(Algo):
    """Daily Bayesian-style regime classifier plus KISS target/VAMS scaling."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="42macro_risk_matrix_proxy", **kwargs):
        if mode not in RISK_MATRIX_REGISTRY:
            raise ValueError(f"Unknown risk-matrix proxy mode: {mode}")
        cfg = RISK_MATRIX_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg)

    def __init__(self, config=None, **kwargs):
        cfg = dict(config or {})
        cfg.update(kwargs)
        super().__init__(min_history_months=10)
        self.config = cfg
        self.universe = list(cfg["tickers"])
        self.indicators = list(cfg["market_indicators"])
        self.risk_assets = list(cfg["risk_assets"])
        self.cash = str(cfg["cash"])
        self.momentum_days = int(cfg.get("momentum_days", 126))
        self.trend_days = int(cfg.get("trend_days", 200))
        self.volatility_days = int(cfg.get("volatility_days", 126))
        self.match_probability = float(cfg.get("match_probability", 0.65))
        self.score_threshold = float(
            cfg.get("risk_adjusted_momentum_threshold", 0.5)
        )
        self.state_confirmation_days = int(cfg.get("state_confirmation_days", 1))
        if self.state_confirmation_days < 1:
            raise ValueError("state_confirmation_days must be at least 1")
        if not np.isfinite(self.score_threshold) or self.score_threshold <= 0:
            raise ValueError("risk-adjusted momentum threshold must be positive")
        if set(self.indicators) - set(self.universe):
            raise ValueError("Every market indicator must be present in the price universe")
        if set(self.risk_assets) - set(self.universe) or self.cash not in self.universe:
            raise ValueError("Risk assets and cash must be present in the price universe")

    def init_weights(self):
        return None

    def run(self, S):
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid = S.dropna(how="any")
        if valid.empty:
            raise ValueError(f"Risk Matrix proxy has no common price history for {self.universe}")
        S = S.loc[valid.index[0]:]
        X = S.pct_change().add(1.0)
        if len(X):
            X.iloc[0] = 1.0
        B = pd.DataFrame(0.0, index=S.index, columns=self.universe)
        current = pd.Series(0.0, index=self.universe)
        current[self.cash] = 1.0
        candidate_states = {}
        candidate_counts = {}
        confirmed_states = {}

        warmup = max(self.momentum_days + 1, self.trend_days, self.volatility_days + 1)
        for i, dt in enumerate(S.index):
            if i >= warmup:
                hist = S.iloc[:i+1]
                states = {
                    asset: vams_state_from_history(
                        hist[asset],
                        momentum_days=self.momentum_days,
                        trend_days=self.trend_days,
                        volatility_days=self.volatility_days,
                        score_threshold=self.score_threshold,
                    )
                    for asset in self.indicators
                }
                confirmed = {
                    asset: update_confirmed_state(
                        asset,
                        state,
                        candidate_states,
                        candidate_counts,
                        confirmed_states,
                        self.state_confirmation_days,
                    )
                    for asset, state in states.items()
                }
                posterior = bayesian_regime_probabilities(confirmed, self.match_probability)
                regime = max(REGIME_ORDER, key=lambda r: posterior[r])
                asset_states = {
                    "VT": confirmed.get("VT"),
                    "GLDM": confirmed.get("GLDM"),
                    "FBTC": confirmed.get("BTC-USD"),
                }
                if all(v is not None for v in asset_states.values()):
                    target = target_allocations(regime, asset_states, bitcoin_ticker="BTC-USD")
                    current = pd.Series(0.0, index=self.universe)
                    for asset, weight in target.items():
                        current[asset] = weight
            B.loc[dt] = current
        return AlgoResult(X.fillna(1.0), B)

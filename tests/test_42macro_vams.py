#!/usr/bin/env python3
"""Synthetic tests for the independent 42 Macro VAMS proxy."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from research.sandbox.sandbox_strategy_42macro_vams import (
    VAMSIndependentProxy,
    classify_vams_state,
    vams_multiplier,
)


def test_public_vams_multiplier_map():
    assert vams_multiplier("BULLISH") == 1.0
    assert vams_multiplier("NEUTRAL") == 0.5
    assert vams_multiplier("BEARISH") == 0.0
    assert vams_multiplier(None) == 0.0


def test_vams_state_classifier():
    assert classify_vams_state(0.15, 0.20, True) == "BULLISH"
    assert classify_vams_state(-0.15, 0.20, False) == "BEARISH"
    assert classify_vams_state(0.10, 0.20, False) == "NEUTRAL"
    # Volatility changes the state for the same raw momentum.
    assert classify_vams_state(0.10, 0.10, True) == "BULLISH"
    assert classify_vams_state(0.10, 0.40, True) == "NEUTRAL"
    assert classify_vams_state(np.nan, 0.20, True) is None


def test_vams_proxy_weights_are_fully_invested_and_lagged():
    index = pd.bdate_range("2022-01-03", periods=520)
    n = len(index)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(np.arange(n) * 0.0005),
        "GLDM": 100 * np.exp(np.arange(n) * 0.0003),
        "BTC-USD": 20000 * np.exp(np.arange(n) * 0.0010),
        "USFR": 50 * np.exp(np.arange(n) * 0.00005),
    }, index=index)
    algo = VAMSIndependentProxy.from_registry()
    result = algo.run(prices)
    assert result.B.index.equals(result.X.index)
    assert list(result.B.columns) == ["VT", "GLDM", "BTC-USD", "USFR"]
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    # No risk signal is used before the required 10-month trend warmup.
    assert result.B.iloc[0]["USFR"] == 1.0
    assert result.B[["VT", "GLDM", "BTC-USD"]].sum(axis=1).max() > 0.0


def test_vams_rejects_overallocated_base_weights():
    try:
        VAMSIndependentProxy(config={
            "tickers": ["A", "CASH"], "risk_assets": ["A"],
            "base_weights": {"A": 1.1}, "cash": "CASH",
        })
    except ValueError as exc:
        assert "above 100%" in str(exc)
    else:
        raise AssertionError("Expected invalid base weights to be rejected")


def test_vams_past_weights_are_invariant_to_future_price_changes():
    index = pd.bdate_range("2022-01-03", periods=520)
    t = np.arange(len(index), dtype=float)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(t * 0.0005),
        "GLDM": 100 * np.exp(t * 0.0003),
        "BTC-USD": 20000 * np.exp(t * 0.0010),
        "USFR": 50 * np.exp(t * 0.00005),
    }, index=index)
    cutoff = index[400]
    altered = prices.copy()
    future = altered.index > cutoff
    altered.loc[future, ["VT", "GLDM", "BTC-USD", "USFR"]] *= np.array(
        [0.7, 1.3, 0.5, 1.0]
    )
    original_weights = VAMSIndependentProxy.from_registry().run(prices).B
    altered_weights = VAMSIndependentProxy.from_registry().run(altered).B
    pd.testing.assert_frame_equal(
        original_weights.loc[:cutoff], altered_weights.loc[:cutoff]
    )


def test_vams_rejects_nonpositive_risk_adjusted_threshold():
    try:
        VAMSIndependentProxy.from_registry(
            risk_adjusted_momentum_threshold=0.0
        )
    except ValueError as exc:
        assert "threshold must be positive" in str(exc)
    else:
        raise AssertionError("Expected invalid momentum threshold to be rejected")

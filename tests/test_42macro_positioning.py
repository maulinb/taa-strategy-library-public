#!/usr/bin/env python3
"""Synthetic tests for the independent 42 Macro Positioning proxy."""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_positioning import (
    PositioningIndependentProxy,
    build_positioning_indicators,
    prior_rolling_zscore,
)


def make_prices(n=700):
    index = pd.bdate_range("2019-01-02", periods=n)
    t = np.arange(n, dtype=float)
    return pd.DataFrame(
        {
            "VT": 100 * np.exp(t * 0.0004 + 0.01 * np.sin(t / 19)),
            "SPY": 100 * np.exp(t * 0.0005 + 0.009 * np.sin(t / 17)),
            "QQQ": 100 * np.exp(t * 0.0007 + 0.012 * np.sin(t / 21)),
            "HYG": 100 * np.exp(t * 0.0003 + 0.005 * np.sin(t / 23)),
            "DBC": 100 * np.exp(t * 0.0002 + 0.008 * np.sin(t / 27)),
            "GLDM": 100 * np.exp(t * 0.0003 + 0.006 * np.sin(t / 29)),
            "TLT": 100 * np.exp(t * 0.0001 + 0.007 * np.sin(t / 31)),
            "UUP": 100 * np.exp(t * 0.0001 + 0.004 * np.sin(t / 33)),
            "VIXY": 30 * np.exp(t * 0.00002 + 0.015 * np.sin(t / 35)),
            "BTC-USD": 10000 * np.exp(t * 0.0008 + 0.02 * np.sin(t / 37)),
            "USFR": 50 * np.exp(t * 0.00005),
        },
        index=index,
    )


def test_feature_builder_creates_fourteen_market_features_and_delayed_aaii():
    prices = make_prices()
    survey = pd.DataFrame(
        {"date": ["2021-01-06"], "bullish": [45.0], "bearish": [25.0]}
    )
    features = build_positioning_indicators(prices, survey)
    assert features.shape[1] == 15
    release = pd.Timestamp("2021-01-07")
    assert pd.isna(features.loc[:"2021-01-06", "aaii_bull_bear_spread"]).all()
    assert features.loc[release, "aaii_bull_bear_spread"] == 20.0
    assert features.columns[:14].is_unique


def test_prior_rolling_zscore_excludes_current_and_future_values():
    index = pd.bdate_range("2020-01-01", periods=400)
    values = pd.DataFrame(
        {"a": np.sin(np.arange(400) / 13), "b": np.cos(np.arange(400) / 17)},
        index=index,
    )
    original = prior_rolling_zscore(values, lookback=100, min_periods=80)
    altered = values.copy()
    altered.loc[index[300]:] = 1000.0
    changed = prior_rolling_zscore(altered, lookback=100, min_periods=80)
    pd.testing.assert_frame_equal(original.loc[:index[299]], changed.loc[:index[299]])
    assert pd.isna(original.iloc[0]).all()


def test_positioning_overlay_reduces_crowded_risk_and_adds_on_washout():
    prices = make_prices()
    index = prices.index
    t = np.arange(len(index), dtype=float)
    baseline = np.column_stack(
        [np.sin(t / (11 + j)) + 0.2 * np.cos(t / (17 + j)) for j in range(14)]
    )
    indicators = pd.DataFrame(baseline, index=index, columns=[f"i{j}" for j in range(14)])
    indicators.iloc[-1] = indicators.iloc[-2].to_numpy() + 8.0
    indicators.iloc[-2] = indicators.iloc[-3].to_numpy() - 8.0
    algo = PositioningIndependentProxy.from_registry(
        lookback_days=252,
        min_history_days=100,
        min_indicators=7,
        crowded_z=1.0,
        washed_out_z=-1.0,
    )
    result = algo.run(prices[["SPY", "QQQ", "USFR"]], positioning_data=indicators)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert result.B["USFR"].iloc[-1] == 0.75
    assert result.B["USFR"].iloc[-2] == 0.0
    assert result.B["USFR"].iloc[0] == 1.0


def test_positioning_proxy_past_weights_are_invariant_to_future_inputs():
    prices = make_prices()
    index = prices.index
    t = np.arange(len(index), dtype=float)
    indicators = pd.DataFrame(
        {f"i{j}": np.sin(t / (9 + j)) for j in range(14)}, index=index
    )
    cutoff = index[500]
    changed = indicators.copy()
    changed.loc[changed.index > cutoff] *= -10.0
    kwargs = {
        "lookback_days": 252,
        "min_history_days": 100,
        "min_indicators": 7,
    }
    original = PositioningIndependentProxy.from_registry(**kwargs).run(
        prices[["SPY", "QQQ", "USFR"]], positioning_data=indicators
    ).B
    altered = PositioningIndependentProxy.from_registry(**kwargs).run(
        prices[["SPY", "QQQ", "USFR"]], positioning_data=changed
    ).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], altered.loc[:cutoff])


def test_positioning_proxy_rejects_invalid_configuration():
    try:
        PositioningIndependentProxy.from_registry(crowded_exposure=1.5)
    except ValueError as exc:
        assert "exposures" in str(exc)
    else:
        raise AssertionError("Expected invalid exposure to be rejected")

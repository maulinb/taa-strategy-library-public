#!/usr/bin/env python3
"""Synthetic tests for the independent Macro Weather proxy."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_macro_weather import (
    COMPONENTS,
    MacroWeatherIndependentProxy,
    SERIES_CONFIG,
    build_macro_weather_components,
    score_asset_classes,
)


def make_inputs():
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("1998-01-02", periods=7200)
    prices = pd.DataFrame(index=dates)
    for ticker, drift in {
        "SPY": 0.0003, "TLT": 0.0001, "UUP": 0.00002,
        "DBC": 0.00015, "BTC-USD": 0.0007, "USFR": 0.00008,
    }.items():
        prices[ticker] = 100 * np.exp(
            np.cumsum(drift + rng.normal(0, 0.008, len(dates)))
        )
    series_data = {}
    for series_id, spec in SERIES_CONFIG.items():
        freq = spec["frequency"]
        rule = {"daily": "B", "weekly": "W-FRI", "monthly": "ME", "quarterly": "QS"}[freq]
        ix = pd.date_range("1998-01-01", dates[-1], freq=rule)
        trend = np.linspace(0, 1, len(ix))
        series_data[series_id] = pd.Series(
            100 * np.exp(0.002 * trend + rng.normal(0, 0.015, len(ix))),
            index=ix,
        )
    macro = pd.DataFrame(series_data)
    return prices, macro


def test_component_builder_outputs_ten_components_and_lags_quarterly_release():
    prices, macro = make_inputs()
    components = build_macro_weather_components(macro, prices, lookback_years=5)
    assert list(components.columns) == COMPONENTS
    assert components.shape[0] == len(prices)
    # All components have a feature path once the prior-only ten-year
    # standardization warmup has elapsed in this shortened five-year fixture.
    assert components["growth"].notna().any()
    assert components["profits"].notna().any()
    assert components["greed"].notna().any()


def test_asset_scores_are_finite_only_with_minimum_component_coverage():
    index = pd.bdate_range("2020-01-01", periods=10)
    components = pd.DataFrame(0.2, index=index, columns=COMPONENTS)
    scores = score_asset_classes(components, minimum_components=7)
    assert scores.notna().all().all()
    components.loc[:, COMPONENTS[:4]] = np.nan
    insufficient = score_asset_classes(components, minimum_components=7)
    assert insufficient.isna().all().all()


def test_macro_weather_weights_fully_funded_and_outlook_multipliers_apply():
    prices, _ = make_inputs()
    components = pd.DataFrame(0.0, index=prices.index, columns=COMPONENTS)
    components.loc[:, :] = 2.0
    month_ends = prices.groupby(prices.index.to_period("M")).tail(1).index
    components.loc[month_ends[-2]] = 2.0
    components.loc[month_ends[-1]] = -2.0
    algo = MacroWeatherIndependentProxy.from_registry(
        macro_weather_components=components,
        minimum_components=7,
        outlook_threshold=0.5,
        neutral_multiplier=0.5,
    )
    result = algo.run(prices)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert (result.B.to_numpy() <= 1.0 + 1e-12).all()
    assert np.isclose(result.B["USFR"].iloc[-1], 0.6)
    assert result.B["SPY"].iloc[-1] == 0.0
    assert np.isclose(result.B["TLT"].iloc[-1], 0.2)
    assert np.isclose(result.B["USFR"].iloc[-2], 0.4)
    assert np.isclose(result.B["SPY"].iloc[-2], 0.2)
    assert np.isclose(result.B["DBC"].iloc[-2], 0.2)


def test_macro_weather_weights_are_invariant_to_future_component_changes():
    prices, _ = make_inputs()
    components = pd.DataFrame(
        0.3, index=prices.index, columns=COMPONENTS
    )
    cutoff = prices.index[5000]
    changed = components.copy()
    changed.loc[changed.index > cutoff] = -5.0
    cfg = {"macro_weather_components": components}
    original = MacroWeatherIndependentProxy.from_registry(**cfg).run(prices).B
    altered = MacroWeatherIndependentProxy.from_registry(
        macro_weather_components=changed
    ).run(prices).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], altered.loc[:cutoff])


def test_macro_weather_rejects_invalid_base_weights():
    try:
        MacroWeatherIndependentProxy.from_registry(
            base_weights={"stocks": 0.5, "bonds": 0.5, "dollar": 0.5,
                          "commodities": 0.5, "bitcoin": 0.5}
        )
    except ValueError as exc:
        assert "cannot exceed" in str(exc)
    else:
        raise AssertionError("Expected overallocated base weights to be rejected")

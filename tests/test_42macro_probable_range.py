#!/usr/bin/env python3
"""Synthetic tests for the independent Probable Range proxy."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_probable_range import (
    build_probable_range,
    run_probable_range_event_study,
    summarize_probable_range_events,
)


def make_prices(n=1100):
    rng = np.random.default_rng(2026)
    index = pd.bdate_range("2019-01-02", periods=n)
    returns = rng.normal(0.0002, 0.008, size=(n, 3))
    return pd.DataFrame(
        {
            "SPY": 100.0 * np.cumprod(1.0 + returns[:, 0]),
            "QQQ": 100.0 * np.cumprod(1.0 + returns[:, 1]),
            "TLT": 100.0 * np.cumprod(1.0 + returns[:, 2]),
        },
        index=index,
    )


def test_probable_range_boundaries_are_ordered_and_warmup_safe():
    prices = make_prices()
    result = build_probable_range(
        prices, lookback=100, horizon=5, min_periods=60
    )
    lower = result["lower_boundary"]
    upper = result["upper_boundary"]
    assert lower.index.equals(prices.index)
    assert upper.index.equals(prices.index)
    valid = lower.notna() & upper.notna()
    assert valid.any().any()
    lower_values = lower.to_numpy()[valid.to_numpy()]
    upper_values = upper.to_numpy()[valid.to_numpy()]
    assert (lower_values <= upper_values).all()
    assert result["lower_breach"].dtypes.eq(bool).all()
    assert result["upper_breach"].dtypes.eq(bool).all()
    assert result["lower_boundary"].iloc[:65].isna().all().all()


def test_breach_uses_previous_close_boundary_and_forward_five_day_return():
    prices = make_prices(900)
    ticker = "SPY"
    shock_i = 700
    prices.iloc[shock_i, prices.columns.get_loc(ticker)] = (
        prices.iloc[shock_i - 1][ticker] * 0.88
    )
    for step in range(1, 6):
        prices.iloc[shock_i + step, prices.columns.get_loc(ticker)] = (
            prices.iloc[shock_i + step - 1][ticker] * 1.01
        )
    result = build_probable_range(
        prices[[ticker]],
        lookback=252,
        horizon=5,
        lower_quantile=0.05,
        upper_quantile=0.95,
        min_periods=126,
    )
    assert bool(result["lower_breach"].iloc[shock_i][ticker])
    expected = prices.iloc[shock_i + 5][ticker] / prices.iloc[shock_i][ticker] - 1.0
    assert np.isclose(result["forward_returns"].iloc[shock_i][ticker], expected)


def test_probable_range_boundaries_and_signals_are_future_invariant():
    prices = make_prices()
    cutoff = prices.index[800]
    changed = prices.copy()
    changed.loc[changed.index > cutoff, ["SPY", "QQQ", "TLT"]] *= [0.7, 1.2, 0.9]
    original = build_probable_range(prices, lookback=100, min_periods=60)
    altered = build_probable_range(changed, lookback=100, min_periods=60)
    for key in (
        "lower_boundary",
        "upper_boundary",
        "lower_breach",
        "upper_breach",
    ):
        pd.testing.assert_frame_equal(
            original[key].loc[:cutoff], altered[key].loc[:cutoff]
        )


def test_event_summary_uses_nonoverlapping_events_across_both_sides():
    index = pd.bdate_range("2020-01-01", periods=30)
    lower = pd.DataFrame(False, index=index, columns=["SPY"])
    upper = pd.DataFrame(False, index=index, columns=["SPY"])
    forward = pd.DataFrame(0.01, index=index, columns=["SPY"])
    lower.iloc[[5, 7, 15]] = True
    upper.iloc[9] = True
    result = {
        "lower_breach": lower,
        "upper_breach": upper,
        "forward_returns": forward,
    }
    summary = summarize_probable_range_events(
        result, horizon=5, nonoverlap=True
    ).set_index("side")
    assert summary.loc["LOWER", "n_events"] == 2
    assert summary.loc["UPPER", "n_events"] == 0
    assert summary.loc["LOWER", "contrarian_hit_rate"] == 1.0


def test_event_study_reports_both_sides_and_validates_inputs():
    prices = make_prices()
    _, summary = run_probable_range_event_study(
        prices,
        tickers=["SPY", "QQQ"],
        lookback=100,
        min_periods=60,
    )
    assert set(summary["ticker"]) == {"SPY", "QQQ"}
    assert set(summary["side"]) == {"LOWER", "UPPER"}
    try:
        build_probable_range(prices, lower_quantile=0.9, upper_quantile=0.1)
    except ValueError as exc:
        assert "quantiles" in str(exc)
    else:
        raise AssertionError("Expected invalid quantiles to be rejected")

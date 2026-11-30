#!/usr/bin/env python3
"""Synthetic tests for the independent Dr. Mo asset-overlay proxy."""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_drmo import (
    DrMoIndependentProxy,
    empirical_lower_range,
)


def make_prices(n=900):
    index = pd.bdate_range("2018-01-02", periods=n)
    t = np.arange(n, dtype=float)
    return pd.DataFrame(
        {
            "SPY": 100 * np.exp(t * 0.0006 + 0.008 * np.sin(t / 17)),
            "QQQ": 100 * np.exp(t * 0.0008 + 0.012 * np.sin(t / 19)),
            "HYG": 100 * np.exp(t * 0.0003 + 0.004 * np.sin(t / 23)),
            "TLT": 100 * np.exp(t * 0.0001 + 0.006 * np.sin(t / 29)),
            "GLDM": 100 * np.exp(t * 0.0004 + 0.005 * np.sin(t / 31)),
            "DBC": 100 * np.exp(t * 0.0002 + 0.009 * np.sin(t / 37)),
            "UUP": 100 * np.exp(t * 0.0001 + 0.003 * np.sin(t / 41)),
            "USFR": 50 * np.exp(t * 0.00005),
        },
        index=index,
    )


def test_empirical_lower_range_is_warmup_safe_and_uses_past_only():
    r = pd.Series(np.sin(np.arange(700) / 11) * 0.01)
    lower = empirical_lower_range(r, lookback=100, horizon=5, quantile=0.05)
    assert lower.iloc[:104].isna().all()
    assert pd.notna(lower.iloc[104])
    changed = r.copy()
    changed.iloc[600:] *= -5
    lower_changed = empirical_lower_range(
        changed, lookback=100, horizon=5, quantile=0.05
    )
    pd.testing.assert_series_equal(lower.iloc[:600], lower_changed.iloc[:600])


def test_drmo_proxy_weights_valid_and_cash_absorbs_unused_risk():
    prices = make_prices()
    algo = DrMoIndependentProxy.from_registry(
        range_days=100, trend_days=100, volatility_days=60, momentum_days=60
    )
    result = algo.run(prices)
    assert result.B.index.equals(result.X.index)
    assert list(result.B.columns) == list(prices.columns)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert (result.B.to_numpy() <= 1.0 + 1e-12).all()
    assert result.B["USFR"].min() >= 0.0
    assert result.B["USFR"].max() > 0.0
    assert (result.B.iloc[:99]["USFR"] == 1.0).all()


def test_drmo_past_weights_are_invariant_to_future_price_changes():
    prices = make_prices()
    cfg = dict(range_days=100, trend_days=100, volatility_days=60, momentum_days=60)
    cutoff = prices.index[550]
    altered = prices.copy()
    altered.loc[
        altered.index > cutoff, ["SPY", "QQQ", "HYG", "TLT", "GLDM", "DBC", "UUP"]
    ] *= [0.7, 1.2, 0.8, 1.1, 1.05, 0.9, 1.02]
    original = DrMoIndependentProxy.from_registry(**cfg).run(prices).B
    changed = DrMoIndependentProxy.from_registry(**cfg).run(altered).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff])


def test_drmo_rejects_invalid_risk_universe_and_range():
    try:
        DrMoIndependentProxy.from_registry(risk_assets=["SPY"], cash="SPY")
    except ValueError as exc:
        assert "Cash cannot be a risk asset" in str(exc)
    else:
        raise AssertionError("Expected cash/risk overlap to be rejected")
    try:
        DrMoIndependentProxy.from_registry(lower_tail_quantile=0.8)
    except ValueError as exc:
        assert "lower_tail_quantile" in str(exc)
    else:
        raise AssertionError("Expected invalid quantile to be rejected")

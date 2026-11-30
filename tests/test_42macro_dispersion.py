#!/usr/bin/env python3
"""Synthetic tests for the independent 42 Macro cross-asset dispersion proxy."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_dispersion import (
    CrossAssetDispersionProxy,
    cross_asset_dispersion,
    expanding_percentile_rank,
)


def test_cross_asset_dispersion_uses_cross_sectional_spread():
    idx = pd.bdate_range("2020-01-01", periods=30)
    t = np.arange(30)
    prices = pd.DataFrame({
        "A": 100 * np.exp(0.001 * t),
        "B": 100 * np.exp(-0.001 * t),
        "C": 100 * np.exp(0.002 * t),
    }, index=idx)
    result = cross_asset_dispersion(prices, return_days=5)
    assert result.iloc[-1] > 0
    assert result.notna().sum() == 25


def test_percentile_rank_uses_only_prior_observations():
    s = pd.Series(np.arange(1.0, 8.0))
    ranks = expanding_percentile_rank(s, lookback=5, min_periods=5)
    assert ranks.iloc[:5].isna().all()
    assert ranks.iloc[5] == 1.0
    assert ranks.iloc[6] == 1.0


def test_dispersion_proxy_stays_in_cash_until_warmup_then_scales_risk():
    idx = pd.bdate_range("2020-01-01", periods=420)
    t = np.arange(len(idx), dtype=float)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(0.0005 * t + 0.01 * np.sin(t / 4)),
        "HYG": 100 * np.exp(0.0004 * t + 0.02 * np.sin(t / 5)),
        "TLT": 100 * np.exp(0.0002 * t + 0.015 * np.cos(t / 6)),
        "GLDM": 100 * np.exp(0.0003 * t + 0.025 * np.sin(t / 7)),
        "DBC": 100 * np.exp(0.0001 * t + 0.03 * np.cos(t / 8)),
        "UUP": 100 * np.exp(-0.0001 * t + 0.012 * np.sin(t / 9)),
        "BTC-USD": 100 * np.exp(0.0008 * t + 0.05 * np.sin(t / 10)),
        "USFR": 100 * np.exp(0.00002 * t),
    }, index=idx)
    algo = CrossAssetDispersionProxy.from_registry(
        return_days=10, percentile_days=40,
        high_dispersion_percentile=0.75, risk_scale_high_dispersion=0.5,
    )
    result = algo.run(prices)
    assert result.B.index.equals(result.X.index)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert result.B.iloc[0]["USFR"] == 1.0
    assert result.B["USFR"].min() < 1.0
    assert result.B["USFR"].max() >= 1.0 - 1e-12


def test_dispersion_configuration_validation():
    try:
        CrossAssetDispersionProxy.from_registry(risk_scale_high_dispersion=1.5)
    except ValueError as exc:
        assert "between 0 and 1" in str(exc)
    else:
        raise AssertionError("Expected invalid risk scale to be rejected")


def test_dispersion_past_weights_are_invariant_to_future_price_changes():
    idx = pd.bdate_range("2020-01-01", periods=220)
    t = np.arange(len(idx), dtype=float)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(0.0005 * t + 0.01 * np.sin(t / 4)),
        "HYG": 100 * np.exp(0.0004 * t + 0.02 * np.sin(t / 5)),
        "TLT": 100 * np.exp(0.0002 * t + 0.015 * np.cos(t / 6)),
        "GLDM": 100 * np.exp(0.0003 * t + 0.025 * np.sin(t / 7)),
        "DBC": 100 * np.exp(0.0001 * t + 0.03 * np.cos(t / 8)),
        "UUP": 100 * np.exp(-0.0001 * t + 0.012 * np.sin(t / 9)),
        "BTC-USD": 100 * np.exp(0.0008 * t + 0.05 * np.sin(t / 10)),
        "USFR": 100 * np.exp(0.00002 * t),
    }, index=idx)
    cutoff = idx[160]
    altered = prices.copy()
    altered.loc[altered.index > cutoff, :] *= np.array(
        [0.7, 1.3, 0.8, 1.2, 0.6, 1.1, 0.5, 1.0]
    )
    kwargs = {
        "return_days": 10,
        "percentile_days": 40,
        "high_dispersion_percentile": 0.75,
    }
    original = CrossAssetDispersionProxy.from_registry(**kwargs).run(prices).B
    changed = CrossAssetDispersionProxy.from_registry(**kwargs).run(altered).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff])

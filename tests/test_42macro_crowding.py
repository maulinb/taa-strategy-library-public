#!/usr/bin/env python3
"""Synthetic tests for the independent 42 Macro cross-asset crowding proxy."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_crowding import (
    CrossAssetCrowdingProxy,
    cross_asset_consensus,
    prior_percentile_rank,
)


def test_prior_percentile_excludes_current_observation():
    values = pd.Series(np.arange(1.0, 8.0), name="corr")
    rank = prior_percentile_rank(values, lookback=5, min_periods=5)
    assert rank.iloc[:5].isna().all()
    assert rank.iloc[5] == 1.0
    assert rank.iloc[6] == 1.0


def test_consensus_measures_breadth_and_pairwise_correlation():
    idx = pd.bdate_range("2020-01-01", periods=100)
    t = np.arange(100, dtype=float)
    common = 0.001 * t + 0.01 * np.sin(t / 4)
    prices = pd.DataFrame({
        "A": 100 * np.exp(common),
        "B": 100 * np.exp(1.01 * common),
        "C": 100 * np.exp(0.99 * common),
        "D": 100 * np.exp(1.02 * common),
    }, index=idx)
    result = cross_asset_consensus(prices, signal_days=20)
    assert result["breadth"].iloc[-1] == 1.0
    assert result["mean_correlation"].iloc[-1] > 0.99


def test_crowding_proxy_weights_sum_to_one_and_de_risks():
    idx = pd.bdate_range("2020-01-01", periods=500)
    t = np.arange(len(idx), dtype=float)
    common = 0.0008 * t + 0.012 * np.sin(t / 4)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(common),
        "SPY": 100 * np.exp(1.01 * common),
        "QQQ": 100 * np.exp(1.02 * common),
        "HYG": 100 * np.exp(0.99 * common),
        "TLT": 100 * np.exp(1.03 * common),
        "GLDM": 100 * np.exp(1.04 * common),
        "DBC": 100 * np.exp(0.98 * common),
        "UUP": 100 * np.exp(1.05 * common),
        "USFR": 100 * np.exp(0.00001 * t),
    }, index=idx)
    algo = CrossAssetCrowdingProxy.from_registry(
        signal_days=15, history_days=30,
        breadth_threshold=0.75, correlation_percentile=0.50,
        risk_scale_crowded=0.40,
    )
    result = algo.run(prices)
    assert result.B.index.equals(result.X.index)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert result.B.iloc[0]["USFR"] == 1.0
    assert result.B["USFR"].min() < 1.0
    assert result.B["USFR"].max() > 0.50


def test_invalid_crowding_configuration_rejected():
    try:
        CrossAssetCrowdingProxy.from_registry(risk_scale_crowded=1.5)
    except ValueError as exc:
        assert "risk_scale_crowded" in str(exc)
    else:
        raise AssertionError("Expected invalid risk scale to be rejected")


def test_crowding_past_weights_are_invariant_to_future_price_changes():
    idx = pd.bdate_range("2020-01-01", periods=240)
    t = np.arange(len(idx), dtype=float)
    common = 0.0008 * t + 0.012 * np.sin(t / 4)
    prices = pd.DataFrame({
        "VT": 100 * np.exp(common),
        "SPY": 100 * np.exp(1.01 * common),
        "QQQ": 100 * np.exp(1.02 * common),
        "HYG": 100 * np.exp(0.99 * common),
        "TLT": 100 * np.exp(1.03 * common),
        "GLDM": 100 * np.exp(1.04 * common),
        "DBC": 100 * np.exp(0.98 * common),
        "UUP": 100 * np.exp(1.05 * common),
        "USFR": 100 * np.exp(0.00001 * t),
    }, index=idx)
    cutoff = idx[170]
    altered = prices.copy()
    altered.loc[altered.index > cutoff, :] *= np.array(
        [0.7, 1.3, 0.8, 1.2, 0.6, 1.1, 0.9, 1.4, 1.0]
    )
    kwargs = {
        "signal_days": 15,
        "history_days": 30,
        "breadth_threshold": 0.75,
        "correlation_percentile": 0.50,
    }
    original = CrossAssetCrowdingProxy.from_registry(**kwargs).run(prices).B
    changed = CrossAssetCrowdingProxy.from_registry(**kwargs).run(altered).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff])

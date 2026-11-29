#!/usr/bin/env python3
"""Focused unit tests for the paper-specific Xu et al. (2025) I-XTSM engine."""

import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_xu_2025_ixtsm import (  # noqa: E402
    IXTSM2025,
    build_daily_weights,
    monthly_regime_signals,
    overlapping_exposure,
)


def test_four_state_regime_map_matches_table_two():
    idx = pd.date_range("2020-01-31", periods=8, freq="ME")
    # The signals at the final rows use the prior completed month.
    spy = pd.Series([100, 101, 102, 103, 102, 101, 100, 99], index=idx)
    metals = pd.Series([100, 101, 102, 101, 100, 101, 102, 103], index=idx)
    monthly = pd.DataFrame({"SPY": spy, "METALS": metals})
    sig = monthly_regime_signals(monthly, 1)
    assert sig["signal"].iloc[3] == 1.0  # stock +, metals + or -
    assert sig["signal"].iloc[5] == -1.0  # stock -, metals -
    assert sig["signal"].iloc[6] == 0.0  # stock -, metals +
    assert sig["signal"].iloc[7] == 0.0  # stock flat? no positive stock return


def test_metals_signal_is_fixed_one_month_for_all_stock_lookbacks():
    idx = pd.date_range("2018-01-31", periods=40, freq="ME")
    spy = pd.Series(np.linspace(100, 140, len(idx)), index=idx)
    metals = pd.Series(100 + np.cumsum(np.sin(np.arange(len(idx)))), index=idx)
    monthly = pd.DataFrame({"SPY": spy, "METALS": metals})
    a = monthly_regime_signals(monthly, 1)
    b = monthly_regime_signals(monthly, 12)
    pd.testing.assert_series_equal(a["metals_momentum_1m"], b["metals_momentum_1m"])


def test_skip_month_stock_signal_uses_prior_month_end_not_current_month():
    idx = pd.date_range("2020-01-31", periods=6, freq="ME")
    monthly = pd.DataFrame(
        {
            "SPY": [100, 110, 121, 60, 61, 62],
            "METALS": [100, 101, 102, 103, 104, 105],
        },
        index=idx,
    )
    sig = monthly_regime_signals(monthly, 1)
    # The collapse in March is not included in the March formation signal.
    assert sig.loc[idx[3], "stock_momentum"] > 0


def test_overlapping_vintages_average_and_expire_after_h():
    signal = pd.Series([1.0, -1.0, 0.0, 1.0, -1.0], index=pd.date_range("2020-01-31", periods=5, freq="ME"))
    exposure = overlapping_exposure(signal, 3)
    assert np.isnan(exposure.iloc[0])
    assert exposure.iloc[1] == 1.0
    assert exposure.iloc[2] == 0.0
    assert exposure.iloc[3] == 0.0
    assert exposure.iloc[4] == 0.0


def test_daily_weights_are_fully_invested_and_use_only_long_short_cash():
    idx = pd.bdate_range("2019-01-01", periods=900)
    t = np.arange(len(idx), dtype=float)
    panel = pd.DataFrame(
        {
            "SPY": 100.0 * np.exp(0.0002 * t + 0.01 * np.sin(t / 30.0)),
            "METALS": 100.0 * np.exp(0.0001 * t + 0.015 * np.sin(t / 17.0)),
            "CASH": 100.0 * np.exp(0.00005 * t),
        },
        index=idx,
    )
    weights, diagnostics = build_daily_weights(panel, 1, 3)
    assert np.allclose(weights.sum(axis=1), 1.0)
    assert weights["SPY"].min() >= -1.0
    assert weights["SPY"].max() <= 1.0
    assert (weights["CASH"] >= 0.0).all()
    assert diagnostics["signal"].dropna().isin([-1.0, 0.0, 1.0]).all()


def test_algo_run_returns_a_valid_result():
    idx = pd.bdate_range("2015-01-01", periods=900)
    t = np.arange(len(idx), dtype=float)
    panel = pd.DataFrame(
        {
            "SPY": 100.0 * np.exp(0.0003 * t + 0.015 * np.sin(t / 22.0)),
            "METALS": 100.0 * np.exp(0.0001 * t + 0.02 * np.sin(t / 31.0)),
            "CASH": 100.0 * np.exp(0.00003 * t),
        },
        index=idx,
    )
    result = IXTSM2025(lookback=1, holding_period=3).run(panel)
    assert result.total_wealth > 0
    assert list(result.B.columns) == ["SPY", "CASH"]
    assert np.allclose(result.B.sum(axis=1), 1.0)


def test_invalid_lookback_rejected():
    with pytest.raises(ValueError):
        IXTSM2025(lookback=2, holding_period=3)

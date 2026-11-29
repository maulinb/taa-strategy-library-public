#!/usr/bin/env python3
"""Focused unit tests for the paper-specific Xu et al. (2025) I-XTSM engine."""

import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

# isort: split
from research.sandbox.sandbox_strategy_xu_2025_ixtsm import (  # noqa: E402
    IXTSM2025,
    build_daily_weights,
    monthly_regime_signals,
    overlapping_exposure,
)


def test_four_state_regime_map_matches_table_two():
    idx = pd.date_range("2020-01-31", periods=8, freq="ME")
    # The signals at the final rows use the prior completed month.
    spy = pd.Series([100, 101, 102, 101, 100, 99, 98, 97], index=idx)
    metals = pd.Series([100, 101, 102, 101, 100, 101, 102, 103], index=idx)
    monthly = pd.DataFrame({"SPY": spy, "METALS": metals})
    sig = monthly_regime_signals(monthly, 1)
    assert sig["signal"].iloc[3] == 1.0  # stock +, metals +
    assert sig["signal"].iloc[4] == 1.0  # stock +, metals - still stays long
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


def test_stock_signal_skips_most_recent_completed_month():
    idx = pd.date_range("2020-01-31", periods=6, freq="ME")
    monthly = pd.DataFrame(
        {
            "SPY": [100, 110, 121, 60, 61, 62],
            "METALS": [100, 101, 102, 103, 104, 105],
        },
        index=idx,
    )
    sig = monthly_regime_signals(monthly, 1)
    # At May formation (idx[4]), April's collapse is skipped. The one-month
    # stock lookback is March (Feb -> Mar), not April (Mar -> Apr).
    assert sig.loc[idx[4], "stock_momentum"] == pytest.approx(0.10)


def test_stock_signal_skips_latest_month_but_metals_uses_it():
    idx = pd.date_range("2010-01-31", periods=50, freq="ME")
    spy = 100.0 * np.exp(np.cumsum(np.sin(np.arange(len(idx))) * 0.01 + 0.002))
    metals = 100.0 * np.exp(np.cumsum(np.cos(np.arange(len(idx))) * 0.01 + 0.001))
    base = pd.DataFrame({"SPY": spy, "METALS": metals}, index=idx)
    for lookback in (1, 3, 6, 12, 24):
        original = monthly_regime_signals(base, lookback)
        changed = base.copy()
        # Formation-month close is unavailable until the close and cannot
        # alter either signal already formed for this month.
        changed.iloc[-1, changed.columns.get_loc("SPY")] *= 7.0
        changed.iloc[-1, changed.columns.get_loc("METALS")] *= 0.1
        altered = monthly_regime_signals(changed, lookback)
        assert original["stock_momentum"].iloc[-1] == altered["stock_momentum"].iloc[-1]
        assert original["metals_momentum_1m"].iloc[-1] == altered["metals_momentum_1m"].iloc[-1]

        # The prior completed month is excluded from stock momentum but is
        # exactly the one-month GSCI-IND cross-asset signal.
        prior_changed = base.copy()
        prior_changed.iloc[-2, prior_changed.columns.get_loc("SPY")] *= 5.0
        prior_changed.iloc[-2, prior_changed.columns.get_loc("METALS")] *= 0.5
        prior_altered = monthly_regime_signals(prior_changed, lookback)
        assert original["stock_momentum"].iloc[-1] == prior_altered["stock_momentum"].iloc[-1]
        assert original["metals_momentum_1m"].iloc[-1] != prior_altered["metals_momentum_1m"].iloc[-1]


def test_exact_zero_stock_momentum_maps_to_cash_not_short():
    idx = pd.date_range("2021-01-31", periods=5, freq="ME")
    # At the last formation date, the skipped-month stock return is exactly zero.
    monthly = pd.DataFrame(
        {"SPY": [100.0, 100.0, 100.0, 100.0, 90.0], "METALS": [100.0, 101.0, 102.0, 103.0, 104.0]},
        index=idx,
    )
    signal = monthly_regime_signals(monthly, 1)
    assert signal["stock_momentum"].iloc[-1] == 0.0
    assert signal["signal"].iloc[-1] == 0.0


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


def test_daily_weights_drift_between_monthly_rebalances():
    idx = pd.bdate_range("2017-01-02", periods=1100)
    rng = np.random.default_rng(17)
    spy = 100.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(idx))))
    metals = 100.0 * np.exp(np.cumsum(rng.normal(0.0001, 0.015, len(idx))))
    cash = 100.0 * np.exp(np.cumsum(np.full(len(idx), 0.00003)))
    panel = pd.DataFrame({"SPY": spy, "METALS": metals, "CASH": cash}, index=idx)
    weights, _ = build_daily_weights(panel, 1, 3)
    month_ends = set(panel.groupby(panel.index.to_period("M")).tail(1).index)
    non_month_end = [dt for dt in weights.index[1:] if dt not in month_ends]
    changes = weights.loc[non_month_end, "SPY"].diff().abs()
    assert (changes > 1e-10).any()


def test_transaction_cost_is_applied_and_reduces_wealth():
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
    gross = IXTSM2025(lookback=1, holding_period=3).run(panel)
    net = IXTSM2025(lookback=1, holding_period=3, transaction_cost=0.005).run(panel)
    assert net.total_wealth < gross.total_wealth
    assert net.transaction_costs.sum() > 0.0
    # Custom execution costs must flow through all portfolio-level return
    # analytics and preserve the asset-return attribution identity.
    assert (net.r_ex_cash <= gross.r_ex_cash + 1e-12).all()
    assert np.allclose(
        net.asset_r["CASH"],
        gross.asset_r["CASH"] - (gross.r - net.r),
        atol=1e-10,
    )
    assert np.allclose(
        net.fees["CASH"],
        gross.r - net.r,
        atol=1e-10,
    )
    assert np.allclose(net.fees.drop(columns="CASH").fillna(0.0), 0.0, atol=1e-12)
    month_ends = set(panel.groupby(panel.index.to_period("M")).tail(1).index)
    non_month_end = [dt for dt in panel.index if dt not in month_ends]
    assert (net.transaction_costs.loc[non_month_end] <= 1e-12).all()


def test_official_yahoo_gsci_ticker_and_bil_cash_aliases_are_accepted():
    from research.sandbox.sandbox_strategy_xu_2025_ixtsm import validate_panel

    idx = pd.bdate_range("2024-01-02", periods=10)
    raw = pd.DataFrame(
        {
            "SPY": np.linspace(100.0, 101.0, len(idx)),
            "^SPGSIN": np.linspace(100.0, 99.0, len(idx)),
            "BIL": np.linspace(100.0, 100.01, len(idx)),
        },
        index=idx,
    )
    prepared = validate_panel(raw)
    assert {"SPY", "METALS", "CASH"}.issubset(prepared.columns)
    assert prepared["METALS"].equals(raw["^SPGSIN"])
    assert prepared["CASH"].equals(raw["BIL"])


def test_short_weight_can_drift_beyond_one_between_monthly_rebalances():
    # A short's notional as a fraction of NAV can exceed 100% after adverse
    # price movement before the next scheduled rebalance. Do not silently
    # clip this self-financing drift back to -1; that would create trades.
    idx = pd.bdate_range("2015-01-02", periods=1500)
    rng = np.random.default_rng(42)
    spy = 100.0 * np.exp(np.cumsum(rng.normal(0.00025, 0.01, len(idx))))
    metals = 100.0 * np.exp(np.cumsum(rng.normal(0.0001, 0.012, len(idx))))
    cash = 100.0 * np.exp(np.cumsum(np.full(len(idx), 0.00003)))
    panel = pd.DataFrame({"SPY": spy, "METALS": metals, "CASH": cash}, index=idx)
    weights, _ = build_daily_weights(panel, 1, 3)
    assert np.allclose(weights.sum(axis=1), 1.0)
    assert weights["SPY"].min() < -1.0
    assert (weights["CASH"] >= 0.0).all()

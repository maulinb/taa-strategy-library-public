#!/usr/bin/env python3
"""Focused paper-rule and production integration tests for SSRN 5511318."""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_sharpe_ratio_stop_reentry as m


def test_registry_and_parameter_grids():
    assert set(m.SHARPESTOP_MODE_REGISTRY) == {
        "sharpe_stop_monthly", "sharpe_stop", "sharpe_stop_reentry"
    }
    for mode in m.SHARPESTOP_MODE_REGISTRY:
        algo = m.SharpeRatioStopReentry.from_registry(mode)
        assert algo.mode == mode
        assert algo.params["first_test_year"] == 1971
    assert len(m._parameter_grid("monthly")) == 19
    assert len(m._parameter_grid("stop")) == 19 * 20
    assert len(m._parameter_grid("stop_reentry")) == 19 * 20 * 19


def test_reentry_keeps_month_to_date_cumulative_return_during_cash_days():
    # Day 2 triggers the stop. Day 3's recovery crosses c and re-enters.
    # The positive day while in cash still belongs in the MTD cumulative
    # return, so the subsequent days must not trigger a false second stop.
    excess = np.array([0.60, -0.80, 1.40, -0.10, -0.10], dtype=np.float64)
    codes = np.zeros(len(excess), dtype=np.int64)
    sr = np.array([1.0], dtype=np.float64)
    sigma = np.array([1.0], dtype=np.float64)
    market, cash = m._state_machine_arrays(
        excess, codes, sr, sigma, 0.0, 0.5, 0.5, True, True
    )
    np.testing.assert_array_equal(market, [1.0, 0.0, 1.0, 1.0, 1.0])
    np.testing.assert_array_equal(cash, [0.0, 1.0, 0.0, 0.0, 0.0])


def test_daily_excess_returns_use_log_rf_and_market_returns():
    idx = pd.to_datetime(["2020-01-02", "2020-01-03"])
    panel = pd.DataFrame(
        {"SP500": [100.0, 101.0], "RF": [0.001, 0.002]}, index=idx
    )
    actual = m.daily_excess_log_returns(panel)
    assert np.isnan(actual.iloc[0])
    expected = np.log(101.0 / 100.0) - np.log1p(0.002)
    assert np.isclose(actual.iloc[1], expected)


def test_production_runner_uses_full_history_cache_and_french_rf(monkeypatch):
    idx = pd.date_range("2020-01-02", periods=3, freq="B")
    prices = pd.DataFrame({"^GSPC": [100.0, 101.0, 100.5]}, index=idx)
    monkeypatch.setattr(m, "_load_sp500_daily", lambda: pd.Series([100.0, 101.0, 100.5], index=idx, name="SP500"))
    monkeypatch.setattr(
        m, "_load_french_rf",
        lambda: pd.Series([0.001, 0.001, 0.001], index=idx, name="RF"),
    )
    expected_weights = pd.DataFrame(
        {"SP500": [1.0, 1.0, 0.0], "CASH": [0.0, 0.0, 1.0]}, index=idx
    )
    monkeypatch.setattr(
        m, "walk_forward_weights",
        lambda data, kind, first_test_year: (expected_weights, [{"kind": kind}]),
    )
    algo = m.SharpeRatioStopReentry.from_registry("sharpe_stop_monthly")
    result = algo.run(prices, log_progress=False)
    assert list(result.X.columns) == ["SP500", "CASH"]
    pd.testing.assert_frame_equal(result.B, expected_weights)
    assert algo.walk_forward_audit == [{"kind": "monthly"}]
    assert np.isclose(result.X.iloc[1]["CASH"], 1.001)


def test_french_rf_cache_percent_values_are_converted_to_decimals(monkeypatch):
    idx = pd.date_range("2021-01-04", periods=2, freq="B")
    frame = pd.DataFrame({"RF": [0.10, -0.20]}, index=idx)
    monkeypatch.setattr(m, "ensure_cache", lambda name: "mock-rf-cache.parquet")
    monkeypatch.setattr(pd, "read_parquet", lambda path: frame)
    rf = m._load_french_rf()
    np.testing.assert_allclose(rf.to_numpy(), [0.001, -0.002])
    assert rf.index.equals(idx)


def test_sp500_cache_requires_paper_warmup_anchor(monkeypatch):
    idx = pd.to_datetime(["1964-12-30", "1964-12-31", "1965-01-04"])
    frame = pd.DataFrame({"SP500": [83.0, 84.0, 84.5]}, index=idx)
    monkeypatch.setattr(m, "ensure_cache", lambda name: "mock-sp500-cache.parquet")
    monkeypatch.setattr(pd, "read_parquet", lambda path: frame)
    close = m._load_sp500_daily()
    assert close.index[0] == pd.Timestamp("1964-12-30")
    assert pd.Timestamp("1964-12-31") in close.index
    assert close.iloc[1] == 84.0


def test_sp500_cache_rejects_missing_exact_anchor(monkeypatch):
    idx = pd.to_datetime(["1964-12-30", "1965-01-04"])
    frame = pd.DataFrame({"SP500": [83.0, 84.5]}, index=idx)
    monkeypatch.setattr(m, "ensure_cache", lambda name: "mock-sp500-cache.parquet")
    monkeypatch.setattr(pd, "read_parquet", lambda path: frame)
    import pytest

    with pytest.raises(ValueError, match="exact 1964-12-31"):
        m._load_sp500_daily()


def test_walk_forward_requires_exact_december_1964_anchor_after_rf_alignment():
    idx = pd.to_datetime(["1964-12-30", "1965-01-04"])
    panel = pd.DataFrame(
        {"SP500": [83.0, 84.5], "RF": [0.001, 0.001]}, index=idx
    )
    import pytest

    with pytest.raises(ValueError, match="exact prior-month close 1964-12-31"):
        m.walk_forward_weights(panel, first_test_year=1971)


def test_required_data_is_declared():
    assert "^GSPC" in m.DATA_SOURCES["yahoo"]
    assert "french_rf_daily.parquet" in m.DATA_SOURCES["parquet"]
    assert "ssrn_5511318_sp500_daily.parquet" in m.DATA_SOURCES["parquet"]
    assert m.SharpeRatioStopReentry.from_registry("sharpe_stop_reentry").required_tickers() == ["^GSPC"]


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q"]))

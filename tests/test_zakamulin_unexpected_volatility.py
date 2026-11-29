import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_unexpected_volatility import (
    allocation_weights, build_monthly_panel, monthly_realized_volatility,
    run_backtest, unexpected_volatility,
)


def test_unexpected_volatility_is_realized_minus_expected():
    idx = pd.date_range("2020-01-31", periods=3, freq="ME")
    got = unexpected_volatility(pd.Series([.2, .3, .1], index=idx),
                                pd.Series([.1, .2, .15], index=idx))
    np.testing.assert_allclose(got.to_numpy(), [.1, .1, -.05])


def test_monthly_realized_vol_uses_sum_of_daily_squares():
    idx = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-02-03"])
    got = monthly_realized_volatility(pd.Series([.01, -.02, .03], index=idx))
    assert got.iloc[0] == pytest.approx(np.sqrt((.01**2 + .02**2) * 12))


def test_allocation_modes_are_bounded_and_causal():
    idx = pd.date_range("2000-01-31", periods=100, freq="ME")
    u = pd.Series(np.sin(np.arange(100) / 4.0), index=idx)
    for mode in ("linear", "switch", "normal_cdf"):
        w = allocation_weights(u, mode, lookback=24, min_history=12)
        assert w.dropna().between(0, 1).all()
        changed = u.copy()
        changed.iloc[-1] += 1000
        w2 = allocation_weights(changed, mode, lookback=24, min_history=12)
        pd.testing.assert_series_equal(w.iloc[:-1], w2.iloc[:-1])


def test_switch_rule_is_binary():
    idx = pd.date_range("2000-01-31", periods=50, freq="ME")
    u = pd.Series(np.r_[np.zeros(30), np.ones(20)], index=idx)
    w = allocation_weights(u, "switch", lookback=24, min_history=12)
    assert set(w.dropna().unique()).issubset({0.0, 1.0})


def test_expected_vol_forecast_excludes_current_month():
    idx = pd.bdate_range("2010-01-01", periods=800)
    spy = 100 * np.cumprod(1 + .001 * np.sin(np.arange(len(idx))))
    bil = 100 * np.cumprod(1 + .00005 * np.ones(len(idx)))
    px = pd.DataFrame({"SPY": spy, "BIL": bil}, index=idx)
    panel = build_monthly_panel(px)
    px2 = px.copy()
    px2.iloc[-1, 0] *= 1.2
    panel2 = build_monthly_panel(px2)
    assert panel["expected_vol"].iloc[-1] == pytest.approx(panel2["expected_vol"].iloc[-1])


def test_backtest_applies_previous_month_weight():
    idx = pd.bdate_range("2010-01-01", periods=1800)
    spy = 100 * np.cumprod(1 + .002 * np.sin(np.arange(len(idx)) / 7))
    bil = 100 * np.cumprod(1 + .00005 * np.ones(len(idx)))
    px = pd.DataFrame({"SPY": spy, "BIL": bil}, index=idx)
    out = run_backtest(px, "switch", cost_bps=0)
    result = out["results"]
    first = result.index[0]
    previous_month = (first.to_period("M") - 1).to_timestamp("M")
    assert result.loc[first, "equity_weight"] == pytest.approx(out["weights"].loc[previous_month])

import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_lag5_predictability import (
    lag5_forecasts, monthly_price_panel, performance_metrics, run_backtest,
)


def test_lag5_feature_is_five_months_old():
    idx = pd.date_range("2000-01-31", periods=20, freq="ME")
    r = pd.Series(np.arange(20, dtype=float) / 1000, index=idx)
    forecast = lag5_forecasts(r, mode="pooled", lag=5, min_history=5)
    assert forecast.iloc[:10].isna().all()
    assert forecast.iloc[10:].notna().any()


def test_future_perturbation_does_not_change_prior_forecasts():
    idx = pd.date_range("2000-01-31", periods=180, freq="ME")
    rng = np.random.default_rng(7)
    r = pd.Series(rng.normal(0.006, 0.04, len(idx)), index=idx)
    base = lag5_forecasts(r, mode="pooled", min_history=24)
    changed = r.copy()
    changed.iloc[-1] += 2.0
    altered = lag5_forecasts(changed, mode="pooled", min_history=24)
    pd.testing.assert_series_equal(base.iloc[:-1], altered.iloc[:-1])


def test_calendar_month_model_is_causal():
    idx = pd.date_range("2000-01-31", periods=240, freq="ME")
    rng = np.random.default_rng(11)
    r = pd.Series(rng.normal(0.005, 0.03, len(idx)), index=idx)
    base = lag5_forecasts(r, mode="calendar_month", min_history=6)
    changed = r.copy()
    changed.loc["2015-01-31"] += 1.0
    altered = lag5_forecasts(changed, mode="calendar_month", min_history=6)
    pd.testing.assert_series_equal(base.loc[:"2014-12-31"], altered.loc[:"2014-12-31"])


def test_monthly_panel_and_backtest_have_bounded_exposure():
    idx = pd.bdate_range("2000-01-03", periods=5000)
    rng = np.random.default_rng(3)
    spy = 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(idx)))
    bil = 100 * np.cumprod(1 + np.full(len(idx), 0.00002))
    prices = pd.DataFrame({"SPY": spy, "BIL": bil}, index=idx)
    panel = monthly_price_panel(prices)
    assert {"SPY", "BIL"}.issubset(panel.columns)
    out = run_backtest(prices, mode="calendar_month", min_history=4, cost_bps=0)
    assert out["results"]["equity_weight"].between(0, 1).all()
    assert len(out["results"]) > 0


def test_metrics_are_finite_for_valid_monthly_returns():
    idx = pd.date_range("2020-01-31", periods=36, freq="ME")
    r = pd.Series(np.full(36, 0.01), index=idx)
    m = performance_metrics(r)
    assert np.isfinite(m["cagr"])
    assert m["max_drawdown"] == pytest.approx(0.0)

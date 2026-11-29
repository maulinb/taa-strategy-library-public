import numpy as np
import pandas as pd
import pytest

from research.sandbox.sandbox_strategy_liut_tang_zhou_2019 import (
    estimate_l,
    kan_zhou_estimation_risk_weights,
    monthly_realized_variance,
    portfolio_excess_returns,
    rolling_l_weights,
    volatility_target_weights,
)


def _monthly(n=150):
    idx = pd.period_range("2000-01", periods=n, freq="M")
    rng = np.random.default_rng(7)
    x = pd.Series(rng.normal(0.006, 0.04, n), index=idx)
    rv = pd.Series(rng.uniform(0.015, 0.08, n), index=idx)
    return x, rv


def test_monthly_realized_variance_annualizes_daily_variance():
    idx = pd.bdate_range("2020-01-01", "2020-02-28")
    r = pd.Series(np.tile([-0.01, 0.01], len(idx) // 2 + 1)[:len(idx)], index=idx)
    rv = monthly_realized_variance(r)
    assert len(rv) == 2
    assert np.allclose(rv.iloc[0], r.loc["2020-01"].var(ddof=1) * 252)


def test_l_estimate_matches_volatility_equalization_formula():
    x, rv = _monthly(30)
    g = x / rv.shift(1)
    valid = x.notna() & g.notna()
    expected = x.loc[valid].std() / g.loc[valid].std()
    assert estimate_l(x, rv) == pytest.approx(expected)


def test_rolling_l_uses_only_completed_training_window_and_prior_rv():
    x, rv = _monthly(30)
    out = rolling_l_weights(x, rv, window_months=12, leverage_cap=None)
    assert out.iloc[:13].isna().all().all()
    # At index 13, the 12 training returns are months 1..12 and their
    # prior-month realized variances are months 0..11.
    train_x = x.iloc[1:13]
    train_g = train_x / rv.iloc[:12].set_axis(train_x.index)
    expected_l = train_x.std() / train_g.std()
    assert out.iloc[13]["L"] == pytest.approx(expected_l)
    assert out.iloc[13]["risky_weight"] == pytest.approx(expected_l / rv.iloc[12])


def test_future_observations_do_not_change_prior_weights():
    x, rv = _monthly(40)
    base = rolling_l_weights(x, rv, window_months=12, leverage_cap=2.0)
    x2, rv2 = x.copy(), rv.copy()
    x2.iloc[25:] = x2.iloc[25:] * 100
    rv2.iloc[25:] = rv2.iloc[25:] * 100
    changed = rolling_l_weights(x2, rv2, window_months=12, leverage_cap=2.0)
    pd.testing.assert_series_equal(base["risky_weight"].iloc[:25], changed["risky_weight"].iloc[:25])


def test_volatility_target_uses_prior_month_rv():
    _, rv = _monthly(20)
    w = volatility_target_weights(rv, target_vol=0.12, leverage_cap=None)
    assert np.isnan(w.iloc[0])
    assert w.iloc[1] == pytest.approx(0.12 / np.sqrt(rv.iloc[0]))


def test_kan_zhou_estimation_risk_uses_prior_sample_only():
    x, rv = _monthly(30)
    w = kan_zhou_estimation_risk_weights(x, rv, window_months=12, risk_aversion=3, leverage_cap=None)
    assert w.iloc[:12].isna().all()
    x2 = x.copy()
    x2.iloc[20:] = 1.0
    w2 = kan_zhou_estimation_risk_weights(x2, rv, window_months=12, risk_aversion=3, leverage_cap=None)
    pd.testing.assert_series_equal(w.iloc[:20], w2.iloc[:20])


def test_portfolio_return_applies_weight_to_same_holding_month():
    x, _ = _monthly(10)
    w = pd.Series(0.5, index=x.index)
    got = portfolio_excess_returns(x, w)
    assert got.iloc[4] == pytest.approx(0.5 * x.iloc[4])

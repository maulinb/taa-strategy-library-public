import numpy as np
import pandas as pd

from research.sandbox.zakamulin_robust_moving_average import (
    ROBUST_DECAY,
    ZakamulinRobustMovingAverage,
    build_decision_weights,
    convex_ema_price_change_indicator,
    price_change_indicator,
)


def test_convex_ema_uses_current_and_prior_price_changes_with_paper_weights():
    idx = pd.date_range("2000-01-31", periods=6, freq="ME")
    prices = pd.Series([100, 101, 103, 102, 106, 107], index=idx, dtype=float)
    indicator = convex_ema_price_change_indicator(prices, window=3, decay=0.5)
    # At t=3, changes ordered latest-to-oldest are -1, +2, +1.
    expected = (1.0 * -1.0 + 0.5 * 2.0 + 0.25 * 1.0) / 1.75
    assert np.isclose(indicator.iloc[3], expected)
    assert indicator.iloc[:3].isna().all()


def test_paper_robust_decay_is_fixed_and_comparator_weights_are_distinct():
    idx = pd.date_range("2000-01-31", periods=15, freq="ME")
    prices = pd.Series(np.arange(100.0, 115.0), index=idx)
    robust = convex_ema_price_change_indicator(prices, 4, 0.87)
    equal = price_change_indicator(prices, 4, "equal")
    linear = price_change_indicator(prices, 4, "linear")
    assert robust.notna().sum() == len(prices) - 4
    assert equal.notna().sum() == len(prices) - 4
    assert linear.notna().sum() == len(prices) - 4
    assert ROBUST_DECAY == 0.87
    assert np.allclose(robust.dropna(), equal.dropna())
    assert np.allclose(linear.dropna(), equal.dropna())


def test_signal_is_causal_under_future_price_perturbation():
    idx = pd.date_range("2000-01-31", periods=30, freq="ME")
    rng = np.random.default_rng(2612307)
    prices = pd.Series(100 * np.cumprod(1 + rng.normal(0.005, 0.04, len(idx))), index=idx)
    original = convex_ema_price_change_indicator(prices, 12)
    cutoff = idx[19]
    changed = prices.copy()
    changed.loc[changed.index > cutoff] *= 1.7
    altered = convex_ema_price_change_indicator(changed, 12)
    pd.testing.assert_series_equal(original.loc[:cutoff], altered.loc[:cutoff])


def test_modes_create_long_cash_decision_weights_and_exactly_one_framework_lag(monkeypatch):
    idx = pd.date_range("2000-01-31", periods=40, freq="ME")
    prices = pd.Series(np.linspace(100, 140, len(idx)), index=idx)
    weights = build_decision_weights(prices, "zakamulin_2612307_robust_k12")
    assert weights.loc[idx[12]:, "MARKET"].notna().all()
    assert (weights.loc[idx[12]:, "MARKET"] == 1.0).all()
    assert (weights.loc[idx[12]:, "CASH"] == 0.0).all()

    market_total = pd.Series(0.01, index=idx)
    rf = pd.Series(0.001, index=idx)
    inputs = pd.DataFrame({"P": prices, "D": 1.0}, index=idx)
    monkeypatch.setattr(
        ZakamulinRobustMovingAverage,
        "load_monthly_inputs",
        staticmethod(lambda: (inputs, market_total, rf)),
    )
    algo = ZakamulinRobustMovingAverage(mode="zakamulin_2612307_robust_k12")
    assert "run" not in type(algo).__dict__
    result = algo.run(pd.DataFrame(), log_progress=False)
    decision_date = idx[12]
    execution_date = idx[13]
    assert np.isclose(result.B.loc[decision_date, "MARKET"], 1.0)
    assert np.isclose(result.r.loc[execution_date], 1.01)

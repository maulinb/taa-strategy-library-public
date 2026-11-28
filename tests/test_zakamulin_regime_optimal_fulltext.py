import numpy as np
import pandas as pd

from research.sandbox.zakamulin_regime_optimal_fulltext import (
    build_oos_decision_weights,
    estimate_regime_exposures,
    market_regimes,
    monthly_compound_daily,
)


def test_monthly_compounding_uses_actual_last_trading_day_labels():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.DataFrame({"A": [0.01, 0.02, -0.01, 0.03]}, index=idx)
    monthly = monthly_compound_daily(daily)
    assert list(monthly.index) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    assert np.isclose(monthly.iloc[0, 0], 1.01 * 1.02 - 1.0)
    assert np.isclose(monthly.iloc[1, 0], 0.99 * 1.03 - 1.0)


def test_monthly_compounding_rejects_incomplete_months():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.DataFrame({"A": [np.nan, 0.02, -0.01, 0.03]}, index=idx)
    monthly = monthly_compound_daily(daily)
    assert np.isnan(monthly.loc[pd.Timestamp("2020-01-31"), "A"])
    assert np.isclose(monthly.loc[pd.Timestamp("2020-02-28"), "A"], 0.99 * 1.03 - 1.0)


def test_two_and_four_state_regimes_use_only_trailing_market_data():
    idx = pd.date_range("2000-01-31", periods=16, freq="ME")
    r = pd.Series([0.01] * 12 + [-0.02, 0.01, -0.01, 0.02], index=idx)
    two = market_regimes(r, 2)
    four = market_regimes(r, 4)
    assert two.iloc[11:].notna().all()
    assert two.iloc[11] == 0  # positive trailing 12-month cumulative return
    assert four.iloc[12] == 1  # slow bull, fast negative: correction
    changed = r.copy()
    changed.iloc[-1] = -0.80
    pd.testing.assert_series_equal(two.iloc[:-1], market_regimes(changed, 2).iloc[:-1])
    pd.testing.assert_series_equal(four.iloc[:-1], market_regimes(changed, 4).iloc[:-1])


def test_optimal_exposure_uses_mean_over_second_moment_and_clips_short_at_minus_one():
    idx = pd.date_range("1960-01-31", periods=8, freq="ME")
    # Regime labels are observed at each date; return at t is conditioned on t-1.
    regimes = pd.Series([0, 0, 0, 1, 1, 1, 1, 1], index=idx, dtype=float)
    returns = pd.DataFrame(
        {"A": [0.0, 0.10, 0.20, 0.10, -0.10, -0.20, -0.10, -0.20]},
        index=idx,
    )
    exposure, counts = estimate_regime_exposures(returns, regimes, train_start=idx[1], train_end=idx[-1], n_regimes=2)
    # State 0: mean=.10, E[r^2]=.015 => score=6.6667.
    # State 1: mean=-.15, E[r^2]=.025 => score=-6; normalized and clipped.
    assert counts.loc["A", 0] == 3
    assert counts.loc["A", 1] == 4
    assert np.isclose(exposure.loc["A", 0], 1.0)
    assert np.isclose(exposure.loc["A", 1], -0.9)


def test_incomplete_industry_history_is_excluded_using_training_data_only():
    idx = pd.date_range("1960-01-31", periods=8, freq="ME")
    regimes = pd.Series([0, 0, 0, 1, 1, 1, 1, 1], index=idx, dtype=float)
    returns = pd.DataFrame(
        {
            "A": [0.0, 0.10, 0.20, 0.10, -0.10, -0.20, -0.10, -0.20],
            "B": [0.0, np.nan, np.nan, np.nan, 0.01, 0.02, 0.01, 0.02],
        },
        index=idx,
    )
    exposures, counts = estimate_regime_exposures(
        returns, regimes, train_start=idx[1], train_end=idx[-1], n_regimes=2
    )
    assert list(exposures.index) == ["A"]
    assert counts.loc["B", 0] == 0
    assert counts.loc["B", 1] == 4


def test_training_estimates_are_frozen_and_future_returns_do_not_leak():
    idx = pd.date_range("1960-01-31", periods=30, freq="ME")
    regimes = pd.Series(([0, 1] * 15), index=idx, dtype=float)
    values = np.where(regimes.to_numpy() == 0, 0.02, -0.01)
    returns = pd.DataFrame({"A": values}, index=idx)
    end = idx[19]
    original, _ = estimate_regime_exposures(returns, regimes, train_start=idx[1], train_end=end, n_regimes=2)
    changed = returns.copy()
    changed.loc[idx[20] :] = 0.5
    altered, _ = estimate_regime_exposures(changed, regimes, train_start=idx[1], train_end=end, n_regimes=2)
    pd.testing.assert_frame_equal(original, altered)


def test_oos_weights_start_on_training_end_decision_date_and_keep_cash_residual():
    idx = pd.date_range("1960-01-31", periods=24, freq="ME")
    idx = idx.to_list()
    idx[12] = pd.Timestamp("1961-01-30")
    idx = pd.DatetimeIndex(idx)
    regimes = pd.Series([np.nan] * 12 + [0.0, 1.0] * 6, index=idx)
    exposures = pd.DataFrame([[1.0, -1.0], [0.5, 0.0]], index=["A", "B"], columns=[0, 1])
    weights = build_oos_decision_weights(regimes, exposures, train_end="1961-01-31")
    assert weights.iloc[:12].isna().all().all()
    assert weights.loc[idx[12], "A"] == 0.5
    assert weights.loc[idx[12], "B"] == 0.25
    assert np.isclose(weights.loc[idx[12]].sum(), 1.0)
    assert np.isclose(weights.loc[idx[12], ["A", "B"]].abs().sum(), 0.75)
    assert weights.loc[idx[13], "A"] == -0.5

def test_monthly_compounding_rejects_incomplete_daily_months():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.DataFrame(
        {"A": [0.01, np.nan, 0.02, 0.03], "B": [0.02, 0.01, 0.01, 0.02]},
        index=idx,
    )
    monthly = monthly_compound_daily(daily)
    assert pd.isna(monthly.loc[pd.Timestamp("2020-01-31"), "A"])
    assert np.isclose(monthly.loc[pd.Timestamp("2020-01-31"), "B"], 1.02 * 1.01 - 1.0)
    assert np.isclose(monthly.loc[pd.Timestamp("2020-02-28"), "A"], 1.02 * 1.03 - 1.0)

    series = monthly_compound_daily(daily["A"])
    assert pd.isna(series.loc[pd.Timestamp("2020-01-31")])
    assert np.isclose(series.loc[pd.Timestamp("2020-02-28")], 1.02 * 1.03 - 1.0)


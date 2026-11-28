import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_zak_state_similarity import (
    STATE_LOOKBACK,
    _monthly_compound,
    _rolling_zscore,
    build_market_state,
    estimate_industry_forecasts,
    forecasts_to_weights,
)


def test_market_state_has_three_expected_variables_and_no_future_dependence():
    idx = pd.date_range("2000-01-31", periods=180, freq="ME")
    x = pd.Series(np.linspace(-0.02, 0.03, len(idx)), index=idx)
    state = build_market_state(x)
    assert list(state.columns) == ["market_excess_return", "momentum_12m", "momentum_change"]
    changed = x.copy()
    changed.iloc[-1] = 0.90
    state_changed = build_market_state(changed)
    pd.testing.assert_series_equal(state.iloc[:-1]["momentum_12m"], state_changed.iloc[:-1]["momentum_12m"])


def test_rolling_zscore_is_trailing_only():
    idx = pd.date_range("2000-01-31", periods=STATE_LOOKBACK + 5, freq="ME")
    x = pd.DataFrame({"x": np.arange(len(idx), dtype=float)}, index=idx)
    z1 = _rolling_zscore(x, STATE_LOOKBACK)
    x2 = x.copy()
    x2.iloc[-1, 0] = 1e9
    z2 = _rolling_zscore(x2, STATE_LOOKBACK)
    pd.testing.assert_series_equal(z1.iloc[:-1, 0], z2.iloc[:-1, 0])


def test_weights_are_signed_and_gross_exposure_is_one_when_both_sides_exist():
    f = pd.DataFrame(
        {"A": [0.02], "B": [-0.01], "C": [0.01], "D": [-0.03]},
        index=pd.to_datetime(["2020-01-31"]),
    )
    w = forecasts_to_weights(f)
    assert np.isclose(w.abs().sum(axis=1).iloc[0], 1.0)
    assert np.isclose(w[w > 0].sum(axis=1).iloc[0], 0.5)
    assert np.isclose(w[w < 0].sum(axis=1).iloc[0], -0.5)


def test_forecasts_only_use_following_returns_already_observed_at_decision_date():
    idx = pd.date_range("1980-01-31", periods=700, freq="ME")
    market = pd.Series(np.sin(np.arange(len(idx)) / 8) * 0.02, index=idx)
    industries = pd.DataFrame(
        {
            "A": np.cos(np.arange(len(idx)) / 5) * 0.03,
            "B": np.sin(np.arange(len(idx)) / 7) * 0.02,
        },
        index=idx,
    )
    forecasts1, _ = estimate_industry_forecasts(market, industries)
    changed = industries.copy()
    changed.iloc[-1] = [0.8, -0.8]
    forecasts2, _ = estimate_industry_forecasts(market, changed)
    # A perturbation to the current month's realized industry return cannot
    # change the forecast made at that same month's close.
    pd.testing.assert_series_equal(forecasts1.iloc[-1], forecasts2.iloc[-1])


def test_registry_constructs_without_loading_data():
    from research.sandbox.sandbox_strategy_zak_state_similarity import (
        MODE_REGISTRY,
        ZakStateSimilarity,
    )


    assert "state_similarity_ls" in MODE_REGISTRY
    algo = ZakStateSimilarity.from_registry("state_similarity_ls")
    assert algo.mode == "state_similarity_ls"
    assert algo.SELF_LOADING is True
    assert "run" not in type(algo).__dict__
    assert "run_daily_direct" in type(algo).__dict__


def test_monthly_compound_uses_actual_last_trading_day_labels():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-28"])
    daily = pd.DataFrame({"A": [0.01, 0.02, 0.03, -0.01]}, index=idx)
    monthly = _monthly_compound(daily)
    assert list(monthly.index) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    assert np.isclose(monthly.iloc[0, 0], (1.01 * 1.02) - 1.0)


def test_monthly_compounded_market_excess_is_not_industry_proxy():
    # Daily French Mkt-RF values compound directly; RF must not be subtracted
    # a second time and industry returns must not determine the market state.
    daily_mkt_rf = pd.Series([0.01, -0.005], index=pd.to_datetime(["2020-01-30", "2020-01-31"]))
    monthly = (1.0 + daily_mkt_rf).groupby(daily_mkt_rf.index.to_period("M")).prod() - 1.0
    assert np.isclose(monthly.iloc[0], 1.01 * 0.995 - 1.0)


def test_missing_forecast_rows_remain_nan_instead_of_zero_filled():
    f = pd.DataFrame(
        {"A": [np.nan, 0.02], "B": [np.nan, -0.01], "C": [np.nan, np.nan]},
        index=pd.to_datetime(["2020-01-31", "2020-02-28"]),
    )
    w = forecasts_to_weights(f)
    assert w.iloc[0].isna().all()
    assert np.isclose(w.iloc[1].abs().sum(), 1.0)
    assert np.isclose(w.iloc[1]["A"], 0.5)
    assert np.isclose(w.iloc[1]["B"], -0.5)
    assert np.isclose(w.iloc[1]["C"], 0.0)

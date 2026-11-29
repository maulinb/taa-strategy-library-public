import numpy as np
import pandas as pd

from research.sandbox.zakamulin_transaction_cost_trend import (
    apply_position_and_costs,
    build_price_index,
    performance_stats,
    run_backtest_grid,
    sma_crossover_position,
    sma_position,
)


def test_sma_crossover_matches_fast_minus_slow_price_averages():
    idx = pd.date_range("2020-01-01", periods=40, freq="B")
    price = pd.Series(np.linspace(100.0, 120.0, len(idx)), index=idx)
    signal = sma_crossover_position(price, fast=5, slow=25)
    expected = price.rolling(6).mean() > price.rolling(26).mean()
    pd.testing.assert_series_equal(
        signal.dropna(), expected.loc[signal.notna()].astype(float).rename("position_signal")
    )


def test_sma_25_is_close_price_above_trailing_average():
    idx = pd.date_range("2020-01-01", periods=35, freq="B")
    price = pd.Series(np.linspace(100.0, 110.0, len(idx)), index=idx)
    signal = sma_position(price, 25)
    assert signal.iloc[:25].isna().all()
    assert signal.iloc[25:].eq(1.0).all()


def test_execution_uses_prior_close_signal_and_charges_only_position_changes():
    idx = pd.date_range("2020-01-01", periods=5, freq="B")
    risky = pd.Series([0.01, 0.02, -0.01, 0.03, 0.01], index=idx)
    rf = pd.Series(0.001, index=idx)
    signal = pd.Series([1.0, 1.0, 0.0, 0.0, 1.0], index=idx)
    result = apply_position_and_costs(risky, rf, signal, one_way_cost=0.01)
    assert result["position"].tolist()[1:] == [1.0, 1.0, 0.0, 0.0]
    assert result["turnover"].tolist() == [0.0, 0.0, 0.0, 1.0, 0.0]
    expected = rf.iloc[3] - 0.01
    assert np.isclose(result["net_return"].iloc[3], expected)


def test_price_index_compounds_total_returns_without_lookahead():
    idx = pd.date_range("2020-01-01", periods=3, freq="B")
    r = pd.Series([0.10, -0.05, 0.02], index=idx)
    price = build_price_index(r)
    assert np.isclose(price.iloc[0], 1.10)
    assert np.isclose(price.iloc[1], 1.10 * 0.95)
    changed = r.copy()
    changed.iloc[2] += 0.5
    assert np.allclose(price.iloc[:2], build_price_index(changed).iloc[:2])


def test_backtest_grid_selects_only_allowed_fast_windows_and_reports_holdout():
    idx = pd.date_range("1980-01-01", "1990-12-31", freq="B")
    t = np.arange(len(idx), dtype=float)
    risky = pd.Series(0.0002 + 0.01 * np.sin(t / 17.0) + 0.004 * np.cos(t / 41.0), index=idx)
    rf = pd.Series(0.00005, index=idx)
    full, holdout = run_backtest_grid(risky, rf, costs=(0.0, 0.0025))
    assert 4 <= len(full) <= 6
    assert len(holdout) == 2
    selected = full.loc[full["strategy"].str.startswith("sma_crossover"), "selected_fast_window"]
    assert selected.isin(range(0, 14)).all()
    assert holdout["training_selected_fast_window"].isin(range(0, 14)).all()

    price = build_price_index(risky)
    for tau in (0.0, 0.0025):
        full_scores = {}
        training_scores = {}
        for fast in range(1, 14):
            result = apply_position_and_costs(risky, rf, sma_crossover_position(price, fast, 25), tau)
            full_scores[fast] = performance_stats(result["net_return"], rf)["excess_sharpe"]
            training = result.loc[:"1986-12-31", "net_return"]
            training_scores[fast] = performance_stats(training, rf.reindex(training.index))["excess_sharpe"]
        expected_full = max(full_scores, key=full_scores.get)
        expected_training = max(training_scores, key=training_scores.get)
        selected_row = full.loc[
            (full["cost"] == tau)
            & full["strategy"].isin(["sma_25", "sma_crossover_1_25", "sma_crossover_2_25",
                                     "sma_crossover_3_25", "sma_crossover_4_25",
                                     "sma_crossover_5_25", "sma_crossover_6_25",
                                     "sma_crossover_7_25", "sma_crossover_8_25",
                                     "sma_crossover_9_25", "sma_crossover_10_25",
                                     "sma_crossover_11_25", "sma_crossover_12_25",
                                     "sma_crossover_13_25"])
            & full["selection_sample"].eq("full_1952_2021")
        ]
        actual_full = int(selected_row["selected_fast_window"].dropna().iloc[0])
        actual_training = holdout.loc[holdout["cost"] == tau, "training_selected_fast_window"].iloc[0]
        assert actual_full == expected_full
        assert actual_training == expected_training


def test_performance_sharpe_uses_total_return_volatility():
    idx = pd.date_range("2020-01-01", periods=6, freq="B")
    returns = pd.Series([0.02, -0.01, 0.015, 0.005, -0.02, 0.01], index=idx)
    rf = pd.Series(0.001, index=idx)
    stats = performance_stats(returns, rf)
    expected = (returns.mean() - rf.mean()) * 252.0 / (returns.std(ddof=1) * np.sqrt(252.0))
    assert np.isclose(stats["excess_sharpe"], expected)
    assert np.isclose(stats["annualized_mean_return"], returns.mean() * 252.0)


def test_daily_return_moments_match_table_one_annualization():
    from research.sandbox.zakamulin_transaction_cost_trend import (
        _daily_return_moments_from_daily,
    )

    idx = pd.DatetimeIndex(
        [
            pd.Timestamp(year=2020, month=month, day=day)
            for month in range(1, 7)
            for day in (2, 3, 4, 5, 6)
        ]
    )
    values = pd.Series(np.linspace(-0.01, 0.02, len(idx)), index=idx)
    moments = _daily_return_moments_from_daily(values)
    assert moments["observations"] == len(values)
    assert moments["frequency"] == "daily"
    assert np.isclose(moments["annualized_mean_return"], values.mean() * 252.0)
    assert np.isclose(moments["annualized_volatility"], values.std(ddof=1) * np.sqrt(252.0))
    assert np.isclose(moments["skewness"], values.skew())
    assert np.isclose(moments["excess_kurtosis"], values.kurt())


def test_s_zero_crossover_is_exactly_the_25_return_sma():
    idx = pd.date_range("2020-01-01", periods=40, freq="B")
    price = pd.Series(np.linspace(100.0, 120.0, len(idx)), index=idx)
    pd.testing.assert_series_equal(
        sma_crossover_position(price, fast=0, slow=25),
        sma_position(price, window=25),
    )


def test_one_way_transaction_cost_is_subtracted_additively_on_reversal():
    idx = pd.date_range("2020-01-01", periods=3, freq="B")
    risky = pd.Series([0.01, 0.02, -0.01], index=idx)
    rf = pd.Series([0.001, 0.001, 0.001], index=idx)
    signal = pd.Series([1.0, 0.0, 0.0], index=idx)
    result = apply_position_and_costs(risky, rf, signal, one_way_cost=0.005)
    assert result["turnover"].tolist() == [0.0, 0.0, 1.0]
    assert np.isclose(result["net_return"].iloc[2], rf.iloc[2] - 0.005)

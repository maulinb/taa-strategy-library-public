import numpy as np
import pandas as pd

from research.sandbox.zakamulin_transaction_cost_trend import (
    apply_position_and_costs,
    build_price_index,
    performance_stats,
    run_backtest_grid,
    sma_crossover_position,
    sma_position,
    ar25_model,
    smac_return_weights,
    theoretical_smac_grid,
    theoretical_trend_metrics,
    optimize_theoretical_weights,
    _indicator_covariance_matrices,
)


def test_sma_crossover_matches_fast_minus_slow_price_averages():
    idx = pd.date_range("2020-01-01", periods=40, freq="B")
    price = pd.Series(np.linspace(100.0, 120.0, len(idx)), index=idx)
    signal = sma_crossover_position(price, fast=5, slow=25)
    expected = price.rolling(5).mean() > price.rolling(25).mean()
    pd.testing.assert_series_equal(
        signal.dropna(), expected.loc[signal.notna()].astype(float).rename("position_signal")
    )


def test_sma_25_is_close_price_above_trailing_average():
    idx = pd.date_range("2020-01-01", periods=35, freq="B")
    price = pd.Series(np.linspace(100.0, 110.0, len(idx)), index=idx)
    signal = sma_position(price, 25)
    assert signal.iloc[:24].isna().all()
    assert signal.iloc[24:].eq(1.0).all()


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
    assert len(full) == 6
    assert len(holdout) == 2
    selected = full.loc[full["strategy"].str.startswith("sma_crossover"), "selected_fast_window"]
    assert selected.isin(range(1, 14)).all()
    assert holdout["training_selected_fast_window"].isin(range(1, 14)).all()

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
        actual_full = full.loc[
            (full["cost"] == tau)
            & full["strategy"].str.startswith("sma_crossover"),
            "selected_fast_window",
        ].iloc[0]
        actual_training = holdout.loc[holdout["cost"] == tau, "training_selected_fast_window"].iloc[0]
        assert actual_full == expected_full
        assert actual_training == expected_training


def test_performance_sharpe_uses_total_return_volatility():
    idx = pd.date_range("2020-01-01", periods=6, freq="B")
    returns = pd.Series([0.02, -0.01, 0.015, 0.005, -0.02, 0.01], index=idx)
    rf = pd.Series(0.001, index=idx)
    stats = performance_stats(returns, rf)
    expected = (returns.mean() - rf.mean()) * 250.0 / (returns.std(ddof=1) * np.sqrt(250.0))
    assert np.isclose(stats["excess_sharpe"], expected)
    assert np.isclose(stats["annualized_mean_return"], returns.mean() * 250.0)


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
    assert np.isclose(moments["annualized_mean_return"], values.mean() * 250.0)
    assert np.isclose(moments["annualized_volatility"], values.std(ddof=1) * np.sqrt(250.0))
    assert np.isclose(moments["skewness"], values.skew())
    assert np.isclose(moments["excess_kurtosis"], values.kurt())


def test_smac_1_25_is_the_25_day_sma_and_smac_7_25_peaks_at_lag_six():
    baseline = smac_return_weights(fast=1, slow=25)
    lags = np.arange(24, dtype=float)
    expected = (24.0 - lags) / 25.0
    expected /= expected.sum()
    assert np.allclose(baseline, expected)
    crossover = smac_return_weights(fast=7, slow=25)
    assert int(np.argmax(crossover)) == 6

    idx = pd.date_range("2020-01-01", periods=50, freq="B")
    price = pd.Series(np.linspace(100.0, 120.0, len(idx)), index=idx)
    pd.testing.assert_series_equal(
        sma_position(price, window=25),
        sma_crossover_position(price, fast=1, slow=25),
    )


def test_one_way_transaction_cost_is_subtracted_additively_on_reversal():
    idx = pd.date_range("2020-01-01", periods=3, freq="B")
    risky = pd.Series([0.01, 0.02, -0.01], index=idx)
    rf = pd.Series([0.001, 0.001, 0.001], index=idx)
    signal = pd.Series([1.0, 0.0, 0.0], index=idx)
    result = apply_position_and_costs(risky, rf, signal, one_way_cost=0.005)
    assert result["turnover"].tolist() == [0.0, 0.0, 1.0]
    assert np.isclose(result["net_return"].iloc[2], rf.iloc[2] - 0.005)


def test_ar25_model_uses_paper_linear_coefficients_and_trend_strength():
    phi, acf = ar25_model(kappa=0.35, order=25)
    assert len(phi) == 25
    assert len(acf) == 26
    assert np.isclose(phi.sum(), 0.35)
    assert np.all(phi > 0.0)
    assert np.all(np.diff(phi) < 0.0)
    assert np.isclose(acf[0], 1.0)


def test_sine_weights_are_analytical_minimum_cost_solution_for_iid_returns():
    n = 25
    acf = np.r_[1.0, np.zeros(n)]
    p_nn, q_nn, _ = _indicator_covariance_matrices(acf, n, n)
    weights = np.sin(np.pi * np.arange(1, n + 1) / (n + 1))
    weights /= weights.sum()
    gamma = float(weights @ q_nn @ weights / (weights @ p_nn @ weights))
    assert np.isclose(gamma, np.cos(np.pi / (n + 1)), atol=1e-10)


def test_smac_return_weights_match_paper_return_weight_equation():
    weights = smac_return_weights(fast=7, slow=25)
    lags = np.arange(24, dtype=float)
    expected = (24.0 - lags) / 25.0
    expected[:6] -= (6.0 - lags[:6]) / 7.0
    expected /= expected.sum()
    assert np.allclose(weights, expected)
    assert np.isclose(weights.sum(), 1.0)


def test_theoretical_cost_metrics_include_reversal_probability_and_cost_variance():
    phi, acf = ar25_model()
    weights = phi / phi.sum()
    no_cost = theoretical_trend_metrics(weights, phi, acf, tau=0.0)
    with_cost = theoretical_trend_metrics(weights, phi, acf, tau=0.0025)
    expected_p = 0.5 - np.arcsin(no_cost["indicator_autocorrelation"]) / np.pi
    assert np.isclose(no_cost["reversal_probability"], expected_p)
    assert np.isclose(with_cost["expected_cost_annualized"], 0.0025 * expected_p * 250.0)
    assert with_cost["sharpe_after_cost"] < no_cost["sharpe_after_cost"]


def test_theoretical_smac_search_reports_one_selected_fast_window_per_cost():
    grid = theoretical_smac_grid(costs=(0.0, 0.0025, 0.01))
    assert set(grid["fast_price_window"]) == set(range(1, 14))
    selected = grid.loc[grid["is_optimal"]].groupby("cost").size()
    assert selected.eq(1).all()


def test_direct_optimizer_reproduces_paper_weight_shape_as_costs_rise():
    expected_peak_lags = {0.0: 0, 0.0025: 6, 0.01: 9}
    for tau, expected_peak in expected_peak_lags.items():
        weights, metrics = optimize_theoretical_weights(tau, objective="sharpe")
        assert len(weights) == 25
        assert np.isclose(weights.sum(), 1.0, atol=1e-8)
        assert np.isfinite(weights).all()
        assert (weights > 0.0).all()
        assert int(np.argmax(weights)) == expected_peak
        assert np.isfinite(metrics["sharpe_after_cost"])



def test_fiz_archive_builder_keeps_value_and_equal_weighted_lo20_separate():
    import io
    import zipfile

    from data.pull_french_4282126_fiz import build_panels

    size_text = """Average Value Weighted Returns -- Daily
,Lo 20,Qnt 2,Qnt 3,Qnt 4,Hi 20
19520102,1,2,3,4,5
19520103,-99.99,2,3,4,5

Average Equal Weighted Returns -- Daily
,Lo 20,Qnt 2,Qnt 3,Qnt 4,Hi 20
19520102,6,7,8,9,10
19520103,11,12,13,14,15
"""
    factors_text = """,Mkt-RF,SMB,HML,RF
19520102,0.1,0.2,0.3,0.01
19520103,0.2,0.3,0.4,0.02
"""

    def archive_bytes(filename, text):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(filename, text)
        return buffer.getvalue()

    vw, ew, rf = build_panels(
        archive_bytes("size.csv", size_text),
        archive_bytes("factors.csv", factors_text),
    )
    assert vw.columns.tolist() == ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]
    assert ew.columns.tolist() == vw.columns.tolist()
    assert np.isclose(vw.loc["1952-01-02", "Lo 20"], 1.0)
    assert np.isnan(vw.loc["1952-01-03", "Lo 20"])
    assert np.isclose(ew.loc["1952-01-02", "Lo 20"], 6.0)
    assert np.isclose(rf.loc["1952-01-02", "RF"], 0.01)
    assert np.isclose(rf.loc["1952-01-03", "RF"], 0.02)

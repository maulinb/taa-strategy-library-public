import numpy as np
import pandas as pd

from research.sandbox.zakamulin_two_state_optimal_trend import (
    PAPER_EMPIRICAL_NB4_PARAMETERS,
    RegimeParameters,
    build_empirical_nb4_weights,
    jobson_korkie_memmel_test,
    run_us_paper_nb4_sharpe_tests,
    expanded_state_transition_matrix,
    macro_transition_probabilities,
    regime_return_autocorrelations,
    stationary_distribution,
    trend_following_performance,
    yule_walker_ar_coefficients,
    monthly_performance_stats,
    fit_negative_binomial_durations,
    pagan_sossounov_turning_points,
    _phase_amplitude_exceeds_threshold,
    estimate_pagan_sossounov_calibration,
)


def test_monthly_weight_rule_does_not_treat_missing_months_as_zero_returns():
    from research.sandbox.zakamulin_two_state_optimal_trend import apply_monthly_weight_rule

    idx = pd.date_range("1914-06-30", periods=10, freq="ME")
    market = pd.Series([0.02, 0.03, np.nan, np.nan, np.nan, np.nan, 0.04, 0.05, 0.01, 0.02], index=idx)
    rf = pd.Series(0.001, index=idx)
    result = apply_monthly_weight_rule(market, rf, np.array([0.5, 0.3, 0.2]))
    assert result.loc[idx[5:8]].isna().all()
    assert np.isfinite(result.loc[idx[9]])


def test_nb_two_substate_transition_matrix_matches_paper_topology():
    p = expanded_state_transition_matrix(
        q=2, s=2, mean_bull_duration=28.0, mean_bear_duration=14.0
    )
    alpha = 1.0 / 28.0
    beta = 1.0 / 14.0
    expected = np.array(
        [
            [1 - 2 * alpha, 2 * alpha, 0, 0],
            [0, 1 - 2 * alpha, 2 * alpha, 0],
            [0, 0, 1 - 2 * beta, 2 * beta],
            [2 * beta, 0, 0, 1 - 2 * beta],
        ]
    )
    np.testing.assert_allclose(p, expected)
    np.testing.assert_allclose(p.sum(axis=1), 1.0)


def test_expanded_state_nb_duration_means_match_input():
    for q in (1, 2, 3, 4):
        p = expanded_state_transition_matrix(q, q, 28.0, 14.0)
        stationary = stationary_distribution(p)
        assert np.isclose(stationary[:q].sum(), 2.0 / 3.0)
        assert np.isclose(stationary[q:].sum(), 1.0 / 3.0)
        p_ab, p_ba = macro_transition_probabilities(p, q, q, lag=1)
        assert np.isclose(1.0 / p_ab, 28.0)
        assert np.isclose(1.0 / p_ba, 14.0)


def test_nb1_autocorrelation_matches_closed_form_markov_solution():
    params = RegimeParameters()
    rho, p = regime_return_autocorrelations(1, 1, n_lags=20, parameters=params)
    pi_a = 2.0 / 3.0
    pi_b = 1.0 / 3.0
    mu_a = params.annual_bull_mean / 12.0
    mu_b = params.annual_bear_mean / 12.0
    sigma_state2 = (params.annual_state_volatility / np.sqrt(12.0)) ** 2
    variance = pi_a * sigma_state2 + pi_b * sigma_state2 + pi_a * pi_b * (mu_a - mu_b) ** 2
    c = pi_a * pi_b * (mu_a - mu_b) ** 2 / variance
    delta = 1.0 - 1.0 / 28.0 - 1.0 / 14.0
    expected = np.array([1.0] + [c * delta**k for k in range(1, 21)])
    np.testing.assert_allclose(rho, expected, rtol=1e-9, atol=1e-10)
    assert p.shape == (2, 2)


def test_yule_walker_recovers_ar1_coefficient():
    rho = np.array([1.0, 0.5, 0.25, 0.125])
    phi = yule_walker_ar_coefficients(rho, order=1)
    assert np.isclose(phi[0], 0.5)


def test_paper_closed_form_performance_uses_finite_weighted_moments():
    rho, _ = regime_return_autocorrelations(4, 4, n_lags=30)
    phi = yule_walker_ar_coefficients(rho, order=30)
    weights = phi / phi.sum()
    result = trend_following_performance(weights, phi, rho)
    assert np.isfinite(result["sharpe"])
    assert np.isfinite(result["alpha"])
    assert -1.0 <= result["indicator_correlation"] <= 1.0



def test_sample_autocorrelation_does_not_bridge_missing_calendar_months():
    import pandas as pd

    from research.sandbox.zakamulin_two_state_optimal_trend import sample_autocorrelations

    idx = pd.date_range("2000-01-31", periods=8, freq="ME")
    values = pd.Series([1.0, 2.0, 3.0, np.nan, 100.0, 101.0, 102.0, 103.0], index=idx)
    rho = sample_autocorrelations(values, n_lags=2)
    without_gap = values.dropna()
    naive_lag1 = np.corrcoef(without_gap.iloc[1:], without_gap.iloc[:-1])[0, 1]
    assert np.isfinite(rho[1])
    assert not np.isclose(rho[1], naive_lag1)


def test_empirical_optimizer_respects_sum_to_one_constraint():
    import pandas as pd

    from research.sandbox.zakamulin_two_state_optimal_trend import (
        optimize_empirical_trend_weights,
    )

    idx = pd.date_range("1880-01-31", periods=600, freq="ME")
    t = np.arange(len(idx), dtype=float)
    returns = pd.Series(0.006 + 0.025 * np.sin(t / 9.0) + 0.008 * np.cos(t / 23.0), index=idx)
    rf = pd.Series(0.002, index=idx)
    weights, phi, rho, stats = optimize_empirical_trend_weights(
        returns, rf, n_lags=10, objective="sharpe"
    )
    assert len(weights) == 10
    assert len(phi) == 10
    assert len(rho) == 11
    assert np.isclose(weights.sum(), 1.0, atol=1e-6)
    assert np.isfinite(stats["sharpe"])


def test_monthly_weight_rule_applies_signal_to_following_month():
    import pandas as pd

    from research.sandbox.zakamulin_two_state_optimal_trend import apply_monthly_weight_rule

    idx = pd.date_range("2000-01-31", periods=5, freq="ME")
    returns = pd.Series([0.1, 0.1, -0.1, 0.1, -0.1], index=idx)
    rf = pd.Series(0.0, index=idx)
    weights = np.array([1.0])
    result = apply_monthly_weight_rule(returns, rf, weights)
    assert np.isnan(result.iloc[0])
    assert np.isclose(result.iloc[1], 0.1)
    assert np.isclose(result.iloc[2], -0.1)
    assert np.isclose(result.iloc[3], 0.0)


def test_paper_empirical_nb4_parameters_reproduce_table_three_transition_probabilities():
    params = PAPER_EMPIRICAL_NB4_PARAMETERS
    assert np.isclose(4.0 / params.mean_bull_duration_months, 0.143)
    assert np.isclose(4.0 / params.mean_bear_duration_months, 0.192)
    assert np.isclose(params.annual_bull_mean, 0.2511)
    assert np.isclose(params.annual_bear_mean, -0.2400)


def test_empirical_nb4_uses_first_30_model_implied_ar_weights():
    weights, phi, rho, stats = build_empirical_nb4_weights(ar_order=100, n_weights=30)
    assert len(weights) == 30
    assert len(phi) == 100
    assert len(rho) == 101
    assert np.isclose(weights.sum(), 1.0, atol=1e-10)
    assert np.allclose(weights, phi[:30] / phi[:30].sum())
    assert np.isfinite(weights).all()
    assert np.isfinite(stats["sharpe"])
    assert np.isfinite(stats["alpha"])


def test_empirical_nb4_preserves_table_two_state_specific_volatilities():
    params = PAPER_EMPIRICAL_NB4_PARAMETERS
    assert np.isclose(params.annual_bull_volatility, 0.1627)
    assert np.isclose(params.annual_bear_volatility, 0.1786)
    rho_heteroskedastic, _ = regime_return_autocorrelations(4, 4, 30, params)
    common = RegimeParameters(
        annual_bull_mean=params.annual_bull_mean,
        annual_bear_mean=params.annual_bear_mean,
        annual_state_volatility=(0.1627 + 0.1786) / 2.0,
        annual_risk_free=params.annual_risk_free,
        mean_bull_duration_months=params.mean_bull_duration_months,
        mean_bear_duration_months=params.mean_bear_duration_months,
    )
    rho_common, _ = regime_return_autocorrelations(4, 4, 30, common)
    assert not np.allclose(rho_heteroskedastic[1:], rho_common[1:])


def test_paper_sharpe_denominator_is_total_strategy_volatility():
    idx = pd.date_range("2020-01-31", periods=36, freq="ME")
    returns = pd.Series(
        0.01 + 0.03 * np.sin(np.arange(36) / 2.0), index=idx
    )
    rf = pd.Series(np.linspace(0.001, 0.006, 36), index=idx)
    stats = monthly_performance_stats(returns, rf)
    expected = (returns.mean() - rf.mean()) * 12.0 / (
        returns.std(ddof=1) * np.sqrt(12.0)
    )
    assert np.isclose(stats["excess_sharpe"], expected)


def test_jobson_korkie_memmel_test_reports_one_sided_superiority():
    index = pd.date_range("2000-01-31", periods=120, freq="ME")
    rng = np.random.default_rng(4217513)
    benchmark = pd.Series(rng.normal(0.006, 0.04, len(index)), index=index)
    strategy = benchmark + 0.002 + rng.normal(0.0, 0.005, len(index))
    risk_free = pd.Series(0.001, index=index)
    result = jobson_korkie_memmel_test(strategy, benchmark, risk_free)
    assert result["observations"] == 120
    assert result["z_statistic"] > 0.0
    assert result["one_sided_p_value"] < 0.5


def test_us_paper_sharpe_test_table_has_the_six_paper_comparisons():
    index = pd.date_range("2000-01-31", periods=120, freq="ME")
    rng = np.random.default_rng(4217514)
    benchmark = pd.Series(rng.normal(0.006, 0.04, len(index)), index=index)
    returns = pd.DataFrame(
        {
            "buy_hold": benchmark,
            "10_month_SMA": benchmark + rng.normal(0.0002, 0.005, len(index)),
            "12_month_momentum": benchmark + rng.normal(0.0001, 0.006, len(index)),
            "NB4_optimal": benchmark + 0.001 + rng.normal(0.0, 0.004, len(index)),
        },
        index=index,
    )
    rf = pd.Series(0.001, index=index)
    table = run_us_paper_nb4_sharpe_tests(returns, rf)
    assert len(table) == 6
    assert table["observations"].eq(120).all()
    assert table["one_sided_p_value"].between(0.0, 1.0).all()


def test_nb4_transition_matrix_uses_paper_phase_self_and_advance_probabilities():
    bull_success = 0.143
    bear_success = 0.192
    parameters = RegimeParameters(
        mean_bull_duration_months=4.0 / bull_success,
        mean_bear_duration_months=4.0 / bear_success,
    )
    transition = expanded_state_transition_matrix(
        q=4,
        s=4,
        mean_bull_duration=parameters.mean_bull_duration_months,
        mean_bear_duration=parameters.mean_bear_duration_months,
    )
    assert transition.shape == (8, 8)
    for i in range(4):
        assert np.isclose(transition[i, i], 1.0 - bull_success)
        assert np.isclose(transition[i, i + 1], bull_success)
    for j in range(4):
        row = 4 + j
        next_state = row + 1 if j < 3 else 0
        assert np.isclose(transition[row, row], 1.0 - bear_success)
        assert np.isclose(transition[row, next_state], bear_success)
    assert np.allclose(transition.sum(axis=1), 1.0)


def test_pagan_sossounov_turns_alternate_and_obey_phase_cycle_filters():
    idx = pd.date_range("1875-01-31", periods=240, freq="ME")
    t = np.arange(len(idx), dtype=float)
    price = pd.Series(np.exp(0.0005 * t + 0.08 * np.sin(2.0 * np.pi * t / 24.0)), index=idx)
    turns = pagan_sossounov_turning_points(price)
    assert len(turns) >= 10
    assert turns["turn"].ne(turns["turn"].shift()).iloc[1:].all()
    assert turns["position"].iloc[0] >= 6
    assert turns["position"].iloc[-1] < len(price) - 6
    positions = turns["position"].to_numpy()
    assert np.all(np.diff(positions) >= 4)
    assert np.all(np.diff(positions[::2]) >= 16)
    assert np.all(np.diff(positions[1::2]) >= 16)


def test_negative_binomial_duration_mle_profiles_success_probability():
    durations = np.array([4, 5, 6, 7, 8, 9])
    fits = fit_negative_binomial_durations(durations)
    assert set(fits["q"]) == set(range(1, 7))
    assert np.allclose(fits["p"], fits["q"] / (fits["q"] + durations.mean()))
    assert np.allclose(fits["mean_duration_implied"], durations.mean())
    assert np.allclose(fits["markov_mean_duration"], fits["q"] / fits["p"])
    assert fits["is_best"].sum() == 1


def test_pagan_sossounov_calibration_does_not_bridge_missing_months():
    idx1 = pd.date_range("1875-01-31", periods=240, freq="ME")
    idx2 = pd.date_range("1895-07-31", periods=240, freq="ME")
    def make_returns(index):
        t = np.arange(len(index), dtype=float)
        price = np.exp(0.0005 * t + 0.08 * np.sin(2.0 * np.pi * t / 24.0))
        return pd.Series(price, index=index).pct_change()
    panel = pd.DataFrame(
        {
            "market_return": pd.concat([make_returns(idx1), make_returns(idx2)])
        }
    )
    summary, nb_fits = estimate_pagan_sossounov_calibration(
        panel, start="1875-01-31", end="1915-12-31"
    )
    assert set(summary["state"]) == {"bull", "bear"}
    assert summary["number_of_states"].gt(0).all()
    assert set(nb_fits["state"]) == {"bull", "bear"}


def test_pagan_sossounov_calibration_uses_supplied_price_only_index():
    idx = pd.date_range("1875-01-31", periods=360, freq="ME")
    t = np.arange(len(idx), dtype=float)
    market_returns = pd.Series(
        0.004 + 0.025 * np.sin(2.0 * np.pi * t / 36.0), index=idx
    )
    panel = pd.DataFrame({
        "market_return": market_returns,
        "risk_free_return": pd.Series(0.001, index=idx),
    })
    # Deliberately different price-only cycle: the dating algorithm must use
    # this input, not reconstruct its extrema from dividend-reinvested returns.
    price_index = pd.Series(
        np.exp(0.0002 * t + 0.10 * np.sin(2.0 * np.pi * t / 24.0)), index=idx
    )
    summary, _ = estimate_pagan_sossounov_calibration(
        panel, start=str(idx[0].date()), end=str(idx[-1].date()),
        price_index=price_index,
    )
    expected_turns = pagan_sossounov_turning_points(price_index)
    expected_durations = np.diff(expected_turns["position"].to_numpy())
    assert summary["dating_price_source"].eq(
        "user-supplied price-only index proxy"
    ).all()
    assert summary["number_of_states"].sum() == len(expected_durations)
    assert summary["mean_duration"].notna().all()
    assert summary["price_only_observed_return_months"].gt(0).all()
    assert np.allclose(
        summary["excess_annualized_mean_return"],
        summary["annualized_mean_return"] - 0.012,
    )
    assert np.allclose(
        summary["excess_annualized_volatility"],
        summary["annualized_volatility"],
    )


def test_price_only_dating_keeps_phase_ids_unique_across_return_panel_gaps():
    idx = pd.date_range("1875-01-31", periods=360, freq="ME")
    t = np.arange(len(idx), dtype=float)
    price_index = pd.Series(
        np.exp(0.0002 * t + 0.10 * np.sin(2.0 * np.pi * t / 24.0)), index=idx
    )
    market_returns = pd.Series(
        0.004 + 0.025 * np.sin(2.0 * np.pi * t / 36.0), index=idx
    )
    market_returns.iloc[170:178] = np.nan
    panel = pd.DataFrame({"market_return": market_returns})
    summary, _ = estimate_pagan_sossounov_calibration(
        panel, start=str(idx[0].date()), end=str(idx[-1].date()),
        price_index=price_index,
    )
    # Turning points are dated once on the continuous price series; a missing
    # return interval must not split or re-date that price history.
    expected_turns = pagan_sossounov_turning_points(price_index)
    expected_phase_count = max(0, len(expected_turns) - 1)
    assert int(summary["number_of_states"].sum()) == expected_phase_count
    assert summary["observed_return_months"].sum() < len(price_index)


def test_pagan_sossounov_short_phase_exception_uses_total_phase_amplitude():
    # A +25% interim jump followed by a reversal leaves only a +10% net
    # turning-point-to-turning-point move; it must not trigger the exception.
    intraphase_spike = np.log(np.array([100.0, 125.0, 110.0]))
    assert not _phase_amplitude_exceeds_threshold(
        intraphase_spike, 0, 2, 0.20
    )
    # A 25% total move between the two turns does trigger the exception.
    large_phase = np.log(np.array([100.0, 110.0, 125.0]))
    assert _phase_amplitude_exceeds_threshold(large_phase, 0, 2, 0.20)


def test_4217513_nb_duration_fit_uses_full_price_history_not_table2_window():
    full_idx = pd.date_range("1870-01-31", periods=1320, freq="ME")
    t = np.arange(len(full_idx), dtype=float)
    price_index = pd.Series(
        np.exp(0.0002 * t + 0.10 * np.sin(2.0 * np.pi * t / 24.0)),
        index=full_idx,
    )
    panel_index = full_idx[(full_idx >= "1875-01-31") & (full_idx <= "1974-12-31")]
    panel_t = np.arange(len(panel_index), dtype=float)
    panel = pd.DataFrame(
        {"market_return": 0.004 + 0.025 * np.sin(2.0 * np.pi * panel_t / 36.0)},
        index=panel_index,
    )
    summary, nb_fits = estimate_pagan_sossounov_calibration(
        panel, start="1875-01-31", end="1974-12-31", price_index=price_index
    )
    full_scope = nb_fits.loc[
        nb_fits["nb_fit_scope"].eq("full_price_history_1835_1997")
    ]
    table2_scope = nb_fits.loc[
        nb_fits["nb_fit_scope"].eq("table2_1875_1974")
    ]
    assert summary["number_of_states"].max() < full_scope["nb_fit_number_of_states"].min()
    assert pd.to_datetime(full_scope["nb_fit_scope_start"]).min() < pd.Timestamp("1875-01-31")
    assert pd.to_datetime(full_scope["nb_fit_scope_end"]).max() > pd.Timestamp("1974-12-31")
    assert set(table2_scope["nb_fit_number_of_states"]) == set(
        summary["number_of_states"]
    )

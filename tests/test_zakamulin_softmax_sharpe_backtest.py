import numpy as np
import pandas as pd

from research.sandbox.run_zakamulin_softmax_sharpe_replication import (
    STRATEGIES,
    backtest_dataset,
    build_all_decision_weights,
    build_softmax_decision_weights,
    backtest_softmax_calibration,
    global_superiority_bootstrap,
    stationary_bootstrap_indices,
    one_way_turnover_for_next_month,
)


def _synthetic_monthly_data():
    index = pd.date_range("1972-01-31", periods=48, freq="ME")
    rng = np.random.default_rng(5539560)
    market = pd.Series(rng.normal(0.006, 0.035, len(index)), index=index)
    noise = rng.normal(0.0, 0.012, (len(index), 4))
    excess = pd.DataFrame(
        {
            "A": 0.003 + 0.9 * market.to_numpy() + noise[:, 0],
            "B": 0.002 + 0.7 * market.to_numpy() + noise[:, 1],
            "C": 0.004 + 1.1 * market.to_numpy() + noise[:, 2],
            "D": 0.001 + 0.5 * market.to_numpy() + noise[:, 3],
        },
        index=index,
    )
    risk_free = pd.Series(0.001, index=index)
    return excess, market, risk_free


def test_all_eight_rolling_allocators_are_long_only_and_fully_invested():
    excess, market, _ = _synthetic_monthly_data()
    weights = build_all_decision_weights(excess, market, window=12)
    assert set(weights) == set(STRATEGIES)
    for name, frame in weights.items():
        valid = frame.dropna()
        assert len(valid) == len(excess) - 11
        assert np.all(valid.to_numpy() >= -1e-9), name
        assert np.allclose(valid.sum(axis=1), 1.0, atol=1e-7), name


def test_future_returns_do_not_change_prior_softmax_or_benchmark_decisions():
    excess, market, _ = _synthetic_monthly_data()
    original = build_all_decision_weights(excess, market, window=12)
    cutoff = excess.index[30]
    changed_excess = excess.copy()
    changed_market = market.copy()
    # Perturb the future without making the synthetic RRT benchmark
    # undefined in transition windows (all estimated market betas <= 0).
    changed_excess.loc[cutoff:] = changed_excess.loc[cutoff:] + 0.001
    changed_market.loc[cutoff:] = changed_market.loc[cutoff:] - 0.001
    changed = build_all_decision_weights(changed_excess, changed_market, window=12)
    for name in STRATEGIES:
        pd.testing.assert_frame_equal(
            original[name].loc[: excess.index[29]],
            changed[name].loc[: excess.index[29]],
        )


def test_full_backtest_applies_decisions_one_month_later_and_reports_oos():
    excess, market, risk_free = _synthetic_monthly_data()
    total = excess.add(risk_free, axis=0)
    results, decisions = backtest_dataset(
        total,
        risk_free,
        market,
        dataset_key="synthetic",
        window=12,
        theta=15.0,
    )
    assert set(results["strategy"]) == set(STRATEGIES)
    assert results.loc[results["strategy"].eq("Softmax"), "theta"].eq(15.0).all()
    assert results["observations"].eq(30).all()
    assert np.isfinite(results["annualized_sharpe"]).all()
    naive_turnover = results.loc[results["strategy"] == "Naive", "average_monthly_one_way_turnover_pct"].iloc[0]
    assert naive_turnover > 0.0
    assert all(frame.loc["1973-06-30"].notna().all() for frame in decisions.values())


def test_turnover_uses_drifted_holdings_and_is_aligned_to_next_month():
    index = pd.date_range("2020-01-31", periods=3, freq="ME")
    decisions = pd.DataFrame({"A": [0.5, 0.5, 0.5], "B": [0.5, 0.5, 0.5]}, index=index)
    returns = pd.DataFrame({"A": [0.0, 0.10, 0.0], "B": [0.0, -0.10, 0.0]}, index=index)
    turnover = one_way_turnover_for_next_month(decisions, returns)
    assert np.isnan(turnover.iloc[1])
    assert np.isclose(turnover.iloc[2], 0.05)


def test_theta_override_changes_softmax_concentration_without_lookahead():
    excess, _, _ = _synthetic_monthly_data()
    low = build_softmax_decision_weights(excess, window=12, theta=1.0)
    high = build_softmax_decision_weights(excess, window=12, theta=110.0)
    first_valid = excess.index[11]
    assert np.isclose(low.loc[first_valid].sum(), 1.0)
    assert np.isclose(high.loc[first_valid].sum(), 1.0)
    assert high.loc[first_valid].max() > low.loc[first_valid].max()

    cutoff = excess.index[30]
    altered = excess.copy()
    altered.loc[cutoff:] = altered.loc[cutoff:] + 0.25
    changed = build_softmax_decision_weights(altered, window=12, theta=25.0)
    original = build_softmax_decision_weights(excess, window=12, theta=25.0)
    pd.testing.assert_frame_equal(original.loc[: excess.index[29]], changed.loc[: excess.index[29]])


def test_pre_1963_theta_calibration_uses_only_requested_evaluation_window():
    excess, _, risk_free = _synthetic_monthly_data()
    total = excess.add(risk_free, axis=0)
    metrics = backtest_softmax_calibration(
        total,
        risk_free,
        theta=25.0,
        window=12,
        evaluation_start="1973-01-31",
        evaluation_end="1974-12-31",
    )
    assert metrics["observations"] == 24
    assert np.isfinite(metrics["annualized_sharpe"])
    assert np.isfinite(metrics["average_monthly_one_way_turnover_pct"])


def test_stationary_bootstrap_is_reproducible_and_circular():
    first = stationary_bootstrap_indices(120, 9, np.random.default_rng(5539560))
    second = stationary_bootstrap_indices(120, 9, np.random.default_rng(5539560))
    assert np.array_equal(first, second)
    assert first.shape == (120,)
    assert first.min() >= 0
    assert first.max() < 120


def test_global_superiority_bootstrap_uses_aligned_multidataset_returns():
    index = pd.date_range("1973-07-31", periods=120, freq="ME")
    rng = np.random.default_rng(5539561)
    datasets = {}
    for dataset in ("size", "book_to_market", "size_beme"):
        common = rng.normal(0.004, 0.025, len(index))
        frame = pd.DataFrame(index=index)
        frame["Softmax"] = common + 0.002 + rng.normal(0.0, 0.004, len(index))
        for name in STRATEGIES[1:]:
            frame[name] = common + rng.normal(0.0, 0.004, len(index))
        datasets[dataset] = frame
    result = global_superiority_bootstrap(
        datasets,
        average_block_length=8,
        replicates=100,
        seed=5539562,
    )
    assert result["benchmark"].tolist() == list(STRATEGIES[1:])
    assert result["datasets"].eq(3).all()
    assert result["observations"].eq(120).all()
    assert result["p_value_one_sided_recentered"].between(0.0, 1.0).all()

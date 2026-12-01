import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_mv_vs_1n import (
    annualized_sharpe,
    global_median_sharpe_bootstrap,
    industry_hhi_from_firm_size,
    jobson_korkie_memmel_test,
    kan_zhou_adjusted_theta2,
    mean_variance_weights,
    one_over_n_weights,
    run_rolling_oos,
    stationary_bootstrap_indices,
)


def test_kan_zhou_adjusted_theta2_reference_values_and_zero_limit():
    assert kan_zhou_adjusted_theta2(0.0, 25, 120) == 0.0
    assert np.isclose(kan_zhou_adjusted_theta2(0.1, 25, 120), 0.0085865719919)
    assert np.isclose(kan_zhou_adjusted_theta2(1.0, 25, 120), 0.566667445448)


def test_kan_zhou_adjusted_theta2_requires_sample_size_above_dimension():
    with pytest.raises(ValueError, match="n_obs > n_assets"):
        kan_zhou_adjusted_theta2(0.2, 32, 36)
    with pytest.raises(ValueError, match="finite and nonnegative"):
        kan_zhou_adjusted_theta2(-0.1, 5, 40)


def test_mv_and_scaled_one_over_n_weights_are_finite_and_unconstrained():
    rng = np.random.default_rng(5527080)
    factor = rng.normal(size=(5, 5))
    covariance = factor @ factor.T / 100.0
    values = rng.multivariate_normal(np.array([0.006, 0.005, 0.004, 0.003, 0.002]), covariance, size=120)
    mv = mean_variance_weights(values)
    one_n = one_over_n_weights(values)
    assert mv.weights.shape == (5,)
    assert one_n.shape == (5,)
    assert np.isfinite(mv.weights).all()
    assert np.isfinite(one_n).all()
    assert 0.0 <= mv.shrinkage_factor <= 1.0
    assert mv.c3 > 0.0
    assert np.allclose(one_n, np.repeat(one_n[0], 5))


def test_mv_rejects_singular_covariance_without_hidden_regularization():
    values = np.column_stack([np.arange(80.0), np.arange(80.0), np.arange(80.0) ** 2])
    with pytest.raises(ValueError, match="singular"):
        mean_variance_weights(values)


def test_rolling_oos_is_causal_and_uses_previous_window_only():
    rng = np.random.default_rng(20261130)
    dates = pd.date_range("1963-07-31", periods=150, freq="ME")
    returns = pd.DataFrame(rng.normal(0.008, 0.04, size=(150, 3)), index=dates, columns=["A", "B", "C"])
    rf = pd.Series(0.002, index=dates)
    base, base_weights = run_rolling_oos(
        returns, rf, window=40, oos_start=dates[60], sample_end=dates[-1]
    )
    altered = returns.copy()
    altered.iloc[81:] = altered.iloc[81:] + 0.10
    changed, changed_weights = run_rolling_oos(
        altered, rf, window=40, oos_start=dates[60], sample_end=dates[-1]
    )
    check_date = dates[80]
    assert np.allclose(base_weights.loc[check_date].to_numpy(), changed_weights.loc[check_date].to_numpy())
    assert np.isclose(base.loc[check_date, "MV_total"], changed.loc[check_date, "MV_total"])
    assert not np.isclose(base.loc[dates[81], "MV_total"], changed.loc[dates[81], "MV_total"])


def test_stationary_bootstrap_and_global_median_test_are_reproducible():
    rng = np.random.default_rng(7)
    idx = stationary_bootstrap_indices(100, 9.0, rng)
    assert idx.shape == (100,)
    assert ((idx >= 0) & (idx < 100)).all()
    dates = pd.date_range("2000-01-31", periods=80, freq="ME")
    mv = pd.DataFrame(
        rng.normal(0.01, 0.04, size=(80, 3)),
        index=dates,
        columns=["D1", "D2", "D3"],
    )
    one_n = pd.DataFrame(
        rng.normal(0.006, 0.04, size=(80, 3)),
        index=dates,
        columns=mv.columns,
    )
    result = global_median_sharpe_bootstrap(mv, one_n, n_bootstrap=40, seed=9)
    assert result["datasets"] == 3
    assert result["observations"] == 80
    assert 0.0 <= result["one_sided_p_value"] <= 1.0
    assert np.isclose(result["expected_block_length"], 80 ** (1 / 3))


def test_annualized_sharpe_uses_monthly_excess_returns():
    values = np.array([0.01, 0.02, -0.01, 0.015, 0.005])
    expected = values.mean() / values.std(ddof=1) * np.sqrt(12.0)
    assert np.isclose(annualized_sharpe(values), expected)


def test_jobson_korkie_memmel_test_uses_one_sided_paper_alternative():
    rng = np.random.default_rng(5527080)
    benchmark = rng.normal(0.006, 0.04, size=300)
    mv = benchmark + rng.normal(0.002, 0.01, size=300)
    forward = jobson_korkie_memmel_test(mv, benchmark)
    reverse = jobson_korkie_memmel_test(benchmark, mv)
    assert np.isclose(forward["jk_memmel_z"], -reverse["jk_memmel_z"])
    assert np.isclose(forward["jk_memmel_p_value"] + reverse["jk_memmel_p_value"], 1.0)
    assert np.isclose(forward["jk_memmel_two_sided_p_value"], reverse["jk_memmel_two_sided_p_value"])
    assert 0.0 <= forward["jk_memmel_p_value"] <= 1.0


def test_jobson_korkie_memmel_requires_paired_finite_returns():
    with pytest.raises(ValueError, match="equal length"):
        jobson_korkie_memmel_test(np.ones(20), np.ones(19))
    with pytest.raises(ValueError, match="positive volatility"):
        jobson_korkie_memmel_test(np.ones(20), np.arange(20.0))


def test_global_bootstrap_supports_synchronous_regime_mask():
    rng = np.random.default_rng(2026)
    dates = pd.date_range("1973-07-31", periods=100, freq="ME")
    mv = pd.DataFrame(rng.normal(0.02, 0.05, size=(100, 3)), index=dates, columns=list("ABC"))
    one_n = pd.DataFrame(rng.normal(0.01, 0.05, size=(100, 3)), index=dates, columns=list("ABC"))
    mask = np.arange(100) % 2 == 0
    result = global_median_sharpe_bootstrap(
        mv, one_n, n_bootstrap=30, expected_block_length=8.0, sample_mask=mask
    )
    assert result["observations"] == 100
    assert result["selected_observations"] == 50
    assert 0.0 <= result["one_sided_p_value"] <= 1.0


def test_49_industry_hhi_uses_number_of_firms_times_average_firm_size():
    columns = [f"I{i:02d}" for i in range(49)]
    index = pd.date_range("2000-01-31", periods=2, freq="ME")
    average_size = pd.DataFrame(1.0, index=index, columns=columns)
    firms = pd.DataFrame(1.0, index=index, columns=columns)
    firms.iloc[:, 0] = 2.0
    hhi = industry_hhi_from_firm_size(average_size, firms)
    expected = (2.0 / 50.0) ** 2 + 48.0 * (1.0 / 50.0) ** 2
    assert np.allclose(hhi.to_numpy(), expected)
    with pytest.raises(ValueError, match="49 canonical"):
        industry_hhi_from_firm_size(average_size.iloc[:, :48], firms.iloc[:, :48])


def test_stationary_bootstrap_honors_explicit_block_length_and_seed():
    rng = np.random.default_rng(5527200)
    dates = pd.date_range("2000-01-31", periods=96, freq="ME")
    mv = pd.DataFrame(rng.normal(0.012, 0.04, size=(96, 4)), index=dates, columns=list("ABCD"))
    one_n = pd.DataFrame(rng.normal(0.008, 0.04, size=(96, 4)), index=dates, columns=list("ABCD"))

    short_a = global_median_sharpe_bootstrap(
        mv, one_n, n_bootstrap=80, expected_block_length=5.0, seed=5527205
    )
    short_b = global_median_sharpe_bootstrap(
        mv, one_n, n_bootstrap=80, expected_block_length=5.0, seed=5527205
    )
    long_block = global_median_sharpe_bootstrap(
        mv, one_n, n_bootstrap=80, expected_block_length=20.0, seed=5527220
    )

    assert short_a["expected_block_length"] == 5.0
    assert long_block["expected_block_length"] == 20.0
    assert short_a["one_sided_p_value"] == short_b["one_sided_p_value"]
    assert short_a["valid_bootstrap_reps"] == 80
    assert long_block["valid_bootstrap_reps"] == 80

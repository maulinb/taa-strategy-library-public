import numpy as np
import pandas as pd
import pytest
from scipy.special import betainc, betaln

from research.sandbox.sandbox_strategy_kan_wang_zhou_2022 import (
    _pav_non_decreasing,
    adjusted_psi_squared,
    apply_next_period_weights,
    apply_transaction_costs,
    factor_reward_to_risk_timing_weights,
    ledoit_wolf_2004_covariance,
    ledoit_wolf_2017_covariance,
    mackinlay_pastor_mle,
    optimal_combining_coefficient,
    panel_reward_to_risk_timing_weights,
    panel_volatility_timing_weights,
    paper_rebalance_turnover,
    reward_to_risk_timing_weights,
    risky_only_two_fund_weights,
    risky_only_two_fund_weights_with_covariance,
    rolling_carhart_betas,
    rolling_conditional_moments,
    rolling_ro2f_weights,
    rolling_ro2f_weights_lw2004,
    rolling_ro2f_weights_lw2017,
    rolling_ro2f_weights_mp,
    sample_psi_squared,
    volatility_timing_weights,
)


def test_adjusted_psi_squared_matches_paper_equation_23():
    t, n, psi = 120, 10, 0.25
    a, b = (n - 1) / 2, (t - n + 1) / 2
    x = psi / (1 + psi)
    incomplete_beta = np.exp(betaln(a, b)) * betainc(a, b, x)
    expected = ((t - n - 1) * psi - (n - 1)) / t + 2 * psi ** ((n - 1) / 2) * (1 + psi) ** (-(t - 2) / 2) / (
        t * incomplete_beta
    )
    assert adjusted_psi_squared(psi, t, n) == pytest.approx(expected)


def test_adjusted_psi_squared_zero_signal_is_zero():
    assert adjusted_psi_squared(0.0, 120, 10) == pytest.approx(0.0)


def test_sample_psi_squared_is_zero_for_equal_expected_returns():
    mu = np.array([0.01, 0.01, 0.01])
    cov = np.array([[0.04, 0.01, 0.005], [0.01, 0.05, 0.008], [0.005, 0.008, 0.03]])
    assert sample_psi_squared(mu, cov) == pytest.approx(0.0, abs=1e-12)


def test_sample_psi_squared_matches_frontier_slope_definition():
    mu = np.array([0.01, 0.02, 0.015])
    cov = np.array([[0.04, 0.01, 0.005], [0.01, 0.05, 0.008], [0.005, 0.008, 0.03]])
    one = np.ones(3)
    inv = np.linalg.solve(cov, np.eye(3))
    mu_g = (one @ inv @ mu) / (one @ inv @ one)
    d = mu - mu_g * one
    expected = d @ inv @ d
    assert sample_psi_squared(mu, cov) == pytest.approx(expected)


def test_paper_combining_coefficient_matches_equations_20_to_23():
    t, n, gamma, psi_a = 120, 10, 3.0, 0.25
    kappa = ((t - n) * (t - n - 3)) / (t * (t - 2))
    c_tilde = kappa * psi_a / (psi_a + (n - 1) / t)
    assert optimal_combining_coefficient(t, n, gamma, psi_a) == pytest.approx(c_tilde / gamma)


def test_combining_weight_is_inversely_proportional_to_risk_aversion():
    args = (120, 10)
    assert optimal_combining_coefficient(*args, 6.0, 0.25) == pytest.approx(
        optimal_combining_coefficient(*args, 3.0, 0.25) / 2
    )


def test_zero_signal_strength_reduces_to_sample_gmv():
    mu = np.array([0.01, 0.01, 0.01])
    cov = np.array([[0.04, 0.01, 0.005], [0.01, 0.05, 0.008], [0.005, 0.008, 0.03]])
    got = risky_only_two_fund_weights(mu, cov, risk_aversion=3.0, sample_size=30)
    v = np.linalg.solve(cov, np.ones(3))
    expected = v / v.sum()
    np.testing.assert_allclose(got.to_numpy(), expected)


def test_risky_only_weights_fully_invested():
    mu = np.array([0.01, 0.02, 0.015, 0.012])
    cov = np.array(
        [
            [0.04, 0.01, 0.005, 0.002],
            [0.01, 0.05, 0.008, 0.003],
            [0.005, 0.008, 0.03, 0.004],
            [0.002, 0.003, 0.004, 0.025],
        ]
    )
    w = risky_only_two_fund_weights(mu, cov, risk_aversion=3.0, sample_size=40)
    assert w.sum() == pytest.approx(1.0, abs=1e-10)


@pytest.mark.parametrize("t,n", [(13, 10), (20, 17), (10, 10)])
def test_coefficient_rejects_invalid_small_sample(t, n):
    with pytest.raises(ValueError, match="T > N"):
        optimal_combining_coefficient(t, n, 3.0, 0.2)


def test_adjusted_psi_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        adjusted_psi_squared(-0.1, 120, 10)
    with pytest.raises(ValueError):
        adjusted_psi_squared(0.2, 13, 10)


def test_rolling_weights_are_causal_and_use_full_window():
    rng = np.random.default_rng(19)
    idx = pd.period_range("2000-01", periods=150, freq="M")
    r = pd.DataFrame(rng.normal(0.005, 0.04, (150, 4)), index=idx, columns=list("ABCD"))
    w = rolling_ro2f_weights(r, window=24, risk_aversion=3)
    assert w.iloc[:23].isna().all().all()
    assert np.isfinite(w.iloc[23:].to_numpy()).all()
    r2 = r.copy()
    r2.iloc[31:] += 5
    w2 = rolling_ro2f_weights(r2, window=24, risk_aversion=3)
    pd.testing.assert_frame_equal(w.iloc[:31], w2.iloc[:31])


def test_application_lags_weights_one_period():
    idx = pd.period_range("2000-01", periods=5, freq="M")
    r = pd.DataFrame({"A": [0.1, 0.2, -0.1, 0, 0.05], "B": [0, 0.1, 0.1, -0.1, 0.02]}, index=idx)
    w = pd.DataFrame({"A": [0.5] * 5, "B": [0.5] * 5}, index=idx)
    got = apply_next_period_weights(r, w)
    assert np.isnan(got.iloc[0])
    assert got.iloc[1] == pytest.approx(0.15)
    assert got.iloc[2] == pytest.approx(0.0)


def test_paper_turnover_accounts_for_return_drift_and_omits_final_rebalance():
    idx = pd.period_range("2000-01", periods=4, freq="M")
    total_returns = pd.DataFrame(
        {"A": [0.0, 0.1, 0.0, 0.0], "B": [0.0, 0.0, 0.0, 0.0]},
        index=idx,
    )
    weights = pd.DataFrame(
        {"A": [0.5, 0.5, 0.6, 0.5], "B": [0.5, 0.5, 0.4, 0.5]},
        index=idx,
    )
    got = paper_rebalance_turnover(total_returns, weights)
    assert len(got) == 2
    assert got.iloc[0] == pytest.approx(2.0 * (0.55 / 1.05 - 0.5))
    assert got.iloc[1] == pytest.approx(0.2)


def test_turnover_drift_uses_total_returns_not_excess_returns():
    idx = pd.period_range("2000-01", periods=3, freq="M")
    weights = pd.DataFrame({"A": [0.5, 0.5, 0.6], "B": [0.5, 0.5, 0.4]}, index=idx)
    total = pd.DataFrame({"A": [0.0, 0.10, 0.0], "B": [0.0, 0.00, 0.0]}, index=idx)
    rf = 0.02
    excess = total.sub(rf)
    got_total = paper_rebalance_turnover(total, weights)
    got_excess = paper_rebalance_turnover(excess, weights)
    # Adding a common RF component changes the realized total-wealth
    # denominator and therefore the drifted risky-asset weights.
    assert got_total.iloc[0] != pytest.approx(got_excess.iloc[0])


def test_transaction_cost_is_l1_turnover_times_bps_and_lagged_one_month():
    idx = pd.period_range("2000-01", periods=4, freq="M")
    gross = pd.Series([0.01, 0.02, 0.03, 0.04], index=idx, name="gross")
    turnover = pd.Series([0.5, 0.2, 0.1], index=idx[:3])
    net = apply_transaction_costs(gross, turnover, 10)
    assert net.iloc[0] == pytest.approx(0.01)
    assert net.iloc[1] == pytest.approx(0.02 - 0.5 * 0.001)
    assert net.iloc[2] == pytest.approx(0.03 - 0.2 * 0.001)
    assert net.iloc[3] == pytest.approx(0.04 - 0.1 * 0.001)


def test_transaction_cost_rejects_negative_bps():
    idx = pd.period_range("2000-01", periods=2, freq="M")
    gross = pd.Series([0.01, 0.02], index=idx)
    turnover = pd.Series([0.5], index=idx[:1])
    with pytest.raises(ValueError, match="cost_bps"):
        apply_transaction_costs(gross, turnover, -1)


def test_ledoit_wolf_2004_shrinkage_is_symmetric_positive_definite_and_bounded():
    rng = np.random.default_rng(41)
    sample = rng.normal(size=(80, 5)) @ np.diag([0.02, 0.03, 0.04, 0.05, 0.06])
    cov = np.cov(sample, rowvar=False, ddof=0)
    shrunk, intensity = ledoit_wolf_2004_covariance(sample, cov)
    assert 0.0 <= intensity <= 1.0
    np.testing.assert_allclose(shrunk, shrunk.T, atol=1e-12)
    assert np.linalg.eigvalsh(shrunk).min() > 0.0
    target = np.trace(cov) / cov.shape[0] * np.eye(cov.shape[0])
    np.testing.assert_allclose(shrunk, (1.0 - intensity) * cov + intensity * target, atol=1e-12)


def test_ledoit_wolf_2004_kwz_weights_remain_fully_invested():
    rng = np.random.default_rng(42)
    sample = rng.normal(0.005, 0.03, size=(60, 4))
    cov = np.cov(sample, rowvar=False, ddof=0)
    shrunk, _ = ledoit_wolf_2004_covariance(sample, cov)
    weights = risky_only_two_fund_weights_with_covariance(
        sample.mean(axis=0), cov, shrunk, risk_aversion=3.0, sample_size=60
    )
    assert weights.sum() == pytest.approx(1.0, abs=1e-10)


def test_ledoit_wolf_2004_rolling_weights_are_causal():
    rng = np.random.default_rng(43)
    idx = pd.period_range("2000-01", periods=80, freq="M")
    returns = pd.DataFrame(rng.normal(0.004, 0.03, (80, 4)), index=idx, columns=list("ABCD"))
    weights = rolling_ro2f_weights_lw2004(returns, window=24)
    assert weights.iloc[:23].isna().all().all()
    assert np.isfinite(weights.iloc[23:].to_numpy()).all()
    changed = returns.copy()
    changed.iloc[40:] += 2.0
    changed_weights = rolling_ro2f_weights_lw2004(changed, window=24)
    pd.testing.assert_frame_equal(weights.iloc[:40], changed_weights.iloc[:40])


def test_pav_non_decreasing_pools_adjacent_violations():
    got = _pav_non_decreasing(np.array([1.0, 3.0, 2.0, 4.0]))
    assert got == pytest.approx([1.0, 2.5, 2.5, 4.0])


def test_lw2017_covariance_is_spd_symmetric_and_scale_equivariant():
    rng = np.random.default_rng(2017)
    sample = rng.normal(size=(120, 10))
    covariance = ledoit_wolf_2017_covariance(sample)
    scaled = ledoit_wolf_2017_covariance(3.0 * sample)
    eigenvalues = np.linalg.eigvalsh(covariance)
    assert np.allclose(covariance, covariance.T, atol=1e-12)
    assert np.all(eigenvalues > 0.0)
    assert np.all(np.diff(eigenvalues) >= -1e-10)
    assert np.allclose(scaled, 9.0 * covariance, rtol=1e-7, atol=1e-10)


def test_lw2017_rolling_weights_are_causal_and_fully_invested():
    rng = np.random.default_rng(2022)
    idx = pd.date_range("2000-01-31", periods=150, freq="ME")
    returns = pd.DataFrame(
        rng.normal(0.001, 0.02, size=(150, 4)),
        index=idx,
        columns=list("ABCD"),
    )
    weights = rolling_ro2f_weights_lw2017(returns, window=60)
    check_date = idx[80]
    assert weights.loc[check_date].sum() == pytest.approx(1.0, abs=1e-8)
    changed = returns.copy()
    changed.loc[idx[81] :] += 0.10
    weights_changed = rolling_ro2f_weights_lw2017(changed, window=60)
    assert weights_changed.loc[check_date].to_numpy() == pytest.approx(weights.loc[check_date].to_numpy(), abs=1e-10)


def _synthetic_mp_returns(seed=123, periods=150, assets=4):
    rng = np.random.default_rng(seed)
    mean = np.linspace(0.01, 0.025, assets)
    factor = rng.normal(size=periods)
    idiosyncratic = rng.normal(size=(periods, assets))
    return mean + np.sqrt(8.0) * factor[:, None] * mean + 0.004 * idiosyncratic


def test_mackinlay_pastor_mle_recovers_valid_positive_single_factor_covariance():
    sample = _synthetic_mp_returns(seed=123, periods=180, assets=5)
    fitted = mackinlay_pastor_mle(sample)
    assert fitted["a"] > 0.0
    assert fitted["sigma2"] > 0.0
    assert np.isfinite(fitted["mean"]).all()
    assert np.all(np.linalg.eigvalsh(fitted["covariance"]) > 0.0)


@pytest.mark.parametrize("risk_aversion", [3.0, 6.0])
def test_mackinlay_pastor_weights_apply_combining_coefficient_once(risk_aversion):
    sample = _synthetic_mp_returns(seed=7, periods=150, assets=4)
    idx = pd.date_range("2000-01-31", periods=len(sample), freq="ME")
    returns = pd.DataFrame(sample, index=idx, columns=list("ABCD"))

    fitted = mackinlay_pastor_mle(sample[:120])
    covariance = fitted["covariance"]
    mean = fitted["mean"]
    ones = np.ones(len(mean))
    inverse_one = np.linalg.solve(covariance, ones)
    gmv = inverse_one / (ones @ inverse_one)
    mean_gmv = float(gmv @ mean)
    zero_investment = np.linalg.solve(covariance, mean - mean_gmv * ones)
    zero_investment -= gmv * float(zero_investment.sum())

    sample_covariance = np.cov(sample[:120], rowvar=False, ddof=0)
    psi_hat = sample_psi_squared(sample[:120].mean(axis=0), sample_covariance)
    psi_adjusted = adjusted_psi_squared(psi_hat, 120, sample.shape[1])
    scale = optimal_combining_coefficient(
        120, sample.shape[1], risk_aversion, psi_adjusted
    )
    expected = gmv + scale * zero_investment

    weights = rolling_ro2f_weights_mp(
        returns, window=120, risk_aversion=risk_aversion
    )
    np.testing.assert_allclose(
        weights.iloc[119].to_numpy(), expected, rtol=1e-9, atol=1e-10
    )


def test_mackinlay_pastor_rolling_weights_are_causal_and_fully_invested():
    sample = _synthetic_mp_returns(seed=7, periods=150, assets=4)
    idx = pd.date_range("2000-01-31", periods=len(sample), freq="ME")
    returns = pd.DataFrame(sample, index=idx, columns=list("ABCD"))
    weights = rolling_ro2f_weights_mp(returns, window=120)
    first_valid = idx[119]
    assert weights.loc[first_valid].sum() == pytest.approx(1.0, abs=1e-8)
    changed = returns.copy()
    changed.loc[idx[120] :] += 0.10
    changed_weights = rolling_ro2f_weights_mp(changed, window=120)
    assert changed_weights.loc[first_valid].to_numpy() == pytest.approx(weights.loc[first_valid].to_numpy(), abs=1e-10)


def test_kort_reward_to_risk_weights_match_equation_57_and_eta_power():
    mean = np.array([0.02, 0.01, -0.01])
    variance = np.array([0.04, 0.01, 0.02])
    raw = np.array([0.5, 1.0, 0.0])
    expected = raw / raw.sum()
    assert reward_to_risk_timing_weights(mean, variance, eta=1) == pytest.approx(expected)
    powered = raw**2
    assert reward_to_risk_timing_weights(mean, variance, eta=2) == pytest.approx(powered / powered.sum())


def test_kort_panel_weights_are_fully_invested_and_reject_all_nonpositive_means():
    idx = pd.date_range("2000-01-31", periods=2, freq="ME")
    means = pd.DataFrame([[0.02, 0.01], [0.01, 0.03]], index=idx, columns=["A", "B"])
    variances = pd.DataFrame([[0.04, 0.01], [0.02, 0.03]], index=idx, columns=["A", "B"])
    weights = panel_reward_to_risk_timing_weights(means, variances, eta=2)
    assert weights.sum(axis=1).to_numpy() == pytest.approx([1.0, 1.0])
    with pytest.raises(ValueError, match="every positive-mean"):
        reward_to_risk_timing_weights([-0.01, 0.0], [0.1, 0.2], eta=1)


def test_kobt_uses_positive_average_factor_beta_and_conditional_variance():
    idx = pd.date_range("2000-01-31", periods=2, freq="ME")
    columns = ["A", "B", "C"]
    betas = [
        pd.DataFrame([[0.3, 0.1, -0.2], [0.1, 0.4, -0.1]], index=idx, columns=columns),
        pd.DataFrame([[0.1, 0.3, -0.1], [0.3, 0.2, -0.2]], index=idx, columns=columns),
        pd.DataFrame([[0.2, 0.2, -0.3], [0.2, 0.3, -0.1]], index=idx, columns=columns),
        pd.DataFrame([[0.2, 0.2, -0.2], [0.2, 0.3, -0.2]], index=idx, columns=columns),
    ]
    variance = pd.DataFrame([[0.04, 0.01, 0.02], [0.02, 0.03, 0.04]], index=idx, columns=columns)
    weights = factor_reward_to_risk_timing_weights(betas, variance, eta=1)
    expected_first = np.array([0.2 / 0.04, 0.2 / 0.01, 0.0])
    expected_first /= expected_first.sum()
    assert weights.iloc[0].to_numpy() == pytest.approx(expected_first)
    assert weights.sum(axis=1).to_numpy() == pytest.approx([1.0, 1.0])


def test_kovt_volatility_timing_weights_match_equations_55_and_56():
    variance = np.array([0.04, 0.01, 0.02])
    raw = 1.0 / variance
    assert volatility_timing_weights(variance, eta=1) == pytest.approx(raw / raw.sum())
    powered = raw**2
    assert volatility_timing_weights(
        variance, eta=2
    ) == pytest.approx(powered / powered.sum())


def test_kovt_panel_weights_are_fully_invested():
    idx = pd.date_range("2000-01-31", periods=2, freq="ME")
    variance = pd.DataFrame(
        [[0.04, 0.01, 0.02], [0.02, 0.03, 0.04]],
        index=idx,
        columns=["A", "B", "C"],
    )
    weights = panel_volatility_timing_weights(variance, eta=4)
    assert weights.sum(axis=1).to_numpy() == pytest.approx([1.0, 1.0])
    assert (weights >= 0.0).all().all()


def test_rolling_moment_and_carhart_estimators_reject_unsorted_time_indexes():
    idx = pd.date_range("2000-01-31", periods=8, freq="ME")
    unsorted = idx[[0, 2, 1, 3, 4, 5, 6, 7]]
    returns = pd.DataFrame(
        np.arange(16, dtype=float).reshape(8, 2) / 100.0,
        index=unsorted,
        columns=["A", "B"],
    )
    factors = pd.DataFrame(
        np.arange(32, dtype=float).reshape(8, 4) / 1000.0,
        index=unsorted,
        columns=["Mkt-RF", "SMB", "HML", "Mom"],
    )
    with pytest.raises(ValueError, match="chronological"):
        rolling_conditional_moments(returns, window=4)
    with pytest.raises(ValueError, match="chronological"):
        rolling_carhart_betas(returns, factors, window=6)


def test_rolling_conditional_moments_use_mle_window_and_are_causal():
    idx = pd.date_range("2000-01-31", periods=8, freq="ME")
    values = np.arange(16, dtype=float).reshape(8, 2) / 100.0
    returns = pd.DataFrame(values, index=idx, columns=["A", "B"])
    means, variances = rolling_conditional_moments(returns, window=4)
    expected = values[:4].mean(axis=0)
    expected_var = values[:4].var(axis=0, ddof=0)
    assert means.iloc[3].to_numpy() == pytest.approx(expected)
    assert variances.iloc[3].to_numpy() == pytest.approx(expected_var)
    changed = returns.copy()
    changed.iloc[4:] += 1.0
    means_changed, vars_changed = rolling_conditional_moments(changed, window=4)
    assert means_changed.iloc[3].to_numpy() == pytest.approx(expected)
    assert vars_changed.iloc[3].to_numpy() == pytest.approx(expected_var)


def test_rolling_carhart_betas_recover_known_factor_loadings_and_are_causal():
    rng = np.random.default_rng(44)
    idx = pd.date_range("2000-01-31", periods=150, freq="ME")
    factors = pd.DataFrame(
        rng.normal(0.0, 0.02, size=(150, 4)),
        index=idx,
        columns=["Mkt-RF", "SMB", "HML", "Mom"],
    )
    true_betas = np.array([[0.8, 0.2, -0.1, 0.4], [1.1, -0.2, 0.3, 0.1]])
    noise = rng.normal(0.0, 0.0001, size=(150, 2))
    returns = pd.DataFrame(
        0.001 + factors.to_numpy() @ true_betas.T + noise,
        index=idx,
        columns=["A", "B"],
    )
    betas = rolling_carhart_betas(returns, factors, window=120)
    assert np.vstack([beta.iloc[119].to_numpy() for beta in betas]).T == pytest.approx(
        true_betas, abs=0.02
    )
    changed_returns = returns.copy()
    changed_returns.iloc[120:] += 0.5
    changed_factors = factors.copy()
    changed_factors.iloc[120:] += 0.5
    changed_betas = rolling_carhart_betas(
        changed_returns, changed_factors, window=120
    )
    for original, changed in zip(betas, changed_betas, strict=True):
        assert changed.iloc[119].to_numpy() == pytest.approx(
            original.iloc[119].to_numpy(), abs=1e-12
        )
    _, variance = rolling_conditional_moments(returns, window=120)
    weights = factor_reward_to_risk_timing_weights(list(betas), variance, eta=1)
    assert weights.iloc[:119].isna().all().all()
    assert weights.iloc[119].sum() == pytest.approx(1.0)

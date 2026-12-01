"""Focused math and timing tests for the Meucci entropy-pooling sandbox."""

# Ruff's isort rule misclassifies the namespace-package research import in tests.
# ruff: noqa: I001

import numpy as np
import pandas as pd
import pytest

from research.sandbox.run_entropy_pooling_backtest import rebalance_turnover_gross
from research.sandbox.sandbox_strategy_entropy_pooling import (
    EntropyPooling,
    correlation_moment_view,
    entropy_pooling,
    entropy_pooling_multiuser,
    entropy_pooling_multiuser_view_confidence,
    entropy_pooling_view_confidence,
    entropy_pooling_views,
    max_sharpe_weights,
    mean_cvar_weights,
    normal_linear_covariance_posterior,
    normal_linear_mean_posterior,
    pool_confidence,
    posterior_moments,
    quantile_threshold_view,
    ranking_view,
    tail_dependence_view,
    volatility_moment_view,
)


def test_no_view_returns_prior_exactly():
    scenarios = np.array([[-0.1, 0.0], [0.0, 0.1], [0.1, -0.1], [0.2, 0.2]])
    prior = np.array([0.1, 0.2, 0.3, 0.4])
    posterior, diag = entropy_pooling(scenarios, prior=prior)
    assert np.allclose(posterior, prior / prior.sum())
    assert diag["kl_divergence"] == pytest.approx(0.0)


def test_entropy_pooling_satisfies_inequality_view_with_minimal_kl():
    scenarios = np.array([[-0.10], [-0.02], [0.03], [0.12], [0.20]])
    posterior, diag = entropy_pooling(
        scenarios,
        view_matrix=np.array([[1.0]]),
        view_lower=np.array([0.06]),
    )
    assert posterior.sum() == pytest.approx(1.0)
    assert np.all(posterior > 0)
    assert posterior @ scenarios[:, 0] >= 0.06 - 5e-7
    assert diag["kl_divergence"] > 0


def test_entropy_pooling_rejects_invalid_and_infeasible_views():
    scenarios = np.array([[-0.1], [0.0], [0.1]])
    with pytest.raises(ValueError, match="view_matrix"):
        entropy_pooling(
            scenarios,
            view_matrix=np.ones((1, 2)),
            view_lower=np.array([0.0]),
        )
    with pytest.raises(ValueError, match="failed|violating"):
        entropy_pooling(
            scenarios,
            view_matrix=np.ones((1, 1)),
            view_lower=np.array([1.0]),
        )


def test_posterior_moments_match_weighted_calculation():
    x = np.array([[0.0, 1.0], [1.0, 3.0], [2.0, 2.0]])
    p = np.array([0.2, 0.3, 0.5])
    mu, cov = posterior_moments(x, p)
    expected_mu = p @ x
    centered = x - expected_mu
    expected_cov = (centered * p[:, None]).T @ centered
    assert np.allclose(mu, expected_mu)
    assert np.allclose(cov, expected_cov)


def test_max_sharpe_weights_are_long_only_fully_invested_and_capped():
    w = max_sharpe_weights(
        np.array([0.08, 0.05, 0.03]),
        np.array([[0.04, 0.01, 0.00], [0.01, 0.03, 0.00], [0.00, 0.00, 0.02]]),
        max_weight=0.60,
    )
    assert w.sum() == pytest.approx(1.0, abs=1e-7)
    assert np.all(w >= -1e-9)
    assert np.all(w <= 0.60 + 1e-7)


def test_strategy_rebalances_only_at_actual_month_end():
    dates = pd.bdate_range("2020-01-02", "2022-12-30")
    n = len(dates)
    prices = pd.DataFrame(
        {
            "SPY": 100 * np.exp(np.arange(n) * 0.0004),
            "QQQ": 100 * np.exp(np.arange(n) * 0.0005),
            "IEF": 100 * np.exp(np.arange(n) * 0.0001),
            "GLD": 100 * np.exp(np.arange(n) * 0.0002),
            "DBC": 100 * np.exp(np.arange(n) * 0.00015),
            "BIL": 100 * np.exp(np.arange(n) * 0.00002),
        },
        index=dates,
    )
    algo = EntropyPooling(mode="ep_prior", lookback=12, max_weight=0.60)
    algo.compute_validity_dates(prices)
    algo.init_step(prices)
    last = algo.init_weights(prices.columns)
    before_month_end = prices.loc[:"2021-01-28"]
    unchanged = algo.step(before_month_end.iloc[-1], last, before_month_end)
    assert np.allclose(unchanged.to_numpy(), last.to_numpy())
    assert algo.diagnostics_history == []
    month_end = prices.loc[:"2021-01-29"]
    changed = algo.step(month_end.iloc[-1], last, month_end)
    assert changed.sum() == pytest.approx(1.0, abs=1e-6)
    assert np.all(changed.to_numpy() >= -1e-9)
    assert len(algo.diagnostics_history) == 1
    assert algo.diagnostics_history[0]["actual_kl"] == pytest.approx(0.0)
    assert algo.diagnostics_history[0]["effective_scenarios"] == pytest.approx(12.0)


def test_dual_solver_handles_nonlinear_views_and_two_sided_bounds():
    # The first view is nonlinear in the underlying return scenario.
    scenarios = np.array([[-0.20], [-0.10], [0.00], [0.10], [0.20]])
    view_panel = np.column_stack([scenarios[:, 0] ** 2, np.abs(scenarios[:, 0])])
    posterior, diag = entropy_pooling_views(
        view_panel,
        lower=np.array([0.018, 0.08]),
        upper=np.array([0.030, 0.12]),
    )
    posterior_views = posterior @ view_panel
    assert np.all(posterior_views >= np.array([0.018, 0.08]) - 2e-6)
    assert np.all(posterior_views <= np.array([0.030, 0.12]) + 2e-6)
    assert diag["dual_dimension"] == 4
    assert posterior.sum() == pytest.approx(1.0)


def test_entropy_pooling_confidence_is_opinion_pooling():
    scenarios = np.array([[-0.2], [-0.1], [0.0], [0.1], [0.2]])
    prior = np.full(5, 0.2)
    full, _ = entropy_pooling(
        scenarios,
        prior=prior,
        view_matrix=np.array([1.0]),
        view_lower=np.array([0.05]),
    )
    half, _ = entropy_pooling(
        scenarios,
        prior=prior,
        view_matrix=np.array([1.0]),
        view_lower=np.array([0.05]),
        confidence=0.5,
    )
    assert np.allclose(half, pool_confidence(prior, full, 0.5))
    assert np.allclose(pool_confidence(prior, full, 0.0), prior)
    assert np.allclose(pool_confidence(prior, full, 1.0), full)


def test_dual_dimension_depends_on_views_not_scenario_count():
    rng = np.random.default_rng(17)
    scenarios = rng.normal(size=(2000, 8))
    views = np.column_stack([scenarios[:, 0] + scenarios[:, 1], np.abs(scenarios[:, 2])])
    posterior, diag = entropy_pooling_views(views, lower=np.array([0.15, 0.8]), upper=np.array([np.inf, 1.0]))
    assert posterior.shape == (2000,)
    assert diag["dual_dimension"] == 3
    assert np.allclose(posterior.sum(), 1.0)


def test_multiuser_opinion_pooling_retains_unallocated_prior_confidence():
    scenarios = np.array([[-0.2], [-0.1], [0.0], [0.1], [0.2]])
    prior = np.full(5, 0.2)
    posterior, diag = entropy_pooling_multiuser(
        prior,
        [
            {"scenario_views": scenarios, "lower": np.array([0.05])},
            {"scenario_views": -scenarios, "lower": np.array([0.04])},
        ],
        np.array([0.2, 0.25]),
    )
    assert posterior.sum() == pytest.approx(1.0)
    assert diag["prior_confidence"] == pytest.approx(0.55)
    assert np.allclose(
        posterior,
        0.55 * prior
        + 0.20 * diag["user_diagnostics"][0]["full_confidence_probabilities"]
        + 0.25 * diag["user_diagnostics"][1]["full_confidence_probabilities"],
    )


def test_dual_solver_handles_exact_expectation_equality():
    scenarios = np.array([[-0.2], [-0.1], [0.0], [0.1], [0.2]])
    target = 0.04
    posterior, diag = entropy_pooling_views(scenarios, lower=np.array([target]), upper=np.array([target]))
    assert posterior @ scenarios[:, 0] == pytest.approx(target, abs=2e-6)
    assert diag["kl_divergence"] > 0


def test_mean_cvar_allocator_is_feasible_and_long_only():
    scenarios = np.array(
        [
            [0.03, 0.01, 0.00],
            [0.02, 0.01, 0.00],
            [-0.08, 0.00, 0.01],
            [0.01, 0.00, 0.00],
            [-0.04, 0.01, 0.00],
        ]
    )
    probabilities = np.array([0.20, 0.20, 0.20, 0.20, 0.20])
    weights = mean_cvar_weights(scenarios, probabilities, risk_aversion=2.0, alpha=0.80, max_weight=0.60)
    assert weights.sum() == pytest.approx(1.0)
    assert np.all(weights >= -1e-9)
    assert np.all(weights <= 0.60 + 1e-8)


def test_quantile_median_view_uses_scenario_probability_mass():
    values = np.array([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    feature, lower, upper = quantile_threshold_view(values, 0.3, quantile=0.5, direction="above")
    posterior, _ = entropy_pooling_views(feature, lower=np.array([lower]), upper=np.array([upper]))
    assert posterior[values < 0.3].sum() <= 0.5 + 2e-6
    assert posterior.sum() == pytest.approx(1.0)


def test_ranking_view_encodes_expected_ordering():
    left = np.array([0.3, 0.2, -0.1, 0.1])
    right = np.array([0.1, 0.1, 0.0, 0.0])
    feature, lower, upper = ranking_view(left, right)
    posterior, _ = entropy_pooling_views(feature, lower=np.array([lower]), upper=np.array([upper]))
    assert posterior @ (left - right) >= -2e-6


def test_volatility_moment_view_matches_paper_second_moment_encoding():
    values = np.array([-0.2, -0.1, 0.0, 0.1, 0.2])
    feature, lower, upper = volatility_moment_view(values, 0.18, direction="above")
    posterior, _ = entropy_pooling_views(feature, lower=np.array([lower]), upper=np.array([upper]))
    assert posterior @ feature >= lower - 2e-6
    assert np.isinf(upper)


def test_correlation_moment_view_encodes_cross_moment_stress():
    values = np.array([-1.0, -0.5, 0.5, 1.0])
    feature, lower, upper = correlation_moment_view(values, values, 0.5, direction="below")
    posterior, _ = entropy_pooling_views(feature, lower=np.array([lower]), upper=np.array([upper]))
    assert posterior @ feature <= upper + 2e-6


def test_tail_dependence_view_constrains_joint_copula_tail_mass():
    ranks = np.array([[0.1, 0.1], [0.2, 0.8], [0.8, 0.2], [0.9, 0.9]])
    feature, lower, upper = tail_dependence_view(ranks, np.array([0.5, 0.5]), 0.4, direction="above")
    posterior, _ = entropy_pooling_views(feature, lower=np.array([lower]), upper=np.array([upper]))
    assert posterior @ feature >= 0.4 - 2e-6


def test_normal_linear_mean_view_matches_meucci_closed_form():
    mean = np.array([0.04, 0.02])
    covariance = np.array([[0.04, 0.01], [0.01, 0.09]])
    q = np.array([[1.0, -1.0]])
    target = np.array([0.05])
    posterior_mean, posterior_cov = normal_linear_mean_posterior(mean, covariance, q, target)
    expected = mean + covariance @ q.T @ np.linalg.solve(q @ covariance @ q.T, target - q @ mean)
    assert np.allclose(posterior_mean, expected)
    assert np.allclose(q @ posterior_mean, target)
    assert np.allclose(posterior_cov, covariance)


def test_normal_linear_covariance_view_matches_meucci_closed_form():
    covariance = np.array([[0.04, 0.01], [0.01, 0.09]])
    g = np.array([[1.0, -1.0]])
    target_covariance = np.array([[0.02]])
    posterior = normal_linear_covariance_posterior(covariance, g, target_covariance)
    assert g @ posterior @ g.T == pytest.approx(target_covariance)
    assert np.linalg.eigvalsh(posterior).min() > 0


def test_base_run_executes_entropy_pooling_close_signal_next_session():
    dates = pd.bdate_range("2021-01-04", periods=5)
    prices = pd.DataFrame(
        {
            "SPY": [100.0, 101.0, 102.0, 103.0, 104.0],
            "QQQ": [100.0] * 5,
            "IEF": [100.0] * 5,
            "GLD": [100.0] * 5,
            "DBC": [100.0] * 5,
            "BIL": [100.0] * 5,
        },
        index=dates,
    )
    algo = EntropyPooling(mode="ep_prior", lookback=12)
    algo.min_history_months = 0
    algo.step = lambda x, last_b, history: pd.Series([1.0, 0.0, 0.0, 0.0, 0.0, 0.0], index=prices.columns)
    result = algo.run(prices, log_progress=False)
    assert result.B.iloc[0]["SPY"] == pytest.approx(1.0)
    assert result.r.iloc[1] == pytest.approx(1.01)


def test_per_view_confidence_matches_meucci_subset_probabilities():
    scenarios = np.array([-0.2, -0.1, 0.0, 0.1, 0.2])
    view_panel = np.column_stack([scenarios, scenarios**2])
    prior = np.full(len(scenarios), 1.0 / len(scenarios))
    lower = np.array([0.05, 0.03])
    upper = np.array([np.inf, np.inf])
    posterior, diag = entropy_pooling_view_confidence(prior, view_panel, lower, upper, np.array([0.10, 0.30]))
    q_second, _ = entropy_pooling_views(view_panel[:, [1]], lower=lower[[1]], upper=upper[[1]])
    q_both, _ = entropy_pooling_views(view_panel, lower=lower, upper=upper)
    expected = 0.70 * prior + 0.20 * q_second + 0.10 * q_both
    assert diag["subset_confidences"][(0, 1)] == pytest.approx(0.10)
    assert diag["subset_confidences"][(0,)] == pytest.approx(0.0)
    assert diag["subset_confidences"][(1,)] == pytest.approx(0.20)
    assert diag["subset_confidences"][()] == pytest.approx(0.70)
    assert np.allclose(posterior, expected)


def test_multiuser_view_specific_confidence_uses_user_times_view_confidence():
    scenarios = np.array([-0.2, -0.1, 0.0, 0.1, 0.2])
    prior = np.full(len(scenarios), 1.0 / len(scenarios))
    user_sets = [
        {
            "scenario_views": scenarios[:, None],
            "lower": np.array([0.05]),
            "upper": np.array([np.inf]),
            "overall_confidence": 0.5,
            "view_confidences": np.array([0.2]),
        },
        {
            "scenario_views": (scenarios**2)[:, None],
            "lower": np.array([0.03]),
            "upper": np.array([np.inf]),
            "overall_confidence": 0.5,
            "view_confidences": np.array([0.6]),
        },
    ]
    multiuser, diag = entropy_pooling_multiuser_view_confidence(prior, user_sets)
    individual, _ = entropy_pooling_view_confidence(
        prior,
        np.column_stack([scenarios, scenarios**2]),
        np.array([0.05, 0.03]),
        np.array([np.inf, np.inf]),
        np.array([0.10, 0.30]),
    )
    assert np.allclose(diag["effective_view_confidences"], [0.10, 0.30])
    assert np.allclose(multiuser, individual)


def test_dual_solution_matches_independent_primal_kl_optimization():
    from scipy.optimize import minimize

    x = np.linspace(-1.0, 1.0, 25)
    view_panel = np.column_stack([x, x**2])
    lower = np.array([0.30, 0.30])
    upper = np.array([np.inf, np.inf])
    prior = np.full(len(x), 1.0 / len(x))
    posterior_dual, _ = entropy_pooling_views(view_panel, prior=prior, lower=lower, upper=upper)

    def objective(probabilities):
        return np.sum(probabilities * np.log(probabilities / prior))

    def gradient(probabilities):
        return np.log(probabilities / prior) + 1.0

    constraints = [
        {"type": "eq", "fun": lambda p: p.sum() - 1.0},
        {"type": "ineq", "fun": lambda p: p @ view_panel - lower},
    ]
    primal = minimize(
        objective,
        prior.copy(),
        jac=gradient,
        method="SLSQP",
        bounds=[(1e-14, 1.0)] * len(prior),
        constraints=constraints,
        options={"maxiter": 2000, "ftol": 1e-12},
    )
    assert primal.success
    assert np.allclose(posterior_dual, primal.x, atol=2e-5)


def test_no_view_wrapper_rejects_invalid_scenarios_and_priors():
    with pytest.raises(ValueError, match="scenarios"):
        entropy_pooling(np.ones((2, 2)))
    with pytest.raises(ValueError, match="prior"):
        entropy_pooling(np.ones((4, 2)), prior=np.zeros(4))


def test_monte_carlo_mean_view_converges_to_normal_closed_form():
    from research.sandbox.sandbox_strategy_entropy_pooling import (
        normal_linear_mean_posterior,
    )

    rng = np.random.default_rng(20261130)
    mean = np.array([0.03, 0.01])
    covariance = np.array([[0.04, 0.012], [0.012, 0.025]])
    view = np.array([[1.0, 0.0]])
    target = np.array([0.06])
    analytical_mean, _ = normal_linear_mean_posterior(mean, covariance, view, target)

    scenarios = rng.multivariate_normal(mean, covariance, size=50000)
    posterior, diagnostics = entropy_pooling_views(
        scenarios @ view.T,
        lower=target,
        upper=target,
    )
    monte_carlo_mean = posterior @ scenarios
    assert diagnostics["success"]
    assert np.allclose(monte_carlo_mean, analytical_mean, atol=0.012)
    assert monte_carlo_mean[0] == pytest.approx(target[0], abs=2e-6)

def test_monte_carlo_covariance_view_converges_and_scales_with_sample_size():
    """Discrete EP covariance views approach Meucci's Gaussian closed form."""
    from research.sandbox.sandbox_strategy_entropy_pooling import (
        normal_linear_covariance_posterior,
    )

    rng = np.random.default_rng(20261130)
    mean = np.array([0.02, -0.01])
    covariance = np.array([[0.04, 0.012], [0.012, 0.025]])
    view = np.array([[1.0, -0.25]])
    target_covariance = np.array([[0.018]])
    scenarios = rng.multivariate_normal(mean, covariance, size=50000)

    errors = {}
    for sample_size in (10000, 50000):
        sample = scenarios[:sample_size]
        sample_mean = sample.mean(axis=0)
        sample_covariance = np.cov(sample, rowvar=False, ddof=0)
        projected = (sample - sample_mean) @ view.T
        posterior, diagnostics = entropy_pooling_views(
            projected**2,
            lower=np.array([target_covariance[0, 0]]),
            upper=np.array([target_covariance[0, 0]]),
        )
        posterior_mean, posterior_covariance = posterior_moments(sample, posterior)
        analytical_covariance = normal_linear_covariance_posterior(
            sample_covariance, view, target_covariance
        )
        errors[sample_size] = np.linalg.norm(
            posterior_covariance - analytical_covariance, ord="fro"
        )
        assert diagnostics["success"]
        assert posterior_mean.shape == (2,)
        assert view @ posterior_covariance @ view.T == pytest.approx(
            target_covariance, abs=2e-6
        )

    # The larger Monte Carlo panel must be close to the Gaussian result;
    # the smaller panel has a looser bound because of finite-sample skewness.
    assert errors[50000] < 0.008
    assert errors[10000] < 0.015


def test_monthly_allocation_weights_drift_between_rebalances():
    dates = pd.bdate_range("2021-01-04", periods=4)
    prices = pd.DataFrame(
        {
            "SPY": [100.0, 200.0, 200.0, 200.0],
            "QQQ": [100.0, 100.0, 100.0, 200.0],
        },
        index=dates,
    )
    algo = EntropyPooling(mode="ep_prior", tickers=["SPY", "QQQ"], lookback=12)
    algo.min_history_months = 0

    def rebalance_once(x, last_b, history):
        if history.index[-1] == dates[0]:
            return pd.Series([0.5, 0.5], index=prices.columns)
        return last_b

    algo.step = rebalance_once
    result = algo.run(prices, log_progress=False)

    assert result.B.loc[dates[1], "SPY"] == pytest.approx(2.0 / 3.0)
    assert result.B.loc[dates[1], "QQQ"] == pytest.approx(1.0 / 3.0)
    assert result.B.loc[dates[3], "SPY"] == pytest.approx(0.5)
    assert result.B.loc[dates[3], "QQQ"] == pytest.approx(0.5)
    assert result.r.loc[dates[1]] == pytest.approx(1.5)
    assert result.r.loc[dates[3]] == pytest.approx(4.0 / 3.0)
    turnover = rebalance_turnover_gross(result)
    assert turnover.loc[dates[1:]].to_numpy() == pytest.approx(np.zeros(3), abs=1e-10)

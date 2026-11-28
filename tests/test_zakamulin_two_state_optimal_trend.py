import numpy as np

from research.sandbox.zakamulin_two_state_optimal_trend import (
    RegimeParameters,
    expanded_state_transition_matrix,
    macro_transition_probabilities,
    regime_return_autocorrelations,
    stationary_distribution,
    trend_following_performance,
    yule_walker_ar_coefficients,
)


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

import numpy as np
import pytest
from scipy.special import gammaln

from research.sandbox.zakamulin_optimal_trend_following import (
    ar_coefficients_from_autocorrelations,
    expanded_state_transition_matrix,
    fit_negative_binomial_duration,
    fit_semi_markov_optimal_weights,
    long_cash_strategy_returns,
    macro_transition_probabilities,
    markov_ema_parameters,
    normalized_ar_return_weights,
    regime_return_autocorrelations,
    return_weight_indicator,
)


def test_expanded_state_matrix_has_paper_topology_and_stochastic_rows():
    matrix = expanded_state_transition_matrix(q=2, s=2, alpha=0.1, beta=0.15)
    expected = np.array(
        [
            [0.8, 0.2, 0.0, 0.0],
            [0.0, 0.8, 0.2, 0.0],
            [0.0, 0.0, 0.7, 0.3],
            [0.3, 0.0, 0.0, 0.7],
        ]
    )
    np.testing.assert_allclose(matrix, expected)
    np.testing.assert_allclose(matrix.sum(axis=1), 1.0)


def test_macro_transition_probabilities_equal_one_period_macro_transition():
    matrix = expanded_state_transition_matrix(q=2, s=2, alpha=0.1, beta=0.15)
    p_ab, p_ba = macro_transition_probabilities(matrix, q=2, s=2, max_lag=1)
    np.testing.assert_allclose(p_ab, [0.1])
    np.testing.assert_allclose(p_ba, [0.15])


def test_nb_duration_fit_uses_paper_total_duration_likelihood_and_mle():
    durations = np.array([4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15])
    fit = fit_negative_binomial_duration(durations, max_q=6)
    assert 1 <= fit.q <= 6
    assert np.isclose(fit.p, fit.q / durations.mean())
    assert np.isclose(fit.mean_duration, durations.mean())
    assert np.isclose(fit.markov_mean_duration, durations.mean())

    # Paper Eq. (11): f(d;q,p)=C(d-1,q-1)*p**q*(1-p)**(d-q).
    failures = durations - fit.q
    expected_ll = np.sum(
        gammaln(durations)
        - gammaln(fit.q)
        - gammaln(failures + 1)
        + fit.q * np.log(fit.p)
        + failures * np.log1p(-fit.p)
    )
    assert np.isclose(fit.log_likelihood, expected_ll)


def test_nb_duration_fit_recovers_geometric_mean_for_q_one():
    durations = np.array([3, 5, 8, 12, 17, 21], dtype=int)
    fit = fit_negative_binomial_duration(durations, max_q=1)
    assert fit.q == 1
    assert np.isclose(fit.p, 1.0 / durations.mean())
    assert np.isclose(fit.markov_mean_duration, durations.mean())


def test_regime_autocorrelation_and_yule_walker_are_finite():
    matrix = expanded_state_transition_matrix(q=4, s=4, alpha=1 / 28, beta=1 / 14)
    p_ab, p_ba = macro_transition_probabilities(matrix, q=4, s=4, max_lag=100)
    rho = regime_return_autocorrelations(
        p_ab,
        p_ba,
        alpha=1 / 28,
        beta=1 / 14,
        bull_mean=0.25 / 12,
        bear_mean=-0.24 / 12,
        bull_std=0.1627 / np.sqrt(12),
        bear_std=0.1786 / np.sqrt(12),
    )
    phi = ar_coefficients_from_autocorrelations(rho, order=100)
    weights = normalized_ar_return_weights(phi, n_weights=30)
    assert np.isfinite(rho).all()
    assert np.isfinite(phi).all()
    assert np.isclose(weights.sum(), 1.0)
    assert np.any(weights < 0.0), "NB(4) should exhibit medium-term mean reversion"


def test_markov_case_has_valid_ema_decay_and_average_lag():
    params = markov_ema_parameters(
        alpha=1 / 24,
        beta=1 / 16,
        bull_mean=0.25 / 12,
        bear_mean=-0.24 / 12,
        bull_std=0.1627 / np.sqrt(12),
        bear_std=0.1786 / np.sqrt(12),
    )
    assert 0.0 < params["ema_decay"] < 1.0
    assert params["ema_equivalent_window"] > 0.0


def test_return_indicator_uses_only_trailing_weights():
    returns = np.array([0.01, 0.02, -0.01, 0.03, 0.04])
    weights = np.array([0.6, 0.3, 0.1])
    indicator = return_weight_indicator(returns, weights)
    assert np.isnan(indicator[:2]).all()
    assert np.isclose(indicator[2], 0.6 * -0.01 + 0.3 * 0.02 + 0.1 * 0.01)
    assert np.isclose(indicator[4], 0.6 * 0.04 + 0.3 * 0.03 + 0.1 * -0.01)


def test_long_cash_execution_lags_signal_exactly_one_period():
    risky = np.array([0.1, -0.2, 0.3, 0.4])
    cash = np.array([0.01, 0.01, 0.01, 0.01])
    indicator = np.array([1.0, -1.0, 1.0, -1.0])
    actual = long_cash_strategy_returns(risky, cash, indicator)
    assert np.isnan(actual[0])
    np.testing.assert_allclose(actual[1:], [-0.2, 0.01, 0.4])


def test_invalid_transition_probabilities_fail_closed():
    with pytest.raises(ValueError):
        expanded_state_transition_matrix(q=4, s=4, alpha=0.3, beta=0.1)

def test_end_to_end_semi_markov_weight_builder_returns_30_finite_weights():
    bull_durations = [12, 15, 17, 18, 20, 22, 24, 27, 29, 31, 35, 40, 44, 48]
    bear_durations = [8, 10, 11, 12, 13, 15, 17, 19, 21, 23, 25, 28, 31, 34]
    result = fit_semi_markov_optimal_weights(
        bull_durations, bear_durations,
        bull_mean=0.25 / 12, bear_mean=-0.24 / 12,
        bull_std=0.1627 / np.sqrt(12), bear_std=0.1786 / np.sqrt(12),
    )
    weights = result["return_weights"]
    assert len(weights) == 30
    assert np.isfinite(weights).all()
    assert np.isclose(weights.sum(), 1.0)
    assert result["transition_matrix"].shape == (
        result["bull_duration_fit"].q + result["bear_duration_fit"].q,
    ) * 2


def test_markov_ema_rejects_nonpersistent_transition_process():
    with pytest.raises(ValueError):
        markov_ema_parameters(
            alpha=0.7,
            beta=0.4,
            bull_mean=0.02,
            bear_mean=-0.02,
            bull_std=0.05,
            bear_std=0.05,
        )

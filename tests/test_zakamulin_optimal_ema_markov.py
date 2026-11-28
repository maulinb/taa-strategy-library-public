import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_optimal_ema_markov import (
    annualized_to_monthly,
    apply_signal_next_period,
    ema_direction_signal,
    ema_return_indicator,
    estimate_parameters_from_states,
    optimal_ema_parameters,
)


def test_paper_reported_sp500_parameters_reproduce_optimal_nine_month_ema():
    # Rounded values from Table 1 of SSRN 4092437. The paper reports
    # alpha=3.50%, beta=7.42%, bull/bear means 23.79%/-28.69%,
    # volatilities 16.19%/19.70%, all annualized.
    mu_bull, sigma_bull = annualized_to_monthly(0.2379, 0.1619)
    mu_bear, sigma_bear = annualized_to_monthly(-0.2869, 0.1970)
    params = optimal_ema_parameters(
        alpha=0.035,
        beta=0.0742,
        mu_bull=mu_bull,
        mu_bear=mu_bear,
        sigma_bull=sigma_bull,
        sigma_bear=sigma_bear,
    )
    assert np.isclose(params.decay, 0.797, atol=0.001)
    assert np.isclose(params.equivalent_ema_window, 8.85, atol=0.03)


def test_paper_formula_matches_direct_autocorrelation_and_quadratic_root():
    p = optimal_ema_parameters(0.05, 0.10, 0.02, -0.02, 0.05, 0.06)
    assert np.isclose(p.persistence, 1.0 - 0.05 - 0.10)
    assert p.arma_d > 1.0
    assert 0.0 < p.decay < 1.0
    # d=(lambda + lambda^-1)/2, equivalent to the paper's quadratic.
    assert np.isclose(p.arma_d, 0.5 * (p.decay + 1.0 / p.decay))


def test_estimator_uses_state_transition_labels_and_monthly_moments():
    idx = pd.date_range("2000-01-31", periods=8, freq="ME")
    returns = pd.Series([.02, .01, -.01, -.02, .01, .02, -.03, -.01], index=idx)
    states = pd.Series(["bull", "bull", "bull", "bear", "bear", "bull", "bull", "bear"], index=idx)
    got = estimate_parameters_from_states(returns, states)
    assert np.isclose(got["alpha"], 1 / 3)
    assert np.isclose(got["beta"], 1 / 2)
    assert got["n_bull"] == 5
    assert got["n_bear"] == 3


def test_transition_estimator_does_not_bridge_missing_months():
    idx = pd.date_range("2000-01-31", periods=8, freq="ME")
    returns = pd.Series([.01, .02, np.nan, -.01, -.02, .01, -.02, -.01], index=idx)
    states = pd.Series(["bull", "bull", "bear", "bull", "bear", "bull", "bear", "bear"], index=idx)
    got = estimate_parameters_from_states(returns, states)
    # Jan->Feb bull->bull; Apr->May bull->bear; May->Jun bear->bull;
    # Jun->Jul bull->bear; Jul->Aug bear->bear. No Feb->Apr bridge.
    assert np.isclose(got["alpha"], 2 / 3)
    assert np.isclose(got["beta"], 1 / 2)


def test_ema_is_causal_and_resets_after_missing_observation():
    idx = pd.date_range("2020-01-31", periods=6, freq="ME")
    r = pd.Series([.01, .02, -.01, .03, np.nan, -.02], index=idx)
    original = ema_return_indicator(r, .8, min_history=2)
    changed = r.copy()
    changed.iloc[4:] = .9
    altered = ema_return_indicator(changed, .8, min_history=2)
    pd.testing.assert_series_equal(original.iloc[:4], altered.iloc[:4])
    assert np.isnan(original.iloc[4])
    assert np.isnan(original.iloc[5])


def test_signal_is_positive_vs_negative_and_executes_next_period():
    idx = pd.date_range("2020-01-31", periods=4, freq="ME")
    indicator = pd.Series([.01, -.01, 0.0, np.nan], index=idx)
    signal = ema_direction_signal(indicator)
    assert list(signal.iloc[:3]) == [1.0, -1.0, -1.0]
    risky = pd.Series([.10, .20, -.10, .05], index=idx)
    rf = pd.Series([.01] * 4, index=idx)
    result = apply_signal_next_period(signal, risky)
    assert np.isnan(result.iloc[0])
    assert np.isclose(result.iloc[1], .20)
    assert np.isclose(result.iloc[2], .10)
    assert np.isclose(result.iloc[3], -.05)


@pytest.mark.parametrize("args", [
    (0.0, .1, .02, -.02, .05, .05),
    (.1, 0.0, .02, -.02, .05, .05),
    (.1, .1, .02, -.02, 0.0, .05),
])
def test_invalid_model_parameters_fail_closed(args):
    with pytest.raises(ValueError):
        optimal_ema_parameters(*args)

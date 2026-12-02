import numpy as np
import pandas as pd

from research.sandbox.zakamulin_regime_optimal_fulltext import market_regimes
from research.sandbox.zakamulin_regime_optimal_market import (
    _annualized_paper_sharpe,
    _dsm_weights_from_mixing,
    _oos_strategy,
    fit_dsm_weights,
)


def test_four_state_dsm_weights_keep_bull_bear_fixed_and_transition_weights_bounded():
    index = pd.date_range("1926-07-31", periods=240, freq="ME")
    states = pd.Series(np.tile([0, 1, 2, 3], 60), index=index)
    rng = np.random.default_rng(6376479)
    state_means = states.map({0: 0.012, 1: 0.003, 2: -0.009, 3: 0.004}).to_numpy()
    excess = pd.Series(state_means + rng.normal(0.0, 0.025, len(index)), index=index)
    rf = pd.Series(0.001, index=index)

    weights = fit_dsm_weights(excess, rf, states, index[-1])

    assert weights[0] == 1.0
    assert weights[2] == -1.0
    assert -1.0 <= weights[1] <= 1.0
    assert -1.0 <= weights[3] <= 1.0


def test_market_oos_applies_decision_date_regime_weight_once_to_next_month():
    index = pd.date_range("1968-10-31", periods=8, freq="ME")
    panel = pd.DataFrame(
        {
            "market_excess": [0.01, -0.02, 0.03, 0.04, -0.01, 0.02, -0.03, 0.01],
            "market_total": [0.012, -0.018, 0.032, 0.042, -0.008, 0.022, -0.028, 0.012],
            "rf": [0.002] * len(index),
        },
        index=index,
    )
    regimes = pd.Series([0, 1, 2, 3, 0, 1, 2, 3], index=index)
    weights = {0: 1.0, 1: 0.4, 2: -0.2, 3: 0.1}

    excess, total = _oos_strategy(panel, regimes, weights, "1968-12-31")

    first_oos = pd.Timestamp("1969-01-31")
    expected_excess = weights[int(regimes.loc[pd.Timestamp("1968-12-31")])] * panel.loc[first_oos, "market_excess"]
    assert excess.index[0] == first_oos
    assert np.isclose(excess.loc[first_oos], expected_excess)
    assert np.isclose(total.loc[first_oos], panel.loc[first_oos, "rf"] + expected_excess)


def test_paper_sharpe_uses_strategy_excess_return_volatility():
    excess = pd.Series([0.02, -0.01, 0.03, 0.01, -0.02, 0.015])
    total = excess + 0.05
    expected = excess.mean() * np.sqrt(12.0) / excess.std(ddof=1)
    assert np.isclose(_annualized_paper_sharpe(excess, total), expected)


def test_dsm_excess_sharpe_weights_are_invariant_to_risk_free_series():
    index = pd.date_range("1926-07-31", periods=240, freq="ME")
    states = pd.Series(np.tile([0, 1, 2, 3], 60), index=index)
    rng = np.random.default_rng(6376480)
    means = states.map({0: 0.012, 1: 0.003, 2: -0.009, 3: 0.004}).to_numpy()
    excess = pd.Series(means + rng.normal(0.0, 0.025, len(index)), index=index)
    rf_low = pd.Series(0.001, index=index)
    rf_high = pd.Series(0.05, index=index)
    low = fit_dsm_weights(excess, rf_low, states, index[-1])
    high = fit_dsm_weights(excess, rf_high, states, index[-1])
    assert low == high


def test_paper_12_month_market_regime_signal_is_arithmetic_sum():
    index = pd.date_range("2000-01-31", periods=12, freq="ME")
    excess = pd.Series([0.20, -0.18] * 6, index=index)
    # Arithmetic sum is positive (+12%), while compounded return is negative.
    assert excess.sum() > 0.0
    assert (1.0 + excess).prod() - 1.0 < 0.0
    regimes = market_regimes(excess, n_regimes=2)
    assert regimes.iloc[-1] == 0.0


def test_dsm_convex_mixing_coefficients_map_to_signed_exposures():
    assert _dsm_weights_from_mixing(0.0, 0.0) == {0: 1.0, 1: 1.0, 2: -1.0, 3: -1.0}
    assert _dsm_weights_from_mixing(1.0, 1.0) == {0: 1.0, 1: -1.0, 2: -1.0, 3: 1.0}
    assert _dsm_weights_from_mixing(0.5, 0.5) == {0: 1.0, 1: 0.0, 2: -1.0, 3: 0.0}


def test_dsm_mixing_coefficients_reject_values_outside_paper_bounds():
    import pytest

    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        _dsm_weights_from_mixing(-0.01, 0.5)
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        _dsm_weights_from_mixing(0.5, 1.01)


def test_market_regime_zero_boundary_is_nonpositive_bear():
    index = pd.date_range("2000-01-31", periods=12, freq="ME")
    # Eleven +1% months and one -11% month produce an exact zero arithmetic sum.
    excess = pd.Series([0.01] * 11 + [-0.11], index=index)
    assert np.isclose(excess.sum(), 0.0)
    assert market_regimes(excess, n_regimes=2).iloc[-1] == 1.0
    assert market_regimes(excess, n_regimes=4).iloc[-1] == 2.0


def test_four_state_zero_fast_return_is_negative_fast_signal():
    index = pd.date_range("2000-01-31", periods=12, freq="ME")
    excess = pd.Series([0.02] * 11 + [0.0], index=index)
    # Positive slow momentum with a zero (non-positive) final month is Correction.
    assert market_regimes(excess, n_regimes=4).iloc[-1] == 1.0

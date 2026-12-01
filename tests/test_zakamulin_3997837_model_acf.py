import numpy as np

from research.sandbox.zakamulin_3997837_model_acf import (
    PAPER_CALIBRATIONS,
    build_model_acf_tables,
)
from research.sandbox.zakamulin_two_state_optimal_trend import (
    first_order_aggregated_return_autocorrelation,
    regime_return_autocorrelations,
)


def test_first_order_aggregated_return_acf_matches_paper_matrix_formula():
    rho = np.array([1.0, 0.4, 0.2, 0.1, 0.05])
    assert np.isclose(first_order_aggregated_return_autocorrelation(rho, 1), rho[1])
    r_matrix = np.array([[1.0, 0.4], [0.4, 1.0]])
    u_matrix = np.array([[0.2, 0.1], [0.4, 0.2]])
    expected = u_matrix.sum() / r_matrix.sum()
    assert np.isclose(first_order_aggregated_return_autocorrelation(rho, 2), expected)


def test_first_order_aggregated_return_acf_rejects_insufficient_lags():
    try:
        first_order_aggregated_return_autocorrelation(np.array([1.0, 0.2, 0.1]), 2)
    except ValueError as exc:
        assert "rho[0] through rho[2k-1]" in str(exc)
    else:
        raise AssertionError("Expected a missing-lag validation error")


def test_paper_3997837_table_one_calibrations_are_distinct_and_complete():
    sp = PAPER_CALIBRATIONS["sp_composite"]
    djia = PAPER_CALIBRATIONS["djia"]
    assert np.isclose(sp.mean_bull_duration_months, 29.03)
    assert np.isclose(sp.mean_bear_duration_months, 14.52)
    assert np.isclose(sp.annual_bull_mean, 0.23)
    assert np.isclose(sp.annual_bear_mean, -0.2733)
    assert np.isclose(sp.annual_bull_volatility, 0.1551)
    assert np.isclose(sp.annual_bear_volatility, 0.1847)
    assert np.isclose(djia.mean_bull_duration_months, 27.11)
    assert np.isclose(djia.mean_bear_duration_months, 13.00)
    assert np.isclose(djia.annual_bull_mean, 0.2392)
    assert np.isclose(djia.annual_bear_mean, -0.2887)
    assert np.isclose(djia.annual_bull_volatility, 0.1595)
    assert np.isclose(djia.annual_bear_volatility, 0.1908)


def test_nb4_model_reproduces_short_momentum_then_medium_term_reversal():
    for market, parameters in PAPER_CALIBRATIONS.items():
        rho, _ = regime_return_autocorrelations(4, 4, 60, parameters)
        ac1 = np.array(
            [first_order_aggregated_return_autocorrelation(rho, k) for k in range(1, 31)]
        )
        assert rho[1] > 0.0
        assert np.any(rho[10:30] < 0.0)
        assert ac1[2:9].max() > 0.0
        assert np.any(ac1[11:20] < 0.0)


def test_markov_nb1_has_no_medium_term_negative_reversal_in_paper_calibration():
    for parameters in PAPER_CALIBRATIONS.values():
        rho, _ = regime_return_autocorrelations(1, 1, 60, parameters)
        ac1 = np.array(
            [first_order_aggregated_return_autocorrelation(rho, k) for k in range(1, 31)]
        )
        assert np.all(rho[1:] > 0.0)
        assert np.all(ac1 > 0.0)


def test_paper_3997837_runner_builds_all_market_q_and_horizon_rows():
    acf, ac1, summary = build_model_acf_tables(n_lags=60, max_aggregation_months=30)
    assert len(acf) == 2 * 4 * 60
    assert len(ac1) == 2 * 4 * 30
    assert len(summary) == 2 * 4
    assert set(acf["market"]) == {"sp_composite", "djia"}
    assert set(acf["q"]) == {1, 2, 3, 4}
    nb4 = summary.loc[summary["q"].eq(4)]
    assert nb4["acf_first_negative_lag"].notna().all()
    assert nb4["ac1_first_negative_horizon"].notna().all()

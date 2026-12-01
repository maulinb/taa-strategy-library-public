import numpy as np
import pandas as pd
import pytest

from research.sandbox.zakamulin_7318318_cost_validation import drift_aware_one_way_turnover, _metrics


def test_turnover_uses_prior_holdings_after_return_drift():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    columns = ["A", "B", "CASH"]
    target = pd.DataFrame([[0.5, 0.5, 0.0], [0.5, 0.5, 0.0]], index=index, columns=columns)
    relatives = pd.DataFrame([[1.0, 1.0, 1.0], [1.2, 1.0, 1.0]], index=index, columns=columns)
    turnover = drift_aware_one_way_turnover(target, relatives)
    assert np.isclose(turnover.iloc[0], 1.0)  # deploy from cash
    assert np.isclose(turnover.iloc[1], 0.5 * (0.5454545454545454 - 0.5) * 2.0)


def test_turnover_is_zero_when_drifted_portfolio_already_matches_target():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    columns = ["A", "B", "CASH"]
    target = pd.DataFrame([[0.5, 0.5, 0.0], [0.5, 0.5, 0.0]], index=index, columns=columns)
    relatives = pd.DataFrame(1.0, index=index, columns=columns)
    turnover = drift_aware_one_way_turnover(target, relatives)
    assert np.isclose(turnover.iloc[1], 0.0)


def test_turnover_rejects_misaligned_inputs():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    target = pd.DataFrame(0.0, index=index, columns=["A", "CASH"])
    relatives = pd.DataFrame(1.0, index=index, columns=["B", "CASH"])
    try:
        drift_aware_one_way_turnover(target, relatives)
    except ValueError:
        return
    raise AssertionError("Expected alignment validation to fail")



def test_cost_validation_sharpe_uses_total_return_volatility():
    index = pd.date_range("2020-01-31", periods=4, freq="ME")
    total = pd.Series([0.02, -0.01, 0.03, 0.00], index=index)
    rf = pd.Series([0.001, 0.001, 0.001, 0.001], index=index)
    result = _metrics(total, rf)
    expected = (total - rf).mean() * 12.0 / (total.std(ddof=1) * np.sqrt(12.0))
    assert np.isclose(result["Sharpe"], expected)


def test_turnover_fails_closed_when_a_held_asset_return_is_missing():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    target = pd.DataFrame(
        [[0.5, 0.5, 0.0], [0.5, 0.5, 0.0]],
        index=index, columns=["A", "B", "CASH"],
    )
    relatives = pd.DataFrame(
        [[1.0, 1.0, 1.0], [np.nan, 1.0, 1.0]],
        index=index, columns=target.columns,
    )
    try:
        drift_aware_one_way_turnover(target, relatives)
    except ValueError as exc:
        assert "held assets" in str(exc)
    else:
        raise AssertionError("Missing held-asset return must not be silently skipped")


def test_missing_return_for_zero_weight_asset_does_not_break_turnover():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    target = pd.DataFrame(
        [[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]],
        index=index, columns=["A", "B", "CASH"],
    )
    relatives = pd.DataFrame(
        [[1.0, 1.0, 1.0], [1.1, np.nan, 1.0]],
        index=index, columns=target.columns,
    )
    turnover = drift_aware_one_way_turnover(target, relatives)
    assert np.isclose(turnover.iloc[1], 0.0)


def test_lagged_portfolio_returns_fail_on_missing_held_asset_but_ignore_zero_weight_nan():
    from research.sandbox.zakamulin_7318318_cost_validation import lagged_portfolio_total_returns
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    target = pd.DataFrame(
        [[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]],
        index=index, columns=["A", "B", "CASH"],
    )
    relatives = pd.DataFrame(
        [[1.0, 1.0, 1.0], [1.1, np.nan, 1.0]],
        index=index, columns=target.columns,
    )
    result = lagged_portfolio_total_returns(target, relatives)
    assert np.isclose(result.iloc[1], 0.10)
    relatives.loc[index[1], "A"] = np.nan
    try:
        lagged_portfolio_total_returns(target, relatives)
    except ValueError as exc:
        assert "held assets" in str(exc)
    else:
        raise AssertionError("Missing held-asset return must fail closed")


def test_period_windows_include_full_oos_and_decade_slices():
    from research.sandbox.zakamulin_7318318_cost_validation import PERIOD_WINDOWS
    assert set(PERIOD_WINDOWS) == {"full_oos", "1990s", "2000s", "2010s", "2020s"}
    assert PERIOD_WINDOWS["2000s"] == ("2000-01-01", "2009-12-31")


def test_turnover_rejects_nonpositive_drifted_portfolio_wealth():
    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    target = pd.DataFrame(
        [[1.0, 0.0], [1.0, 0.0]], index=index, columns=["A", "CASH"]
    )
    relatives = pd.DataFrame(
        [[1.0, 1.0], [-0.5, 1.0]], index=index, columns=target.columns
    )
    try:
        drift_aware_one_way_turnover(target, relatives)
    except ValueError as exc:
        assert "Non-positive" in str(exc)
    else:
        raise AssertionError("Non-positive portfolio wealth must not be skipped")


def test_one_way_costs_reduce_monthly_wealth_monotonically():
    from research.sandbox.zakamulin_7318318_cost_validation import (
        apply_one_way_transaction_cost,
    )

    index = pd.date_range("2020-01-31", periods=4, freq="ME")
    gross = pd.Series([0.02, -0.01, 0.03, 0.005], index=index)
    turnover = pd.Series([0.0, 0.25, 0.75, 1.0], index=index)
    net_0 = apply_one_way_transaction_cost(gross, turnover, 0.0)
    net_5 = apply_one_way_transaction_cost(gross, turnover, 5.0)
    net_25 = apply_one_way_transaction_cost(gross, turnover, 25.0)

    np.testing.assert_allclose(net_0, gross, atol=1e-15)
    assert (net_5 <= net_0 + 1e-15).all()
    assert (net_25 <= net_5 + 1e-15).all()
    wealth_0 = float((1.0 + net_0).prod())
    wealth_5 = float((1.0 + net_5).prod())
    wealth_25 = float((1.0 + net_25).prod())
    assert wealth_25 <= wealth_5 <= wealth_0


def test_one_way_cost_helper_rejects_invalid_inputs():
    from research.sandbox.zakamulin_7318318_cost_validation import (
        apply_one_way_transaction_cost,
    )

    index = pd.date_range("2020-01-31", periods=2, freq="ME")
    gross = pd.Series([0.01, 0.02], index=index)
    turnover = pd.Series([0.1, 0.2], index=index)
    with pytest.raises(ValueError, match="non-negative"):
        apply_one_way_transaction_cost(gross, turnover, -1.0)
    with pytest.raises(ValueError, match="identical indexes"):
        apply_one_way_transaction_cost(gross, turnover.iloc[::-1], 5.0)
    with pytest.raises(ValueError, match="non-positive post-trade wealth"):
        apply_one_way_transaction_cost(
            gross, pd.Series([300.0, 0.2], index=index), 50.0
        )

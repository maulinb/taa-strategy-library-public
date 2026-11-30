import numpy as np
import pandas as pd

from research.sandbox.zakamulin_7318318_cost_validation import drift_aware_one_way_turnover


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

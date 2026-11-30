import numpy as np
import pandas as pd

from research.sandbox.zakamulin_6376479_regime_convention_audit import regime_labels


def test_compound_simple_and_log_regimes_match_for_small_returns():
    idx = pd.date_range("2000-01-31", periods=14, freq="ME")
    r = pd.Series([0.01, -0.005, 0.02, 0.01, -0.01, 0.005,
                   0.015, -0.002, 0.008, 0.004, -0.006, 0.012,
                   0.01, -0.02], index=idx)
    compound = regime_labels(r, 2, "compound_simple")
    log_compound = regime_labels(r, 2, "compound_log")
    assert compound.iloc[:11].isna().all()
    assert compound.iloc[11:].notna().all()
    assert np.array_equal(compound.iloc[11:].to_numpy(), log_compound.iloc[11:].to_numpy())


def test_arithmetic_sum_is_a_distinct_explicit_convention():
    idx = pd.date_range("2000-01-31", periods=12, freq="ME")
    r = pd.Series([0.20, -0.18] * 6, index=idx)
    compounded = regime_labels(r, 2, "compound_simple")
    summed = regime_labels(r, 2, "arithmetic_sum")
    assert compounded.iloc[-1] != summed.iloc[-1]


def test_four_state_mapping_uses_current_month_sign_and_trailing_sign():
    idx = pd.date_range("2000-01-31", periods=13, freq="ME")
    r = pd.Series([0.01] * 12 + [-0.02], index=idx)
    labels = regime_labels(r, 4, "arithmetic_sum")
    assert labels.iloc[-1] == 1.0  # positive slow trend, negative fast return

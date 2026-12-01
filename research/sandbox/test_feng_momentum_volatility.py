"""Unit tests for the Feng et al. expanding inverse-variance overlay.

Run from the repository root:
    python -m pytest research/sandbox/test_feng_momentum_volatility.py -q
"""

import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_feng_momentum_volatility import (
    expanding_inverse_variance_weights,
)


def test_weights_are_capped_and_nonnegative():
    idx = pd.date_range("2000-01-31", periods=80, freq="ME")
    r = pd.Series(np.random.default_rng(7).normal(0.006, 0.04, len(idx)), index=idx)
    w = expanding_inverse_variance_weights(r, lookback_months=12, max_leverage=3.0)

    valid = w.dropna()
    assert len(valid) > 0
    assert (valid >= 0).all()
    assert (valid <= 3.0).all()
    assert np.isfinite(valid.to_numpy()).all()


def test_first_signal_requires_twelve_completed_returns():
    idx = pd.date_range("2000-01-31", periods=20, freq="ME")
    r = pd.Series(0.01, index=idx)
    w = expanding_inverse_variance_weights(r, lookback_months=12, max_leverage=3.0)

    # A constant series has zero variance, so no finite inverse-variance signal.
    assert w.isna().all()

    r.iloc[4:] = [0.01, -0.02, 0.015, 0.03, -0.01, 0.02, 0.005, -0.015,
                  0.012, 0.025, -0.018, 0.009, 0.014, -0.006, 0.021, -0.011]
    w = expanding_inverse_variance_weights(r, lookback_months=12, max_leverage=3.0)
    assert w.first_valid_index() == idx[11]


def test_future_returns_do_not_change_past_weights():
    idx = pd.date_range("2000-01-31", periods=60, freq="ME")
    rng = np.random.default_rng(11)
    r = pd.Series(rng.normal(0.004, 0.03, len(idx)), index=idx)
    baseline = expanding_inverse_variance_weights(r)

    changed = r.copy()
    changed.loc[idx[40]:] = changed.loc[idx[40]:] * 7.0 + 0.2
    altered = expanding_inverse_variance_weights(changed)

    pd.testing.assert_series_equal(
        baseline.loc[:idx[39]],
        altered.loc[:idx[39]],
    )

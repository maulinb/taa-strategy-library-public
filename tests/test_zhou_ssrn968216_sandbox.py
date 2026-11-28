import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_zhou_ssrn968216 import (
    EstimatedGeneralizedMATiming, daily_strategy_returns, estimate_gma_coefficients,
    geometric_ma_signal, gma_weights,
)


def panel(n=700):
    idx = pd.bdate_range("2010-01-01", periods=n)
    rng = np.random.default_rng(23)
    rets = rng.normal(0.0004, 0.01, n)
    asset = 100.0 * np.cumprod(1.0 + rets)
    rf = 100.0 * np.cumprod(np.full(n, 1.00002))
    return pd.DataFrame({"SPY": asset, "RF": rf}, index=idx)


class TestZhouSSRN968216(unittest.TestCase):
    def test_geometric_ma_signal_warmup(self):
        s = geometric_ma_signal(pd.Series([10., 11., 12., 13.]), 3)
        self.assertTrue(s.iloc[:2].isna().all())
        self.assertEqual(s.iloc[2], 1.0)

    def test_moment_estimator_uses_lagged_signal(self):
        idx = pd.RangeIndex(8)
        r = pd.Series([.01, .02, .03, .04, .05, .06, .07, .08], index=idx)
        eta = pd.Series([0., 1., 0., 1., 0., 1., 0., 1.], index=idx)
        out = estimate_gma_coefficients(r, eta, min_observations=3)
        # At t=3, the pair for return 3 uses signal 2, not signal 3.
        self.assertAlmostEqual(out.loc[3, "b2"], np.mean([0., 1., 0.]))
        self.assertAlmostEqual(out.loc[3, "b1"], np.mean([.02 * 0., .03 * 1., .04 * 0.]))

    def test_future_data_does_not_change_prior_weights(self):
        p = panel()
        base = gma_weights(p, "SPY", 50, 100)
        cutoff = p.index[500]
        changed = p.copy()
        changed.loc[changed.index > cutoff, "SPY"] *= 1.5
        revised = gma_weights(changed, "SPY", 50, 100)
        pd.testing.assert_frame_equal(base.loc[:cutoff], revised.loc[:cutoff])

    def test_weights_are_unshifted_decisions_and_sum_to_one(self):
        p = panel()
        w = gma_weights(p, "SPY", 50, 100)
        np.testing.assert_allclose(w.sum(axis=1), 1.0)
        self.assertTrue((w.iloc[:99]["RF"] == 1.0).all())
        result = EstimatedGeneralizedMATiming("SPY", 50, 100).run(p, log_progress=False)
        pd.testing.assert_frame_equal(result.B, w)
        self.assertTrue(np.isfinite(daily_strategy_returns(p, "SPY", 50, 100).dropna()).all())

    def test_degenerate_signal_falls_back_to_fixed_rule(self):
        idx = pd.RangeIndex(20)
        r = pd.Series(np.linspace(.001, .02, 20), index=idx)
        eta = pd.Series(1.0, index=idx)
        out = estimate_gma_coefficients(r, eta, min_observations=5)
        self.assertTrue((out.loc[5:, "xi_mv"] == 0.0).all())
        self.assertTrue(out.loc[5:, "xi_fix"].notna().all())


if __name__ == "__main__":
    unittest.main()

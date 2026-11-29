import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_zhou_ssrn968216 import (
    EstimatedGeneralizedMATiming,
    apply_limited_liability,
    daily_strategy_returns,
    estimate_gma_coefficients,
    geometric_ma_signal,
    gma_weights,
    performance,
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


    def test_ex_dividend_price_is_used_for_signal_and_missing_prices_are_cash(self):
        p = panel()
        p["PRICE"] = 100.0 * np.exp(
            np.arange(len(p)) * 0.0001 + 0.12 * np.sin(np.arange(len(p)) / 17.0)
        )
        p.loc[p.index[400], "PRICE"] = np.nan
        weights = gma_weights(p, "SPY", 50, 100, price_col="PRICE")
        self.assertEqual(weights.loc[p.index[400], "SPY"], 0.0)
        self.assertEqual(weights.loc[p.index[400], "RF"], 1.0)
        self.assertEqual(len(weights), len(p))
        total_return_signal_weights = gma_weights(p, "SPY", 50, 100)
        self.assertFalse(weights.equals(total_return_signal_weights))

    def test_live_exposure_bounds_are_an_explicit_overlay(self):
        p = panel()
        paper_weights = gma_weights(p, "SPY", 50, 100)
        bounded_weights = gma_weights(
            p, "SPY", 50, 100, weight_bounds=(0.0, 1.0)
        )
        np.testing.assert_allclose(
            bounded_weights["SPY"],
            paper_weights["SPY"].clip(0.0, 1.0),
        )
        self.assertTrue(bounded_weights["SPY"].between(0.0, 1.0).all())
        np.testing.assert_allclose(bounded_weights.sum(axis=1), 1.0)

    def test_class_uses_ex_dividend_signal_and_exposure_bounds(self):
        p = panel()
        p["PRICE"] = 100.0 * np.exp(
            np.arange(len(p)) * 0.0001 + 0.12 * np.sin(np.arange(len(p)) / 17.0)
        )
        expected = gma_weights(
            p, "SPY", 50, 100, price_col="PRICE", weight_bounds=(0.0, 1.0)
        )
        result = EstimatedGeneralizedMATiming(
            "SPY", 50, 100, price_col="PRICE", weight_bounds=(0.0, 1.0)
        ).run(p, log_progress=False)
        pd.testing.assert_frame_equal(result.B, expected)

    def test_transaction_costs_reduce_bounded_gma_returns(self):
        p = panel()
        gross = daily_strategy_returns(
            p, "SPY", 50, 100, weight_bounds=(0.0, 1.0)
        )
        net = daily_strategy_returns(
            p,
            "SPY",
            50,
            100,
            weight_bounds=(0.0, 1.0),
            transaction_cost_bps=25.0,
        )
        valid = gross.notna() & net.notna()
        self.assertTrue((net.loc[valid] <= gross.loc[valid] + 1e-15).all())
        self.assertLess(
            float((1.0 + net.loc[valid]).prod()),
            float((1.0 + gross.loc[valid]).prod()),
        )

    def test_future_signal_prices_do_not_change_prior_bounded_weights(self):
        p = panel()
        p["PRICE"] = 100.0 * np.exp(
            np.arange(len(p)) * 0.0001 + 0.12 * np.sin(np.arange(len(p)) / 17.0)
        )
        base = gma_weights(p, "SPY", 50, 100, price_col="PRICE", weight_bounds=(0.0, 1.0))
        cutoff = p.index[500]
        changed = p.copy()
        changed.loc[changed.index > cutoff, "PRICE"] *= 1.5
        revised = gma_weights(
            changed, "SPY", 50, 100, price_col="PRICE", weight_bounds=(0.0, 1.0)
        )
        pd.testing.assert_frame_equal(base.loc[:cutoff], revised.loc[:cutoff])


    def test_limited_liability_stops_at_total_loss(self):
        returns = pd.Series([0.02, -1.25, 0.05, -0.10])
        actual = apply_limited_liability(returns)
        np.testing.assert_allclose(actual, [0.02, -1.0, 0.0, 0.0])
        stats = performance(returns)
        self.assertEqual(stats["maxdd"], -1.0)
        self.assertTrue(np.isnan(stats["cagr"]))


if __name__ == "__main__":
    unittest.main()

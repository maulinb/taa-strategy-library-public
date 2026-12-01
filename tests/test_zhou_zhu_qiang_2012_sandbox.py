import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_zhou_zhu_qiang_2012 import (
    ZhouZhuQiang2012GMA,
    arithmetic_ma_signal,
    constrained_gma_allocation,
    daily_strategy_returns,
    estimate_constant_vol_coefficients,
    estimate_full_sample_gma_coefficients,
    estimate_garch11_variance,
    estimate_garch_gma_coefficients,
    full_sample_gma_weights,
    gma_weights,
    log_excess_returns,
    performance,
    portfolio_returns_from_weights,
    validate_panel,
)


def sample_panel(n=900):
    idx = pd.bdate_range("2000-01-03", periods=n)
    rng = np.random.default_rng(2012)
    asset_returns = rng.normal(0.00035, 0.012, n)
    rf_returns = np.full(n, 0.00002)
    asset = 100.0 * np.cumprod(1.0 + asset_returns)
    rf = 100.0 * np.cumprod(1.0 + rf_returns)
    return pd.DataFrame({"SPY": asset, "RF": rf}, index=idx)


class TestZhouZhuQiang2012(unittest.TestCase):
    def test_arithmetic_ma_signal_and_warmup(self):
        prices = pd.Series([10.0, 11.0, 12.0, 10.0, 14.0])
        signal = arithmetic_ma_signal(prices, lookback=3)
        self.assertTrue(signal.iloc[:2].isna().all())
        self.assertEqual(signal.iloc[2], 1.0)
        self.assertEqual(signal.iloc[3], 0.0)
        self.assertEqual(signal.iloc[4], 1.0)

    def test_arithmetic_ma_restarts_at_price_source_boundary(self):
        prices = pd.Series([10.0, 11.0, 12.0, 100.0, 90.0, 110.0, 120.0])
        segment = pd.Series(["dow", "dow", "dow", "sp", "sp", "sp", "sp"])
        signal = arithmetic_ma_signal(prices, lookback=2, segment=segment)
        self.assertTrue(signal.iloc[[0, 3]].isna().all())
        self.assertEqual(signal.iloc[1], 1.0)
        self.assertEqual(signal.iloc[2], 1.0)
        self.assertEqual(signal.iloc[4], 0.0)
        self.assertEqual(signal.iloc[5], 1.0)

    def test_log_excess_returns_follow_paper_definition(self):
        asset = pd.Series([100.0, 101.0, 102.01])
        rf = pd.Series([100.0, 100.01, 100.02])
        result = log_excess_returns(asset, rf)
        expected = np.log(asset).diff() - np.log(rf).diff()
        pd.testing.assert_series_equal(result, expected.rename("log_excess_return"))

    def test_constant_variance_coefficients_match_closed_form(self):
        r = pd.Series([0.01, -0.02, 0.03, 0.02, -0.01, 0.04, 0.01])
        eta = pd.Series([0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0])
        out = estimate_constant_vol_coefficients(r, eta, min_observations=4)
        # At t=5, returns 1..5 pair with signals 0..4.
        paired_r = r.iloc[1:6].to_numpy()
        paired_eta = eta.iloc[:5].to_numpy()
        m1 = paired_r.mean()
        m2 = np.mean(paired_r * paired_eta)
        p = paired_eta.mean()
        variance = paired_r.var(ddof=1)
        expected_fix = (m1 - m2) / (variance * (1.0 - p))
        expected_mv = (m2 - p * m1) / (variance * p * (1.0 - p))
        self.assertAlmostEqual(out.loc[5, "xi_fix"], expected_fix)
        self.assertAlmostEqual(out.loc[5, "xi_mv"], expected_mv)

    def test_estimator_pairs_completed_return_with_prior_signal(self):
        r = pd.Series([0.01, 0.02, 0.03, 0.04, 0.05, 0.06], index=pd.RangeIndex(6))
        eta = pd.Series([1.0, 0.0, 1.0, 0.0, 1.0, 0.0], index=pd.RangeIndex(6))
        out = estimate_constant_vol_coefficients(r, eta, min_observations=3)
        self.assertAlmostEqual(out.loc[3, "p"], np.mean([1.0, 0.0, 1.0]))
        self.assertAlmostEqual(out.loc[3, "m2"], np.mean([0.02, 0.03, 0.04] * np.array([1.0, 0.0, 1.0])))

    def test_future_prices_do_not_change_prior_decisions(self):
        panel = sample_panel()
        base = gma_weights(panel, "SPY", 50, 100, gamma=4.0)
        cutoff = panel.index[650]
        changed = panel.copy()
        changed.loc[changed.index > cutoff, "SPY"] *= 1.7
        revised = gma_weights(changed, "SPY", 50, 100, gamma=4.0)
        pd.testing.assert_frame_equal(base.loc[:cutoff], revised.loc[:cutoff])

    def test_weights_are_bounded_and_unshifted_in_algo_runner(self):
        panel = sample_panel()
        weights = gma_weights(panel, "SPY", 50, 100, gamma=4.0)
        self.assertTrue((weights["SPY"] >= 0.0).all())
        self.assertTrue((weights["SPY"] <= 1.0).all())
        np.testing.assert_allclose(weights.sum(axis=1), 1.0)
        self.assertTrue((weights.iloc[:49]["SPY"] == 0.0).all())
        result = ZhouZhuQiang2012GMA("SPY", lookback=50, min_observations=100, gamma=4.0).run(panel, log_progress=False)
        pd.testing.assert_frame_equal(result.B, weights)

    def test_base_runner_returns_match_single_lag_direct_calculation(self):
        panel = sample_panel(700)
        algo = ZhouZhuQiang2012GMA("SPY", lookback=50, min_observations=100, gamma=4.0)
        result = algo.run(panel, log_progress=False)
        expected = daily_strategy_returns(panel, asset_col="SPY", lookback=50, min_observations=100, gamma=4.0)
        actual = (result.r - 1.0).reindex(expected.index)
        valid = expected.notna() & actual.notna()
        np.testing.assert_allclose(actual.loc[valid], expected.loc[valid], atol=1e-12)

    def test_garch_variance_forecasts_are_positive_and_causal(self):
        panel = sample_panel(700)
        excess = panel["SPY"].pct_change() - panel["RF"].pct_change()
        h = estimate_garch11_variance(excess, min_observations=100, window=250, refit_every=21)
        self.assertTrue((h.dropna() > 0).all())
        self.assertTrue(h.notna().any())
        cutoff = excess.index[500]
        altered = excess.copy()
        altered.loc[altered.index > cutoff] *= 3.0
        h2 = estimate_garch11_variance(altered, min_observations=100, window=250, refit_every=21)
        pd.testing.assert_series_equal(h.loc[:cutoff], h2.loc[:cutoff])

    def test_garch_conditional_moment_coefficients(self):
        idx = pd.RangeIndex(8)
        r = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01, 0.02, 0.04, 0.01], index=idx)
        eta = pd.Series([1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0], index=idx)
        h = pd.Series([0.001, 0.002, 0.0015, 0.0025, 0.0012, 0.0018, 0.0022, 0.0014], index=idx)
        out = estimate_garch_gma_coefficients(r, eta, h, min_observations=4)
        # At t=5, paired rows 1..5 use signals 0..4.
        rr = r.iloc[1:6].to_numpy()
        ee = eta.iloc[:5].to_numpy()
        hh = h.iloc[1:6].to_numpy()
        m1, m2 = rr.mean(), np.mean(rr * ee)
        v1, v2 = hh.mean(), np.mean(hh * ee)
        det = v1 * v2 - v2**2
        self.assertAlmostEqual(out.loc[5, "xi_fix"], (m1 * v2 - m2 * v2) / det)
        self.assertAlmostEqual(out.loc[5, "xi_mv"], (m2 * v1 - m1 * v2) / det)

    def test_garch_mode_produces_bounded_portfolio_weights(self):
        panel = sample_panel(650)
        weights = gma_weights(
            panel,
            "SPY",
            50,
            100,
            gamma=4.0,
            constrain=True,
            volatility_method="garch11",
            garch_window=250,
            garch_refit_every=21,
        )
        self.assertTrue(np.isfinite(weights.to_numpy()).all())
        self.assertTrue((weights["SPY"] >= 0.0).all())
        self.assertTrue((weights["SPY"] <= 1.0).all())
        np.testing.assert_allclose(weights.sum(axis=1), 1.0)

    def test_separate_price_signal_preserves_returns_when_price_has_gaps(self):
        panel = sample_panel(700)
        panel["PRICE"] = np.linspace(80.0, 180.0, len(panel))
        panel.loc[panel.index[250:330], "PRICE"] = np.nan

        validated = validate_panel(panel, "SPY", "PRICE")
        self.assertEqual(len(validated), len(panel))
        self.assertTrue(validated["PRICE"].isna().any())

        weights = gma_weights(
            panel,
            "SPY",
            lookback=50,
            min_observations=100,
            gamma=4.0,
            price_col="PRICE",
        )
        self.assertEqual(len(weights), len(panel))
        self.assertTrue((weights.loc[panel.index[250:330], "SPY"] == 0.0).all())
        self.assertTrue((weights["SPY"] >= 0.0).all())
        self.assertTrue((weights["SPY"] <= 1.0).all())
        result = ZhouZhuQiang2012GMA(
            asset_col="SPY",
            price_col="PRICE",
            lookback=50,
            min_observations=100,
            gamma=4.0,
        ).run(panel, log_progress=False)
        self.assertEqual(list(result.B.columns), ["SPY", "RF"])

    def test_performance_sharpe_uses_excess_mean_over_total_volatility(self):
        idx = pd.bdate_range("2020-01-02", periods=8)
        total = pd.Series(
            [0.010, -0.004, 0.012, 0.006, -0.003, 0.009, 0.004, 0.011],
            index=idx,
        )
        rf = pd.Series(0.0002, index=idx)
        stats = performance(total, risk_free_returns=rf)
        excess = total - rf
        expected = excess.mean() * 252.0 / (total.std(ddof=1) * np.sqrt(252.0))
        self.assertAlmostEqual(stats["sharpe"], expected)
        self.assertIn("vol_excess_ann", stats)

    def test_full_sample_coefficients_match_paper_equations(self):
        idx = pd.RangeIndex(8)
        r = pd.Series([0.01, -0.02, 0.03, 0.01, -0.01, 0.02, 0.04, 0.01], index=idx)
        eta = pd.Series([1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0], index=idx)
        h = pd.Series([0.001, 0.002, 0.0015, 0.0025, 0.0012, 0.0018, 0.0022, 0.0014], index=idx)
        out = estimate_full_sample_gma_coefficients(r, eta, h)
        paired_r = r.iloc[1:].to_numpy()
        paired_eta = eta.iloc[:-1].to_numpy()
        paired_h = h.iloc[1:].to_numpy()
        m1 = r.mean()
        m2 = np.mean(paired_eta * paired_r)
        v1 = h.mean()
        v2 = np.mean(paired_eta * paired_h)
        determinant = v1 * v2 - v2**2
        self.assertAlmostEqual(out["xi_fix_unit_gamma"], (m1 * v2 - m2 * v2) / determinant)
        self.assertAlmostEqual(out["xi_mv_unit_gamma"], (m2 * v1 - m1 * v2) / determinant)
        self.assertAlmostEqual(out["fixed_weight_unit_gamma"], m1 / v1)
        self.assertEqual(out["observations"], 7.0)

    def test_constrained_gma_optimizes_both_signal_state_weights(self):
        moments = {"m1": 0.08, "m2": 0.06, "v1": 0.04, "v2": 0.03, "v12": 0.02}
        allocation = constrained_gma_allocation(moments, gamma=4.0)
        self.assertAlmostEqual(allocation["sell_weight"], 0.375)
        self.assertAlmostEqual(allocation["buy_weight"], 0.625)
        self.assertAlmostEqual(allocation["xi_fix"], 0.375)
        self.assertAlmostEqual(allocation["xi_mv"], 0.25)
        self.assertTrue(0.0 <= allocation["sell_weight"] <= 1.0)
        self.assertTrue(0.0 <= allocation["buy_weight"] <= 1.0)

        # Check the analytic constrained optimum against a dense feasible grid.
        grid = np.linspace(0.0, 1.0, 101)
        best_grid = max(
            moments["m1"] * sell
            + moments["m2"] * (buy - sell)
            - 0.5
            * 4.0
            * (moments["v1"] * sell**2 + moments["v2"] * (buy - sell) ** 2 + 2.0 * moments["v12"] * sell * (buy - sell))
            for sell in grid
            for buy in grid
        )
        self.assertGreaterEqual(allocation["objective"] + 1e-12, best_grid)

    def test_full_sample_gma_is_distinctly_retrospective_and_bounded(self):
        panel = sample_panel(700)
        panel["PRICE"] = panel["SPY"]
        h = pd.Series(0.0001, index=panel.index)
        weights, coeff = full_sample_gma_weights(
            panel,
            asset_col="SPY",
            lookback=50,
            gamma=4.0,
            conditional_variance=h,
            price_col="PRICE",
        )
        self.assertGreater(coeff["observations"], 500)
        expected_log_excess = log_excess_returns(panel["SPY"], panel["RF"]).dropna().mean()
        self.assertAlmostEqual(coeff["m1"], expected_log_excess, places=12)
        self.assertTrue(weights["SPY"].between(0.0, 1.0).all())
        np.testing.assert_allclose(weights.sum(axis=1), 1.0)
        self.assertTrue((weights.iloc[:49]["SPY"] == 0.0).all())

    def test_degenerate_signal_uses_fixed_allocation_fallback(self):
        r = pd.Series(np.linspace(-0.01, 0.02, 30))
        eta = pd.Series(1.0, index=r.index)
        out = estimate_constant_vol_coefficients(r, eta, min_observations=5)
        self.assertTrue((out.loc[5:, "xi_mv"] == 0.0).all())
        self.assertTrue(out.loc[5:, "xi_fix"].notna().all())

    def test_garch_constrained_weights_are_future_invariant(self):
        panel = sample_panel(650)
        base = gma_weights(
            panel,
            "SPY",
            lookback=50,
            min_observations=100,
            gamma=4.0,
            constrain=True,
            volatility_method="garch11",
            garch_window=250,
            garch_refit_every=21,
        )
        cutoff = panel.index[500]
        changed = panel.copy()
        changed.loc[changed.index > cutoff, "SPY"] *= 1.7
        revised = gma_weights(
            changed,
            "SPY",
            lookback=50,
            min_observations=100,
            gamma=4.0,
            constrain=True,
            volatility_method="garch11",
            garch_window=250,
            garch_refit_every=21,
        )
        pd.testing.assert_frame_equal(base.loc[:cutoff], revised.loc[:cutoff])
        self.assertTrue(base["SPY"].between(0.0, 1.0).all())
        np.testing.assert_allclose(base.sum(axis=1), 1.0)

    def test_transaction_costs_reduce_gma_returns_and_zero_cost_is_unchanged(self):
        panel = sample_panel(700)
        gross = daily_strategy_returns(panel, "SPY", 50, 100, gamma=4.0, transaction_cost_bps=0.0)
        zero = daily_strategy_returns(panel, "SPY", 50, 100, gamma=4.0, transaction_cost_bps=0.0)
        net = daily_strategy_returns(panel, "SPY", 50, 100, gamma=4.0, transaction_cost_bps=25.0)
        pd.testing.assert_series_equal(gross, zero)
        valid = gross.notna() & net.notna()
        self.assertTrue((net.loc[valid] <= gross.loc[valid] + 1e-15).all())
        self.assertLess(
            float((1.0 + net.loc[valid]).prod()),
            float((1.0 + gross.loc[valid]).prod()),
        )

    def test_turnover_cost_uses_return_drifted_holdings(self):
        panel = sample_panel(650)
        weights = gma_weights(panel, "SPY", lookback=50, min_observations=100, gamma=4.0)
        gross = portfolio_returns_from_weights(panel, weights, "SPY", 0.0)
        net = portfolio_returns_from_weights(panel, weights, "SPY", 25.0)

        held = weights.shift(1)
        relatives = panel[["SPY", "RF"]].pct_change(fill_method=None) + 1.0
        gross_relative = relatives.mul(held).sum(axis=1, min_count=2)
        drifted = held.mul(relatives).div(gross_relative, axis=0)
        turnover = (weights - drifted).abs().sum(axis=1) / 2.0
        turnover = turnover.where(gross_relative.notna(), 0.0)
        expected = gross - turnover * 0.0025
        pd.testing.assert_series_equal(net, expected.rename("gma_return"))


if __name__ == "__main__":
    unittest.main()

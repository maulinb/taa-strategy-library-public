import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_zhou_ssrn1656460 import (
    PAPER_LOOKBACKS, VolatilityDecileMATiming, daily_strategy_returns,
    moving_average_signal, performance, run_sensitivity, timing_weights,
    timing_strategy_frame, holding_diagnostics, hac_alpha, run_factor_sensitivity,
    run_subperiod_sensitivity, conditional_ff3_hac,
    run_conditional_factor_sensitivity, lagged_up_market_dummy,
    state_dependent_ff3_hac, run_state_factor_sensitivity,
    align_monthly_conditioning_to_daily, merge_conditional_predictors,
)


def panel(n=320):
    idx = pd.bdate_range("2019-01-01", periods=n)
    asset = np.linspace(100.0, 150.0, n) + 2.0 * np.sin(np.arange(n) / 7.0)
    rf = 100.0 * np.cumprod(np.full(n, 1.00005))
    return pd.DataFrame({"DECILE_10": asset, "RF": rf}, index=idx)


class TestZhouSSRN1656460(unittest.TestCase):
    def test_paper_lookbacks(self):
        self.assertEqual(PAPER_LOOKBACKS, (10, 20, 50, 100, 200))

    def test_signal_warms_up_and_compares_to_inclusive_ma(self):
        s = moving_average_signal(pd.Series([10., 11., 12., 13.]), 3)
        self.assertTrue(s.iloc[:2].isna().all())
        self.assertEqual(s.iloc[2], 1.0)
        self.assertEqual(moving_average_signal(pd.Series([10., 10., 10.]), 3).iloc[-1], 0.0)

    def test_weights_are_binary_and_fully_invested(self):
        all_weights = timing_weights(panel(40), "DECILE_10", 10)
        self.assertTrue((all_weights.iloc[:9]["RF"] == 1.0).all())
        w = all_weights.dropna()
        np.testing.assert_allclose(w.sum(axis=1), 1.0)
        self.assertTrue(set(w["DECILE_10"].unique()).issubset({0.0, 1.0}))

    def test_algo_returns_unshifted_decision_weights(self):
        p = panel(50)
        result = VolatilityDecileMATiming("DECILE_10", 10).run(p, log_progress=False)
        pd.testing.assert_frame_equal(result.B, timing_weights(p, "DECILE_10", 10))

    def test_future_prices_do_not_change_past_signals(self):
        p = panel(80)
        base = timing_weights(p, "DECILE_10", 10)
        changed = p.copy()
        cutoff = p.index[50]
        changed.loc[changed.index > cutoff, "DECILE_10"] *= 1.4
        pd.testing.assert_frame_equal(base.loc[:cutoff],
                                     timing_weights(changed, "DECILE_10", 10).loc[:cutoff])

    def test_returns_use_prior_close_decision(self):
        p = panel(30)
        held = timing_weights(p, "DECILE_10", 10).shift(1)
        rel = p.pct_change().add(1.0)
        expected = ((rel - 1.0) * held).sum(axis=1, min_count=2).rename("timing_return")
        pd.testing.assert_series_equal(daily_strategy_returns(p, "DECILE_10", 10), expected)

    def test_timing_strategy_charges_only_entry_and_exit_costs(self):
        p = panel(80)
        p["DECILE_10"] = 100.0 * np.cumprod(
            1.0 + 0.015 * np.sin(np.arange(len(p)) / 4.0) + 0.0002
        )
        frame = timing_strategy_frame(p, "DECILE_10", lookback=5, one_way_cost=0.001)
        np.testing.assert_allclose(frame["cost"], 0.001 * frame["switch"])
        self.assertEqual(int((frame["cost"] > 0).sum()), int(frame["switch"].sum()))
        self.assertTrue((frame.loc[frame["switch"] == 0, "cost"] == 0.0).all())
        self.assertTrue((frame["cost"] <= 0.001).all())

    def test_ex_dividend_signal_price_is_separate_from_total_return_stream(self):
        idx = pd.bdate_range("2020-01-01", periods=80)
        panel_data = pd.DataFrame(
            {
                "DECILE_10": 100.0 * np.cumprod(np.full(len(idx), 1.002)),
                "PRICE_DECILE_10": np.linspace(200.0, 100.0, len(idx)),
                "RF": 100.0 * np.cumprod(np.full(len(idx), 1.00001)),
            },
            index=idx,
        )
        frame = timing_strategy_frame(
            panel_data, "DECILE_10", lookback=10, price_col="PRICE_DECILE_10"
        )
        self.assertTrue((frame["signal"].dropna() == 0.0).all())
        self.assertTrue((frame["position"] == 0.0).all())
        self.assertTrue((frame["asset_return"].dropna() > 0.0).all())
        np.testing.assert_allclose(
            frame["net_return"].dropna(), frame["rf_return"].dropna()
        )

    def test_position_uses_prior_close_signal(self):
        p = panel(40)
        frame = timing_strategy_frame(p, "DECILE_10", lookback=5)
        signal = moving_average_signal(p["DECILE_10"], 5)
        pd.testing.assert_series_equal(
            frame["position"].iloc[1:],
            signal.shift(1).fillna(0.0).iloc[1:],
            check_names=False,
        )

    def test_holding_diagnostics_count_switches_and_in_market_runs(self):
        signal = pd.Series([0, 1, 1, 0, 0, 1, 1, 1, 0], dtype=float)
        out = holding_diagnostics(signal)
        self.assertAlmostEqual(out["average_holding_days"], 2.5)
        self.assertEqual(out["switches"], 4.0)
        self.assertAlmostEqual(out["trading_frequency"], 4.0 / 9.0)

    def test_holding_diagnostics_use_executed_position_after_warmup(self):
        p = panel(50)
        p["DECILE_10"] = np.linspace(100.0, 150.0, len(p))
        frame = timing_strategy_frame(p, "DECILE_10", lookback=10)
        # The close-t signal first turns positive at index 9, but the position
        # is entered on index 10 under the paper's prior-close convention.
        self.assertEqual(frame["position"].iloc[:10].sum(), 0.0)
        self.assertTrue((frame["position"].iloc[10:] == 1.0).all())
        out = holding_diagnostics(frame["position"])
        self.assertAlmostEqual(out["average_holding_days"], 40.0)
        self.assertEqual(out["switches"], 1.0)
        self.assertAlmostEqual(out["trading_frequency"], 1.0 / 50.0)

    def test_hac_alpha_recovers_synthetic_intercept(self):
        rng = np.random.default_rng(1656460)
        idx = pd.bdate_range("2000-01-03", periods=1200)
        x = pd.DataFrame({"Mkt-RF": rng.normal(0.0, 0.01, len(idx))}, index=idx)
        y = pd.Series(0.0005 + 0.4 * x["Mkt-RF"] + rng.normal(0.0, 0.002, len(idx)), index=idx)
        out = hac_alpha(y, x, maxlags=5)
        self.assertAlmostEqual(out["alpha_ann"], 0.126, delta=0.04)
        self.assertGreater(out["nobs"], 1100)

    def test_factor_sensitivity_reports_capm_ff3_and_momentum_hac(self):
        p = panel(500)
        rng = np.random.default_rng(2013)
        p["Mkt-RF"] = rng.normal(0.0002, 0.01, len(p))
        p["SMB"] = rng.normal(0.0, 0.005, len(p))
        p["HML"] = rng.normal(0.0, 0.005, len(p))
        p["Mom"] = rng.normal(0.0, 0.007, len(p))
        out = run_factor_sensitivity(p, "DECILE_10", one_way_cost=0.0001)
        self.assertEqual(len(out), len(PAPER_LOOKBACKS))
        self.assertIn("capm_alpha_ann", out.columns)
        self.assertIn("ff3_alpha_t", out.columns)
        self.assertIn("ff4_umd_alpha_ann", out.columns)
        self.assertIn("tm_beta_mkt2", out.columns)
        self.assertIn("tm_beta_mkt2_t", out.columns)
        self.assertIn("hm_gamma_mkt", out.columns)
        self.assertIn("hm_gamma_mkt_t", out.columns)
        self.assertTrue(np.isfinite(out["break_even_cost_bps_simple"]).all())
        self.assertTrue(np.isfinite(out["tm_beta_mkt2"]).all())
        self.assertTrue(np.isfinite(out["hm_gamma_mkt"]).all())

    def test_hac_alpha_returns_market_timing_coefficients(self):
        rng = np.random.default_rng(1656460)
        idx = pd.bdate_range("2000-01-03", periods=3000)
        market = pd.Series(rng.normal(0.0002, 0.01, len(idx)), index=idx)
        noise = rng.normal(0.0, 0.0005, len(idx))

        tm = pd.DataFrame(
            {"Mkt-RF": market, "Mkt-RF-Squared": market.pow(2)}, index=idx
        )
        tm_y = 0.0001 + 0.25 * market + 4.0 * market.pow(2) + noise
        tm_result = hac_alpha(tm_y, tm, maxlags=5)
        self.assertGreater(tm_result["Mkt-RF-Squared_beta"], 0.0)
        self.assertTrue(np.isfinite(tm_result["Mkt-RF-Squared_t"]))

        hm = pd.DataFrame(
            {
                "Mkt-RF": market,
                "Mkt-Up-Interaction": market * market.gt(0.0),
            },
            index=idx,
        )
        hm_y = 0.0001 - 0.2 * market + 0.7 * market * market.gt(0.0) + noise
        hm_result = hac_alpha(hm_y, hm, maxlags=5)
        self.assertGreater(hm_result["Mkt-Up-Interaction_beta"], 0.0)
        self.assertTrue(np.isfinite(hm_result["Mkt-Up-Interaction_t"]))

    def test_subperiod_sensitivity_preserves_full_history_at_boundaries(self):
        idx = pd.bdate_range("1963-07-01", "2009-12-31")
        rng = np.random.default_rng(1656460)
        asset_returns = rng.normal(0.0004, 0.012, len(idx))
        rf_returns = np.full(len(idx), 0.00003)
        data = pd.DataFrame(
            {
                "DECILE_10": 100.0 * np.cumprod(1.0 + asset_returns),
                "RF": 100.0 * np.cumprod(1.0 + rf_returns),
                "Mkt-RF": rng.normal(0.0002, 0.01, len(idx)),
                "SMB": rng.normal(0.0, 0.005, len(idx)),
                "HML": rng.normal(0.0, 0.005, len(idx)),
                "Mom": rng.normal(0.0, 0.007, len(idx)),
            },
            index=idx,
        )
        out = run_subperiod_sensitivity(data, "DECILE_10", lookback=10)
        self.assertEqual(list(out.index), ["full", "first", "second", "recent"])
        self.assertEqual(out.loc["first", "start"], "1963-07-02")
        self.assertEqual(out.loc["second", "start"], "1986-10-01")
        self.assertEqual(out.loc["recent", "start"], "2004-01-02")
        self.assertTrue(np.isfinite(out["ff3_alpha_ann"]).all())
        self.assertTrue(np.isfinite(out["hm_gamma_mkt_t"]).all())

    def test_monthly_conditioning_is_not_available_in_its_own_month(self):
        monthly = pd.Series(
            [1.0, 2.0, 3.0],
            index=pd.to_datetime(["2000-01-31", "2000-02-29", "2000-03-31"]),
            name="SentimentChange",
        )
        daily = pd.bdate_range("2000-01-03", "2000-05-05")
        aligned = align_monthly_conditioning_to_daily(monthly, daily)
        self.assertTrue(aligned.loc["2000-01"].isna().all())
        self.assertTrue((aligned.loc["2000-02"] == 1.0).all())
        self.assertTrue((aligned.loc["2000-03"] == 2.0).all())
        self.assertTrue((aligned.loc["2000-04"] == 3.0).all())
        self.assertTrue((aligned.loc["2000-05"] == 3.0).all())
        with self.assertRaises(ValueError):
            align_monthly_conditioning_to_daily(monthly, daily, lag_months=0)

    def test_conditional_ff3_uses_prior_observation_only(self):
        rng = np.random.default_rng(1656460)
        idx = pd.bdate_range("2000-01-03", periods=1200)
        market = pd.Series(rng.normal(0.0002, 0.01, len(idx)), index=idx)
        smb = pd.Series(rng.normal(0.0, 0.006, len(idx)), index=idx)
        hml = pd.Series(rng.normal(0.0, 0.006, len(idx)), index=idx)
        z = pd.Series(rng.normal(0.0, 1.0, len(idx)), index=idx)
        z_lag = z.shift(1)
        noise = pd.Series(rng.normal(0.0, 0.0003, len(idx)), index=idx)
        y = (
            0.0001 + 0.2 * market - 0.1 * smb + 0.05 * hml
            + 0.0004 * z_lag + 0.0007 * z_lag * market + noise
        )
        factors = pd.DataFrame(
            {"Mkt-RF": market, "SMB": smb, "HML": hml}, index=idx
        )
        conditioning = pd.DataFrame({"SentimentChange": z}, index=idx)
        result = conditional_ff3_hac(y, factors, conditioning, maxlags=5)
        self.assertGreater(result["Z:SentimentChange_beta"], 0.0)
        self.assertGreater(result["ZxMkt:SentimentChange_beta"], 0.0)
        self.assertAlmostEqual(
            result["Z:SentimentChange_beta_x100"],
            result["Z:SentimentChange_beta"] * 100.0,
        )
        self.assertAlmostEqual(
            result["alpha_ann_pct"], result["alpha_ann"] * 100.0
        )
        self.assertTrue(np.isfinite(result["ZxMkt:SentimentChange_t"]))

        # Changing the last same-day Z value cannot alter the sample regression:
        # after the required one-row lag, that observation has no later return.
        changed = conditioning.copy()
        changed.iloc[-1, 0] += 1000.0
        changed_result = conditional_ff3_hac(y, factors, changed, maxlags=5)
        for key in ["alpha_ann", "Z:SentimentChange_beta",
                    "ZxMkt:SentimentChange_beta", "ZxMkt:SentimentChange_t"]:
            self.assertAlmostEqual(result[key], changed_result[key], places=12)

    def test_conditional_ff3_sensitivity_reports_all_ma_horizons(self):
        p = panel(700)
        rng = np.random.default_rng(42)
        p["Mkt-RF"] = rng.normal(0.0002, 0.01, len(p))
        p["SMB"] = rng.normal(0.0, 0.005, len(p))
        p["HML"] = rng.normal(0.0, 0.005, len(p))
        p["SentimentChange"] = rng.normal(0.0, 1.0, len(p))
        out = run_conditional_factor_sensitivity(
            p,
            ["SentimentChange"],
            asset_col="DECILE_10",
            sample_start=str(p.index[300].date()),
            sample_end=str(p.index[500].date()),
        )
        self.assertEqual(
            list(out.index.get_level_values("lookback")), list(PAPER_LOOKBACKS)
        )
        self.assertIn("z_mkt_SentimentChange_gamma", out.columns)
        self.assertTrue(np.isfinite(out["alpha_ann"]).all())
        self.assertTrue(np.isfinite(out["alpha_ann_pct"]).all())
        self.assertTrue(out["adj_r2_defined"].isin([True, False]).all())
        self.assertTrue(
            np.isfinite(out.loc[out["adj_r2_defined"], "adj_r2_pct"]).all()
        )
        self.assertTrue(
            out.loc[~out["adj_r2_defined"], "adj_r2_pct"].isna().all()
        )
        self.assertTrue((out["sample_start"] == p.index[300].date().isoformat()).all())
        self.assertTrue((out["sample_end"] == p.index[500].date().isoformat()).all())

    def test_up_market_state_uses_only_prior_year_returns(self):
        idx = pd.bdate_range("2000-01-03", periods=600)
        market = pd.Series(0.001, index=idx)
        state = lagged_up_market_dummy(market, lookback=252)
        self.assertTrue(state.iloc[:252].isna().all())
        self.assertEqual(state.iloc[252], 1.0)
        changed = market.copy()
        changed.iloc[400] = -1.0
        changed_state = lagged_up_market_dummy(changed, lookback=252)
        # A change at t cannot affect the state assigned to t itself.
        self.assertEqual(state.iloc[400], changed_state.iloc[400])
        self.assertNotEqual(state.iloc[401], changed_state.iloc[401])

    def test_state_dependent_ff3_regression_and_horizon_wrapper(self):
        rng = np.random.default_rng(2013)
        idx = pd.bdate_range("2001-01-02", periods=900)
        market = pd.Series(rng.normal(0.0002, 0.01, len(idx)), index=idx)
        smb = pd.Series(rng.normal(0.0, 0.005, len(idx)), index=idx)
        hml = pd.Series(rng.normal(0.0, 0.005, len(idx)), index=idx)
        state = pd.Series((np.arange(len(idx)) % 3 == 0).astype(float), index=idx)
        noise = rng.normal(0.0, 0.0003, len(idx))
        y = 0.0001 + 0.2 * market - 0.1 * smb + 0.05 * hml + 0.001 * state + noise
        factors = pd.DataFrame(
            {"Mkt-RF": market, "SMB": smb, "HML": hml}, index=idx
        )
        result = state_dependent_ff3_hac(y, factors, state, maxlags=5)
        self.assertGreater(result["StateDummy_beta"], 0.0)
        self.assertAlmostEqual(
            result["StateDummy_beta_ann"],
            result["StateDummy_beta"] * 252.0,
        )
        self.assertAlmostEqual(
            result["StateDummy_beta_ann_pct"],
            result["StateDummy_beta"] * 252.0 * 100.0,
        )
        self.assertTrue(np.isfinite(result["StateDummy_t"]))

        p = panel(700)
        p["Mkt-RF"] = market.iloc[:700].values
        p["SMB"] = smb.iloc[:700].values
        p["HML"] = hml.iloc[:700].values
        p["NBER_Recession"] = state.iloc[:700].values
        out = run_state_factor_sensitivity(p, ["NBER_Recession"])
        self.assertEqual(list(out.index.get_level_values("lookback")),
                         list(PAPER_LOOKBACKS))
        self.assertTrue(np.isfinite(out["NBER_Recession_state_beta"]).all())
        self.assertTrue(
            np.isfinite(out["NBER_Recession_state_beta_ann"]).all()
        )

    def test_merge_conditional_predictors_preserves_panel_and_rejects_overwrite(self):
        idx = pd.bdate_range("2000-01-03", periods=3)
        panel_data = pd.DataFrame({"Mkt-RF": [0.01, 0.02, 0.03]}, index=idx)
        predictors = pd.DataFrame(
            {
                "SentimentChange": [np.nan, 0.1, 0.2],
                "NBER_Recession": [0.0, 0.0, 1.0],
            },
            index=idx,
        )
        merged = merge_conditional_predictors(panel_data, predictors)
        self.assertIn("Mkt-RF", merged.columns)
        self.assertIn("SentimentChange", merged.columns)
        self.assertEqual(merged.loc[idx[2], "NBER_Recession"], 1.0)
        duplicate = predictors.assign(**{"Mkt-RF": [1.0, 1.0, 1.0]})
        with self.assertRaises(ValueError):
            merge_conditional_predictors(panel_data, duplicate)

    def test_metrics_include_initial_wealth_in_drawdown(self):
        stats = performance(pd.Series([-0.10, 0.10]))
        self.assertAlmostEqual(stats["maxdd"], -0.10)
        self.assertTrue(np.isfinite(stats["cagr"]))

    def test_all_horizons_reported(self):
        out = run_sensitivity(panel(), "DECILE_10")
        self.assertEqual(list(out.index.get_level_values("lookback")), list(PAPER_LOOKBACKS))
        self.assertTrue(np.isfinite(out["timing_cagr"]).all())


if __name__ == "__main__":
    unittest.main()

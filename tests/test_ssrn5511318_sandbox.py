import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_ssrn5511318 import (  # noqa: E402
    A_GRID,
    B_GRID,
    C_GRID,
    _parameter_grid,
    _state_machine_arrays,
    daily_excess_log_returns,
    daily_log_risk_free_returns,
    daily_total_log_returns,
    performance,
    walk_forward_weights,
    weights_for_thresholds,
)


def _daily_panel(months=14):
    dates = pd.bdate_range("2019-01-01", "2020-02-28")
    returns = np.tile([0.0015, 0.0005], len(dates) // 2 + 1)[: len(dates)]
    # A sharp first-day loss followed by a recovery in January 2020,
    # after 12 complete formation months.
    jan_2020 = np.flatnonzero(dates.to_period("M") == pd.Period("2020-01"))
    returns[jan_2020[0]] = -0.02
    returns[jan_2020[0] + 1] = 0.03
    prices = 100.0 * np.cumprod(1.0 + returns)
    return pd.DataFrame({"SP500": prices, "RF": 0.0}, index=dates)


class TestSSRN5511318(unittest.TestCase):
    def test_paper_parameter_grid_has_7220_combinations(self):
        self.assertEqual(len(A_GRID), 19)
        self.assertEqual(len(B_GRID), 20)
        self.assertEqual(len(C_GRID), 19)
        self.assertEqual(len(_parameter_grid("monthly")), 19)
        self.assertEqual(len(_parameter_grid("stop")), 380)
        self.assertEqual(len(_parameter_grid("stop_reentry")), 7220)

    def test_stop_and_reentry_are_daily_close_decisions(self):
        panel = _daily_panel()
        jan_2020 = panel.index[panel.index.to_period("M") == pd.Period("2020-01")]
        month_start, recovery_day, reentry_day, held_day = jan_2020[:4]
        previous_day = panel.index[panel.index.get_loc(month_start) - 1]
        panel.loc[month_start, "SP500"] = panel.loc[previous_day, "SP500"] * 0.98
        panel.loc[recovery_day, "SP500"] = panel.loc[month_start, "SP500"] * 1.005
        panel.loc[reentry_day, "SP500"] = panel.loc[recovery_day, "SP500"] * 1.03
        panel.loc[held_day, "SP500"] = panel.loc[reentry_day, "SP500"] * 1.001

        weights = weights_for_thresholds(panel, a=0.01, b=0.0, c=1.5)
        self.assertEqual(weights.loc[month_start, "SP500"], 0.0)
        self.assertEqual(weights.loc[recovery_day, "SP500"], 0.0)
        self.assertEqual(weights.loc[reentry_day, "SP500"], 1.0)

        # The stop-day loss is part of the recovery hurdle, and close decisions
        # affect only the following session.
        held = weights["SP500"].shift(1)
        self.assertEqual(held.loc[month_start], 1.0)
        self.assertEqual(held.loc[recovery_day], 0.0)
        self.assertEqual(held.loc[reentry_day], 0.0)
        self.assertEqual(held.loc[held_day], 1.0)

        # Paper equations (37)-(40) count the same-day close decision;
        # the causal version applies that decision on the next session.
        market_excess = daily_excess_log_returns(panel)
        paper_exact = weights["SP500"] * market_excess
        causal_next = weights["SP500"].shift(1) * market_excess
        self.assertAlmostEqual(paper_exact.loc[month_start], 0.0)
        self.assertAlmostEqual(causal_next.loc[month_start], np.log(0.98), places=10)
        self.assertAlmostEqual(paper_exact.loc[reentry_day], market_excess.loc[reentry_day])
        self.assertAlmostEqual(causal_next.loc[reentry_day], 0.0)

    def test_paper_exact_month_gate_does_not_leak_to_prior_month_last_day(self):
        excess = np.zeros(4, dtype=np.float64)
        codes = np.array([0, 0, 1, 1], dtype=np.int64)
        sr = np.array([1.0, 0.0], dtype=np.float64)
        sigma = np.ones(2, dtype=np.float64)

        causal, _ = _state_machine_arrays(excess, codes, sr, sigma, 0.5, 0.0, 0.0, False, False)
        paper_exact, _ = _state_machine_arrays(excess, codes, sr, sigma, 0.5, 0.0, 0.0, False, False, True)

        # Causal weights are close-of-day decisions: the next month's gate is
        # set at the prior close and applied by the runner on the next session.
        np.testing.assert_array_equal(causal, [1.0, 0.0, 0.0, 0.0])
        # Paper-exact same-day scoring must retain the old gate through the
        # final return of month 0 and switch only on month 1's first return.
        np.testing.assert_array_equal(paper_exact, [1.0, 1.0, 0.0, 0.0])

    def test_walk_forward_uses_1965_warmup_for_1971_oos(self):
        dates = pd.bdate_range("1964-12-31", "1975-12-31")
        rng = np.random.default_rng(5511318)
        daily = 0.0003 + rng.normal(0.0, 0.004, len(dates))
        prices = 100.0 * np.exp(np.cumsum(daily))
        panel = pd.DataFrame({"SP500": prices, "RF": 0.00005}, index=dates)
        weights, audit = walk_forward_weights(
            panel,
            kind="monthly",
            train_years=5,
            test_years=5,
            grid=[(0.03, 0.0, 0.0)],
            first_test_year=1971,
        )
        self.assertEqual(len(audit), 1)
        self.assertTrue(audit[0]["train_start"].startswith("1966-"))
        self.assertTrue(audit[0]["test_start"].startswith("1971-"))
        self.assertFalse(weights.loc["1970-12-31"].isna().all())

    def test_walk_forward_rejects_missing_1965_signal_warmup(self):
        dates = pd.bdate_range("1966-01-03", "1975-12-31")
        daily = np.full(len(dates), 0.0003)
        panel = pd.DataFrame(
            {"SP500": 100.0 * np.exp(np.cumsum(daily)), "RF": 0.00005},
            index=dates,
        )
        with self.assertRaisesRegex(ValueError, "prior-month close"):
            walk_forward_weights(
                panel,
                kind="monthly",
                grid=[(0.03, 0.0, 0.0)],
                first_test_year=1971,
            )

    def test_valid_decision_rows_are_fully_invested(self):
        panel = _daily_panel()
        weights = weights_for_thresholds(panel, a=0.01, b=0.0, c=0.1)
        valid = weights.dropna()
        np.testing.assert_allclose(valid.sum(axis=1).to_numpy(), 1.0)

    def test_future_price_changes_do_not_change_past_decisions(self):
        panel = _daily_panel()
        cutoff = panel.index[12 * 21 + 5]
        base = weights_for_thresholds(panel, a=0.01, b=0.0, c=0.1)
        changed = panel.copy()
        changed.loc[changed.index > cutoff, "SP500"] *= 1.75
        changed_weights = weights_for_thresholds(changed, a=0.01, b=0.0, c=0.1)
        pd.testing.assert_frame_equal(base.loc[:cutoff], changed_weights.loc[:cutoff])

    def test_reentry_keeps_month_to_date_cumulative_return_during_cash_days(self):
        excess = np.array([0.60, -0.80, 1.40, -0.10, -0.10], dtype=np.float64)
        codes = np.zeros(len(excess), dtype=np.int64)
        market, cash = _state_machine_arrays(
            excess,
            codes,
            np.array([1.0]),
            np.array([1.0]),
            0.0,
            0.5,
            0.5,
            True,
            True,
        )
        np.testing.assert_array_equal(market, [1.0, 0.0, 1.0, 1.0, 1.0])
        np.testing.assert_array_equal(cash, [0.0, 1.0, 0.0, 0.0, 0.0])

    def test_daily_excess_returns_are_log_returns(self):
        panel = _daily_panel()
        excess = daily_excess_log_returns(panel)
        expected = np.log(panel["SP500"] / panel["SP500"].shift(1))
        pd.testing.assert_series_equal(excess, expected.rename("excess_log"))

    def test_performance_annualizes_monthly_aggregated_returns(self):
        monthly = pd.Series([0.01, 0.02, -0.01])
        stats = performance(monthly)
        self.assertAlmostEqual(stats["mean_ann"], monthly.mean() * 12.0)
        self.assertAlmostEqual(stats["vol_ann"], monthly.std(ddof=1) * np.sqrt(12.0))

    def test_performance_drawdown_uses_daily_total_return_wealth(self):
        monthly_excess = pd.Series([0.01, 0.02, -0.01])
        daily_total = pd.Series([0.10, -0.20, 0.05])
        stats = performance(
            monthly_excess,
            daily_total_log_returns=daily_total,
        )
        wealth = np.exp(daily_total.cumsum())
        expected = (wealth / wealth.cummax().clip(lower=1.0) - 1.0).min()
        self.assertAlmostEqual(stats["maxdd"], expected)

    def test_daily_total_and_risk_free_helpers_use_log_returns(self):
        panel = _daily_panel()
        total = daily_total_log_returns(panel)
        risk_free = daily_log_risk_free_returns(panel)
        expected_total = np.log(panel["SP500"] / panel["SP500"].shift(1))
        expected_rf = np.log1p(panel["RF"])
        pd.testing.assert_series_equal(total, expected_total.rename("market_log"))
        pd.testing.assert_series_equal(risk_free, expected_rf.rename("rf_log"))


if __name__ == "__main__":
    unittest.main()

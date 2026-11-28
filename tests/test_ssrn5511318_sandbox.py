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
    daily_excess_log_returns,
    performance,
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


if __name__ == "__main__":
    unittest.main()

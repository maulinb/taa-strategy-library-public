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

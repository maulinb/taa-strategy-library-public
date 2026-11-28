"""SSRN 2407199: stop state machine, registry, and French-decile fixture."""

import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_hzz2407199 import (  # noqa: E402
    HZZ2407199_MODE_REGISTRY,
    HanZhouZhuMomentum,
    decision_weights,
    leg_returns,
    limit_prices,
    simulate_leg,
    wml_excess,
)

FIXTURE = os.path.join(ROOT, "data", "test_fixtures", "hzz2407199_monthly.csv")


def fixture_panel():
    frame = pd.read_csv(FIXTURE, parse_dates=["Date"]).set_index("Date")
    # The other eight deciles are unused by the WML legs. Fill them so a
    # full-file reader would still see a decile panel.
    for weighting in ("ew", "vw"):
        for decile in range(2, 10):
            frame["%s_d%02d" % (weighting, decile)] = 0.0
    return frame


class TestStopStateMachine(unittest.TestCase):
    def test_headline_limit_prices(self):
        prices = limit_prices(100.0, 0.15)
        self.assertAlmostEqual(prices["spd"], 85.0)
        self.assertAlmostEqual(prices["lpd"], 78.625)
        self.assertAlmostEqual(prices["spu"], 115.0)
        self.assertAlmostEqual(prices["lpu"], 123.625)

    def test_long_does_not_sell_on_the_trigger_day(self):
        # Day 0 trades through the trigger and the limit. The fill is forbidden
        # that day. Day 1 stays above the limit, so the stock is kept.
        out = simulate_leg(
            high=[90.0, 82.0],
            low=[70.0, 80.0],
            close=[75.0, 81.0],
            p0=100.0,
            side="long",
        )
        self.assertEqual(out["triggered_on"], 0)
        self.assertIsNone(out["exit_on"])
        self.assertAlmostEqual(out["simple_return"], 81.0 / 100.0 - 1.0)

    def test_long_next_day_limit_cross_fills_at_the_limit(self):
        out = simulate_leg(
            high=[90.0, 90.0],
            low=[80.0, 70.0],
            close=[86.0, 72.0],
            p0=100.0,
            side="long",
        )
        self.assertEqual(out["exit_on"], 1)
        self.assertAlmostEqual(out["exit_price"], 78.625)
        self.assertAlmostEqual(out["simple_return"], 78.625 / 100.0 - 1.0)

    def test_long_gap_through_sells_at_the_close(self):
        out = simulate_leg(
            high=[90.0, 70.0],
            low=[80.0, 55.0],
            close=[86.0, 60.0],
            p0=100.0,
            side="long",
        )
        self.assertEqual(out["exit_on"], 1)
        self.assertAlmostEqual(out["exit_price"], 60.0)

    def test_long_repeated_no_fill_then_a_later_cross(self):
        out = simulate_leg(
            high=[90.0, 82.0, 83.0, 90.0],
            low=[80.0, 80.0, 79.0, 70.0],
            close=[86.0, 81.0, 81.5, 72.0],
            p0=100.0,
            side="long",
        )
        self.assertEqual(out["exit_on"], 3)
        self.assertAlmostEqual(out["exit_price"], 78.625)

    def test_long_trigger_on_the_last_day_is_not_executed(self):
        out = simulate_leg(high=[90.0], low=[80.0], close=[84.0], p0=100.0, side="long")
        self.assertEqual(out["triggered_on"], 0)
        self.assertIsNone(out["exit_on"])
        self.assertAlmostEqual(out["simple_return"], -0.16)

    def test_short_limit_cross_and_gap_through(self):
        cross = simulate_leg(
            high=[116.0, 130.0],
            low=[100.0, 120.0],
            close=[108.0, 128.0],
            p0=100.0,
            side="short",
        )
        self.assertEqual(cross["exit_on"], 1)
        self.assertAlmostEqual(cross["exit_price"], 123.625)
        self.assertAlmostEqual(cross["simple_return"], (100.0 - 123.625) / 100.0)
        gap = simulate_leg(
            high=[116.0, 140.0],
            low=[100.0, 130.0],
            close=[108.0, 135.0],
            p0=100.0,
            side="short",
        )
        self.assertEqual(gap["exit_on"], 1)
        self.assertAlmostEqual(gap["exit_price"], 135.0)

    def test_short_no_fill_keeps_the_short(self):
        out = simulate_leg(
            high=[120.0, 120.0],
            low=[100.0, 100.0],
            close=[118.0, 110.0],
            p0=100.0,
            side="short",
        )
        self.assertEqual(out["triggered_on"], 0)
        self.assertIsNone(out["exit_on"])
        self.assertAlmostEqual(out["simple_return"], (100.0 - 110.0) / 100.0)

    def test_rf_starts_the_session_after_the_exit(self):
        out = simulate_leg(
            high=[90.0, 90.0, 90.0],
            low=[80.0, 70.0, 70.0],
            close=[86.0, 72.0, 72.0],
            p0=100.0,
            side="long",
            rf_daily=[0.0, 0.01, 0.02],
        )
        self.assertEqual(out["exit_on"], 1)
        stock = 78.625 / 100.0 - 1.0
        self.assertAlmostEqual(out["simple_return"], (1.0 + stock) * 1.02 - 1.0)

    def test_later_bars_do_not_change_an_earlier_exit(self):
        base = simulate_leg(
            high=[90.0, 90.0, 200.0],
            low=[80.0, 70.0, 1.0],
            close=[86.0, 72.0, 50.0],
            p0=100.0,
            side="long",
        )
        self.assertEqual(base["exit_on"], 1)
        self.assertAlmostEqual(base["exit_price"], 78.625)


class TestFrenchDecileModes(unittest.TestCase):
    def test_import_and_every_mode_constructs(self):
        self.assertEqual(set(HZZ2407199_MODE_REGISTRY), {"hzz2407199_ew_wml", "hzz2407199_vw_wml"})
        for mode in HZZ2407199_MODE_REGISTRY:
            algo = HanZhouZhuMomentum.from_registry(mode)
            self.assertEqual(algo.mode, mode)

    def test_fixture_smoke_and_execution_lag(self):
        panel = fixture_panel()
        for mode, weighting in (("hzz2407199_ew_wml", "ew"), ("hzz2407199_vw_wml", "vw")):
            algo = HanZhouZhuMomentum.from_registry(mode)
            algo.panel_override = panel
            result = algo.run_daily_direct(None)
            self.assertTrue(result.B.iloc[0].notna().all())
            self.assertTrue(result.B.iloc[-1].isna().all())
            np.testing.assert_allclose(result.B.iloc[0].to_numpy(), [1.0, -1.0, 1.0])
            # January's decision earns February. February EW winners/losers are -1% and +3%.
            legs = leg_returns(panel, weighting)
            earned = result.B["WINNERS"].shift(1) * legs["winners"] + result.B["LOSERS"].shift(1) * legs["losers"]
            earned = earned + result.B["CASH"].shift(1) * legs["rf"]
            self.assertAlmostEqual(float(earned.iloc[1]), float(legs["winners"].iloc[1] - legs["losers"].iloc[1] + legs["rf"].iloc[1]))

    def test_future_return_does_not_change_an_earlier_weight(self):
        panel = fixture_panel()
        base = decision_weights(leg_returns(panel, "ew"))
        changed = panel.copy()
        changed.iloc[-1, changed.columns.get_loc("ew_d10")] = 50.0
        revised = decision_weights(leg_returns(changed, "ew"))
        pd.testing.assert_frame_equal(base.iloc[:-1], revised.iloc[:-1])

    def test_missing_print_is_nan_not_a_flat_weight(self):
        panel = fixture_panel()
        panel.iloc[3, panel.columns.get_loc("ew_d01")] = np.nan
        weights = decision_weights(leg_returns(panel, "ew"))
        # The March decision earns April. April's loser print is missing.
        self.assertTrue(weights.iloc[2].isna().all())
        self.assertTrue(weights.iloc[1].notna().all())
        spread = wml_excess(leg_returns(panel, "ew"))
        self.assertTrue(pd.isna(spread.iloc[3]))


if __name__ == "__main__":
    unittest.main()

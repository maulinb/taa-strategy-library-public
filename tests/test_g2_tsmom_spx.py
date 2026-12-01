"""Smoke and rule tests for SSRN 3585714 (Zakamulin S&P Composite TSMOM)."""

from __future__ import annotations

import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TAA_OFFLINE", "1")

from research.sandbox.sandbox_strategy_g2_tsmom_spx import (  # noqa: E402
    PAPER_N,
    TSMOM_SPX_MODE_REGISTRY,
    ZakamulinTsmomSpx,
    decision_weights,
    momentum_sum,
)


class TestTsmomSpx(unittest.TestCase):
    def test_every_mode_constructs(self):
        self.assertEqual(PAPER_N, 9)
        for mode in TSMOM_SPX_MODE_REGISTRY:
            strat = ZakamulinTsmomSpx.from_registry(mode)
            self.assertIn(strat.params["n"], (7, 8, 9, 12))

    def test_registry_copy_is_not_shared(self):
        strat = ZakamulinTsmomSpx.from_registry("long_only_n9", n=6)
        self.assertEqual(strat.params["n"], 6)
        self.assertEqual(TSMOM_SPX_MODE_REGISTRY["long_only_n9"]["params"]["n"], 9)

    def test_momentum_sum_includes_the_current_month(self):
        excess = pd.Series([0.01, 0.02, -0.04, 0.03])
        mom = momentum_sum(excess, 2)
        self.assertTrue(np.isnan(mom.iloc[0]))
        self.assertAlmostEqual(mom.iloc[1], 0.03)
        self.assertAlmostEqual(mom.iloc[2], -0.02)
        self.assertAlmostEqual(mom.iloc[3], -0.01)

    def test_flat_momentum_is_cash_not_long(self):
        excess = pd.Series([0.01, -0.01, 0.02])
        weights = decision_weights(excess, n=2, long_short=False)
        # Sum at t=1 is 0, which is not a buy.
        self.assertEqual(weights["MKT"].iloc[1], 0.0)
        self.assertEqual(weights["CASH"].iloc[1], 1.0)
        self.assertTrue(np.isnan(weights["MKT"].iloc[0]))

    def test_long_short_earns_two_bills_minus_the_market(self):
        excess = pd.Series([0.02, -0.01])
        weights = decision_weights(excess, n=1, long_short=True)
        self.assertEqual(list(weights.loc[0, ["MKT", "CASH"]]), [1.0, 0.0])
        self.assertEqual(list(weights.loc[1, ["MKT", "CASH"]]), [-1.0, 2.0])

    def test_future_returns_do_not_change_past_weights(self):
        excess = pd.Series(np.linspace(-0.02, 0.03, 18))
        base = decision_weights(excess, n=9, long_short=False)
        changed = excess.copy()
        changed.iloc[-1] = -0.5
        other = decision_weights(changed, n=9, long_short=False)
        pd.testing.assert_frame_equal(base.iloc[:-1], other.iloc[:-1])

    def test_fixture_smoke_sums_to_one_after_warmup(self):
        idx = pd.date_range("2010-01-31", periods=24, freq="ME")
        panel = pd.DataFrame({"TR": np.linspace(-0.02, 0.03, 24), "RF": 0.001}, index=idx)
        result = ZakamulinTsmomSpx.from_registry("long_only_n9").run_daily_direct(panel)
        valid = result.B.dropna()
        self.assertGreater(len(valid), 0)
        np.testing.assert_allclose(valid.sum(axis=1).to_numpy(), 1.0)
        self.assertTrue(result.B["MKT"].iloc[:8].isna().all())
        path = os.path.join(ROOT, "data", "test_fixtures", "spy_ief_daily_2020_2023.csv")
        frame = pd.read_csv(path, index_col=0, parse_dates=True)
        self.assertIn("SPY", frame.columns)
        # A price fixture is not the research panel. Construction still works.
        self.assertEqual(ZakamulinTsmomSpx.from_registry("long_short_n9").params["long_short"], True)


if __name__ == "__main__":
    unittest.main()

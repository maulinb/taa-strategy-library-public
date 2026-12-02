#!/usr/bin/env python3
"""Regression tests for the BestFolio Weird Portfolio static variants."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from lazy_portfolios import portfolios
from lp_algo import LazyPortfolioAlgo


class TestBestFolioWeirdPortfolio(unittest.TestCase):
    def test_six_fund_default_matches_published_weights_and_gl_dm(self):
        p = portfolios["Weird Portfolio (Value Stock Geek)"]
        expected = {
            "IJS": 0.20, "SCZ": 0.20, "VNQ": 0.10,
            "VNQI": 0.10, "TLT": 0.20, "GLDM": 0.20,
        }
        self.assertEqual(p["weights"], expected)
        self.assertEqual(set(p["tickers"]), set(expected))
        self.assertEqual(p["default_rebalance"], 252)
        self.assertNotIn("GLD", p["tickers"])

    def test_annual_rebalance_drifts_then_resets_on_day_252(self):
        # LazyPortfolioAlgo uses a 252-session interval. Its step() result is
        # the next-session allocation; the current row is recorded beforehand
        # by Algo.weights(), so the reset must not be applied to day 252 itself.
        algo = LazyPortfolioAlgo({"IJS": 0.20, "SCZ": 0.20, "VNQ": 0.10,
                                  "VNQI": 0.10, "TLT": 0.20, "GLDM": 0.20},
                                 rebalance_period=252)
        # Direct step() calls must mirror Algo.run() initialization.
        algo.init_step(None)
        last = portfolios["Weird Portfolio (Value Stock Geek)"]["weights"]
        import pandas as pd

        last_b = pd.Series(last, dtype=float)
        relatives = pd.Series({ticker: 1.0 for ticker in last_b.index})
        relatives["IJS"] = 1.5

        # 251 elapsed sessions: holdings drift, no periodic reset yet.
        history_251 = pd.DataFrame(index=range(252))
        drifted = algo.step(relatives, last_b, history_251)
        expected_drift = last_b * relatives
        expected_drift /= expected_drift.sum()
        pd.testing.assert_series_equal(drifted, expected_drift)

        # At t=252 the state machine emits target weights for the next row.
        history_252 = pd.DataFrame(index=range(253))
        reset = algo.step(relatives, drifted, history_252)
        pd.testing.assert_series_equal(reset, last_b)

    def test_five_fund_variant_is_separate_and_equal_weighted(self):
        p = portfolios["Weird Portfolio Five-Fund Variation (Value Stock Geek)"]
        self.assertEqual(
            p["weights"],
            {"IJS": 0.20, "SCZ": 0.20, "VNQ": 0.20, "TLT": 0.20, "GLDM": 0.20},
        )
        self.assertEqual(p["default_rebalance"], 252)
        self.assertNotIn("VNQI", p["tickers"])


if __name__ == "__main__":
    unittest.main()

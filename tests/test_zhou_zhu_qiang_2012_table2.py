import unittest

import numpy as np
import pandas as pd

from research.sandbox.diagnose_zhou2012_table2 import (
    conditional_return_statistics,
    simple_total_returns,
)


class TestZhou2012Table2Diagnostics(unittest.TestCase):
    def test_table2_uses_simple_dividend_inclusive_market_returns(self):
        dates = pd.bdate_range("2025-01-02", periods=4)
        total_return_index = pd.Series([100.0, 101.0, 100.0, 103.0], index=dates)
        actual = simple_total_returns(total_return_index)
        expected = pd.Series(
            [np.nan, 0.01, 100.0 / 101.0 - 1.0, 0.03],
            index=dates,
            name="market_return",
        )
        pd.testing.assert_series_equal(actual, expected)

    def test_signal_is_lagged_one_session_before_return(self):
        dates = pd.bdate_range("2025-01-02", periods=6)
        returns = pd.Series([0.01, 0.02, -0.01, 0.03, -0.02, 0.01], index=dates)
        signal = pd.Series([0, 1, 0, 1, 0, 1], index=dates, dtype=float)
        result = conditional_return_statistics(returns, signal)
        # The close-t signal is applied to the following session's return.
        # signal[:-1] = [0, 1, 0, 1, 0], so buy observations are returns
        # at indices 2 and 4; the first return is unavailable.
        self.assertEqual(result.loc["buy", "observations"], 2)
        self.assertEqual(result.loc["sell", "observations"], 3)
        self.assertEqual(result.loc["all", "observations"], 5)
        self.assertAlmostEqual(
            result.loc["buy", "mean_ann_pct"],
            np.mean([-0.01, -0.02]) * 252 * 100,
        )
        self.assertAlmostEqual(
            result.loc["sell", "mean_ann_pct"],
            np.mean([0.02, 0.03, 0.01]) * 252 * 100,
        )

    def test_annualization_and_ordinary_kurtosis(self):
        dates = pd.bdate_range("2025-01-02", periods=8)
        returns = pd.Series(
            [0.01, -0.02, 0.03, -0.01, 0.02, -0.03, 0.04, -0.01],
            index=dates,
        )
        signal = pd.Series(
            [1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0],
            index=dates,
        )
        result = conditional_return_statistics(returns, signal)
        sample = returns.iloc[[1, 3, 5, 7]]
        self.assertAlmostEqual(result.loc["buy", "mean_ann_pct"], sample.mean() * 252 * 100)
        self.assertAlmostEqual(result.loc["buy", "std_ann_pct"], sample.std(ddof=1) * np.sqrt(252) * 100)
        self.assertAlmostEqual(result.loc["buy", "kurtosis"], sample.kurt() + 3.0)

    def test_rejects_non_binary_signal(self):
        dates = pd.bdate_range("2025-01-02", periods=4)
        returns = pd.Series([0.01, 0.02, 0.03, 0.04], index=dates)
        signal = pd.Series([0.0, 0.5, 1.0, 0.0], index=dates)
        with self.assertRaises(ValueError):
            conditional_return_statistics(returns, signal)

    def test_unconditional_statistics_use_same_lagged_signal_sample(self):
        dates = pd.bdate_range("1926-01-02", periods=12)
        returns = pd.Series(
            [0.01, -0.02, 0.03, 0.04, -0.01, 0.02, 0.015, -0.005, 0.025, 0.01, -0.015, 0.02],
            index=dates,
        )
        signal = pd.Series(
            [1.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0],
            index=dates,
        )
        result = conditional_return_statistics(returns, signal)
        paired = pd.DataFrame({"r": returns, "s": signal.shift(1)}).dropna()
        self.assertEqual(
            result.loc["all", "observations"],
            result.loc["buy", "observations"] + result.loc["sell", "observations"],
        )
        self.assertAlmostEqual(
            result.loc["all", "mean_ann_pct"],
            paired["r"].mean() * 252.0 * 100.0,
        )
        self.assertAlmostEqual(
            result.loc["all", "std_ann_pct"],
            paired["r"].std(ddof=1) * np.sqrt(252.0) * 100.0,
        )
        self.assertAlmostEqual(
            result.loc["buy", "fraction"] + result.loc["sell", "fraction"],
            1.0,
        )


if __name__ == "__main__":
    unittest.main()

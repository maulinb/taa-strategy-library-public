import unittest

import pandas as pd

from research.sandbox.sandbox_strategy_hzz2016_stoploss import (
    simulate_position, simulate_monthly_wml, form_momentum_deciles,
)


def bars(rows, dates=None):
    if dates is None:
        dates = pd.date_range("2020-01-02", periods=len(rows), freq="B")
    return pd.DataFrame(rows, index=dates, columns=["Open", "High", "Low", "Close"])


class TestHanZhouZhu2016StopLoss(unittest.TestCase):
    def test_no_trigger_long_and_short(self):
        x = bars([[100, 104, 98, 102], [102, 106, 101, 105]])
        self.assertAlmostEqual(simulate_position(x, 100, "long").return_, .05)
        self.assertAlmostEqual(simulate_position(x, 100, "short").return_, -.05)

    def test_long_trigger_does_not_execute_same_day(self):
        x = bars([[100, 101, 84, 86], [80, 82, 77, 79]])
        r = simulate_position(x, 100, "long")
        self.assertTrue(r.stopped)
        self.assertEqual(r.trigger_date, x.index[0])
        self.assertEqual(r.exit_date, x.index[1])
        self.assertAlmostEqual(r.exit_price, 78.625)

    def test_long_limit_cross_executes_at_limit(self):
        x = bars([[100, 101, 84, 86], [80, 82, 77, 79]])
        r = simulate_position(x, 100, "long")
        self.assertAlmostEqual(r.exit_price, 78.625)

    def test_long_gap_below_limit_executes_at_close(self):
        x = bars([[100, 101, 84, 86], [75, 77, 70, 72]])
        r = simulate_position(x, 100, "long")
        self.assertAlmostEqual(r.exit_price, 72.0)

    def test_long_no_fill_above_limit_waits_for_later_day(self):
        x = bars([[100, 101, 84, 86], [90, 92, 89, 91],
                  [80, 82, 77, 79]])
        r = simulate_position(x, 100, "long")
        self.assertEqual(r.exit_date, x.index[2])
        self.assertAlmostEqual(r.exit_price, 78.625)

    def test_short_trigger_does_not_execute_same_day(self):
        x = bars([[100, 116, 99, 114], [120, 125, 119, 124]])
        r = simulate_position(x, 100, "short")
        self.assertTrue(r.stopped)
        self.assertEqual(r.trigger_date, x.index[0])
        self.assertEqual(r.exit_date, x.index[1])
        self.assertAlmostEqual(r.exit_price, 123.625)

    def test_short_limit_cross_executes_at_limit(self):
        x = bars([[100, 116, 99, 114], [124, 126, 122, 125]])
        r = simulate_position(x, 100, "short")
        self.assertAlmostEqual(r.exit_price, 123.625)

    def test_short_gap_above_limit_executes_at_close(self):
        x = bars([[100, 116, 99, 114], [126, 130, 125, 129]])
        r = simulate_position(x, 100, "short")
        self.assertAlmostEqual(r.exit_price, 129.0)

    def test_short_no_fill_below_limit_waits(self):
        x = bars([[100, 116, 99, 114], [118, 122, 117, 120],
                  [124, 128, 122, 126]])
        r = simulate_position(x, 100, "short")
        self.assertEqual(r.exit_date, x.index[2])
        self.assertAlmostEqual(r.exit_price, 123.625)

    def test_trigger_without_later_fill_holds_to_month_end(self):
        x = bars([[100, 101, 84, 86], [80, 82, 79, 81],
                  [82, 84, 80, 83]])
        r = simulate_position(x, 100, "long")
        self.assertIsNotNone(r.trigger_date)
        self.assertIsNone(r.exit_date)
        self.assertFalse(r.stopped)
        self.assertAlmostEqual(r.return_, -.17)

    def test_cash_reinvestment_after_long_exit(self):
        dates = pd.date_range("2020-01-02", periods=3, freq="B")
        x = bars([[100, 101, 84, 86], [80, 82, 77, 79],
                  [80, 81, 79, 80]], dates)
        rf = pd.Series([.01, .02, .03], index=dates)
        r = simulate_position(x, 100, "long", risk_free=rf)
        self.assertAlmostEqual(r.cash_growth, 1.03)
        self.assertAlmostEqual(r.return_, (78.625 / 100) * 1.03 - 1)

    def test_monthly_wml_aggregates_long_and_short(self):
        dates = pd.date_range("2020-01-02", periods=2, freq="B")
        rows = []
        for ticker, vals in {
            "W": [[100, 101, 99, 100], [102, 104, 101, 103]],
            "L": [[100, 101, 99, 100], [98, 99, 96, 97]],
        }.items():
            for date, v in zip(dates, vals):
                rows.append([date, ticker, *v])
        panel = pd.DataFrame(rows, columns=["Date", "Ticker", "Open", "High", "Low", "Close"])
        result = simulate_monthly_wml(panel, pd.Series({"W": 100, "L": 100}),
                                      ["W"], ["L"], theta=.15)
        self.assertAlmostEqual(result["winner_return"], .03)
        self.assertAlmostEqual(result["loser_short_return"], .03)
        self.assertAlmostEqual(result["wml_return"], .06)


    def test_6_1_deciles_skip_formation_month_and_apply_filters(self):
        tickers = [f"S{i:02d}" for i in range(20)]
        dates = pd.date_range("2020-01-31", periods=8, freq="ME")
        values = {}
        for i, ticker in enumerate(tickers):
            values[ticker] = [0.001 * i] * 8
        returns = pd.DataFrame(values, index=dates)
        # A huge return in the skipped formation month must not affect ranks.
        returns.loc[dates[-1], "S00"] = 5.0
        prices = pd.Series(10.0, index=tickers)
        caps = pd.Series(100.0, index=tickers)
        shares = pd.Series(10, index=tickers)
        exchanges = pd.Series(1, index=tickers)
        # Exclude one low-price stock, one non-common share, and one OTC stock.
        prices["S01"] = 4.99
        shares["S02"] = 12
        exchanges["S03"] = 4
        deciles = form_momentum_deciles(
            returns, dates[-1], prices, caps, shares, exchanges, 10.0
        )
        self.assertEqual(set(deciles), set(range(1, 11)))
        flattened = [ticker for group in deciles.values() for ticker in group]
        self.assertEqual(len(flattened), 17)
        self.assertNotIn("S01", flattened)
        self.assertNotIn("S02", flattened)
        self.assertNotIn("S03", flattened)
        self.assertIn("S00", deciles[1])
        self.assertIn("S19", deciles[10])

    def test_rejects_bad_ohlc_and_bad_side(self):
        x = bars([[100, 90, 95, 98]])
        with self.assertRaises(ValueError):
            simulate_position(x, 100, "long")
        with self.assertRaises(ValueError):
            simulate_position(bars([[100, 101, 99, 100]]), 100, "bull")


if __name__ == "__main__":
    unittest.main()

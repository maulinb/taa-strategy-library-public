import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.prepare_zhou_zhu_qiang_2012_data import (
    _month_key,
    build_live_spy_panel,
    load_cached_shiller_dividends,
    load_cached_sp500_close,
    parse_french_text,
    parse_schwert_text,
)


class TestZhou2012DataSources(unittest.TestCase):
    def test_schwert_parser(self):
        raw = """
        STKDATD sample header
        19260701 0.0010000 0.0008000 0.0002000
        19260702 -0.0020000 -0.0021000 0.0001000
        """
        frame = parse_schwert_text(raw)
        self.assertEqual(len(frame), 2)
        self.assertAlmostEqual(frame.iloc[0]["total_return"], 0.001)
        self.assertAlmostEqual(frame.iloc[0]["capital_gain_return"], 0.0008)
        self.assertEqual(str(frame.index[0].date()), "1926-07-01")

    def test_french_daily_returns_are_decimalized(self):
        raw = """
        Fama/French Research Data Factors
        ,Mkt-RF,SMB,HML,RF
        19260701,0.12,0.03,-0.01,0.01
        19260702,-0.25,0.01,0.02,0.01

        Annual Factors
        """
        frame = parse_french_text(raw)
        self.assertEqual(len(frame), 2)
        self.assertAlmostEqual(frame.iloc[0]["market_return"], 0.0013)
        self.assertAlmostEqual(frame.iloc[0]["rf_return"], 0.0001)
        self.assertAlmostEqual(frame.iloc[1]["market_return"], -0.0024)

    def test_shiller_month_key_encodings(self):
        self.assertEqual(_month_key(1926.07), "1926-07")
        self.assertEqual(_month_key(1926.5), "1926-07")
        self.assertEqual(_month_key("1926-07-01"), "1926-07")

    def test_cached_sp500_close_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "GSPC_daily.csv"
            path.write_text("Date,GSPC\n1950-01-03,16.66\n1950-01-04,16.85\n")
            close = load_cached_sp500_close(Path(tmp))
            self.assertEqual(len(close), 2)
            self.assertAlmostEqual(close.iloc[0], 16.66)

    def test_cached_shiller_dividend_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kumarmargin_shiller.csv"
            path.write_text("date,P,D\n1926-07-31,15.0,0.42\n1926-08-31,15.1,0.43\n")
            dividends = load_cached_shiller_dividends(Path(tmp))
            self.assertEqual(dividends.index.tolist(), ["1926-07", "1926-08"])
            self.assertAlmostEqual(dividends.loc["1926-07"], 0.42)

    def test_live_spy_panel_reconstructs_total_return_from_cash_dividends(self):
        dates = pd.bdate_range("2025-01-02", periods=4)
        raw = pd.Series([50.0, 49.0, 51.0, 52.0], index=dates)
        dividends = pd.Series([0.0, 0.5, 0.0, 0.5], index=dates)
        rf = pd.Series([0.0001, 0.0002, 0.0001, 0.0002], index=dates)
        panel = build_live_spy_panel(raw, rf, dividends)

        daily_total_returns = np.array(
            [0.0, (49.0 + 0.5) / 50.0 - 1.0, 51.0 / 49.0 - 1.0, (52.0 + 0.5) / 51.0 - 1.0]
        )
        np.testing.assert_allclose(
            panel["ASSET_TR"], 100.0 * np.cumprod(1.0 + daily_total_returns)
        )
        np.testing.assert_allclose(panel["PRICE"], [100.0, 98.0, 102.0, 104.0])
        np.testing.assert_allclose(
            panel["RF"],
            100.0 * np.cumprod([1.0001, 1.0002, 1.0001, 1.0002]),
        )
        self.assertEqual(list(panel.columns), ["ASSET_TR", "PRICE", "RF"])

    def test_live_spy_panel_aligns_only_common_price_and_rf_dates(self):
        dates = pd.bdate_range("2025-01-02", periods=4)
        raw = pd.Series([50.0, 51.0, 52.0], index=dates[1:])
        dividends = pd.Series([0.5, 0.0, 0.5], index=dates[1:])
        rf = pd.Series([0.0001, 0.0002, 0.0001, 0.0002], index=dates)
        panel = build_live_spy_panel(raw, rf, dividends)
        self.assertEqual(panel.index[0], dates[1])
        self.assertEqual(panel.index[-1], dates[3])
        self.assertEqual(len(panel), 3)


if __name__ == "__main__":
    unittest.main()

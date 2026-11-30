#!/usr/bin/env python3
"""Deterministic unit tests for Olympus signals and next-open timing."""
import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from strategy_olympus import Olympus


class TestOlympus(unittest.TestCase):
    def test_volatility_hysteresis(self):
        rv = pd.Series([0.20, 0.36, 0.30, 0.26, 0.24, 0.30, 0.36])
        got = Olympus._volatility_state(rv).tolist()
        self.assertEqual(got, [False, True, True, True, False, False, True])

    def test_core_weights_sum_and_no_short(self):
        for high in (False, True):
            w = Olympus._core_target(high)
            self.assertAlmostEqual(sum(w.values()), 1.0)
            self.assertTrue(all(v >= 0 for v in w.values()))
        self.assertAlmostEqual(Olympus._core_target(False)["TQQQ"], 0.20)
        self.assertAlmostEqual(Olympus._core_target(False)["AVUV"], 0.20)
        self.assertAlmostEqual(Olympus._core_target(True)["TQQQ"], 0.0)
        self.assertAlmostEqual(Olympus._core_target(True)["KMLM"], 0.30)
        actual = pd.Series({"TQQQ": 0.40, "AVUV": 0.10, "AVDV": 0.20, "KMLM": 0.15, "GLD": 0.15})
        trimmed = Olympus._trim_core_weights(actual)
        self.assertAlmostEqual(trimmed["TQQQ"], 0.20)
        self.assertAlmostEqual(trimmed["AVUV"], 0.15)
        self.assertAlmostEqual(trimmed["AVDV"], 0.25)
        self.assertAlmostEqual(sum(trimmed.values()), 1.0)

    def test_r4_states(self):
        normal = Olympus._r4_target(False, False)
        high = Olympus._r4_target(True, True)  # high-vol priority
        dip = Olympus._r4_target(False, True)
        self.assertAlmostEqual(normal["TQQQ"], 1/3)
        self.assertAlmostEqual(high["TQQQ"], 0.0)
        self.assertAlmostEqual(high["IEF"], 1/3)
        self.assertAlmostEqual(dip["TQQQ"], 0.5)
        for w in (normal, high, dip):
            self.assertAlmostEqual(sum(w.values()), 1.0)

    def test_transaction_fee_can_be_disabled(self):
        self.assertAlmostEqual(Olympus.from_registry().fee, 0.001)
        self.assertEqual(Olympus.from_registry(fee=0.0).fee, 0.0)

        idx = pd.bdate_range("2024-01-01", periods=230)
        tickers = list(Olympus.ALL_ASSETS) + ["QQQ"]
        cols = pd.MultiIndex.from_product([tickers, ["open", "high", "low", "close", "volume"]])
        data = pd.DataFrame(index=idx, columns=cols, dtype=float)
        for j, ticker in enumerate(tickers):
            base = 100.0 + np.arange(len(idx)) * 0.02 * (j + 1)
            for field in ["open", "high", "low", "close"]:
                data[(ticker, field)] = base
            data[(ticker, "volume")] = 1_000_000
        for ticker in tickers:
            data[(ticker, "open")] = data[(ticker, "close")] * 0.99

        result = Olympus.from_registry(fee=0.0).run_daily_direct(data)
        self.assertTrue(np.allclose(result.transaction_costs.to_numpy(), 0.0))
        self.assertTrue(np.allclose(result.X.to_numpy(), result.gross_X.to_numpy()))

    def test_close_signal_applies_after_next_open(self):
        idx = pd.bdate_range("2024-01-01", periods=230)
        tickers = list(Olympus.ALL_ASSETS) + ["QQQ"]
        cols = pd.MultiIndex.from_product([tickers, ["open", "high", "low", "close", "volume"]])
        data = pd.DataFrame(index=idx, columns=cols, dtype=float)
        for j, ticker in enumerate(tickers):
            base = 100.0 + np.arange(len(idx)) * 0.02 * (j + 1)
            for field in ["open", "high", "low", "close"]:
                data[(ticker, field)] = base
            data[(ticker, "volume")] = 1_000_000
        # Distinct opens prove X is open-to-open, not close-to-close.
        for ticker in tickers:
            data[(ticker, "open")] = data[(ticker, "close")] * 0.99
        algo = Olympus()
        res = algo.run_daily_direct(data)
        expected = data[("TQQQ", "open")].shift(-1).div(data[("TQQQ", "open")])
        expected = expected.reindex(res.gross_X.index)
        pd.testing.assert_series_equal(res.gross_X["TQQQ"], expected, check_names=False)
        self.assertEqual(res.B.index[0], idx[199])  # first full SMA200 signal
        self.assertEqual(res.execution, "signal_close_to_next_session_open; open_to_open_returns")
        self.assertTrue(np.allclose(res.B.sum(axis=1), 1.0))
        # With no signal flip, holdings drift rather than being rebalanced
        # back to the original fixed target every session.
        self.assertFalse(np.allclose(res.B.iloc[0].values, res.B.iloc[1].values))
        self.assertAlmostEqual(res.transaction_costs.iloc[1], 0.001, places=10)
        self.assertEqual(res.fee.sum(), 0.0)  # no duplicate framework fee pass


if __name__ == "__main__":
    unittest.main()

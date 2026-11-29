#!/usr/bin/env python3
"""Focused deterministic tests for the Buy the Dip production adapter."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from strategy_buythedip import BuyTheDip as ProductionBuyTheDip\nfrom result import AlgoResult\nfrom research.sandbox.sandbox_strategy_buythedip import (
    BTD_MODE_REGISTRY,
    _state_machine,
    _targets,
    _wilder_rsi,
)


class TestBuyTheDipAdapter(unittest.TestCase):
    def test_production_adapter_constructs_framework_algo(self):\n        algo = ProductionBuyTheDip(mode="btd_standard")\n        self.assertEqual(algo.mode, "btd_standard")\n        self.assertIsInstance(algo, __import__("algo").Algo)\n\n    def test_registry_modes_are_distinct_and_labeled(self):
        self.assertEqual(set(BTD_MODE_REGISTRY), {"btd_standard", "btd_sim_ext"})
        self.assertFalse(BTD_MODE_REGISTRY["btd_standard"]["simulated"])
        self.assertTrue(BTD_MODE_REGISTRY["btd_sim_ext"]["simulated"])

    def test_state_priority_and_thresholds(self):
        import pandas as pd
        idx = pd.date_range("2020-01-01", periods=4, freq="D")
        q = pd.Series([110.0, 110.0, 100.0, 100.0], index=idx)
        rsi = pd.Series([20.0, 85.0, 50.0, 50.0], index=idx)
        sma = pd.Series([100.0] * 4, index=idx)
        states = _state_machine(q, rsi, sma)
        self.assertEqual(states.tolist(), ["OVERSOLD", "OVERHEATED", "FALLBACK", "FALLBACK"])

    def test_sleeve_allocations_and_fallback_swap(self):
        tk = BTD_MODE_REGISTRY["btd_standard"]["tickers"]
        targets = _targets(tk)
        self.assertEqual(targets["OVERSOLD"], {"TQQQ": 1.0})
        self.assertEqual(targets["OVERHEATED"], {"SQQQ": 1.0})
        self.assertAlmostEqual(sum(targets["MOMENTUM"].values()), 1.0)
        self.assertAlmostEqual(sum(targets["FALLBACK"].values()), 1.0)
        self.assertNotIn("TQQQ", targets["FALLBACK"])
        self.assertEqual(targets["FALLBACK"]["IEI"], 0.20)

    def test_wilder_rsi_is_warmup_gated(self):
        import pandas as pd
        close = pd.Series([100 + ((i % 7) - 3) * 0.8 + i * 0.05 for i in range(40)])
        rsi = _wilder_rsi(close, n=14)
        self.assertTrue(rsi.iloc[:14].isna().all())
        self.assertGreater(rsi.notna().sum(), 20)
        self.assertTrue(rsi.dropna().between(0, 100).all())


if __name__ == "__main__":
    unittest.main()

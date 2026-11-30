#!/usr/bin/env python3
"""Focused deterministic tests for the Buy the Dip production adapter."""
import os
import sys
import types
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from algo import Algo
from result import AlgoResult
from strategy_buythedip import BuyTheDip as ProductionBuyTheDip
from research.sandbox.sandbox_strategy_buythedip import (
    BTD_MODE_REGISTRY,
    _daily_returns,
    _state_machine,
    _targets,
    _wilder_rsi,
)


class TestBuyTheDipAdapter(unittest.TestCase):
    def test_production_adapter_constructs_framework_algo(self):
        algo = ProductionBuyTheDip(mode="btd_standard")
        self.assertEqual(algo.mode, "btd_standard")
        self.assertIsInstance(algo, Algo)
        self.assertTrue(algo.SELF_LOADING)

    def test_adapter_run_applies_convention_a_once(self):
        idx = pd.date_range("2024-01-02", periods=3, freq="B")
        raw = types.SimpleNamespace(
            X=pd.DataFrame({"TQQQ": [1.0, 1.10, 0.90]}, index=idx),
            B=pd.DataFrame({"TQQQ": [1.0, 0.0, 1.0]}, index=idx),
            states=pd.Series(["OVERSOLD", "FALLBACK", "OVERSOLD"], index=idx),
            equity=pd.Series([1.0, 1.10, 0.99], index=idx),
        )
        algo = ProductionBuyTheDip(mode="btd_standard")
        with patch.object(algo.engine, "run", return_value=raw):
            result = algo.run()
        self.assertIsInstance(result, AlgoResult)
        # Day 0 is flat; day 1 earns day-1 return using day-0 weight;
        # day 2 earns day-2 return using day-1 weight (zero).
        self.assertAlmostEqual(result.r.iloc[0], 1.0)
        self.assertAlmostEqual(result.r.iloc[1], 1.10)
        self.assertAlmostEqual(result.r.iloc[2], 1.0)
        self.assertEqual(result.states.tolist(), raw.states.tolist())

    def test_registry_modes_are_distinct_and_labeled(self):
        self.assertEqual(set(BTD_MODE_REGISTRY), {"btd_standard", "btd_sim_ext"})
        self.assertFalse(BTD_MODE_REGISTRY["btd_standard"]["simulated"])
        self.assertTrue(BTD_MODE_REGISTRY["btd_sim_ext"]["simulated"])

    def test_state_priority_and_thresholds(self):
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

    def test_missing_close_does_not_become_a_zero_return(self):
        close = pd.Series([100.0, float("nan"), 110.0, 121.0])
        returns = _daily_returns(close)
        self.assertTrue(pd.isna(returns.iloc[1]))
        self.assertTrue(pd.isna(returns.iloc[2]))
        self.assertAlmostEqual(returns.iloc[3], 0.10)

    def test_wilder_rsi_is_warmup_gated(self):
        close = pd.Series(
            [100 + ((i % 7) - 3) * 0.8 + i * 0.05 for i in range(40)]
        )
        rsi = _wilder_rsi(close, n=14)
        self.assertTrue(rsi.iloc[:14].isna().all())
        self.assertGreater(rsi.notna().sum(), 20)
        self.assertTrue(rsi.dropna().between(0, 100).all())


if __name__ == "__main__":
    unittest.main()

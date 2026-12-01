"""Smoke and rule tests for SSRN 6513421 (log BSEYD crash signals)."""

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

from research.sandbox.sandbox_strategy_g2_crash_bseyd import (  # noqa: E402
    CANTELLI_K,
    CRASH_BSEYD_MODE_REGISTRY,
    ROLL,
    ZakamulinCrashBseyd,
    cantelli_signal,
    decision_weights,
    log_bseyd,
    protection_flag,
)


class TestCrashBseyd(unittest.TestCase):
    def test_every_mode_constructs(self):
        self.assertEqual(set(CRASH_BSEYD_MODE_REGISTRY), {
            "long_only_h252", "long_short_h252", "long_only_h504", "long_short_h504",
        })
        for mode in CRASH_BSEYD_MODE_REGISTRY:
            strat = ZakamulinCrashBseyd.from_registry(mode)
            self.assertIn(strat.params["horizon"], (252, 504))

    def test_registry_copy_is_not_shared(self):
        strat = ZakamulinCrashBseyd.from_registry("long_only_h252", horizon=10)
        self.assertEqual(strat.params["horizon"], 10)
        self.assertEqual(CRASH_BSEYD_MODE_REGISTRY["long_only_h252"]["params"]["horizon"], 252)

    def test_log_bseyd_is_the_yield_gap(self):
        idx = pd.date_range("2000-01-03", periods=3, freq="B")
        gap = log_bseyd(
            pd.Series([100, 100, 100], index=idx),
            pd.Series([5, 5, 0], index=idx),
            pd.Series([0.04, 0.08, 0.04], index=idx),
        )
        self.assertAlmostEqual(gap.iloc[0], np.log(0.04) - np.log(0.05))
        self.assertAlmostEqual(gap.iloc[1], np.log(0.08) - np.log(0.05))
        self.assertTrue(np.isnan(gap.iloc[2]))

    def test_cantelli_threshold_is_sqrt3_standard_deviations(self):
        self.assertAlmostEqual(CANTELLI_K, np.sqrt(3.0))
        idx = pd.bdate_range("2001-01-02", periods=ROLL + 5)
        measure = pd.Series(0.0, index=idx)
        measure.iloc[-1] = 10.0
        signal = cantelli_signal(measure)
        self.assertTrue(signal.iloc[:ROLL - 1].isna().all())
        self.assertEqual(bool(signal.iloc[-1]), True)
        self.assertEqual(bool(signal.iloc[-2]), False)

    def test_protection_lasts_h_days_and_restarts(self):
        signal = pd.Series([False, False, True, False, False, False])
        flag = protection_flag(signal, 2)
        self.assertEqual(flag.tolist(), [False, False, True, True, False, False])
        restarted = pd.Series([True, False, True, False, False])
        self.assertEqual(protection_flag(restarted, 2).tolist(), [True, True, True, True, False])

    def test_warmup_stays_missing_and_weights_sum_to_one(self):
        idx = pd.bdate_range("1990-01-02", periods=40)
        rng = np.random.default_rng(3)
        panel = pd.DataFrame({
            "MEASURE": rng.normal(0.0, 1.0, len(idx)),
            "MKT": rng.normal(0.0004, 0.01, len(idx)),
            "RF": 0.0001,
        }, index=idx)
        weights = decision_weights(panel, horizon=5, long_short=False)
        self.assertTrue(weights["MKT"].iloc[:ROLL - 1].isna().all() or len(idx) < ROLL)
        # With only 40 days the 252-day window is not full, so every weight is missing.
        self.assertTrue(weights["MKT"].isna().all())
        long = pd.Series(np.linspace(-1, 3, 300))
        big = pd.DataFrame({
            "MEASURE": long,
            "MKT": 0.001,
            "RF": 0.0001,
        })
        weights = decision_weights(big, horizon=5, long_short=True)
        valid = weights.dropna()
        self.assertGreater(len(valid), 0)
        np.testing.assert_allclose(valid.sum(axis=1).to_numpy(), 1.0)
        self.assertTrue(set(valid["MKT"].unique()).issubset({-1.0, 1.0}))

    def test_future_measure_does_not_change_past_signals(self):
        measure = pd.Series(np.linspace(0.0, 1.0, 300))
        base = cantelli_signal(measure)
        changed = measure.copy()
        changed.iloc[-1] = 50.0
        other = cantelli_signal(changed)
        pd.testing.assert_series_equal(base.iloc[:-1], other.iloc[:-1])

    def test_fixture_smoke(self):
        idx = pd.bdate_range("1995-01-02", periods=280)
        panel = pd.DataFrame({
            "MEASURE": np.sin(np.linspace(0, 12, len(idx))) + np.linspace(0, 1, len(idx)),
            "MKT": 0.0005,
            "RF": 0.0001,
        }, index=idx)
        result = ZakamulinCrashBseyd.from_registry("long_only_h252").run_daily_direct(panel)
        valid = result.B.dropna()
        self.assertGreater(len(valid), 0)
        np.testing.assert_allclose(valid.sum(axis=1).to_numpy(), 1.0)
        path = os.path.join(ROOT, "data", "test_fixtures", "spy_ief_daily_2020_2023.csv")
        frame = pd.read_csv(path, index_col=0, parse_dates=True)
        self.assertIn("SPY", frame.columns)


if __name__ == "__main__":
    unittest.main()

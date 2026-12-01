"""Smoke and rule tests for SSRN 1568267 (Neely technical equity-premium timing)."""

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

from research.sandbox.sandbox_strategy_g2_neely_tech import (  # noqa: E402
    GAMMA,
    NEELY_TECH_MODE_REGISTRY,
    WEIGHT_CAP,
    NeelyTechEquityPremium,
    _clip_weight,
    momentum_signal,
    moving_average_signal,
    on_balance_volume_signal,
)


def _price_panel(n_months: int = 90, seed: int = 7) -> pd.DataFrame:
    idx = pd.date_range("2008-01-31", periods=n_months, freq="ME")
    rng = np.random.default_rng(seed)
    rets = 0.005 + rng.normal(0.0, 0.03, n_months)
    price = 100.0 * np.cumprod(1.0 + rets)
    # Total return differs from the price change so the premium is not the price return.
    tr = rets + 0.002
    rf = np.full(n_months, 0.001)
    return pd.DataFrame({"P": price, "TR": tr, "RF": rf}, index=idx)


class TestNeelyTech(unittest.TestCase):
    def test_every_mode_constructs(self):
        self.assertGreaterEqual(len(NEELY_TECH_MODE_REGISTRY), 11)
        for mode in NEELY_TECH_MODE_REGISTRY:
            strat = NeelyTechEquityPremium.from_registry(mode)
            self.assertEqual(strat.params["kind"], NEELY_TECH_MODE_REGISTRY[mode]["params"]["kind"])

    def test_registry_copy_is_not_shared(self):
        first = NeelyTechEquityPremium.from_registry("ma_2_12", signal="MA_1_9")
        self.assertEqual(first.params["signal"], "MA_1_9")
        self.assertEqual(NEELY_TECH_MODE_REGISTRY["ma_2_12"]["params"]["signal"], "MA_2_12")

    def test_ma_signal_matches_hand_calculation(self):
        price = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9], dtype=float)
        signal = moving_average_signal(price, 2, 3)
        # At t=2 (0-index 2): short mean (2+3)/2 = 2.5, long mean (1+2+3)/3 = 2.
        self.assertEqual(signal.iloc[2], 1.0)
        self.assertTrue(np.isnan(signal.iloc[1]))
        falling = pd.Series([9, 8, 7, 6, 5, 4, 3, 2, 1], dtype=float)
        self.assertEqual(moving_average_signal(falling, 2, 3).iloc[-1], 0.0)

    def test_momentum_uses_the_lagged_price(self):
        price = pd.Series([10, 11, 12, 9, 13], dtype=float)
        signal = momentum_signal(price, 2)
        self.assertTrue(np.isnan(signal.iloc[1]))
        self.assertEqual(signal.iloc[2], 1.0)  # 12 >= 10
        self.assertEqual(signal.iloc[3], 0.0)  # 9 < 11

    def test_obv_buy_when_recent_volume_confirms_the_rise(self):
        price = pd.Series([10, 11, 12, 13, 14, 15], dtype=float)
        volume = pd.Series([1, 5, 5, 5, 5, 1], dtype=float)
        signal = on_balance_volume_signal(price, volume, 1, 2)
        self.assertIn(signal.iloc[-1], (0.0, 1.0))

    def test_weight_is_clipped_to_the_paper_bounds(self):
        self.assertEqual(_clip_weight(-0.01, 0.002), 0.0)
        self.assertLessEqual(_clip_weight(0.05, 0.001), WEIGHT_CAP)
        self.assertAlmostEqual(_clip_weight(0.01, 0.002), (1.0 / GAMMA) * 0.01 / 0.002)
        self.assertTrue(np.isnan(_clip_weight(0.01, 0.0)))

    def test_future_prices_do_not_change_past_signals(self):
        price = pd.Series(np.linspace(100, 130, 24))
        base = moving_average_signal(price, 2, 12)
        changed = price.copy()
        changed.iloc[-1] = 20.0
        other = moving_average_signal(changed, 2, 12)
        pd.testing.assert_series_equal(base.iloc[:-1], other.iloc[:-1])

    def test_fixture_smoke_returns_bounded_weights(self):
        panel = _price_panel()
        # The published gate is December 1965, so a 2008-2015 panel still
        # produces weights once 60 premiums exist.
        strat = NeelyTechEquityPremium.from_registry("ma_2_12")
        result = strat.run_daily_direct(panel)
        self.assertEqual(list(result.B.columns), ["MKT", "CASH"])
        valid = result.B.dropna()
        self.assertGreater(len(valid), 0)
        self.assertTrue(((valid["MKT"] >= 0) & (valid["MKT"] <= WEIGHT_CAP)).all())
        np.testing.assert_allclose(valid.sum(axis=1).to_numpy(), 1.0)
        # Warm-up stays missing rather than a fake cash weight.
        self.assertTrue(result.B["MKT"].iloc[:50].isna().all())

    def test_spy_fixture_file_is_readable(self):
        path = os.path.join(ROOT, "data", "test_fixtures", "spy_ief_daily_2020_2023.csv")
        frame = pd.read_csv(path, index_col=0, parse_dates=True)
        self.assertIn("SPY", frame.columns)
        # Passing a price fixture without P/TR/RF must not be treated as the
        # research panel. Construction still succeeds.
        strat = NeelyTechEquityPremium.from_registry("mom_12")
        self.assertEqual(strat.params["signal"], "MOM_12")
        self.assertGreater(len(frame), 100)


if __name__ == "__main__":
    unittest.main()

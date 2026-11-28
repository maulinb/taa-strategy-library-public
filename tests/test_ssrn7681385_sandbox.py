import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_ssrn7681385 import (  # noqa: E402
    MomentumCrashTiming,
    expanding_forecast,
    performance,
    prepare_state_panel,
    strategy_weights,
)


def _panel(n=96):
    index = pd.date_range("1995-01-31", periods=n, freq="ME")
    rng = np.random.default_rng(17)
    mom = rng.normal(0.006, 0.045, n)
    mkt = rng.normal(0.007, 0.04, n)
    rv = np.abs(rng.normal(0.02, 0.01, n))
    vix = np.abs(rng.normal(19.0, 4.0, n))
    return pd.DataFrame({"MOM": mom, "MKT": mkt, "RV": rv, "VIX": vix}, index=index)


class TestSSRN7681385(unittest.TestCase):
    def test_algo_panel_contract_preserves_pre_vix_training_history(self):
        panel = _panel(96)
        panel.loc[panel.index < "2000-01-01", "VIX"] = np.nan
        prepared = MomentumCrashTiming().prepare_panel(panel)
        self.assertEqual(len(prepared), len(panel))
        self.assertTrue(prepared["VIX"].isna().any())

    def test_bear_state_uses_trailing_24_month_market_compound(self):
        panel = _panel(48)
        panel["MKT"] = 0.01
        panel.loc[panel.index[-24:], "MKT"] = -0.02
        states = prepare_state_panel(panel)
        self.assertEqual(states["BEAR"].iloc[23], 0.0)
        self.assertEqual(states["BEAR"].iloc[-1], 1.0)

    def test_vix_threshold_uses_only_prior_months(self):
        panel = _panel(72)
        panel["MKT"] = 0.01
        panel["VIX"] = 15.0
        panel.iloc[-1, panel.columns.get_loc("VIX")] = 80.0
        states = prepare_state_panel(panel)
        self.assertEqual(states["COMPOSITE"].iloc[-1], 1.0)
        changed = panel.copy()
        changed.iloc[-1, changed.columns.get_loc("VIX")] = 1.0
        changed_states = prepare_state_panel(changed)
        # Changing today's VIX changes today's high-VIX flag, not its cutoff.
        self.assertNotEqual(states["COMPOSITE"].iloc[-1], changed_states["COMPOSITE"].iloc[-1])

    def test_expanding_forecast_does_not_use_current_or_future_target(self):
        panel = _panel(100)
        date = panel.index[80]
        forecast = expanding_forecast(panel, model="dm", min_train=20)
        changed = panel.copy()
        changed.loc[changed.index > date, "MOM"] = 0.30
        changed_forecast = expanding_forecast(changed, model="dm", min_train=20)
        self.assertAlmostEqual(forecast.loc[date], changed_forecast.loc[date], places=12)

    def test_volatility_weights_are_lagged_and_capped(self):
        panel = _panel(60)
        w = strategy_weights(panel, mode="vol_scale_cap1")
        self.assertLessEqual(float(w.max()), 1.0)
        self.assertGreaterEqual(float(w.dropna().min()), 0.0)
        date = panel.index[-2]
        changed = panel.copy()
        changed.loc[changed.index > date, "MOM"] = -0.50
        w_changed = strategy_weights(changed, mode="vol_scale_cap1")
        self.assertAlmostEqual(w.loc[date], w_changed.loc[date], places=12)

    def test_formation_month_return_is_included_in_trailing_volatility(self):
        panel = _panel(60)
        date = panel.index[-2]
        baseline = strategy_weights(panel, mode="vol_scale_cap1")
        changed = panel.copy()
        changed.loc[date, "MOM"] = 0.40
        revised = strategy_weights(changed, mode="vol_scale_cap1")
        self.assertNotAlmostEqual(baseline.loc[date], revised.loc[date], places=8)

    def test_risk_budget_is_capped_at_two(self):
        panel = _panel(60)
        panel["MOM"] = 0.0
        panel.iloc[-13:, panel.columns.get_loc("MOM")] = 0.001
        w = strategy_weights(panel, mode="risk_budget_15")
        self.assertLessEqual(float(w.max()), 2.0)

    def test_fixed_benchmarks_have_exact_exposure(self):
        panel = _panel(24)
        self.assertTrue((strategy_weights(panel, "static_1x").dropna() == 1.0).all())
        self.assertTrue(np.allclose(strategy_weights(panel, "constant_0891").dropna(), 0.891))

    def test_drawdown_includes_initial_wealth(self):
        stats = performance(pd.Series([-0.10, 0.10]))
        self.assertAlmostEqual(stats["maxdd"], -0.10, places=12)


if __name__ == "__main__":
    unittest.main()

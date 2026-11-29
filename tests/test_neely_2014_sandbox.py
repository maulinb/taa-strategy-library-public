import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_neely_2014 import (
    NeelyEquityPremiumTiming,
    pc_tech_forecasts,
    technical_indicators,
)


def _monthly_inputs(n=300, seed=2014):
    rng = np.random.default_rng(seed)
    idx = pd.period_range("1993-01", periods=n, freq="M")
    dates = idx.to_timestamp("M")
    ret = 0.006 + rng.normal(0.0, 0.035, n)
    price = pd.Series(100.0 * np.exp(np.cumsum(ret)), index=dates)
    volume = pd.Series(rng.integers(1_000_000, 5_000_000, n), index=dates, dtype=float)
    rf = pd.Series(np.full(n, 0.002), index=dates)
    return price, volume, rf


class TestNeely2014Sandbox(unittest.TestCase):
    def test_fourteen_paper_technical_indicators(self):
        p, v, _ = _monthly_inputs()
        signals = technical_indicators(p, v)
        self.assertEqual(signals.shape[1], 14)
        self.assertTrue(set(np.unique(signals.dropna().to_numpy())).issubset({0.0, 1.0}))

    def test_walkforward_pc_tech_after_initial_training(self):
        p, v, rf = _monthly_inputs()
        signals = technical_indicators(p, v).dropna()
        out = pc_tech_forecasts(p, v, rf, initial_train_months=120)
        self.assertGreater(len(out), 0)
        self.assertEqual(out.index[0], signals.index[119].to_period("M"))
        self.assertTrue((out["equity_weight"] >= 0.0).all())
        self.assertTrue((out["equity_weight"] <= 1.5).all())
        np.testing.assert_allclose(out["equity_weight"] + out["cash_weight"], 1.0)

    def test_future_data_does_not_change_prior_forecasts(self):
        p, v, rf = _monthly_inputs()
        base = pc_tech_forecasts(p, v, rf, initial_train_months=120)
        cutoff = pd.Period("2015-12", freq="M")
        p2, v2 = p.copy(), v.copy()
        future = p2.index.to_period("M") > cutoff
        p2.loc[future] *= 1.7
        v2.loc[future] *= 2.0
        changed = pc_tech_forecasts(p2, v2, rf, initial_train_months=120)
        pd.testing.assert_frame_equal(base.loc[:cutoff], changed.loc[:cutoff])

    def test_daily_algo_returns_close_decisions_with_next_session_lag(self):
        rng = np.random.default_rng(42)
        dates = pd.bdate_range("1993-01-04", periods=260 * 21)
        ret = rng.normal(0.0003, 0.008, len(dates))
        period = dates.to_period("M")
        spy = 100.0 * np.exp(np.cumsum(ret))
        volume = rng.integers(100_000, 1_000_000, len(dates))
        rf_by_month = {m: 0.002 for m in period.unique()}
        daily = pd.DataFrame(
            {"SPY": spy, "Volume": volume, "RF_MONTHLY": [rf_by_month[m] for m in period]},
            index=dates,
        )
        algo = NeelyEquityPremiumTiming(mode="pc_tech", initial_train_months=120)
        result = algo.run_daily_direct(daily)
        np.testing.assert_allclose(result.B.sum(axis=1), 1.0)
        pd.testing.assert_index_equal(result.B.index, result.X.index)
        first_period = algo._forecasts.index[0]
        first_date = dates[period == first_period][-1]
        next_date = dates[dates.get_loc(first_date) + 1]
        self.assertAlmostEqual(result.B.loc[first_date, "SPY"], algo._forecasts.iloc[0]["equity_weight"])
        self.assertAlmostEqual(result.B.loc[next_date, "SPY"], algo._forecasts.iloc[0]["equity_weight"])


if __name__ == "__main__":
    unittest.main()

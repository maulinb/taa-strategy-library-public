import unittest
import numpy as np
import pandas as pd
from research.sandbox.sandbox_strategy_han_lu_zhou_2026_macro_trends import *

def sample(n=80):
    idx = pd.date_range("2000-01-31", periods=n, freq="ME")
    t = np.arange(n, dtype=float)
    d = {k: np.sin(t/(3+i)) + .01*t for i,k in enumerate(PAPER_PREDICTORS)}
    d["y"] = .004 + .012*np.sin(t/5) + .003*np.cos(t/2)
    return pd.DataFrame(d, index=idx)

class TestHanLuZhouMacroTrends(unittest.TestCase):
    def test_fourteen_predictors(self):
        self.assertEqual(len(PAPER_PREDICTORS),14)
    def test_validation_rejects_missing_and_duplicate(self):
        p=sample()
        with self.assertRaises(ValueError): validate_panel(p.drop(columns=["DP"]))
        with self.assertRaises(ValueError): validate_panel(pd.concat([p,p.iloc[[-1]]]))
    def test_trailing_ma_includes_current(self):
        p=sample(20); x=moving_average_features(p,3)
        self.assertTrue(x["DP__MA3"].iloc[:2].isna().all())
        self.assertAlmostEqual(x["DP__MA3"].iloc[2],p.DP.iloc[:3].mean())
    def test_regression_targets_next_month(self):
        idx=pd.date_range("2000-01-31",periods=8,freq="ME")
        x=pd.DataFrame({"x":np.arange(8,dtype=float)},index=idx)
        y=pd.Series([0.,1.,3.,5.,7.,9.,11.,13.],index=idx)
        r=expanding_univariate_combination(x,y,3)
        self.assertAlmostEqual(r.loc[idx[4],"forecast"],7.)
        self.assertTrue(r.loc[idx[:4],"forecast"].isna().all())
    def test_paper_oos_origin_is_december_1964_for_january_1965_target(self):
        self.assertEqual(PAPER_FIRST_OOS_ORIGIN_INDEX, 456)
        idx = pd.date_range("1926-12-31", periods=1153, freq="ME")
        x = pd.DataFrame({"x": np.arange(len(idx), dtype=float)}, index=idx)
        y = pd.Series(np.arange(len(idx), dtype=float), index=idx)
        r = expanding_univariate_combination(x, y, PAPER_FIRST_OOS_ORIGIN_INDEX)
        self.assertTrue(pd.isna(r.loc[idx[456], "forecast"]))
        self.assertTrue(np.isfinite(r.loc[idx[457], "forecast"]))
        self.assertTrue(np.isfinite(r.loc[idx[-1], "forecast"]))
        self.assertEqual(r["forecast"].notna().sum(), 696)

    def test_grouped_pcr_collapses_to_linear_combination_at_lag_one(self):
        p = sample(50)
        x = moving_average_features(p, 1)
        linear = expanding_univariate_combination(x, p.y, 20)
        pcr = expanding_grouped_pcr_combination(x, p.y, max_lag=1, n_components=1, first_oos_index=20)
        pd.testing.assert_series_equal(linear.forecast.dropna(), pcr.forecast.dropna(), check_exact=False, atol=1e-10, rtol=1e-10)

    def test_grouped_pls_collapses_to_linear_combination_at_lag_one(self):
        p = sample(50)
        x = moving_average_features(p, 1)
        linear = expanding_univariate_combination(x, p.y, 20)
        pls = expanding_grouped_pls_combination(x, p.y, max_lag=1, first_oos_index=20)
        pd.testing.assert_series_equal(linear.forecast.dropna(), pls.forecast.dropna(), check_exact=False, atol=1e-10, rtol=1e-10)

    def test_grouped_pls_is_causal(self):
        p = sample(60)
        x = moving_average_features(p, 4)
        a = expanding_grouped_pls_combination(x, p.y, max_lag=4, first_oos_index=20)
        q = p.copy()
        q.iloc[45:, q.columns.get_loc("y")] += 10
        b = expanding_grouped_pls_combination(moving_average_features(q, 4), q.y, max_lag=4, first_oos_index=20)
        pd.testing.assert_series_equal(a.forecast.loc[:p.index[44]], b.forecast.loc[:p.index[44]], check_exact=False, atol=1e-10, rtol=1e-10)

    def test_grouped_pcr_default_is_standardized(self):
        p = sample(60)
        x = moving_average_features(p, 4)
        default = expanding_grouped_pcr_combination(x, p.y, max_lag=4, first_oos_index=20)
        explicit = expanding_grouped_pcr_combination(x, p.y, max_lag=4, first_oos_index=20, standardize=True)
        pd.testing.assert_frame_equal(default, explicit)

    def test_grouped_pcr_is_causal(self):
        p = sample(60)
        x = moving_average_features(p, 4)
        a = expanding_grouped_pcr_combination(x, p.y, max_lag=4, first_oos_index=20)
        q = p.copy()
        q.iloc[45:, q.columns.get_loc("y")] += 10
        b = expanding_grouped_pcr_combination(moving_average_features(q, 4), q.y, max_lag=4, first_oos_index=20)
        pd.testing.assert_series_equal(a.forecast.loc[:p.index[44]], b.forecast.loc[:p.index[44]], check_exact=False, atol=1e-10, rtol=1e-10)

    def test_future_data_cannot_change_past_forecast(self):
        p=sample(); a=run_linear_trend_forecast(p,3,20)
        q=p.copy(); q.iloc[50:,q.columns.get_loc("y")]+=5
        b=run_linear_trend_forecast(q,3,20)
        pd.testing.assert_series_equal(a["forecast_frame"].forecast.loc[:p.index[49]],b["forecast_frame"].forecast.loc[:p.index[49]])
    def test_historical_mean_is_expanding(self):
        p=sample(12); f=historical_mean_forecast(p.y,3)
        self.assertTrue(f.iloc[:4].isna().all())
        self.assertAlmostEqual(f.iloc[4],p.y.iloc[:4].mean())
    def test_perfect_forecast_r2(self):
        ix=pd.date_range("2000-01-31",periods=5,freq="ME")
        y=pd.Series([1.,2.,3.,4.,5.],index=ix)
        self.assertAlmostEqual(out_of_sample_r2(y,y,y*0),1.)
    def test_grouped_spcr_collapses_to_linear_combination_at_lag_one(self):
        p = sample(50)
        x = moving_average_features(p, 1)
        linear = expanding_univariate_combination(x, p.y, 20)
        spcr = expanding_grouped_spcr_combination(x, p.y, max_lag=1, first_oos_index=20)
        pd.testing.assert_series_equal(linear.forecast.dropna(), spcr.forecast.dropna(), check_exact=False, atol=1e-10, rtol=1e-10)

    def test_grouped_spcr_is_causal(self):
        p = sample(60)
        x = moving_average_features(p, 4)
        a = expanding_grouped_spcr_combination(x, p.y, max_lag=4, first_oos_index=20)
        q = p.copy()
        q.iloc[45:, q.columns.get_loc("y")] += 10
        b = expanding_grouped_spcr_combination(moving_average_features(q, 4), q.y, max_lag=4, first_oos_index=20)
        pd.testing.assert_series_equal(a.forecast.loc[:p.index[44]], b.forecast.loc[:p.index[44]], check_exact=False, atol=1e-10, rtol=1e-10)

    def test_run_output(self):
        r=run_linear_trend_forecast(sample(),3,20)
        self.assertEqual(r["n_oos"],len(r["forecast_frame"]))
        self.assertTrue(np.isfinite(r["r2_os"]))

if __name__ == "__main__": unittest.main()

import numpy as np
import pandas as pd

from research.sandbox.zakamulin_momentum_risk_timing import (
    ZakamulinMomentumRiskTiming,
    build_decision_weights,
    build_monthly_market_inputs,
    build_predictors,
)


def test_monthly_excess_and_realized_vol_use_last_trading_day_and_daily_squares():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.Series([0.01, -0.02, 0.03, 0.04], index=idx, name="Mkt-RF")
    monthly, rv = build_monthly_market_inputs(daily)
    assert list(monthly.index) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    assert np.isclose(monthly.iloc[0], 1.01 * 0.98 - 1.0)
    assert np.isclose(rv.iloc[0], np.sqrt(0.01**2 + 0.02**2))
    assert np.isclose(monthly.iloc[1], 1.03 * 1.04 - 1.0)
    assert np.isclose(rv.iloc[1], np.sqrt(0.03**2 + 0.04**2))


def test_monthly_market_features_reject_incomplete_daily_months():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.Series([0.01, np.nan, 0.03, 0.04], index=idx, name="Mkt-RF")
    monthly, rv = build_monthly_market_inputs(daily)
    assert pd.isna(monthly.loc[pd.Timestamp("2020-01-31")])
    assert pd.isna(rv.loc[pd.Timestamp("2020-01-31")])
    assert np.isfinite(monthly.loc[pd.Timestamp("2020-02-28")])
    assert np.isfinite(rv.loc[pd.Timestamp("2020-02-28")])


def test_predictors_use_current_and_prior_eleven_months_and_paper_z_definition():
    idx = pd.date_range("2000-01-31", periods=14, freq="ME")
    r = pd.Series(0.01, index=idx)
    rv = pd.Series(0.02, index=idx)
    predictors = build_predictors(r, rv, mu_hat=0.005)
    assert np.isnan(predictors.loc[idx[10], "momentum_12m"])
    assert np.isclose(predictors.loc[idx[11], "momentum_12m"], 0.12)
    assert np.isclose(predictors.loc[idx[11], "log_rv2"], np.log(0.02**2))
    assert np.isclose(predictors.loc[idx[11], "log_z2"], np.log(((0.01 - 0.005) / 0.02) ** 2))


def _synthetic_monthly_inputs(end="1998-12-31"):
    idx = pd.date_range("1927-01-31", end, freq="ME")
    rng = np.random.default_rng(6910478)
    r = pd.Series(rng.normal(0.005, 0.04, len(idx)), index=idx, name="Mkt-RF")
    rv = pd.Series(rng.uniform(0.02, 0.09, len(idx)), index=idx, name="RV")
    return r, rv


def test_momentum_modes_use_decision_date_signals_and_cash_residual():
    r, rv = _synthetic_monthly_inputs()
    long_only, _ = build_decision_weights(r, rv, "zakamulin_6910478_momentum_longonly")
    long_short, _ = build_decision_weights(r, rv, "zakamulin_6910478_momentum_longshort")
    first = pd.Timestamp("1994-12-31")
    assert long_only.loc[:first].iloc[:-1].isna().all().all()
    assert long_short.loc[:first].iloc[:-1].isna().all().all()
    assert long_only.loc[first].notna().all()
    assert long_short.loc[first].notna().all()
    assert np.isclose(long_only.loc[first].sum(), 1.0)
    assert np.isclose(long_short.loc[first].sum(), 1.0)
    assert long_only.loc[first, "MARKET"] in (0.0, 1.0)
    assert long_short.loc[first, "MARKET"] in (-1.0, 0.0, 1.0)


def test_log_garch_x_weights_are_bounded_and_future_perturbations_do_not_leak():
    r, rv = _synthetic_monthly_inputs()
    original, diagnostics = build_decision_weights(
        r, rv, "zakamulin_6910478_volatility_timing"
    )
    oos = original.loc["1994-12-31":"1998-12-31", "MARKET"].dropna()
    assert len(oos) > 0
    assert (oos >= 0.0).all() and (oos <= 1.5).all()
    assert diagnostics.loc[oos.index, "forecast_log_rv2"].notna().all()
    assert diagnostics.loc[pd.Timestamp("1994-12-31"), "model_train_end"] == pd.Timestamp("1994-12-31")

    cutoff = pd.Timestamp("1996-06-30")
    changed_r = r.copy()
    changed_r.loc[changed_r.index > cutoff] = 0.20
    changed_rv = rv.copy()
    changed_rv.loc[changed_rv.index > cutoff] = 0.15
    altered, _ = build_decision_weights(
        changed_r, changed_rv, "zakamulin_6910478_volatility_timing"
    )
    pd.testing.assert_frame_equal(
        original.loc[:cutoff], altered.loc[:cutoff], check_exact=True
    )


def test_class_uses_base_algo_run_and_monthly_single_execution_lag(monkeypatch):
    r, rv = _synthetic_monthly_inputs("1996-12-31")
    rf = pd.Series(0.001, index=r.index, name="RF")
    monkeypatch.setattr(
        ZakamulinMomentumRiskTiming,
        "load_monthly_inputs",
        staticmethod(lambda: (r, rv, rf)),
    )
    algo = ZakamulinMomentumRiskTiming(mode="zakamulin_6910478_momentum_longonly")
    assert "run" not in type(algo).__dict__
    result = algo.run(pd.DataFrame(), log_progress=False)
    assert result.B.dropna().index[0] == pd.Timestamp("1994-12-31")
    assert result.B.dropna().index[-1] == pd.Timestamp("1996-12-31")
    # Decision weights at Dec-1994 are executed for Jan-1995, not Feb-1995.
    decision = pd.Timestamp("1994-12-31")
    execution = pd.Timestamp("1995-01-31")
    w = result.B.loc[decision, "MARKET"]
    expected_relative = 1.0 + rf.loc[execution] + w * r.loc[execution]
    assert np.isclose(result.r.loc[execution], expected_relative, atol=1e-10)

def test_momentum_benchmarks_do_not_depend_on_realized_volatility_availability():
    r, rv = _synthetic_monthly_inputs()
    rv.loc[rv.index >= pd.Timestamp("1994-12-31")] = np.nan
    weights, _ = build_decision_weights(
        r, rv, "zakamulin_6910478_momentum_longonly"
    )
    assert weights.loc[pd.Timestamp("1994-12-31"):,"MARKET"].notna().any()
    assert weights.loc[pd.Timestamp("1994-12-31"):,"CASH"].notna().any()


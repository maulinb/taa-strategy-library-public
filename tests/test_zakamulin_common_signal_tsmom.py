import numpy as np
import pandas as pd

from research.sandbox.zakamulin_common_signal_tsmom import (
    ZakamulinCommonSignalTSMOM,
    build_decision_weights,
    ewma_annualized_volatility,
    monthly_compound_daily,
)


def test_monthly_compounding_uses_last_trading_day_and_rejects_incomplete_months():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.DataFrame({"A": [0.01, 0.02, -0.01, 0.03]}, index=idx)
    monthly = monthly_compound_daily(daily)
    assert list(monthly.index) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    assert np.isclose(monthly.iloc[0, 0], 1.01 * 1.02 - 1.0)
    incomplete = daily.copy()
    incomplete.loc[idx[0], "A"] = np.nan
    assert np.isnan(monthly_compound_daily(incomplete).iloc[0, 0])


def test_ewma_volatility_matches_paper_weighting_formula():
    idx = pd.date_range("2020-01-01", periods=20, freq="B")
    values = np.linspace(-0.02, 0.03, len(idx))
    daily = pd.DataFrame({"A": values}, index=idx)
    delta = 0.8
    actual = ewma_annualized_volatility(
        daily,
        pd.DatetimeIndex([idx[-1]]),
        delta=delta,
        annualization=261.0,
        max_history_days=10,
        min_observations=1,
    ).iloc[0, 0]
    recent = values[-10:][::-1]
    weights = (1.0 - delta) * delta ** np.arange(len(recent))
    weights = weights / weights.sum()
    mean = np.sum(weights * recent)
    variance = np.sum(weights * (recent - mean) ** 2)
    expected = np.sqrt(261.0 * variance)
    assert np.isclose(actual, expected)


def test_ewma_volatility_is_causal_under_future_perturbations():
    idx = pd.date_range("2020-01-01", periods=100, freq="B")
    rng = np.random.default_rng(7318318)
    daily = pd.DataFrame({"A": rng.normal(0.0, 0.01, len(idx))}, index=idx)
    dates = pd.DatetimeIndex([idx[60], idx[70], idx[80]])
    original = ewma_annualized_volatility(daily, dates, min_observations=1)
    changed = daily.copy()
    changed.loc[changed.index > idx[70]] = 0.25
    altered = ewma_annualized_volatility(changed, dates, min_observations=1)
    pd.testing.assert_frame_equal(original.loc[: idx[70]], altered.loc[: idx[70]])


def _synthetic_monthly_inputs(periods=30):
    idx = pd.date_range("1961-01-31", periods=periods, freq="ME")
    industry_excess = pd.DataFrame(
        {"A": np.full(periods, 0.02), "B": np.full(periods, -0.01)},
        index=idx,
    )
    market_excess = pd.Series(0.02, index=idx, name="Mkt-RF")
    volatility = pd.DataFrame(0.05, index=idx, columns=industry_excess.columns)
    return idx, industry_excess, market_excess, volatility


def test_own_and_market_signals_and_long_only_inactive_cash_are_distinct():
    idx, own, market, vol = _synthetic_monthly_inputs()
    own_longonly, _ = build_decision_weights(
        own, market, vol, "zakamulin_7318318_own_longonly"
    )
    market_longonly, _ = build_decision_weights(
        own, market, vol, "zakamulin_7318318_market_longonly"
    )
    date = idx[-1]
    assert np.isclose(own_longonly.loc[date, "A"], 0.5)
    assert np.isclose(own_longonly.loc[date, "B"], 0.0)
    assert np.isclose(own_longonly.loc[date, "CASH"], 0.5)
    assert np.isclose(market_longonly.loc[date, "A"], 0.5)
    assert np.isclose(market_longonly.loc[date, "B"], 0.5)
    assert np.isclose(market_longonly.loc[date, "CASH"], 0.0)


def test_common_signal_does_not_allocate_on_incomplete_industry_return_rows():
    idx, own, market, vol = _synthetic_monthly_inputs()
    own.loc[idx[-1], "B"] = np.nan
    weights, _ = build_decision_weights(
        own, market, vol, "zakamulin_7318318_market_longonly"
    )
    assert weights.loc[idx[-1]].isna().all()


def test_long_short_sign_and_volatility_scaling_have_no_hidden_leverage_cap():
    idx, own, market, vol = _synthetic_monthly_inputs()
    own_longshort, _ = build_decision_weights(
        own, market, vol, "zakamulin_7318318_own_longshort"
    )
    market_vol_longonly, _ = build_decision_weights(
        own, market, vol, "zakamulin_7318318_market_longonly_vol"
    )
    date = idx[-1]
    assert np.isclose(own_longshort.loc[date, "A"], 0.5)
    assert np.isclose(own_longshort.loc[date, "B"], -0.5)
    # 10% target / 5% EWMA volatility = 2x; 1/2 universe scaling
    # produces 100% per-industry weights and a -100% cash residual.
    assert np.isclose(market_vol_longonly.loc[date, "A"], 1.0)
    assert np.isclose(market_vol_longonly.loc[date, "B"], 1.0)
    assert np.isclose(market_vol_longonly.loc[date, "CASH"], -1.0)


def test_future_monthly_returns_do_not_change_past_decision_weights():
    idx, own, market, vol = _synthetic_monthly_inputs()
    original, _ = build_decision_weights(own, market, vol, "zakamulin_7318318_own_longshort")
    changed_own = own.copy()
    changed_market = market.copy()
    changed_own.loc[idx[20] :] = -0.30
    changed_market.loc[idx[20] :] = -0.30
    altered, _ = build_decision_weights(
        changed_own, changed_market, vol, "zakamulin_7318318_own_longshort"
    )
    pd.testing.assert_frame_equal(original.loc[: idx[19]], altered.loc[: idx[19]])


def test_class_uses_base_algo_run_and_one_month_execution_lag(monkeypatch):
    idx, own, market, vol = _synthetic_monthly_inputs(24)
    rf = pd.Series(0.001, index=idx, name="RF")
    industry_total = own.add(rf, axis=0)
    monkeypatch.setattr(
        ZakamulinCommonSignalTSMOM,
        "load_monthly_inputs",
        staticmethod(lambda: (industry_total, own, market, rf, vol)),
    )
    algo = ZakamulinCommonSignalTSMOM(mode="zakamulin_7318318_own_longonly")
    assert "run" not in type(algo).__dict__
    result = algo.run(pd.DataFrame(), log_progress=False)
    decision = idx[11]
    execution = idx[12]
    assert result.B.loc[decision].notna().all()
    held = result.B.loc[decision, ["A", "B"]]
    expected_relative = 1.0 + rf.loc[execution] + float((held * own.loc[execution]).sum())
    assert np.isclose(result.r.loc[execution], expected_relative, atol=1e-10)

import numpy as np
import pandas as pd

from data.pull_french_ff3_monthly import parse_monthly_factors
from research.sandbox.zakamulin_indrot_fulltext import (
    ZakamulinIndustryRotationFullText,
    build_decision_weights,
    compound_daily_returns,
    market_state_features,
    nearest_state_indices,
    drawdown_convention_audit,
    oos_equity_window,
    build_oos_path_diagnostic,
)


def test_month_period_index_accepts_datetime_and_period_indexes():
    from research.sandbox.zakamulin_indrot_fulltext import month_period_index

    dates = pd.to_datetime(["2020-01-31", "2020-02-28"])
    expected = pd.PeriodIndex(["2020-01", "2020-02"], freq="M")
    pd.testing.assert_index_equal(month_period_index(dates), expected)
    pd.testing.assert_index_equal(month_period_index(expected), expected)


def test_market_state_features_match_paper_definitions():
    idx = pd.date_range("2000-01-31", periods=150, freq="ME")
    r = pd.Series(np.linspace(-0.03, 0.04, len(idx)), index=idx)
    state = market_state_features(r)
    expected_mom = r.rolling(12, min_periods=12).mean()
    expected_delta = expected_mom - expected_mom.shift(1)
    assert np.allclose(state["momentum_12m"].dropna().index.isin(expected_mom.index), True)
    assert np.allclose(
        state.loc[state.index[140], "momentum_12m"],
        (expected_mom.iloc[140] - expected_mom.rolling(120).mean().iloc[140])
        / expected_mom.rolling(120).std(ddof=1).iloc[140],
    )
    assert np.isclose(
        state.loc[state.index[140], "momentum_change"],
        np.clip(
            (expected_delta.iloc[140] - expected_delta.rolling(120).mean().iloc[140])
            / expected_delta.rolling(120).std(ddof=1).iloc[140],
            -3,
            3,
        ),
    )
    assert state.abs().max().max() <= 3.0


def test_neighbour_boundary_and_ceil_count():
    idx = pd.date_range("1980-01-31", periods=600, freq="ME")
    states = pd.DataFrame(
        {"a": np.arange(600, dtype=float), "b": np.zeros(600), "c": np.zeros(600)},
        index=idx,
    )
    t = 550
    selected = nearest_state_indices(states, t, sim_window=480, exclude_recent=36)
    lo, hi = t - 480 + 1, t - 36 - 1
    eligible = hi - lo + 1
    assert len(selected) == int(np.ceil(0.20 * eligible))
    assert selected.min() >= lo
    assert selected.max() <= hi
    assert np.all(selected + 1 <= t)


def test_paper_weights_are_signed_equal_absolute_1_over_n():
    idx = pd.date_range("1980-01-31", periods=620, freq="ME")
    rng = np.random.default_rng(7)
    states = pd.DataFrame(rng.normal(size=(len(idx), 3)), index=idx)
    # Make every state valid; forecasts will be determined by successor rows.
    returns = pd.DataFrame(
        {
            "A": np.full(len(idx), 0.01),
            "B": np.full(len(idx), -0.02),
            "C": np.full(len(idx), 0.005),
            "D": np.full(len(idx), -0.001),
        },
        index=idx,
    )
    weights = build_decision_weights(returns, states)
    valid = weights.dropna()
    assert len(valid) > 0
    row = valid.iloc[0]
    assert np.allclose(row[["A", "C"]].to_numpy(), [0.25, 0.25])
    assert np.allclose(row[["B", "D"]].to_numpy(), [-0.25, -0.25])
    assert np.isclose(row.sum(), 1.0)
    assert np.isclose(row[["A", "B", "C", "D"]].abs().sum(), 1.0)
    # Decisions are stored on their formation date, not shifted to t+1.
    assert valid.index[0] == idx[479]


def test_future_perturbation_does_not_change_past_weights():
    idx = pd.date_range("1980-01-31", periods=650, freq="ME")
    rng = np.random.default_rng(11)
    states = pd.DataFrame(rng.normal(size=(len(idx), 3)), index=idx)
    returns = pd.DataFrame(rng.normal(0, 0.02, (len(idx), 5)), index=idx)
    original = build_decision_weights(returns, states)
    cutoff = 560
    changed = returns.copy()
    changed.iloc[cutoff + 1 :] = rng.normal(0, 0.5, changed.iloc[cutoff + 1 :].shape)
    altered = build_decision_weights(changed, states)
    pd.testing.assert_frame_equal(
        original.loc[: idx[cutoff]],
        altered.loc[: idx[cutoff]],
        check_exact=True,
    )


def test_long_only_extension_keeps_cash_residual_and_is_not_paper_baseline():
    idx = pd.date_range("1980-01-31", periods=620, freq="ME")
    rng = np.random.default_rng(21)
    states = pd.DataFrame(rng.normal(size=(len(idx), 3)), index=idx)
    returns = pd.DataFrame(
        {"A": 0.01, "B": -0.02, "C": 0.005, "D": -0.001},
        index=idx,
    )
    weights = build_decision_weights(returns, states, mode="zakamulin_indrot_longonly_extension").dropna()
    row = weights.iloc[0]
    assert row[["A", "C"]].sum() == 1.0
    assert row[["B", "D"]].abs().sum() == 0.0
    assert row["CASH"] == 0.0
    assert np.isclose(row.sum(), 1.0)


def test_ff3_monthly_parser_preserves_1926_start_and_skips_annual_rows():
    source = """French Data Library
,Mkt-RF,SMB,HML,RF
192607,2.96,-2.56,-2.43,0.22
192608,2.64,-1.17,3.82,0.25

Annual Factors:
1926,10.12,3.45,-1.25,2.90
"""
    factors = parse_monthly_factors(source)
    assert list(factors.columns) == ["Mkt-RF", "SMB", "HML", "RF"]
    assert factors.index[0] == pd.Timestamp("1926-07-01")
    assert factors.shape == (2, 4)


def test_strategy_uses_base_algo_run_and_monthly_execution_lag(monkeypatch):
    idx = pd.date_range("1980-01-31", periods=620, freq="ME")
    rng = np.random.default_rng(31)
    industries = pd.DataFrame(rng.normal(0.01, 0.04, (len(idx), 4)), index=idx)
    market_excess = pd.Series(rng.normal(0.005, 0.03, len(idx)), index=idx)
    rf = pd.Series(0.001, index=idx)

    monkeypatch.setattr(
        ZakamulinIndustryRotationFullText,
        "load_inputs",
        staticmethod(lambda universe: (industries, market_excess, rf)),
    )
    algo = ZakamulinIndustryRotationFullText()
    assert "run" not in type(algo).__dict__
    assert "run_daily_direct" in type(algo).__dict__

    result = algo.run(None, log_progress=False)
    assert algo._last_result is result
    assert result.B.dropna().index[0] == idx[479]
    assert result.B.dropna().index[-1] == idx[-1]
    # AlgoResult applies the one and only execution lag internally.
    expected = ((result.X.iloc[480] - 1.0) * result.B.iloc[479]).sum() + 1.0
    assert np.isclose(result.r.iloc[480], expected - result.fees.iloc[480].sum())


def test_paper_weights_do_not_renormalize_when_an_industry_forecast_is_missing():
    idx = pd.date_range("1980-01-31", periods=620, freq="ME")
    rng = np.random.default_rng(41)
    states = pd.DataFrame(rng.normal(size=(len(idx), 3)), index=idx)
    returns = pd.DataFrame(
        {
            "A": np.full(len(idx), 0.01),
            "B": np.full(len(idx), -0.01),
            "C": np.full(len(idx), 0.02),
        },
        index=idx,
    )
    returns["C"] = np.nan
    weights = build_decision_weights(returns, states)
    assert weights.dropna().empty


def test_daily_industry_compounding_uses_last_trading_day_and_requires_complete_months():
    idx = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-27", "2020-02-28"])
    daily = pd.DataFrame({"A": [0.01, 0.02, -0.01, 0.03], "B": [0.02, 0.01, 0.01, 0.02]}, index=idx)
    monthly = compound_daily_returns(daily)
    assert list(monthly.index) == [pd.Timestamp("2020-01-31"), pd.Timestamp("2020-02-28")]
    assert np.isclose(monthly.loc[idx[1], "A"], 1.01 * 1.02 - 1.0)
    assert np.isclose(monthly.loc[idx[-1], "B"], 1.01 * 1.02 - 1.0)

    incomplete = daily.copy()
    incomplete.loc[idx[0], "A"] = np.nan
    monthly_incomplete = compound_daily_returns(incomplete)
    assert np.isnan(monthly_incomplete.loc[idx[1], "A"])

def test_factor_warmup_trimming_preserves_industry_specific_missing_history():
    from research.sandbox.zakamulin_indrot_fulltext import (
        align_factor_history_preserve_industries,
    )

    idx = pd.date_range("1926-07-31", periods=4, freq="ME")
    industries = pd.DataFrame(
        {"A": [np.nan, 0.01, 0.02, 0.03], "B": [np.nan, np.nan, 0.01, 0.02]},
        index=idx,
    )
    factors = pd.DataFrame(
        {"Mkt-RF": [np.nan, 0.01, 0.02, 0.03], "RF": [np.nan, 0.001, 0.001, 0.001]},
        index=idx,
    )
    kept_industries, kept_factors = align_factor_history_preserve_industries(
        industries, factors
    )
    assert kept_industries.index[0] == idx[1]
    assert kept_industries.index[-1] == idx[-1]
    assert pd.isna(kept_industries.loc[idx[1], "B"])
    assert len(kept_industries) == len(kept_factors) == 3


def test_factor_history_rejects_interior_market_factor_gaps():
    from research.sandbox.zakamulin_indrot_fulltext import (
        align_factor_history_preserve_industries,
    )

    idx = pd.date_range("1926-07-31", periods=4, freq="ME")
    industries = pd.DataFrame({"A": [0.01, 0.02, 0.03, 0.04]}, index=idx)
    factors = pd.DataFrame(
        {"Mkt-RF": [0.01, 0.02, np.nan, 0.04], "RF": [0.001, 0.001, 0.001, 0.001]},
        index=idx,
    )
    try:
        align_factor_history_preserve_industries(industries, factors)
    except ValueError as exc:
        assert "missing month after warm-up" in str(exc)
    else:
        raise AssertionError("Interior factor gap should fail explicitly.")



def test_drawdown_audit_distinguishes_initial_capital_and_excess_wealth():
    idx = pd.date_range("1990-01-31", periods=3, freq="ME")
    total = pd.Series([-0.10, 0.05, 0.02], index=idx)
    rf = pd.Series([0.01, 0.01, 0.01], index=idx)
    equity = pd.Series([1.0, 0.90, 0.945, 0.9639],
                       index=pd.date_range("1989-12-31", periods=4, freq="ME"))
    audit = drawdown_convention_audit(total, rf, result_equity=equity)
    assert np.isclose(audit["total_with_initial_capital"], -0.10)
    assert np.isclose(audit["total_without_initial_capital"], 0.0)
    assert np.isclose(audit["excess_with_initial_capital"], -0.11)
    assert np.isclose(audit["result_equity_maxdd"], -0.10)
    assert audit["total_peak_date"] == "1989-12-31"
    assert audit["total_trough_date"] == "1990-01-31"


def test_679_oos_equity_window_includes_anchor_but_excludes_post_end_data():
    index = pd.date_range("1989-12-31", "2026-09-30", freq="ME")
    equity = pd.Series(np.arange(1.0, len(index) + 1.0), index=index)
    window = oos_equity_window(equity, "1990-01-31", "2025-12-31")
    assert window.index[0] == pd.Timestamp("1989-12-31")
    assert window.index[-1] == pd.Timestamp("2025-12-31")
    assert len(window) == 433


def test_679_oos_path_diagnostic_uses_executed_one_month_lagged_weights():
    index = pd.date_range("1989-12-31", periods=3, freq="ME")
    decision_weights = pd.DataFrame(
        {"A": [0.5, 1.0, 0.0], "B": [-0.5, 0.0, 1.0]},
        index=index,
    )
    total = pd.Series([0.02, -0.01], index=index[1:])
    rf = pd.Series([0.001, 0.001], index=index[1:])
    equity = pd.Series([1.0, 1.02, 1.0098], index=index)
    result = build_oos_path_diagnostic(
        total, rf, equity, decision_weights.loc[:index[-1]]
    )
    assert np.isclose(result.loc[index[1], "net_exposure"], 0.0)
    assert np.isclose(result.loc[index[2], "net_exposure"], 1.0)
    assert np.isclose(result.loc[index[1], "gross_exposure"], 1.0)
    assert np.isclose(result.loc[index[2], "gross_exposure"], 1.0)
    assert np.isclose(result.loc[index[1], "cash_residual"], 1.0)
    assert np.isclose(result.loc[index[2], "cash_residual"], 0.0)
    assert np.isclose(result.loc[index[2], "excess_return"], -0.011)
    assert np.isclose(result.loc[index[2], "positive_industry_share"], 0.5)
    assert np.isclose(result.loc[index[2], "drawdown"], -0.01)

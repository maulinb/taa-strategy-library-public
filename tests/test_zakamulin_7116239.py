import io
import zipfile

import numpy as np
import pandas as pd

from data.pull_french_7116239_daily import (
    parse_equal_weighted_daily_archive,
    parse_value_weighted_daily_archive,
)
from research.sandbox.zakamulin_momentum_augmented_volatility import (
    MODEL_COLUMNS,
    build_monthly_series,
    build_predictors,
    recursive_oos_forecasts,
    score_oos_forecasts,
)


def make_archive(columns, values):
    csv_text = (
        "French daily test file\n"
        "Average Value Weighted Returns -- Daily\n"
        + "," + ",".join(columns) + "\n"
        + "20200102," + ",".join(str(value) for value in values) + "\n"
        + "20200103," + ",".join(str(value + 1) for value in values) + "\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample.csv", csv_text)
    return buffer.getvalue()


def test_french_parser_selects_five_exact_quintiles_from_expanded_archive():
    columns = [
        "<= 0",
        "Lo 30",
        "Med 40",
        "Hi 30",
        "Lo 20",
        "Qnt 2",
        "Qnt 3",
        "Qnt 4",
        "Hi 20",
        "Lo 10",
        "Dec 2",
        "Dec 3",
        "Dec 4",
        "Dec 5",
        "Dec 6",
        "Dec 7",
        "Dec 8",
        "Dec 9",
        "Hi 10",
    ]
    frame = parse_value_weighted_daily_archive(
        make_archive(columns, list(range(1, 20))),
        selected_columns=["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"],
    )
    assert list(frame.columns) == ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]
    assert frame.iloc[0].tolist() == [5.0, 6.0, 7.0, 8.0, 9.0]
    assert frame.iloc[1].tolist() == [6.0, 7.0, 8.0, 9.0, 10.0]


def test_french_parser_keeps_all_ten_industry_columns():
    columns = ["NoDur", "Durbl", "Manuf", "Enrgy", "HiTec", "Telcm", "Shops", "Hlth", "Utils", "Other"]
    frame = parse_value_weighted_daily_archive(make_archive(columns, list(range(1, 11))))
    assert list(frame.columns) == columns
    assert frame.shape == (2, 10)


def test_monthly_series_uses_daily_excess_squared_sum_for_realized_variance():
    idx = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-02-03"])
    total = pd.Series([1.0, -0.5, 0.25], index=idx)
    rf = pd.Series([0.1, 0.1, 0.1], index=idx)
    market = pd.Series([0.5, -0.2, 0.1], index=idx)
    panel = build_monthly_series(total, market, rf)
    jan_daily_excess = np.array([0.009, -0.006])
    assert np.isclose(panel.loc[pd.Timestamp("2020-01-31"), "realized_variance"], np.sum(jan_daily_excess**2))
    monthly_total = (1.01 * 0.995 - 1.0)
    monthly_rf = (1.001 * 1.001 - 1.0)
    assert np.isclose(panel.loc[pd.Timestamp("2020-01-31"), "excess_return"], monthly_total - monthly_rf)


def test_market_monthly_series_uses_mkt_rf_not_total_minus_rf():
    idx = pd.to_datetime(["2020-01-02", "2020-01-03"])
    mkt_rf = pd.Series([0.5, -0.2], index=idx)
    rf = pd.Series([0.1, 0.1], index=idx)
    panel = build_monthly_series(None, mkt_rf, rf, is_market=True)
    expected = (1.005 * 0.998) - 1.0
    assert np.isclose(panel.iloc[0]["excess_return"], expected)
    assert np.isclose(panel.iloc[0]["realized_variance"], 0.005**2 + (-0.002) ** 2)


def test_next_month_target_does_not_skip_missing_calendar_months():
    from research.sandbox.zakamulin_momentum_augmented_volatility import next_month_target

    idx = pd.date_range("2000-01-31", periods=5, freq="ME").delete(2)
    values = pd.Series([1.0, 2.0, 4.0, 5.0], index=idx)
    target = next_month_target(values)
    assert target.loc[idx[0]] == 2.0
    assert np.isnan(target.loc[idx[1]])
    assert target.loc[idx[2]] == 5.0


def test_momentum_includes_current_and_prior_eleven_months():
    idx = pd.date_range("2000-01-31", periods=15, freq="ME")
    returns = pd.Series(np.arange(1.0, 16.0), index=idx)
    log_rv2 = pd.Series(np.log(np.arange(1.0, 16.0)), index=idx)
    predictors = build_predictors(returns, log_rv2, mean_return=0.0)
    assert predictors.loc[idx[11], "momentum"] == np.mean(np.arange(1.0, 13.0))
    assert predictors.loc[idx[12], "momentum"] == np.mean(np.arange(2.0, 14.0))
    assert np.isnan(predictors.loc[idx[10], "momentum"])


def test_predictor_innovation_and_downside_terms_follow_paper_definitions():
    idx = pd.date_range("2000-01-31", periods=13, freq="ME")
    returns = pd.Series([0.0] * 11 + [-2.0, 1.0], index=idx)
    log_rv2 = pd.Series(np.log(0.5), index=idx)
    predictors = build_predictors(returns, log_rv2, mean_return=0.0)
    assert predictors.loc[idx[11], "epsilon"] == -2.0
    assert predictors.loc[idx[11], "downside_epsilon2"] == 4.0
    assert predictors.loc[idx[12], "downside_epsilon2"] == 0.0
    assert np.isclose(predictors.loc[idx[11], "log_epsilon2"], np.log(4.0))
    assert np.isclose(predictors.loc[idx[0], "log_epsilon2"], np.log(1e-8))


def synthetic_history(n=430):
    idx = pd.date_range("1980-01-31", periods=n, freq="ME")
    t = np.arange(n, dtype=float)
    returns = pd.Series(0.15 * np.sin(t / 7.0) + 0.03 * np.cos(t / 17.0), index=idx)
    log_rv2 = pd.Series(-5.0 + 0.25 * np.sin(t / 5.0) + 0.08 * np.cos(t / 13.0), index=idx)
    return returns, log_rv2


def test_recursive_oos_forecasts_use_only_information_through_origin():
    returns, log_rv2 = synthetic_history()
    baseline = recursive_oos_forecasts(returns, log_rv2, initial_observations=240)
    cutoff = returns.index[330]
    changed_returns = returns.copy()
    changed_rv = log_rv2.copy()
    changed_returns.loc[changed_returns.index > cutoff] += 100.0
    changed_rv.loc[changed_rv.index > cutoff] += 4.0
    changed = recursive_oos_forecasts(changed_returns, changed_rv, initial_observations=240)
    left = baseline.loc[baseline["origin"] <= cutoff].reset_index(drop=True)
    right = changed.loc[changed["origin"] <= cutoff].reset_index(drop=True)
    # The realized target after the cutoff is intentionally different; only
    # forecasts and origin-time information must remain invariant.
    invariant_columns = [
        "origin",
        "target_date",
        "model",
        "forecast",
        "mean_return_at_origin",
        "training_observations",
    ]
    pd.testing.assert_frame_equal(left[invariant_columns], right[invariant_columns])


def test_recursive_oos_has_240_training_rows_and_next_month_target():
    returns, log_rv2 = synthetic_history()
    forecasts = recursive_oos_forecasts(returns, log_rv2, initial_observations=240)
    first = forecasts.loc[forecasts["origin"] == forecasts["origin"].min()]
    assert len(first) == 4
    assert set(first["training_observations"]) == {240}
    assert (first["target_date"] > first["origin"]).all()
    assert set(first["model"]) == set(MODEL_COLUMNS)


def test_oos_scoring_counts_and_orders_four_nested_models():
    forecasts = pd.DataFrame(
        {
            "model": ["BRV", "BRV", "D-BRV", "D-BRV", "MARV", "MARV", "D-MARV", "D-MARV"],
            "actual": [1.0, 2.0] * 4,
            "forecast": [1.1, 1.8, 1.2, 1.9, 0.9, 2.1, 1.0, 2.0],
        }
    )
    scores = score_oos_forecasts(forecasts)
    assert set(scores["model"]) == set(MODEL_COLUMNS)
    assert (scores["observations"] == 2).all()
    assert (scores["msfe"] >= 0.0).all()
    assert (scores["mafe"] >= 0.0).all()


def test_french_parser_distinguishes_value_and_equal_weighted_daily_blocks():
    csv_text = (
        "French daily test file\\n"
        "Average Value Weighted Returns -- Daily\\n"
        ",Lo 20,Qnt 2\\n"
        "20200102,1.0,2.0\\n"
        "Average Equal Weighted Returns -- Daily\\n"
        ",Lo 20,Qnt 2\\n"
        "20200102,3.0,4.0\\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("sample.csv", csv_text)
    payload = buffer.getvalue()
    vw = parse_value_weighted_daily_archive(payload, ["Lo 20", "Qnt 2"])
    ew = parse_equal_weighted_daily_archive(payload, ["Lo 20", "Qnt 2"])
    assert vw.iloc[0].tolist() == [1.0, 2.0]
    assert ew.iloc[0].tolist() == [3.0, 4.0]

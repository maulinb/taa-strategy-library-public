import numpy as np
import pandas as pd
import pytest

from research.sandbox.prepare_liu_zhou_zhu_sp500_proxy_panel import (
    build_sp500_proxy_panel,
    make_daily_excess_return_panel,
)


def _proxy_inputs():
    dates = pd.bdate_range("2015-01-01", "2021-03-31")
    raw = pd.DataFrame({
        ("Close", "AAA"): 10.0 * (1.001 ** np.arange(len(dates))),
        ("Close", "BBB"): 12.0 * (1.001 ** np.arange(len(dates))),
        ("Close", "CCC"): np.full(len(dates), 3.0),
    }, index=dates)
    raw.columns = pd.MultiIndex.from_tuples(raw.columns)
    total_return = pd.DataFrame({
        "AAA": 10.0 * (1.001 ** np.arange(len(dates))),
        "BBB": 12.0 * (1.001 ** np.arange(len(dates))),
        "CCC": np.full(len(dates), 3.0),
    }, index=dates)
    share_dates = pd.date_range("2015-01-31", "2021-03-31", freq="ME")
    share_values = np.arange(len(share_dates), dtype=float) + 100.0
    shares = pd.DataFrame({
        "AAA": share_values,
        "BBB": share_values,
        "CCC": share_values,
    }, index=share_dates)
    membership = pd.DataFrame({
        "ticker": ["AAA", "BBB", "CCC"],
        "date_added": ["2010-01-01", "2010-01-01", "2010-01-01"],
        "date_removed": [None, "2020-06-30", None],
    })
    return raw, total_return, pd.DataFrame(index=dates), shares, membership


def test_sp500_proxy_builder_uses_pit_membership_and_next_month_labels():
    raw, total_return, removed, shares, membership = _proxy_inputs()
    panel = build_sp500_proxy_panel(
        raw, total_return, removed, shares, membership,
        start_date="2020-01-01", end_date="2021-03-31",
        ma_windows=(2, 3),
    )
    assert set(panel["asset"]) == {"AAA", "BBB"}
    assert "CCC" not in set(panel["asset"])
    b_dates = pd.to_datetime(panel.loc[panel["asset"] == "BBB", "date"])
    assert b_dates.max() < pd.Timestamp("2020-06-30")
    assert panel["date"].min() >= pd.Timestamp("2020-01-01")
    assert (pd.to_datetime(panel["feature_asof_date"]) <= panel["date"]).all()
    assert (pd.to_datetime(panel["return_period_end"]) > panel["date"]).all()
    assert {"size", "srev_1m", "mom_12_2", "lrev_60_13", "ma_2d", "ma_3d"} <= set(panel.columns)
    jan_row = panel.loc[
        (panel["asset"] == "AAA")
        & (pd.to_datetime(panel["date"]).dt.to_period("M") == pd.Period("2020-01"))
    ].iloc[0]
    prior_month_shares = shares.loc[
        shares.index.to_period("M") == pd.Period("2019-12"), "AAA"
    ].iloc[-1]
    jan_raw_price = raw[("Close", "AAA")].loc[
        raw.index.to_period("M") == pd.Period("2020-01")
    ].iloc[-1]
    assert jan_row["mcap"] == pytest.approx(prior_month_shares * jan_raw_price)


def test_sp500_proxy_builder_rejects_missing_raw_close_field():
    raw, total_return, removed, shares, membership = _proxy_inputs()
    with pytest.raises(ValueError, match="Close"):
        build_sp500_proxy_panel(
            raw.drop(columns=list(raw.columns)),
            total_return, removed, shares, membership,
            ma_windows=(2, 3),
        )



def test_proxy_panel_converts_french_rf_percent_to_next_month_excess_return():
    raw, total_return, removed, shares, membership = _proxy_inputs()
    rf_dates = pd.date_range("2015-01-01", "2021-03-01", freq="MS")
    rf = pd.Series(0.25, index=rf_dates)
    panel = build_sp500_proxy_panel(
        raw, total_return, removed, shares, membership,
        start_date="2020-01-01", end_date="2021-03-31",
        ma_windows=(2, 3),
        risk_free_monthly_percent=rf,
    )
    jan = panel.loc[
        (panel["asset"] == "AAA")
        & (pd.to_datetime(panel["date"]).dt.to_period("M") == pd.Period("2020-01"))
    ].iloc[0]
    assert jan["next_rf"] == pytest.approx(0.0025)
    assert jan["next_excess_ret"] == pytest.approx(jan["next_ret"] - 0.0025)



def test_daily_excess_return_panel_combines_current_removed_and_subtracts_rf():
    dates = pd.bdate_range("2024-01-02", periods=3)
    current = pd.DataFrame({"AAA": [100.0, 101.0, 102.01]}, index=dates)
    removed = pd.DataFrame({"BBB": [50.0, 50.5, 51.005]}, index=dates)
    rf = pd.Series(0.1, index=dates)
    daily = make_daily_excess_return_panel(current, removed, rf)
    assert set(daily.columns) == {"AAA", "BBB"}
    assert daily.loc[dates[1], "AAA"] == pytest.approx(0.009)
    assert daily.loc[dates[1], "BBB"] == pytest.approx(0.009)

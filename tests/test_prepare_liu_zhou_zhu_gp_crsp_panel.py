import numpy as np
import pandas as pd
import pytest

from research.sandbox.prepare_liu_zhou_zhu_gp_crsp_panel import (
    build_liu_zhou_zhu_gp_panel,
)


def _daily_crsp(months=64):
    rows = []
    month_starts = pd.date_range("2019-01-01", periods=months, freq="MS")
    for permno in (10001, 10002, 10003, 10004):
        for month_idx, month_start in enumerate(month_starts):
            dates = pd.bdate_range(month_start, periods=3)
            for day_idx, date in enumerate(dates):
                price = (10.0 if permno != 10003 else 3.0) * (
                    1.001 ** (month_idx * 3 + day_idx)
                )
                rows.append({
                    "PERMNO": permno,
                    "date": date,
                    "PRC": price,
                    "RET": 0.001,
                    "DLRET": np.nan,
                    "SHROUT": 1000.0,
                    "EXCHCD": 1,
                    "SHRCD": 12 if permno == 10002 else 10,
                    "SICCD": 6798 if permno == 10004 else 1234,
                })
    return pd.DataFrame(rows)


def test_builder_applies_common_stock_and_price_filters_and_aligns_next_month():
    panel = build_liu_zhou_zhu_gp_panel(
        _daily_crsp(),
        start_date="2024-01-01",
        end_date="2024-12-31",
        ma_windows=(2, 3),
    )
    assert set(panel["asset"]) == {"10001"}
    assert panel["date"].is_monotonic_increasing
    assert (pd.to_datetime(panel["feature_asof_date"]) <= panel["date"]).all()
    assert (pd.to_datetime(panel["return_period_end"]) > panel["date"]).all()
    assert np.allclose(panel["next_ret"], (1.001 ** 3) - 1.0)
    assert {"size", "srev_1m", "mom_12_2", "lrev_60_13", "ma_2d", "ma_3d"} <= set(panel.columns)


def test_builder_combines_delisting_return_with_regular_return():
    daily = _daily_crsp()
    months = daily["date"].dt.to_period("M").drop_duplicates().sort_values().tolist()
    delist_month = months[-2]
    target_date = daily.loc[daily["date"].dt.to_period("M") == delist_month, "date"].max()
    target = daily.index[(daily["PERMNO"] == 10001) & (daily["date"] == target_date)][0]
    daily.loc[target, "RET"] = 0.10
    daily.loc[target, "DLRET"] = -0.50
    panel = build_liu_zhou_zhu_gp_panel(
        daily,
        start_date="2024-01-01",
        end_date="2024-12-31",
        ma_windows=(2, 3),
    )
    prior_formation_month = months[-3]
    prior_date = panel.loc[
        pd.to_datetime(panel["date"]).dt.to_period("M") == prior_formation_month, "next_ret"
    ].iloc[0]
    assert prior_date == pytest.approx((1.001 ** 2) * (1.1 * 0.5) - 1.0)


def test_builder_rejects_duplicate_permno_date_rows():
    daily = _daily_crsp()
    daily = pd.concat([daily, daily.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate permno/date"):
        build_liu_zhou_zhu_gp_panel(daily, ma_windows=(2, 3))


def test_builder_requires_security_history_for_long_characteristics():
    daily = _daily_crsp(months=10)
    with pytest.raises(ValueError, match="no complete monthly rows"):
        build_liu_zhou_zhu_gp_panel(
            daily,
            start_date="2019-01-01",
            end_date="2020-12-31",
            ma_windows=(2, 3),
        )



def test_builder_treats_legacy_crsp_negative_return_codes_as_missing():
    daily = _daily_crsp()
    months = daily["date"].dt.to_period("M").drop_duplicates().sort_values().tolist()
    missing_month = months[-2]
    target = daily.index[
        (daily["PERMNO"] == 10001)
        & (daily["date"].dt.to_period("M") == missing_month)
    ][0]
    daily.loc[target, "RET"] = -66.0
    panel = build_liu_zhou_zhu_gp_panel(
        daily,
        start_date="2024-01-01",
        end_date="2024-12-31",
        ma_windows=(2, 3),
    )
    preceding_month = months[-3]
    assert not (
        pd.to_datetime(panel["date"]).dt.to_period("M") == preceding_month
    ).any()



def test_crsp_builder_adds_forward_excess_return_using_french_rf_percent():
    daily = _daily_crsp()
    rf_dates = pd.date_range("2019-01-01", "2024-04-01", freq="MS")
    rf = pd.Series(0.25, index=rf_dates)
    panel = build_liu_zhou_zhu_gp_panel(
        daily,
        start_date="2024-01-01",
        end_date="2024-12-31",
        ma_windows=(2, 3),
        risk_free_monthly_percent=rf,
    )
    assert not panel.empty
    assert np.allclose(panel["next_rf"], 0.0025)
    np.testing.assert_allclose(
        panel["next_excess_ret"].to_numpy(),
        panel["next_ret"].to_numpy() - 0.0025,
    )

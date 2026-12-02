import numpy as np
import pandas as pd
import pytest

from research.sandbox.han_huang_zhou_2020_anomalies_enhanced import (
    alpha_moving_average_signal,
    build_formation_price_panels,
    build_monthly_total_return_panel,
    compute_annual_characteristics,
    compute_book_equity,
    form_decile_membership,
    moving_average_signal,
    rolling_capm_alpha,
    simulate_anomaly_legs,
    volatility_manage_spread,
)


def test_book_equity_uses_paper_fallback_hierarchy_and_preferred_stock():
    frame = pd.DataFrame(
        {
            "seq": [100.0, np.nan, np.nan],
            "ceq": [80.0, 80.0, np.nan],
            "at": [150.0, 150.0, 150.0],
            "lt": [50.0, 50.0, 60.0],
            "pstkrv": [10.0, np.nan, np.nan],
            "pstkl": [np.nan, 5.0, np.nan],
            "pstk": [np.nan, np.nan, np.nan],
            "itcb": [2.0, np.nan, 1.0],
            "txdb": [3.0, 4.0, np.nan],
        }
    )
    result = compute_book_equity(frame)
    assert np.allclose(result, [95.0, 84.0, 91.0])


def test_crsp_monthly_total_returns_combine_ret_and_dlret_without_sentinel_values():
    raw = pd.DataFrame(
        {
            "PERMNO": [1, 2, 3],
            "date": ["2000-01-31", "2000-01-31", "2000-01-31"],
            "RET": [0.10, np.nan, -66.0],
            "DLRET": [-0.50, -0.20, np.nan],
        }
    )
    panel = build_monthly_total_return_panel(raw)
    assert np.isclose(panel.loc["2000-01-31", 1], -0.45)
    assert np.isclose(panel.loc["2000-01-31", 2], -0.20)
    assert pd.isna(panel.loc["2000-01-31", 3])


def test_crsp_formation_snapshots_use_december_market_cap_and_june_absolute_price():
    raw = pd.DataFrame(
        {
            "PERMNO": [1, 1, 2, 2],
            "date": ["1999-12-31", "2000-06-30", "1999-12-31", "2000-06-30"],
            "PRC": [-10.0, -5.5, 20.0, 6.0],
            "SHROUT": [1000.0, 1000.0, 500.0, 500.0],
        }
    )
    december, june = build_formation_price_panels(raw)
    assert december.set_index("permno").loc[1, "market_equity"] == 10000.0
    assert june.set_index("permno").loc[1, "june_price"] == 5.5
    assert set(december["formation_year"]) == {2000}
    assert set(june["formation_year"]) == {2000}


def test_annual_characteristics_use_only_statements_available_by_june():
    rows = []
    for permno in range(1, 11):
        for year in (1999, 2000):
            current = year == 2000
            rows.append(
                {
                    "permno": permno,
                    "datadate": f"{year}-12-31",
                    "accepted_date": f"{year + 1}-03-31",
                    "seq": 100.0 + permno if current else 90.0 + permno,
                    "ceq": 90.0 if current else 80.0,
                    "at": (200.0 if current else 180.0) + permno,
                    "lt": 100.0,
                    "gp": 80.0 + permno if current else 70.0 + permno,
                    "xsga": 10.0,
                    "xint": 2.0,
                    "capx": 10.0 + permno if current else 8.0 + permno,
                    "csho": 100.0 if current else 95.0,
                    "ajex": 1.0,
                    "act": 80.0 if current else 70.0,
                    "che": 10.0 if current else 8.0,
                    "lct": 50.0 if current else 45.0,
                    "dlc": 5.0 if current else 4.0,
                    "dltt": 20.0 if current else 18.0,
                    "mib": 0.0,
                    "pstkrv": 0.0,
                    "itcb": 0.0,
                    "txdb": 0.0,
                }
            )
    annual = pd.DataFrame(rows)
    dec = pd.DataFrame(
        {
            "formation_year": 2001,
            "permno": range(1, 11),
            "market_equity": [10000.0 + i for i in range(1, 11)],
        }
    )
    result = compute_annual_characteristics(annual, dec)
    row = result.set_index("permno").loc[1]
    assert np.isclose(row["book_equity"], 101.0)
    assert np.isclose(row["bm"], 101.0 / 10001.0)
    assert np.isclose(row["gp"], 81.0 / 201.0)
    assert np.isclose(row["op"], 69.0 / 101.0)
    assert np.isclose(row["ag"], 201.0 / 181.0 - 1.0)
    assert np.isclose(row["ik"], 11.0 / 9.0 - 1.0)
    assert np.isclose(row["ns"], 100.0 / 95.0 - 1.0)
    assert np.isfinite(row["ac"])
    assert np.isclose(row["noa"], 105.0 / 181.0)

    late = annual.copy()
    late.loc[late["datadate"] == "2000-12-31", "accepted_date"] = "2001-07-01"
    blocked = compute_annual_characteristics(late, dec)
    assert blocked.empty or blocked["formation_year"].ne(2001).all()


def test_deciles_apply_paper_long_short_direction_and_five_dollar_filter():
    chars = pd.DataFrame(
        {
            "formation_year": [2001] * 10,
            "permno": range(1, 11),
            "bm": range(1, 11),
            "gp": range(1, 11),
            "op": range(1, 11),
            "ag": range(1, 11),
            "ik": range(1, 11),
            "ns": range(1, 11),
            "ac": range(1, 11),
            "noa": range(1, 11),
        }
    )
    prices = pd.DataFrame(
        {"formation_year": [2001] * 10, "permno": range(1, 11), "june_price": [5.0] * 10}
    )
    membership = form_decile_membership(chars, prices)
    bm_long = membership.query("anomaly == 'BM' and leg == 'long'").iloc[0]
    bm_short = membership.query("anomaly == 'BM' and leg == 'short'").iloc[0]
    ag_long = membership.query("anomaly == 'AG' and leg == 'long'").iloc[0]
    ag_short = membership.query("anomaly == 'AG' and leg == 'short'").iloc[0]
    assert bm_long["permno"] == 10 and bm_long["decile"] == 10
    assert bm_short["permno"] == 1 and bm_short["decile"] == 1
    assert ag_long["permno"] == 1 and ag_long["decile"] == 1
    assert ag_short["permno"] == 10 and ag_short["decile"] == 10
    assert (membership["weight_at_formation"] == 1.0).all()


def test_moving_average_signal_is_month_end_and_causal():
    idx = pd.bdate_range("2020-01-01", periods=320)
    prices = pd.DataFrame({"A": np.linspace(100.0, 180.0, len(idx))}, index=idx)
    original = moving_average_signal(prices)
    cutoff = idx[260]
    changed = prices.copy()
    changed.loc[changed.index > cutoff, "A"] *= 1.5
    altered = moving_average_signal(changed)
    pd.testing.assert_frame_equal(original.loc[:cutoff.to_period("M").to_timestamp("M")],
                                  altered.loc[:cutoff.to_period("M").to_timestamp("M")])
    assert original.iloc[-1, 0] > 0
    assert original.index[-1].day in (28, 29, 30, 31)


def test_rolling_capm_alpha_and_alpha_signal_use_trailing_data_only():
    idx = pd.date_range("2000-01-31", periods=72, freq="ME")
    market = pd.Series(np.sin(np.arange(len(idx)) / 4.0) * 0.04, index=idx)
    rf = pd.Series(0.001, index=idx)
    stock = pd.DataFrame({"A": rf + 0.02 + 1.2 * market}, index=idx)
    alpha = rolling_capm_alpha(stock, market, rf)
    assert alpha["A"].iloc[:59].isna().all()
    assert np.isclose(alpha["A"].iloc[59], 0.02, atol=1e-10)
    cutoff = idx[65]
    changed = stock.copy()
    changed.loc[changed.index > cutoff, "A"] += 0.25
    changed_alpha = rolling_capm_alpha(changed, market, rf)
    pd.testing.assert_series_equal(alpha.loc[:cutoff, "A"], changed_alpha.loc[:cutoff, "A"])
    signal = alpha_moving_average_signal(alpha)
    assert signal["A"].iloc[:69].isna().all()
    assert signal["A"].iloc[69:].abs().max() < 1e-10


def test_monthly_signal_exits_only_after_signal_month_and_holds_cash():
    months = pd.date_range("2020-07-31", periods=3, freq="ME")
    membership = pd.DataFrame(
        {
            "formation_year": [2020, 2020],
            "permno": ["A", "B"],
            "anomaly": ["BM", "BM"],
            "leg": ["long", "short"],
        }
    )
    stock_returns = pd.DataFrame({"A": [0.10, 0.10, 0.10], "B": [0.0, 0.0, 0.0]}, index=months)
    rf = pd.Series([0.0, 0.01, 0.01], index=months)
    signal = pd.DataFrame({"A": [-1.0, -1.0, -1.0], "B": [1.0, 1.0, 1.0]}, index=months)
    result = simulate_anomaly_legs(membership, stock_returns, rf, signal=signal)
    assert np.isclose(result.loc[months[0], "BM_long"], 0.10)
    assert np.isclose(result.loc[months[1], "BM_long"], 0.01)
    assert np.isclose(result.loc[months[1], "BM_short"], 0.01)
    assert np.isclose(result.loc[months[0], "BM_spread"], 0.10)
    assert np.isclose(result.loc[months[1], "BM_spread"], 0.0)


def test_volatility_management_uses_previous_month_variance_and_12_percent_target():
    daily_idx = pd.to_datetime(["2020-01-02", "2020-01-03", "2020-02-03", "2020-02-04"])
    daily = pd.Series([0.01, 0.02, 0.02, 0.01], index=daily_idx)
    months = pd.date_range("2020-01-31", periods=3, freq="ME")
    monthly = pd.Series([0.10, 0.20, 0.30], index=months)
    result = volatility_manage_spread(monthly, daily)
    jan_variance = 21.0 / 2.0 * (0.01**2 + 0.02**2)
    expected_scale = (0.12 / np.sqrt(12.0)) / np.sqrt(jan_variance)
    assert pd.isna(result.loc[months[0], "scale"])
    assert np.isclose(result.loc[months[1], "scale"], expected_scale)
    assert np.isclose(
        result.loc[months[1], "volatility_managed_return"],
        0.20 * expected_scale,
    )


def test_pit_builder_requires_publication_dates_and_missing_data_fails_closed():
    annual = pd.DataFrame({"permno": [1], "datadate": ["2000-12-31"]})
    dec = pd.DataFrame({"formation_year": [2001], "permno": [1], "market_equity": [100.0]})
    with pytest.raises(ValueError, match="accepted_date"):
        compute_annual_characteristics(annual, dec)
    with pytest.raises(ValueError, match="missing"):
        build_monthly_total_return_panel(pd.DataFrame({"permno": [1], "date": ["2000-01-31"]}))


def test_bm_and_op_exclude_missing_or_nonpositive_book_equity():
    rows = []
    for permno, equity in ((1, 100.0), (2, -100.0), (3, np.nan)):
        for year in (1999, 2000):
            rows.append(
                {
                    "permno": permno,
                    "datadate": f"{year}-12-31",
                    "accepted_date": f"{year + 1}-03-31",
                    "seq": equity,
                    "ceq": equity,
                    "at": 200.0 if np.isfinite(equity) else np.nan,
                    "lt": 100.0 if np.isfinite(equity) else np.nan,
                    "gp": 80.0 if np.isfinite(equity) else np.nan,
                    "xsga": 10.0,
                    "xint": 2.0,
                    "capx": 10.0,
                    "csho": 100.0,
                    "ajex": 1.0,
                    "act": 80.0,
                    "che": 10.0,
                    "lct": 50.0,
                    "dlc": 5.0,
                    "dltt": 20.0,
                    "mib": 0.0,
                    "pstkrv": 0.0,
                    "itcb": 0.0,
                    "txdb": 0.0,
                }
            )
    annual = pd.DataFrame(rows)
    december = pd.DataFrame(
        {
            "formation_year": [2001, 2001, 2001],
            "permno": [1, 2, 3],
            "market_equity": [1000.0, 1000.0, 1000.0],
        }
    )
    result = compute_annual_characteristics(annual, december).set_index("permno")
    assert np.isfinite(result.loc[1, "bm"])
    assert np.isfinite(result.loc[1, "op"])
    assert pd.isna(result.loc[2, "bm"])
    assert pd.isna(result.loc[2, "op"])
    assert pd.isna(result.loc[3, "bm"])
    assert pd.isna(result.loc[3, "op"])


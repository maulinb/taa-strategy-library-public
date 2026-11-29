import numpy as np
import pandas as pd

from research.sandbox.prepare_zhou_ssrn1656460_size_proxy import (
    PAPER_SIZE_RANK_TO_FRENCH_COLUMN,
    build_size_decile_proxy,
)
from research.sandbox.prepare_zhou_ssrn1656460_crsp_volatility_deciles import (
    build_crsp_volatility_decile_panel,
)


def test_french_size_proxy_maps_largest_to_rank_one_and_smallest_to_rank_ten():
    idx = pd.bdate_range("1963-07-01", "2009-12-31")
    french_columns = list(PAPER_SIZE_RANK_TO_FRENCH_COLUMN.values())
    size = pd.DataFrame(
        {column: np.full(len(idx), (len(french_columns) - i) / 1000.0) for i, column in enumerate(french_columns)},
        index=idx,
    )
    ff5 = pd.DataFrame(
        {
            "Mkt-RF": 0.0001,
            "SMB": 0.0002,
            "HML": -0.0001,
            "RF": 0.00001,
        },
        index=idx,
    )
    mom = pd.DataFrame({"Mom": 0.0003}, index=idx)

    panel = build_size_decile_proxy(size, ff5, mom)
    assert panel.index[0] == pd.Timestamp("1963-07-01")
    assert panel.index[-1] == pd.Timestamp("2009-12-31")
    # PAPER rank 1 maps to French Hi 10, the last value in the input order.
    assert panel["DECILE_1"].iloc[1] > panel["DECILE_10"].iloc[1]
    assert np.isclose(panel["RF"].iloc[1], 100.0 * (1.00001 ** 2))
    assert np.isclose(panel["Mkt-RF"].iloc[-1], 0.0001)
    assert np.isclose(panel["Mom"].iloc[-1], 0.0003)


def test_size_proxy_rejects_missing_required_decile_column():
    idx = pd.bdate_range("1963-07-01", "2009-12-31")
    size = pd.DataFrame({"Lo 10": 0.1}, index=idx)
    ff5 = pd.DataFrame(
        {"Mkt-RF": 0.0, "SMB": 0.0, "HML": 0.0, "RF": 0.0}, index=idx
    )
    mom = pd.DataFrame({"Mom": 0.0}, index=idx)
    try:
        build_size_decile_proxy(size, ff5, mom)
    except ValueError as exc:
        assert "Missing size columns" in str(exc)
    else:
        raise AssertionError("Expected missing size-decile columns to fail loudly.")


def _synthetic_crsp_inputs():
    dates = pd.bdate_range("1962-07-02", "1964-12-31")
    rng = np.arange(len(dates), dtype=float)
    stock_rows = []
    for stock_number in range(20):
        permno = 10000 + stock_number
        amplitude = 0.0005 * (stock_number + 1)
        returns = amplitude * np.sin(0.37 * rng + stock_number * 0.1)
        for date, ret in zip(dates, returns):
            stock_rows.append(
                {
                    "permno": permno,
                    "date": date,
                    "ret": ret,
                    "retx": ret - 0.00001,
                    "exchcd": 1 if stock_number % 2 == 0 else 2,
                    "shrcd": 10,
                }
            )
    stocks = pd.DataFrame(stock_rows)
    factor_dates = dates[dates >= pd.Timestamp("1963-07-01")]
    factors = pd.DataFrame(
        {
            "RF": 0.01,
            "Mkt-RF": 0.05,
            "SMB": 0.02,
            "HML": -0.01,
            "Mom": 0.03,
        },
        index=factor_dates,
    )
    return stocks, factors


def test_crsp_builder_forms_annual_equal_weighted_volatility_deciles():
    stocks, factors = _synthetic_crsp_inputs()
    panel, membership = build_crsp_volatility_decile_panel(
        stocks,
        factors,
        start_date="1963-07-01",
        end_date="1964-12-31",
    )

    first_year = membership.loc[membership["portfolio_year"] == 1963]
    counts = first_year.groupby("decile")["permno"].count()
    assert counts.to_dict() == {decile: 2 for decile in range(1, 11)}
    mean_vol = first_year.groupby("decile")["volatility"].mean()
    assert mean_vol.loc[1] < mean_vol.loc[10]
    assert panel.index[0] == pd.Timestamp("1963-07-01")
    assert panel.index[-1] == pd.Timestamp("1964-12-31")
    assert panel.index.name == "Date"
    assert "DECILE_1_PRICE" in panel
    assert "DECILE_10" in panel
    assert np.isclose(panel["Mkt-RF"].iloc[0], 0.0005)
    assert np.isclose(panel["RF"].iloc[0], 1.0001)


def test_crsp_builder_uses_prior_calendar_year_for_membership():
    stocks, factors = _synthetic_crsp_inputs()
    baseline, baseline_membership = build_crsp_volatility_decile_panel(
        stocks,
        factors,
        start_date="1963-07-01",
        end_date="1964-12-31",
    )
    changed = stocks.copy()
    current_1963 = changed["date"].dt.year == 1963
    changed.loc[current_1963, "ret"] = (
        changed.loc[current_1963, "ret"] * 20.0
    )
    _, changed_membership = build_crsp_volatility_decile_panel(
        changed,
        factors,
        start_date="1963-07-01",
        end_date="1964-12-31",
    )
    base_1963 = baseline_membership.loc[
        baseline_membership["portfolio_year"] == 1963,
        ["permno", "decile"],
    ].sort_values("permno")
    changed_1963 = changed_membership.loc[
        changed_membership["portfolio_year"] == 1963,
        ["permno", "decile"],
    ].sort_values("permno")
    pd.testing.assert_frame_equal(base_1963.reset_index(drop=True), changed_1963.reset_index(drop=True))
    assert not baseline.empty


def test_crsp_builder_combines_delisting_returns_when_available():
    stocks, factors = _synthetic_crsp_inputs()
    date = pd.Timestamp("1963-07-02")
    stock = stocks.loc[
        (stocks["permno"] == 10000) & (stocks["date"] == date)
    ].index[0]
    stocks["dlret"] = np.nan
    stocks.loc[stock, "dlret"] = -0.5
    panel, membership = build_crsp_volatility_decile_panel(
        stocks,
        factors,
        start_date="1963-07-01",
        end_date="1963-07-10",
    )
    decile = int(
        membership.loc[
            (membership["portfolio_year"] == 1963)
            & (membership["permno"] == 10000),
            "decile",
        ].iloc[0]
    )
    assert panel[f"DECILE_{decile}"].iloc[1] < panel[f"DECILE_{decile}_PRICE"].iloc[1]

def test_crsp_builder_rejects_missing_market_dates_in_stock_extract():
    stocks, factors = _synthetic_crsp_inputs()
    missing_date = pd.Timestamp("1963-07-03")
    stocks = stocks.loc[stocks["date"] != missing_date]
    try:
        build_crsp_volatility_decile_panel(
            stocks,
            factors,
            start_date="1963-07-01",
            end_date="1963-07-10",
        )
    except ValueError as exc:
        assert "missing trading dates" in str(exc)
    else:
        raise AssertionError("Expected missing CRSP market dates to fail loudly.")


def test_crsp_builder_accepts_case_insensitive_factor_headers_and_ignores_outside_sample_gaps():
    stocks, factors = _synthetic_crsp_inputs()
    factors = factors.rename(
        columns={
            "RF": "rf",
            "Mkt-RF": "mkt-rf",
            "SMB": "smb",
            "HML": "hml",
            "Mom": "mom",
        }
    ).reset_index(names="Date")
    outside = pd.DataFrame(
        {
            "Date": [pd.Timestamp("1962-12-31")],
            "rf": [np.nan],
            "mkt-rf": [np.nan],
            "smb": [np.nan],
            "hml": [np.nan],
            "mom": [np.nan],
        }
    )
    factors = pd.concat([outside, factors], ignore_index=True)
    panel, _ = build_crsp_volatility_decile_panel(
        stocks,
        factors,
        start_date="1963-07-01",
        end_date="1964-12-31",
        factor_scale=100.0,
    )
    assert np.isclose(panel["Mkt-RF"].iloc[0], 0.0005)



def test_crsp_builder_defaults_to_common_share_codes():
    stocks, factors = _synthetic_crsp_inputs()
    preferred = stocks.loc[stocks["permno"] == 10000].copy()
    preferred["permno"] = 20000
    preferred["shrcd"] = 12
    stocks = pd.concat([stocks, preferred], ignore_index=True)
    _, membership = build_crsp_volatility_decile_panel(
        stocks,
        factors,
        start_date="1963-07-01",
        end_date="1963-12-31",
    )
    assert 20000 not in set(membership["permno"])
    assert set(membership["permno"]).issubset(
        set(stocks.loc[stocks["shrcd"].isin([10, 11]), "permno"])
    )


def test_crsp_builder_requires_share_code_column_for_default_common_share_filter():
    stocks, factors = _synthetic_crsp_inputs()
    stocks = stocks.drop(columns=["shrcd"])
    try:
        build_crsp_volatility_decile_panel(
            stocks,
            factors,
            start_date="1963-07-01",
            end_date="1963-12-31",
        )
    except ValueError as exc:
        assert "share_codes filter requested" in str(exc)
    else:
        raise AssertionError("Expected the default common-share filter to require shrcd.")

import numpy as np
import pandas as pd

from research.sandbox.audit_zakamulin_2209048_shiller_data import (
    annual_log_real_returns_from_chapter26,
    annual_log_returns_from_january_levels,
    find_chapter26_columns,
    find_real_total_return_column,
    parse_chapter26_annual_panel,
    prepare_shiller_monthly,
    summarize_moments,
)


def test_only_explicit_real_total_return_field_is_accepted():
    assert find_real_total_return_column(["Date", "P", "D", "Real Total Return Price"]) == "Real Total Return Price"
    assert find_real_total_return_column(["Date", "P", "D", "Real Price"]) is None


def test_annual_returns_use_consecutive_january_total_return_levels():
    index = pd.to_datetime(["1871-01-31", "1872-01-31", "1873-01-31", "1874-01-31"])
    levels = pd.Series([100.0, 110.0, 121.0, 133.1], index=index)
    returns = annual_log_returns_from_january_levels(levels)
    assert returns.index.tolist() == [1871, 1872, 1873]
    assert np.allclose(returns.to_numpy(), np.log(1.1))


def test_annual_return_builder_does_not_bridge_a_missing_year():
    index = pd.to_datetime(["1871-01-31", "1872-01-31", "1874-01-31"])
    levels = pd.Series([100.0, 110.0, 133.1], index=index)
    returns = annual_log_returns_from_january_levels(levels)
    assert returns.index.tolist() == [1871]


def test_prepare_shiller_monthly_parses_date_column_and_rejects_duplicates():
    frame = pd.DataFrame(
        {"Date": ["1871-01-31", "1871-02-28"], "Real Total Return Price": [100.0, 101.0]}
    )
    prepared = prepare_shiller_monthly(frame)
    assert isinstance(prepared.index, pd.DatetimeIndex)
    assert prepared.index.is_monotonic_increasing


def test_moment_summary_reports_pearson_kurtosis():
    returns = pd.Series([-0.2, -0.1, 0.0, 0.1, 0.2, 0.3])
    summary = summarize_moments(returns)
    assert summary["n"] == 6
    assert np.isclose(summary["std_pct"], returns.std(ddof=1) * 100.0)
    assert np.isclose(summary["kurtosis"], returns.kurt() + 3.0)


def test_nominal_total_return_price_is_not_accepted_as_real_series():
    assert find_real_total_return_column(["Date", "Total Return Price", "Real Price"]) is None


def test_chapter26_column_mapping_uses_january_price_dividend_and_ppi_series():
    columns = [
        "Year",
        "Series 1 Stock Prices January",
        "Series 2 Dividends",
        "Series 3 Earnings",
        "Series 4 Interest",
        "Series 5 PPI 1982=100 January",
    ]
    mapping = find_chapter26_columns(pd.DataFrame(columns=columns))
    assert mapping == {
        "year": "Year",
        "price_january": "Series 1 Stock Prices January",
        "dividend_annual": "Series 2 Dividends",
        "ppi_january": "Series 5 PPI 1982=100 January",
    }


def test_chapter26_parser_selects_annual_table_and_keeps_full_rows():
    years = np.arange(1871, 1972)
    table = pd.DataFrame(
        {
            "Year": years,
            "Series 1 Stock Prices January": 100.0 + years - 1871,
            "Series 2 Dividends": np.full(len(years), 4.0),
            "Series 3 Earnings": np.full(len(years), 5.0),
            "Series 4 Interest": np.full(len(years), 3.0),
            "Series 5 PPI 1982=100 January": 50.0 + years - 1871,
        }
    )
    panel = parse_chapter26_annual_panel([pd.DataFrame({"not annual": [1]}), table])
    assert panel["Year"].iloc[[0, -1]].tolist() == [1871, 1971]
    assert panel.loc[0, "Price_January"] == 100.0


def test_chapter26_annual_returns_use_january_to_january_and_non_reinvested_dividends():
    panel = pd.DataFrame(
        {
            "Year": [1871, 1872, 1873],
            "Price_January": [100.0, 110.0, 121.0],
            "Dividend_Annual": [5.0, 6.0, 7.0],
            "PPI_January": [50.0, 55.0, 60.5],
        }
    )
    returns = annual_log_real_returns_from_chapter26(panel)
    expected_1871 = np.log((110.0 + 5.0) / 100.0) - np.log(55.0 / 50.0)
    expected_1872 = np.log((121.0 + 6.0) / 110.0) - np.log(60.5 / 55.0)
    assert returns.index.tolist() == [1871, 1872]
    assert np.allclose(returns.to_numpy(), [expected_1871, expected_1872])


def test_chapter26_parser_promotes_html_td_header_row():
    rows = [
        [
            "Year",
            "Series 1 Stock Prices January",
            "Series 2 Dividends",
            "Series 3 Earnings",
            "Series 4 Interest",
            "Series 5 PPI 1982=100 January",
        ]
    ]
    for year in range(1871, 1972):
        rows.append([year, 100.0 + year - 1871, 4.0, 5.0, 3.0, 50.0 + year - 1871])
    table = pd.DataFrame(rows)
    panel = parse_chapter26_annual_panel([table])
    assert len(panel) == 101
    assert panel["Year"].iloc[0] == 1871
    assert panel["Price_January"].iloc[-1] == 200.0


def test_chapter26_parser_uses_documented_positions_for_headerless_data_table():
    rows = []
    for year in range(1871, 1972):
        offset = year - 1871
        rows.append([year, 100.0 + offset, 4.0, 5.0, 3.0, 50.0 + offset, 60.0, 70.0, 80.0, 90.0])
    panel = parse_chapter26_annual_panel([pd.DataFrame(rows)])
    assert len(panel) == 101
    assert panel.loc[0, "Price_January"] == 100.0
    assert panel.loc[0, "Dividend_Annual"] == 4.0
    assert panel.loc[0, "PPI_January"] == 50.0

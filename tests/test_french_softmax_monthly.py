import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from data.pull_french_softmax_monthly import parse_archive


def make_zip(text, member="test.csv"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member, text)
    return buffer.getvalue()


def test_parse_monthly_value_weighted_and_decile_selection():
    text = """Description
Average Value Weighted Returns -- Monthly
,Lo 10,2-Dec,3-Dec,4-Dec,5-Dec,6-Dec,7-Dec,8-Dec,9-Dec,Hi 10,Lo 5,Hi 5
192607,1,2,3,4,5,6,7,8,9,10,11,12
192608,2,3,4,5,6,7,8,9,10,11,12,13

Average Equal Weighted Returns -- Monthly
,Lo 10,Hi 10
192607,99,99
"""
    got = parse_archive(make_zip(text), 10, "192607", "size")
    assert got.shape == (2, 10)
    assert got.iloc[0, 0] == 0.01
    assert got.iloc[0, -1] == 0.10
    assert got.index[0] == pd.Timestamp("1926-07-31")


def test_parse_current_french_size_file_with_nineteen_columns():
    header = [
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
        "2-Dec",
        "3-Dec",
        "4-Dec",
        "5-Dec",
        "6-Dec",
        "7-Dec",
        "8-Dec",
        "9-Dec",
        "Hi 10",
    ]
    values = list(range(1, 20))
    text = (
        "Average Value Weighted Returns -- Monthly\n,"
        + ",".join(header)
        + "\n192607,"
        + ",".join(map(str, values))
        + "\n"
    )
    got = parse_archive(make_zip(text), 10, "192607", "size_10")
    assert got.shape == (1, 10)
    np.testing.assert_allclose(got.iloc[0].to_numpy(), np.arange(10, 20) / 100.0)


def test_parse_decile_header_with_dec_prefix_aliases():
    text = (
        "Average Value Weighted Returns -- Monthly\n"
        ",Lo 10,Dec 2,Dec 3,Dec 4,Dec 5,Dec 6,Dec 7,Dec 8,Dec 9,Hi 10\n"
        "192607,1,2,3,4,5,6,7,8,9,10\n"
    )
    got = parse_archive(make_zip(text), 10, "192607", "size_10_alias")
    assert got.iloc[0, 1] == 0.02
    assert got.iloc[0, -2] == 0.09


def test_parse_25_portfolio_panel_and_missing_sentinels():
    columns = [f"P{i}" for i in range(1, 26)]
    text = "Header\nAverage Value Weighted Returns -- Monthly\n," + ",".join(columns) + "\n"
    text += "196307," + ",".join(["1"] * 24 + ["-99.99"]) + "\n\n"
    got = parse_archive(make_zip(text), 25, "196307", "bivariate")
    assert got.shape == (1, 25)
    assert np.isnan(got.iloc[0, -1])
    assert got.iloc[0, 0] == 0.01


def test_wrong_start_date_fails_closed():
    text = "Average Value Weighted Returns -- Monthly\n,A,B\n192608,1,2\n"
    with pytest.raises(RuntimeError, match="starts 192608"):
        parse_archive(make_zip(text), 2, "192607", "bad")


def test_parse_cashflow_price_fixed_width_txt_archive_and_deciles():
    labels = [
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
    header = "          " + "".join(f"{label:>8}" for label in labels)
    first = "195107" + "".join(f"{value:8.2f}" for value in range(1, 20))
    second = "195108" + "".join(f"{value:8.2f}" for value in range(2, 21))
    text = "\n".join(
        [
            "Cashflow-to-price portfolio returns",
            "  Value Weight Returns -- Monthly",
            header,
            first,
            second,
            "",
            "  Value Weight Returns -- Annual",
        ]
    )
    got = parse_archive(
        make_zip(text, member="Portfolios_Formed_on_CF-P.txt"),
        10,
        "195107",
        "cashflow_price_10",
    )
    assert got.shape == (2, 10)
    np.testing.assert_allclose(got.iloc[0].to_numpy(), np.arange(10, 20) / 100)
    np.testing.assert_allclose(got.iloc[1].to_numpy(), np.arange(11, 21) / 100)
    assert got.index[0] == pd.Timestamp("1951-07-31")


def test_parse_32_portfolio_hierarchical_header_renames_duplicate_labels():
    labels = ["Lo OP", "2", "3", "Hi OP"] * 8
    values = list(range(1, 33))
    text = (
        "Average Value Weighted Returns -- Monthly\n,"
        + ",".join(labels)
        + "\n199007,"
        + ",".join(map(str, values))
        + "\n"
    )
    payload = make_zip(text)

    with pytest.raises(ValueError, match="duplicate column names"):
        parse_archive(payload, 32, "199007", "international_32")

    got = parse_archive(
        payload,
        32,
        "199007",
        "international_32",
        rename_duplicate_columns=True,
    )
    assert got.shape == (1, 32)
    assert got.columns.tolist() == [f"P{i:02d}" for i in range(1, 33)]
    assert got.iloc[0, 0] == 0.01
    assert got.iloc[0, -1] == 0.32

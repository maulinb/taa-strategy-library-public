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
    assert got.iloc[0, 0] == .01
    assert got.iloc[0, -1] == .10
    assert got.index[0] == pd.Timestamp("1926-07-31")


def test_parse_25_portfolio_panel_and_missing_sentinels():
    columns = [f"P{i}" for i in range(1, 26)]
    text = "Header\nAverage Value Weighted Returns -- Monthly\n," + ",".join(columns) + "\n"
    text += "196307," + ",".join(["1"] * 24 + ["-99.99"]) + "\n\n"
    got = parse_archive(make_zip(text), 25, "196307", "bivariate")
    assert got.shape == (1, 25)
    assert np.isnan(got.iloc[0, -1])
    assert got.iloc[0, 0] == .01


def test_wrong_start_date_fails_closed():
    text = "Average Value Weighted Returns -- Monthly\n,A,B\n192608,1,2\n"
    with pytest.raises(RuntimeError, match="starts 192608"):
        parse_archive(make_zip(text), 2, "192607", "bad")

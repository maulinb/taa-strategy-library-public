import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from research.sandbox.run_42macro_kiss_backtest import extract_close_series


def test_extract_close_series_from_single_ticker_response():
    idx = pd.date_range("2024-01-02", periods=3, freq="B")
    raw = pd.DataFrame({"Close": [10.0, 11.0, 12.0]}, index=idx)
    result = extract_close_series(raw, "VT")
    assert result.name == "VT"
    assert result.tolist() == [10.0, 11.0, 12.0]


def test_extract_close_series_from_multiindex_response():
    idx = pd.date_range("2024-01-02", periods=3, freq="B")
    columns = pd.MultiIndex.from_product([["Close"], ["GLDM"]])
    raw = pd.DataFrame([10.0, 11.0, 12.0], index=idx, columns=columns)
    result = extract_close_series(raw, "GLDM")
    assert result.name == "GLDM"
    assert result.tolist() == [10.0, 11.0, 12.0]

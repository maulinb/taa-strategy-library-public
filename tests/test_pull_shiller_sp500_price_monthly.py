import pandas as pd

import data.pull_shiller_sp500_price_monthly as shiller
from data.pull_shiller_sp500_price_monthly import (
    discover_shiller_workbook_url,
    parse_shiller_csv_mirror,
    parse_shiller_monthly_frame,
)


def test_official_shiller_parser_preserves_real_total_return_price():
    raw = pd.DataFrame(
        {
            "Date": ["1871.01", "1871.02"],
            "P": [4.44, 4.50],
            "D": [0.26, 0.26],
            "CPI": [12.46, 12.84],
            "Rate": [5.32, 5.32],
            "Real Total Return Price": [116.82, 115.44],
        }
    )
    parsed = parse_shiller_monthly_frame(raw)
    assert "Real Total Return Price" in parsed.columns
    assert parsed.index.tolist() == [pd.Timestamp("1871-01-31"), pd.Timestamp("1871-02-28")]
    assert parsed["Real Total Return Price"].tolist() == [116.82, 115.44]


def test_shiller_price_only_frame_remains_supported_without_fabricated_total_return():
    raw = pd.DataFrame(
        {
            "Date": ["1871.01"],
            "P": [4.44],
            "D": [0.26],
            "CPI": [12.46],
            "Rate": [5.32],
        }
    )
    parsed = parse_shiller_monthly_frame(raw)
    assert parsed.columns.tolist() == ["P", "D", "CPI", "Rate"]


def test_csv_mirror_remains_price_only_and_does_not_claim_real_total_return():
    content = (
        "Date,SP500,Dividend,Consumer Price Index,Long Interest Rate\n"
        "1871-01-01,4.44,0.26,12.46,5.32\n"
        "2015-01-01,2028.18,42.12,234.75,2.00\n"
    ).encode()
    parsed = parse_shiller_csv_mirror(content)
    assert "Real Total Return Price" not in parsed.columns


def test_shiller_page_discovery_uses_current_ie_data_workbook_link():
    html = """
    <a href="https://img1.wsimg.com/files/Fig3-1.xls">Other workbook</a>
    <a href="https://img1.wsimg.com/blobby/go/rotating-id/ie_data.xls?ver=123">Download</a>
    """
    assert discover_shiller_workbook_url(html) == "https://img1.wsimg.com/blobby/go/rotating-id/ie_data.xls?ver=123"


def test_shiller_page_discovery_fails_closed_when_workbook_link_is_missing():
    import pytest

    with pytest.raises(ValueError, match="ie_data.xls"):
        discover_shiller_workbook_url('<a href="Fig3-1.xls">Other</a>')


def test_official_workbook_loader_reads_named_data_sheet(monkeypatch):
    class FakeResponse:
        content = b"workbook-bytes"
        url = "https://example.test/ie_data.xls"
        headers = {"Content-Type": "application/vnd.ms-excel"}

        @staticmethod
        def raise_for_status():
            return None

    seen = {}

    def fake_read_excel(*args, **kwargs):
        seen["sheet_name"] = kwargs["sheet_name"]
        return pd.DataFrame(
            {
                "Date": ["1871.01"],
                "P": [4.44],
                "D": [0.26],
                "Real Total Return Price": [116.82],
            }
        )

    monkeypatch.setattr(shiller.requests, "get", lambda *args, **kwargs: FakeResponse())
    monkeypatch.setattr(shiller.pd, "read_excel", fake_read_excel)

    parsed = shiller._read_official_shiller_workbook(
        FakeResponse.url,
        {"User-Agent": "test"},
    )

    assert seen["sheet_name"] == "Data"
    assert parsed["Real Total Return Price"].tolist() == [116.82]


def test_official_shiller_data_sheet_price1_is_real_total_return_price():
    columns = [
        "Date", "P", "D", "E", "CPI", "Fraction", "Rate GS10", "Price",
        "Dividend", "Price.1", "Earnings", "Earnings.1", "CAPE", "Unnamed: 13",
        "TR CAPE", "Unnamed: 15", "Yield", "Returns", "Returns.1", "Real Return",
        "Real Return.1", "Returns.2",
    ]
    values = [
        "1871.01", 4.44, 0.26, 0.40, 12.46, 1871.04, 5.32, 116.82,
        6.84, 116.82, 10.52, 10.52, "NA", None, "NA", None, None, 1.0,
        1.0, None, None, None,
    ]
    parsed = shiller.parse_shiller_monthly_frame(pd.DataFrame([values], columns=columns))

    assert parsed["Real Total Return Price"].tolist() == [116.82]
    assert parsed["Rate"].tolist() == [5.32]
    assert pd.isna(parsed["CAPE"].iloc[0])
    assert parsed.index.tolist() == [pd.Timestamp("1871-01-31")]

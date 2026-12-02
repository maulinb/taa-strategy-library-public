import pandas as pd

from data.pull_shiller_sp500_price_monthly import (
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

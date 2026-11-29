#!/usr/bin/env python3
"""Download Shiller's monthly S&P composite price index for price-return research.

This is a transparent public-data proxy for the CRSP capital-gain series used
in Zakamulin & Giner (2022), SSRN 4092437. It is not represented as CRSP data.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import requests

DATA_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = DATA_DIR / "shiller_sp500_price_monthly.csv"
SHILLER_URL = "https://www.econ.yale.edu/~shiller/data/ie_data.xls"


def parse_shiller_monthly_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Extract Shiller monthly date, S&P price/dividend, CPI, and long rate."""
    frame = raw.copy()
    frame.columns = [str(column).strip() for column in frame.columns]
    date_column = next((column for column in frame.columns if column.startswith("Date")), None)
    if date_column is None or "P" not in frame.columns or "D" not in frame.columns:
        raise ValueError("Shiller workbook must contain Date, P, and D columns.")
    optional = [column for column in ("CPI", "Rate") if column in frame.columns]
    columns = ["P", "D", *optional]

    rows: list[tuple[object, ...]] = []
    for _, row in frame.iterrows():
        date_text = str(row[date_column]).strip()
        if not date_text or "." not in date_text:
            continue
        year_text, _, fraction = date_text.partition(".")
        try:
            year = int(year_text)
            month = int(round(float("0." + fraction) * 100.0))
            values = [float(row[column]) for column in columns]
        except (TypeError, ValueError):
            continue
        if not (1 <= month <= 12) or not np.isfinite(values[0]) or values[0] <= 0.0:
            continue
        date = pd.Timestamp(year, month, 1) + pd.offsets.MonthEnd(0)
        rows.append((date, *values))

    if not rows:
        raise ValueError("Shiller workbook contained no valid monthly price observations.")
    result = pd.DataFrame(rows, columns=["Date", *columns]).set_index("Date").sort_index()
    result = result.apply(pd.to_numeric, errors="coerce").dropna(subset=["P"])
    if result.index.has_duplicates:
        raise ValueError("Shiller monthly dates are duplicated.")
    result.index.name = "Date"
    return result

def fetch_shiller_monthly() -> pd.DataFrame:
    response = requests.get(
        SHILLER_URL,
        timeout=90,
        headers={"User-Agent": "Mozilla/5.0 (compatible; TAA-research/1.0)"},
    )
    response.raise_for_status()
    raw = pd.read_excel(
        BytesIO(response.content),
        sheet_name=0,
        header=7,
        engine="xlrd",
    )
    return parse_shiller_monthly_frame(raw)


def main() -> None:
    frame = fetch_shiller_monthly()
    temporary = OUTPUT_PATH.with_suffix(".tmp.csv")
    frame.to_csv(temporary, index_label="Date", date_format="%Y-%m-%d")
    temporary.replace(OUTPUT_PATH)
    print(
        f"Wrote {OUTPUT_PATH.name}: {frame.shape}, "
        f"{frame.index[0].date()} -> {frame.index[-1].date()}"
    )


if __name__ == "__main__":
    main()

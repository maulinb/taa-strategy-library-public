#!/usr/bin/env python3
"""Download Shiller's monthly S&P composite price index for price-return research.

This is a transparent public-data proxy for the CRSP capital-gain series used
in Zakamulin & Giner (2022), SSRN 4092437. It is not represented as CRSP data.
"""

from __future__ import annotations

from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

import numpy as np
import pandas as pd
import requests

DATA_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = DATA_DIR / "shiller_sp500_price_monthly.csv"
SHILLER_DATA_PAGE_URL = "https://shillerdata.com/"
SHILLER_DATA_SHEET_NAME = "Data"
LEGACY_SHILLER_URL = "https://www.econ.yale.edu/~shiller/data/ie_data.xls"
SHILLER_CSV_MIRROR_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv"
SHILLER_CSV_MIRROR_LAST_FULL_MONTH = "2023-06-01"


class _ShillerWorkbookLinkParser(HTMLParser):
    """Find the current official workbook link on Shiller's data page."""

    def __init__(self) -> None:
        super().__init__()
        self.workbook_href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a" or self.workbook_href is not None:
            return
        href = dict(attrs).get("href")
        if href and "ie_data.xls" in href.lower():
            self.workbook_href = href


def discover_shiller_workbook_url(html: str, page_url: str = SHILLER_DATA_PAGE_URL) -> str:
    """Resolve the official ie_data.xls link, whose hosted URL is periodically rotated."""
    parser = _ShillerWorkbookLinkParser()
    parser.feed(html)
    if parser.workbook_href is None:
        raise ValueError("Shiller data page did not expose an ie_data.xls download link.")
    return urljoin(page_url, parser.workbook_href)


def parse_shiller_monthly_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Extract Shiller monthly date, S&P price/dividend, CPI, and long rate."""
    frame = raw.copy()
    frame.columns = [str(column).strip() for column in frame.columns]

    # Shiller's official Data worksheet has a two-level header. Pandas' row-8
    # labels duplicate generic names (for example, Price.1); the published
    # worksheet layout maps column J / Price.1 to the real total-return price.
    # This positional mapping is guarded by the identifying first columns and
    # the duplicate Price.1 label, matching the workbook's documented schema.
    normalized = [
        "".join(
            character
            for character in str(column).lower()
            if character.isalnum()
        )
        for column in frame.columns
    ]
    if (
        len(frame.columns) >= 17
        and normalized[:5] == ["date", "p", "d", "e", "cpi"]
        and normalized[6] in {"rategs10", "longinterestrategs10"}
        and normalized[9] == "price1"
    ):
        aliases = {
            frame.columns[6]: "Rate",
            frame.columns[7]: "Real Price",
            frame.columns[8]: "Real Dividend",
            frame.columns[9]: "Real Total Return Price",
            frame.columns[10]: "Real Earnings",
            frame.columns[11]: "Real TR Scaled Earnings",
            frame.columns[14]: "TR CAPE",
            frame.columns[16]: "Excess CAPE Yield",
        }
        frame = frame.rename(columns=aliases)

    date_column = next((column for column in frame.columns if str(column).startswith("Date")), None)
    if date_column is None or "P" not in frame.columns or "D" not in frame.columns:
        raise ValueError("Shiller workbook must contain Date, P, and D columns.")
    optional_names = (
        "E",
        "CPI",
        "Rate",
        "Real Price",
        "Real Dividend",
        "Real Earnings",
        "Real TR Scaled Earnings",
        "CAPE",
        "TR CAPE",
        "Excess CAPE Yield",
    )
    optional = [column for column in optional_names if column in frame.columns]
    # Preserve Shiller's published, already real and dividend-reinvested index
    # when the official workbook provides it. The CSV mirror has no such field.
    normalized_columns = {
        "".join(character for character in str(column).lower() if character.isalnum()): column
        for column in frame.columns
    }
    real_total_return = normalized_columns.get("realtotalreturnprice")
    columns = ["P", "D", *optional]
    if real_total_return is not None:
        columns.append(real_total_return)

    rows: list[tuple[object, ...]] = []
    for _, row in frame.iterrows():
        date_text = str(row[date_column]).strip()
        if not date_text or "." not in date_text:
            continue
        year_text, _, fraction = date_text.partition(".")
        try:
            year = int(year_text)
            month = int(round(float("0." + fraction) * 100.0))
        except (TypeError, ValueError):
            continue
        values = [pd.to_numeric(row[column], errors="coerce") for column in columns]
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

def parse_shiller_csv_mirror(content: bytes) -> pd.DataFrame:
    """Parse the public Shiller-derived CSV mirror, excluding its price-only tail."""
    raw = pd.read_csv(BytesIO(content))
    required = {"Date", "SP500", "Dividend"}
    missing = required.difference(raw.columns)
    if missing:
        raise ValueError(f"Shiller CSV mirror is missing columns: {sorted(missing)}")
    raw = raw.rename(
        columns={
            "SP500": "P",
            "Dividend": "D",
            "Consumer Price Index": "CPI",
            "Long Interest Rate": "Rate",
        }
    )
    dates = pd.to_datetime(raw["Date"], errors="coerce")
    raw = raw.loc[dates <= pd.Timestamp(SHILLER_CSV_MIRROR_LAST_FULL_MONTH)].copy()
    raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce").dt.strftime("%Y.%m")
    if raw.empty or pd.to_datetime(raw["Date"], format="%Y.%m").max() < pd.Timestamp("2014-12-01"):
        raise ValueError("Shiller CSV mirror does not cover the required 2014 paper sample.")
    return parse_shiller_monthly_frame(raw)


def _read_official_shiller_workbook(url: str, headers: dict[str, str]) -> pd.DataFrame:
    """Download and parse one official Shiller Excel workbook URL."""
    request_headers = {
        **headers,
        "Accept": "application/vnd.ms-excel, application/octet-stream, */*",
        "Referer": SHILLER_DATA_PAGE_URL,
    }
    response = requests.get(url, timeout=90, headers=request_headers)
    response.raise_for_status()
    try:
        raw = pd.read_excel(
            BytesIO(response.content),
            sheet_name=SHILLER_DATA_SHEET_NAME,
            header=7,
            engine="xlrd",
        )
    except Exception as exc:  # noqa: BLE001 - include response diagnostics for source-data failures
        prefix = response.content[:160].decode("utf-8", errors="replace")
        raise ValueError(
            "Official Shiller workbook response was not a readable Excel sheet "
            f"(url={response.url!r}, content_type={response.headers.get('Content-Type')!r}, "
            f"bytes={len(response.content)}, prefix={prefix!r})."
        ) from exc
    parsed = parse_shiller_monthly_frame(raw)
    if "Real Total Return Price" not in parsed.columns:
        print(f"Official Shiller Data sheet raw columns: {list(raw.columns)!r}")
        print(f"Official Shiller parsed columns: {list(parsed.columns)!r}")
    return parsed


def fetch_shiller_monthly() -> pd.DataFrame:
    """Prefer Shiller's current official workbook, then legacy URL, then price-only mirror."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; TAA-research/1.0)"}
    try:
        page = requests.get(SHILLER_DATA_PAGE_URL, timeout=45, headers=headers)
        page.raise_for_status()
        workbook_url = discover_shiller_workbook_url(page.text)
        return _read_official_shiller_workbook(workbook_url, headers)
    except (requests.RequestException, ValueError, OSError) as current_error:
        print(f"Current Shiller data page/workbook unavailable: {current_error}")

    try:
        return _read_official_shiller_workbook(LEGACY_SHILLER_URL, headers)
    except (requests.RequestException, ValueError, OSError) as legacy_error:
        print(
            "Legacy Yale Shiller workbook unavailable; falling back to the "
            f"public Shiller-derived CSV mirror: {legacy_error}"
        )

    response = requests.get(SHILLER_CSV_MIRROR_URL, timeout=90, headers=headers)
    response.raise_for_status()
    return parse_shiller_csv_mirror(response.content)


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

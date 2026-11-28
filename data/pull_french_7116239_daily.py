#!/usr/bin/env python3
"""Download daily French panels for Zakamulin (2026), SSRN 7116239.

Outputs are raw French percentage returns (missing sentinels retained):
- french_7116239_size_vw_daily.parquet (five size quintiles)
- french_7116239_beme_vw_daily.parquet (five book-to-market quintiles)
- french_7116239_industry_vw_daily.parquet (ten industries)

Market Mkt-RF and RF are supplied by pull_french_industry_daily.py.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .atomic_io import atomic_write_parquet
    from .pull_french_industry_daily import _fetch
except ImportError:
    from atomic_io import atomic_write_parquet
    from pull_french_industry_daily import _fetch

BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
DATA_DIR = Path(__file__).resolve().parent
QUINTILE_COLUMNS = ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]

ARCHIVES = {
    "french_7116239_size_vw_daily.parquet": (
        "Portfolios_Formed_on_ME_Daily_CSV.zip",
        QUINTILE_COLUMNS,
    ),
    "french_7116239_beme_vw_daily.parquet": (
        "Portfolios_Formed_on_BE-ME_Daily_CSV.zip",
        QUINTILE_COLUMNS,
    ),
    "french_7116239_industry_vw_daily.parquet": (
        "10_Industry_Portfolios_daily_CSV.zip",
        None,
    ),
}


def _csv_text(archive_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError(f"Expected one CSV in French archive, found {names!r}")
        return archive.read(names[0]).decode("utf-8", errors="replace")


def parse_value_weighted_daily_archive(
    archive_bytes: bytes,
    selected_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Parse the value-weighted daily block, optionally selecting exact columns."""
    text = _csv_text(archive_bytes).replace("\r", "")
    lines = text.splitlines()
    marker = next(
        (
            i for i, line in enumerate(lines)
            if "Average Value Weighted Returns -- Daily" in line
        ),
        None,
    )
    if marker is None or marker + 1 >= len(lines):
        raise ValueError("French archive has no value-weighted daily section.")

    header = [item.strip() for item in lines[marker + 1].split(",")[1:]]
    while header and not header[-1]:
        header.pop()
    if selected_columns is None:
        selected = header
        positions = list(range(len(header)))
    else:
        missing = [name for name in selected_columns if name not in header]
        if missing:
            raise ValueError(f"French archive missing requested columns: {missing!r}")
        selected = list(selected_columns)
        positions = [header.index(name) for name in selected]

    rows = []
    for line in lines[marker + 2:]:
        date_text = line[:8].strip()
        if not date_text.isdigit():
            if rows:
                break
            continue
        parts = line.split(",")
        date = pd.to_datetime(date_text, format="%Y%m%d")
        raw = parts[1:]
        if len(raw) < len(header):
            raise ValueError(f"Malformed French daily row for {date.date()}: {line!r}")
        values = [float(raw[position]) if raw[position].strip() else np.nan for position in positions]
        rows.append((date, values))

    if not rows:
        raise ValueError("French value-weighted daily section parsed as empty.")
    frame = pd.DataFrame(
        [values for _, values in rows],
        index=pd.DatetimeIndex([date for date, _ in rows], name="Date"),
        columns=selected,
    ).sort_index()
    frame = frame.replace([-99.99, -999.0, -99.9], np.nan)
    if frame.index.has_duplicates:
        raise ValueError("French daily dates are duplicated.")
    return frame


def main() -> None:
    for output_name, (archive_name, selected_columns) in ARCHIVES.items():
        output_path = DATA_DIR / output_name
        if output_path.exists() and output_path.stat().st_size:
            print(f"cache exists: {output_name}")
            continue
        url = BASE_URL + archive_name
        print(f"downloading {archive_name}")
        frame = parse_value_weighted_daily_archive(
            _fetch(url), selected_columns=selected_columns
        )
        if selected_columns is not None and list(frame.columns) != selected_columns:
            raise ValueError(f"{output_name}: quintile column order mismatch.")
        atomic_write_parquet(frame, output_path)
        print(
            f"wrote {output_name}: {frame.shape}, "
            f"{frame.index[0].date()} -> {frame.index[-1].date()}"
        )


if __name__ == "__main__":
    main()

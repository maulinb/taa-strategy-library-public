#!/usr/bin/env python3
"""Build December-2024 FIZ-vintage French daily size and RF panels for SSRN 4282126.

The current French library switched from CRSP FIZ to CIZ beginning with the
January 2025 release. This builder pins the December-2024 FIZ archive so the
2023 paper's historical input can be compared without silently mixing vintages.

Outputs (raw French percentage returns):
- french_4282126_size_vw_fiz_daily.parquet
- french_4282126_size_ew_fiz_daily.parquet
- french_4282126_rf_fiz_daily.parquet
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

try:
    from .atomic_io import atomic_write_parquet
except ImportError:
    from atomic_io import atomic_write_parquet

DATA_DIR = Path(__file__).resolve().parent
BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/ftp_202412/"
SIZE_URL = BASE_URL + "Portfolios_Formed_on_ME_Daily_CSV.zip"
FACTORS_URL = BASE_URL + "F-F_Research_Data_Factors_daily_CSV.zip"
SIZE_COLUMNS = ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]


def _fetch(url: str) -> bytes:
    response = requests.get(url, timeout=180)
    response.raise_for_status()
    return response.content


def _zip_csv(archive_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError(f"Expected one CSV in archive, found {names!r}")
        return archive.read(names[0]).decode("utf-8", errors="replace").replace("\r", "")


def _parse_daily_returns(text: str, marker_text: str, columns: list[str]) -> pd.DataFrame:
    lines = text.splitlines()
    marker = next((i for i, line in enumerate(lines) if marker_text in line), None)
    if marker is None or marker + 1 >= len(lines):
        candidates = [
            (i, line.strip())
            for i, line in enumerate(lines)
            if "average" in line.lower() or "daily" in line.lower()
        ][:30]
        raise ValueError(
            f"Missing French section {marker_text!r}; archive section headers={candidates!r}; "
            f"first lines={lines[:12]!r}"
        )
    header = [part.strip() for part in lines[marker + 1].split(",")[1:]]
    while header and not header[-1]:
        header.pop()
    missing = [column for column in columns if column not in header]
    if missing:
        raise ValueError(f"French section missing {missing!r}; available={header!r}")
    positions = [header.index(column) for column in columns]
    rows = []
    for line in lines[marker + 2:]:
        date_text = line[:8].strip()
        if not date_text.isdigit():
            if rows:
                break
            continue
        parts = line.split(",")
        raw = parts[1:]
        if len(raw) < len(header):
            raise ValueError(f"Malformed daily row {line!r}")
        values = [float(raw[pos]) if raw[pos].strip() else np.nan for pos in positions]
        rows.append((pd.to_datetime(date_text, format="%Y%m%d"), values))
    if not rows:
        raise ValueError(f"French section {marker_text!r} parsed empty")
    frame = pd.DataFrame(
        [values for _, values in rows],
        index=pd.DatetimeIndex([date for date, _ in rows], name="Date"),
        columns=columns,
    ).sort_index()
    if frame.index.has_duplicates:
        raise ValueError("Duplicate daily dates in French archive")
    return frame.replace([-99.99, -999.0, -99.9], np.nan)


def _parse_daily_factors(text: str) -> pd.DataFrame:
    lines = text.splitlines()
    header_pos = next(
        (i for i, line in enumerate(lines) if "Mkt-RF" in line and "SMB" in line and "RF" in line),
        None,
    )
    if header_pos is None:
        raise ValueError("French daily factor header not found")
    columns = [part.strip() for part in lines[header_pos].split(",") if part.strip()]
    rf_pos = columns.index("RF")
    rows = []
    for line in lines[header_pos + 1:]:
        date_text = line[:8].strip()
        if not date_text.isdigit():
            continue
        parts = line.split(",")
        rows.append((pd.to_datetime(date_text, format="%Y%m%d"), float(parts[1 + rf_pos])))
    if not rows:
        raise ValueError("French daily RF section parsed empty")
    frame = pd.DataFrame(
        {"RF": [value for _, value in rows]},
        index=pd.DatetimeIndex([date for date, _ in rows], name="Date"),
    ).sort_index()
    if frame.index.has_duplicates:
        raise ValueError("Duplicate daily RF dates in French archive")
    return frame.replace([-99.99, -999.0, -99.9], np.nan)


def build_panels(
    size_archive: bytes,
    factors_archive: bytes,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Parse FIZ value-weighted/equal-weighted Lo 20 and daily RF blocks."""
    size_text = _zip_csv(size_archive)
    vw = _parse_daily_returns(size_text, "Average Value Weighted Returns -- Daily", SIZE_COLUMNS)
    ew = _parse_daily_returns(size_text, "Average Equal Weighted Returns -- Daily", SIZE_COLUMNS)
    rf = _parse_daily_factors(_zip_csv(factors_archive))
    return vw, ew, rf


def main() -> None:
    print(f"Downloading FIZ size archive: {SIZE_URL}", flush=True)
    size_archive = _fetch(SIZE_URL)
    print(f"Downloading FIZ daily factors: {FACTORS_URL}", flush=True)
    factors_archive = _fetch(FACTORS_URL)
    vw, ew, rf = build_panels(size_archive, factors_archive)
    outputs = (
        (vw, "french_4282126_size_vw_fiz_daily.parquet"),
        (ew, "french_4282126_size_ew_fiz_daily.parquet"),
        (rf, "french_4282126_rf_fiz_daily.parquet"),
    )
    for frame, filename in outputs:
        path = DATA_DIR / filename
        atomic_write_parquet(frame, path)
        print(f"Wrote {filename}: {frame.shape}, {frame.index[0].date()} -> {frame.index[-1].date()}")
    print("Source vintage: Kenneth French U.S. historical research returns as of December 2024 (CRSP FIZ).")


if __name__ == "__main__":
    main()

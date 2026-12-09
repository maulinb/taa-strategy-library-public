#!/usr/bin/env python3
"""Download Schwert's historical monthly U.S. stock return file for local research.

IMPORTANT: Schwert's page requests that users do not pass the data to others
and prohibits commercial use without permission. This script stores only a
local, git-ignored cache; it does not upload or commit the source data.
Source: https://www.billschwert.com/mstock.htm
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "schwert_monthly_private.parquet"
SOURCE_URL = "https://www.billschwert.com/stkdatm.zip"
PAPER_SAMPLE_START = "1857-01-31"
PAPER_SAMPLE_END = "1925-12-31"
PAPER_SAMPLE_MONTHS = 828


def parse_schwert_monthly_archive(payload: bytes) -> pd.DataFrame:
    """Parse STKDATM.ZIP's fixed-width I6,4F12.8 monthly observations."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = [
            name for name in archive.namelist()
            if not name.endswith("/") and name.lower().endswith((".dat", ".txt", ".prn"))
        ]
        if len(members) != 1:
            members = [name for name in archive.namelist() if not name.endswith("/")]
        if len(members) != 1:
            raise ValueError(f"Expected one Schwert data member, found {members!r}")
        raw = archive.read(members[0]).decode("ascii", errors="replace")

    frame = pd.read_fwf(
        io.StringIO(raw),
        widths=[6, 12, 12, 12, 12],
        names=["yyyymm", "market_return", "capital_gain_adjusted", "dividend_yield", "capital_return"],
        header=None,
    )
    frame = frame.dropna(subset=["yyyymm"]).copy()
    frame["yyyymm"] = pd.to_numeric(frame["yyyymm"], errors="coerce")
    frame = frame.dropna(subset=["yyyymm"])
    frame["yyyymm"] = frame["yyyymm"].astype(int).astype(str).str.zfill(6)
    frame.index = pd.to_datetime(frame["yyyymm"], format="%Y%m").dt.to_period("M").dt.to_timestamp("M")
    frame.index.name = "date"
    frame = frame.drop(columns=["yyyymm"])
    frame = frame.apply(pd.to_numeric, errors="coerce")
    frame = frame.replace([-99.99, -999.0, -99.9], float("nan"))
    frame = frame.loc[PAPER_SAMPLE_START:PAPER_SAMPLE_END]
    if len(frame) != PAPER_SAMPLE_MONTHS:
        raise ValueError(
            f"Expected {PAPER_SAMPLE_MONTHS} monthly observations from "
            f"{PAPER_SAMPLE_START} to {PAPER_SAMPLE_END}; got {len(frame)}"
        )
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        raise ValueError("Schwert monthly dates are duplicated or unsorted.")
    # Schwert documents four missing monthly observations when U.S. markets
    # were closed in 1914 (August-November). Preserve these as NaN; do not
    # interpolate or synthesize returns across the closure.
    expected_missing = pd.date_range("1914-08-31", "1914-11-30", freq="ME")
    missing = frame.index[frame["market_return"].isna()]
    if not missing.equals(expected_missing):
        raise ValueError(
            "Schwert market-return missing dates differ from the documented "
            f"1914 closure: {missing.astype(str).tolist()}"
        )
    if frame["market_return"].abs().max() > 2.0:
        raise ValueError("Schwert returns do not appear to be decimal returns.")
    return frame


def main() -> None:
    response = requests.get(SOURCE_URL, timeout=120)
    response.raise_for_status()
    frame = parse_schwert_monthly_archive(response.content)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(OUTPUT)
    print(
        f"Wrote local Schwert research cache: {OUTPUT.name}, {frame.shape}, "
        f"{frame.index[0].date()} -> {frame.index[-1].date()}"
    )
    print("Source data are git-ignored and must not be redistributed.")


if __name__ == "__main__":
    main()

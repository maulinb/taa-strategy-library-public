#!/usr/bin/env python3
"""Build the long-history monthly Fama/French market, SMB, HML, and RF panel.

Output:
    data/french_ff3_monthly.parquet

The French three-factor monthly series begins in 1926-07, unlike the FF5
monthly panel (1963-07). Zakamulin SSRN 6792618 requires a long market-excess
history so its 480-month state-similarity window can support the 1990 OOS
period. Values remain in percent, and French missing-value sentinels remain
unchanged for consumers to handle explicitly.

Source:
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip
"""

from __future__ import annotations

import argparse
import io
import os
import re
import urllib.request
import zipfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "french_ff3_monthly.parquet")
URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
EXPECTED_COLUMNS = ["Mkt-RF", "SMB", "HML", "RF"]
MONTHLY_ROW = re.compile(r"^\\s*(\\d{6}),")


def parse_monthly_factors(text: str) -> pd.DataFrame:
    """Parse only YYYYMM monthly rows; annual rows and footers are excluded."""
    lines = text.splitlines()
    header_pos = next(
        (i for i, line in enumerate(lines) if "Mkt-RF" in line and "SMB" in line and "RF" in line),
        None,
    )
    if header_pos is None:
        raise RuntimeError("French FF3 CSV header not found.")
    columns = [value.strip() for value in lines[header_pos].split(",") if value.strip()]
    if columns != EXPECTED_COLUMNS:
        raise RuntimeError(f"Unexpected French FF3 columns: {columns!r}")

    dates = []
    rows = []
    for line in lines[header_pos + 1 :]:
        match = MONTHLY_ROW.match(line)
        if not match:
            if rows:
                break
            continue
        cells = line.split(",")[1 : 1 + len(columns)]
        if len(cells) != len(columns):
            raise RuntimeError(f"French FF3 row {match.group(1)} has {len(cells)} values.")
        dates.append(match.group(1))
        rows.append([float(value.strip()) for value in cells])

    if not dates or dates[0] != "192607":
        raise RuntimeError(f"French FF3 monthly history must start 192607; got {dates[:1]!r}.")
    frame = pd.DataFrame(rows, columns=columns, index=pd.to_datetime(dates, format="%Y%m"))
    frame.index.name = ""
    if frame.empty or frame.isna().any().any():
        raise RuntimeError("French FF3 monthly panel is empty or contains parsed NaNs.")
    return frame.sort_index()


def download_csv_text() -> str:
    request = urllib.request.Request(URL)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = response.read()
    except Exception as exc:
        raise RuntimeError(f"Could not download French FF3 monthly data: {exc}") from exc
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = [
                name for name in archive.namelist()
                if name.endswith("F-F_Research_Data_Factors.csv")
            ]
            if not members:
                raise RuntimeError(f"French FF3 ZIP has no expected CSV: {archive.namelist()!r}")
            return archive.read(members[0]).decode("utf-8", errors="replace")
    except zipfile.BadZipFile as exc:
        raise RuntimeError("French FF3 download was not a valid ZIP archive.") from exc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="rebuild even if the cache exists")
    args = parser.parse_args()

    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_french_ff3_monthly] cache exists: {OUT}")
        return 0

    frame = parse_monthly_factors(download_csv_text())
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(frame, OUT)
    print(
        f"[pull_french_ff3_monthly] wrote {OUT} {frame.shape} "
        f"{frame.index[0].date()}->{frame.index[-1].date()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

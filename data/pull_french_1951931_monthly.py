#!/usr/bin/env python3
"""Build exact French Size-portfolio total/ex-dividend monthly inputs for SSRN 1951931."""

from __future__ import annotations

import sys
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent
TOTAL_FILE = "french_1951931_size_total_monthly.parquet"
EXDIV_FILE = "french_1951931_size_exdiv_monthly.parquet"
DECILe_LABELS = (
    "Lo 10", "2-Dec", "3-Dec", "4-Dec", "5-Dec",
    "6-Dec", "7-Dec", "8-Dec", "9-Dec", "Hi 10",
)


def parse_size_portfolio_archive(
    payload: bytes,
    *,
    include_deciles: bool,
    mkt_column: str = "MKT",
) -> pd.DataFrame:
    """Parse the monthly VW top-quintile (Hi 20) and optional 10 size deciles."""
    with zipfile.ZipFile(BytesIO(payload)) as archive:
        members = [name for name in archive.namelist() if name.lower().endswith((".csv", ".txt"))]
        if len(members) != 1:
            raise ValueError(f"Expected one French CSV/TXT member, found {members!r}")
        text = archive.read(members[0]).decode("latin1")

    lines = text.replace("\r", "").splitlines()
    marker = next(
        (
            i for i, line in enumerate(lines)
            if "Average Value Weight Returns -- Monthly" in line
            or "Average Value Weighted Returns -- Monthly" in line
        ),
        None,
    )
    if marker is None or marker + 1 >= len(lines):
        raise ValueError("French size archive has no value-weighted monthly block.")

    header = [value.strip() for value in lines[marker + 1].split(",")]
    selected = {"MKT": "Hi 20"}
    if include_deciles:
        selected.update({f"S{i + 1}": label for i, label in enumerate(DECILe_LABELS)})
    missing = [label for label in selected.values() if label not in header]
    if missing:
        raise ValueError(f"French size archive missing required columns: {missing!r}")
    positions = {name: header.index(label) for name, label in selected.items()}

    rows = []
    for line in lines[marker + 2 :]:
        date_text = line[:6].strip()
        if not date_text.isdigit():
            if rows:
                break
            continue
        parts = [value.strip() for value in line.split(",")]
        if len(parts) <= max(positions.values()):
            raise ValueError(f"Malformed French size row: {line!r}")
        values = []
        for name in selected:
            raw = parts[positions[name]]
            value = float(raw) if raw else np.nan
            values.append(value / 100.0 if value not in (-99.99, -999.0, -99.0) else np.nan)
        date = pd.to_datetime(date_text, format="%Y%m") + pd.offsets.MonthEnd(0)
        rows.append((date, values))

    if not rows:
        raise ValueError("French size archive contains no monthly value-weighted returns.")
    frame = pd.DataFrame(
        [values for _, values in rows],
        index=pd.DatetimeIndex([date for date, _ in rows], name="Date"),
        columns=list(selected),
    ).sort_index()
    if frame.index.has_duplicates:
        raise ValueError("French size archive has duplicate monthly dates.")
    if not frame["MKT"].notna().any():
        raise ValueError("French Hi 20 top-quintile return series is empty.")
    frame = frame.rename(columns={"MKT": mkt_column})
    return frame


def main() -> None:
    total_path = HERE / TOTAL_FILE
    exdiv_path = HERE / EXDIV_FILE
    if not (total_path.exists() and total_path.stat().st_size):
        total = parse_size_portfolio_archive(
            fetch(BASE + "Portfolios_Formed_on_ME_CSV.zip"),
            include_deciles=True,
            mkt_column="MKT",
        )
        atomic_parquet(total, total_path)
        print(f"Wrote {TOTAL_FILE}: {total.shape}", flush=True)
    else:
        print(f"Cache exists: {TOTAL_FILE}", flush=True)

    if not (exdiv_path.exists() and exdiv_path.stat().st_size):
        exdiv = parse_size_portfolio_archive(
            fetch(BASE + "Portfolios_Formed_on_ME_Wout_Div_CSV.zip"),
            include_deciles=False,
            mkt_column="MKT_exdiv",
        )
        atomic_parquet(exdiv, exdiv_path)
        print(f"Wrote {EXDIV_FILE}: {exdiv.shape}", flush=True)
    else:
        print(f"Cache exists: {EXDIV_FILE}", flush=True)


if __name__ == "__main__":
    main()

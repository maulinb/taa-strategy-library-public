#!/usr/bin/env python3
"""Build monthly firm-size and firm-count panels for the 5527080 HHI test."""

from __future__ import annotations

import os
import sys

try:
    from .pull_french_49_monthly import (
        EXPECTED_COLS_49,
        SENTINELS,
        URL_INDUSTRY,
        fetch_zip,
        parse_monthly_section,
        read_zip_member,
    )
except ImportError:
    from pull_french_49_monthly import (
        EXPECTED_COLS_49,
        SENTINELS,
        URL_INDUSTRY,
        fetch_zip,
        parse_monthly_section,
        read_zip_member,
    )

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUTS = {
    "Average Firm Size -- Monthly": "french_49_industry_avg_firm_size_monthly.parquet",
    "Number of Firms -- Monthly": "french_49_industry_n_firms_monthly.parquet",
}


def raw_frame(section_marker: str, text: str):
    import numpy as np
    import pandas as pd

    columns, dates, rows = parse_monthly_section(text, section_marker)
    if list(columns) != EXPECTED_COLS_49:
        raise RuntimeError(f"{section_marker}: expected the canonical 49 industry columns.")
    frame = pd.DataFrame(rows, columns=columns, dtype="float64")
    frame.index = pd.to_datetime(dates, format="%Y%m")
    frame.index.name = "yyyymm"
    frame = frame.sort_index().replace(list(SENTINELS), np.nan)
    return frame


def atomic_write(frame, path: str) -> None:
    import pandas as pd  # noqa: F401

    tmp = path + ".tmp"
    frame.to_parquet(tmp)
    os.replace(tmp, path)
    print(f"WROTE {path}: {frame.shape} {frame.index.min()}..{frame.index.max()}")


def build(force: bool = False) -> dict[str, object]:
    import pandas as pd

    paths = {marker: os.path.join(HERE, filename) for marker, filename in OUTPUTS.items()}
    if not force and all(os.path.exists(path) and os.path.getsize(path) > 0 for path in paths.values()):
        cached = {marker: pd.read_parquet(path) for marker, path in paths.items()}
        if all(frame.shape[1] == 49 for frame in cached.values()):
            print("REUSE existing 49-industry firm-size/count caches.")
            return cached

    zip_bytes, status = fetch_zip(URL_INDUSTRY)
    print(f"Downloaded 49-industry archive: HTTP {status}, {len(zip_bytes)} bytes")
    text = read_zip_member(zip_bytes, "49_Industry_Portfolios.csv")
    outputs = {}
    for marker, path in paths.items():
        frame = raw_frame(marker, text)
        atomic_write(frame, path)
        outputs[marker] = frame
    return outputs


def main() -> int:
    build(force="--force" in sys.argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build the 30 value-weighted French industry monthly panel.

Output:
    data/french_30_industry_vw_monthly.parquet

The 30-industry universe is the baseline used by Zakamulin (2026), SSRN
6792618. Values remain in percent and French missing-value sentinels remain
unchanged. Month-start labels are converted to actual last-trading-day labels
by the consuming strategy using the French daily trading calendar.

Source:
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/30_Industry_Portfolios_CSV.zip
"""

from __future__ import annotations

import argparse
import os
import zipfile

from pull_french_panels import (
    atomic_write_parquet,
    build_frame,
    fetch_zip,
    parse_monthly_section,
    read_zip_member,
)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "french_30_industry_vw_monthly.parquet")
URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/30_Industry_Portfolios_CSV.zip"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="rebuild even if the cache exists")
    args = parser.parse_args()

    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_french_30_industry_monthly] cache exists: {OUT}")
        return 0

    payload, status = fetch_zip(URL)
    print(f"[pull_french_30_industry_monthly] HTTP {status}, {len(payload)} bytes")
    text = read_zip_member(payload, "30_Industry_Portfolios.csv")
    columns, dates, rows = parse_monthly_section(text, "Average Value Weighted Returns -- Monthly")
    if len(columns) != 30:
        raise RuntimeError(f"Expected 30 French industry columns, found {len(columns)}.")
    frame = build_frame(columns, dates, rows, columns, "192607", "industry 30 VW")
    atomic_write_parquet(frame, OUT)
    print(
        f"[pull_french_30_industry_monthly] wrote {OUT} {frame.shape} "
        f"{frame.index[0].date()}->{frame.index[-1].date()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

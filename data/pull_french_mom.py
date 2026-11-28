#!/usr/bin/env python3
"""Build data/french_mom_monthly.parquet — Fama/French momentum factor (Mom).

Source: Kenneth R. French Data Library,
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_CSV.zip
Mom = average return of the two high-prior-return portfolios minus the average
of the two low-prior-return portfolios (2x3 size/prior-return sorts, monthly).
Companion to data/pull_french_panels.py (which does not pull momentum).

Output: parquet DataFrame, percent units, month-start index, columns [Mom].

Run directly: python3 data/pull_french_mom.py [--force]
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_MOM = os.path.join(HERE, "french_mom_monthly.parquet")
URL_MOM = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_CSV.zip"
EXPECTED_COLS = ["Mom"]
START_YM = "192701"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output exists")
    args = ap.parse_args()

    if not args.force and os.path.exists(OUT_MOM) and os.path.getsize(OUT_MOM) > 0:
        print(f"[pull_french_mom] {OUT_MOM} exists; nothing to do. Use --force to rebuild.")
        return 0

    sys.path.insert(0, HERE)
    from pull_french_panels import (
        atomic_write_parquet,
        build_frame,
        fetch_zip,
        parse_monthly_section,
        read_zip_member,
        vintage_note,
    )

    print(f"[pull_french_mom] downloading {URL_MOM}")
    mom_bytes, mom_status = fetch_zip(URL_MOM)
    print(f"[pull_french_mom] MOM zip: HTTP {mom_status}, {len(mom_bytes)} bytes")
    mom_text = read_zip_member(mom_bytes, "F-F_Momentum_Factor.csv")
    vintage_note(mom_text)

    cols, dates, rows = parse_monthly_section(mom_text, None)
    mom = build_frame(cols, dates, rows, EXPECTED_COLS, START_YM, "MOM")
    atomic_write_parquet(mom, OUT_MOM)
    return 0


if __name__ == "__main__":
    sys.exit(main())

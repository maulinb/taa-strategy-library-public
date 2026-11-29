#!/usr/bin/env python3
"""Build the 10 French momentum-decile portfolios used by Kan, Wang & Zhou (2022).

Source: Kenneth R. French Data Library,
https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/10_Portfolios_Prior_12_2_CSV.zip
The portfolios are formed monthly on NYSE prior (2-12) return decile
breakpoints and include NYSE/AMEX/NASDAQ stocks. The current data-library
vintage is reconstructed from the current CRSP files; it is not frozen at
the paper's original 2020 data vintage.

Output: percent monthly returns, month-start index, columns Lo PRIOR .. Hi PRIOR.
The companion RF series is in french_ff3_monthly.parquet; subtract RF when
constructing excess returns for the paper's risky-only portfolio rule.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "french_10_mom_monthly.parquet")
URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/10_Portfolios_Prior_12_2_CSV.zip"
EXPECTED_COLS = ["Lo PRIOR"] + [f"PRIOR {i}" for i in range(2, 10)] + ["Hi PRIOR"]
START_YM = "192701"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_french_mom_deciles] {OUT} exists; use --force to rebuild.")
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

    print(f"[pull_french_mom_deciles] downloading {URL}")
    payload, status = fetch_zip(URL)
    print(f"[pull_french_mom_deciles] HTTP {status}, {len(payload)} bytes")
    raw = read_zip_member(payload, "10_Portfolios_Prior_12_2.csv")
    vintage_note(raw)
    cols, dates, rows = parse_monthly_section(raw, None)
    frame = build_frame(cols, dates, rows, EXPECTED_COLS, START_YM, "MOM_DECILES")
    atomic_write_parquet(frame, OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())

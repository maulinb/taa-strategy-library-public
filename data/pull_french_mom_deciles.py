#!/usr/bin/env python3
"""Build data/french_mom_deciles_monthly.parquet.

Kenneth French 10 portfolios formed on prior 12-2 return (momentum deciles),
value-weighted and equal-weighted monthly total returns.

Source (public, no credentials):
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/10_Portfolios_Prior_12_2_CSV.zip

This is not the Han, Zhou and Zhu (2016) six-month decile. French's file is
the twelve-month sort from t-12 through t-2, with no $5 price screen and no
exclusion of the smallest NYSE size decile. Those filters are in the paper
and are not in this file.

Format:
  - Index: month-start timestamps (YYYY-MM-01), name ''.
  - Columns: vw_d01..vw_d10 and ew_d01..ew_d10.
    d01 is Lo PRIOR (losers). d10 is Hi PRIOR (winners).
  - Values in percent, as published. Sentinels -99.99 and -999 are kept.

Run: python3 data/pull_french_mom_deciles.py [--force]
"""

from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "french_mom_deciles_monthly.parquet")
URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/10_Portfolios_Prior_12_2_CSV.zip"
FRENCH_COLS = [
    "Lo PRIOR",
    "PRIOR 2",
    "PRIOR 3",
    "PRIOR 4",
    "PRIOR 5",
    "PRIOR 6",
    "PRIOR 7",
    "PRIOR 8",
    "PRIOR 9",
    "Hi PRIOR",
]
START_YM = "192701"


def _rename(prefix: str) -> list[str]:
    return ["%s_d%02d" % (prefix, i) for i in range(1, 11)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print("[pull_french_mom_deciles] %s exists; nothing to do." % OUT)
        return 0

    sys.path.insert(0, HERE)
    import pandas as pd

    from pull_french_panels import (
        atomic_write_parquet,
        build_frame,
        fetch_zip,
        parse_monthly_section,
        read_zip_member,
        vintage_note,
    )

    print("[pull_french_mom_deciles] downloading %s" % URL)
    payload, status = fetch_zip(URL)
    print("[pull_french_mom_deciles] HTTP %s, %d bytes" % (status, len(payload)))
    text = read_zip_member(payload, ".csv")
    vintage_note(text)

    sections = (
        ("vw", "Value Weight Returns -- Monthly"),
        ("ew", "Average Equal Weighted Returns -- Monthly"),
    )
    frames = []
    for prefix, marker in sections:
        cols, dates, rows = parse_monthly_section(text, marker)
        frame = build_frame(cols, dates, rows, FRENCH_COLS, START_YM, prefix)
        frame.columns = _rename(prefix)
        frames.append(frame)
    panel = pd.concat(frames, axis=1)
    if not frames[0].index.equals(frames[1].index):
        raise RuntimeError("Equal-weight and value-weight momentum deciles have different dates.")
    atomic_write_parquet(panel, OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Daily LBMA gold fixes for the low-drawdown ``_ext_lbma`` modes.

The cache ``data/gold_lbma_daily.csv`` is a VENDORED, user-supplied file —
it is tracked in git and this builder does NOT download it. The FRED
LBMA series (GOLDAMGBD228NLBM) was deleted from FRED in Jan 2022
(including the API), and the LBMA portal needs an IBA licence + MyLBMA
sign-in, so there is no public endpoint that reproduces this exact
daily file:

- Source: https://www.goldprice.com/gold-price-history
  (daily LBMA fixes + Metals.dev, CC BY 4.0 — attribute
  https://goldprice.com/gold-price-history, as stated in the file's
  own trailing comment line). Maulin supplied the file Nov 25, 2026.
- Contents: ``date,close_usd_per_troy_oz``; 1968-04-01 → 2026-11-24;
  14,796 rows; daily LBMA fixes (business days + a few forward-filled
  weekend rows, which the trading-day alignment ignores).
- NOTE: this is a DAILY-fixes file, not FRED's old monthly-average
  series — the plan's monthly-average → month-end-returns conversion
  does not apply; month-end levels are sampled directly from the daily
  fixes and the returns-space splice at the GLD seam (2004-11-18) is
  unchanged. See ``taa_common/ext_splice.py`` (``load_lbma_daily`` /
  ``splice_gold_lbma_to_gld``).

Behaviour: if the file exists, verify it (columns, row count, date
range) and exit 0. If it is missing, FAIL LOUDLY naming the manual
step — never silently substitute another series (the datahub.io
gold-prices file is monthly, a different series, and must NOT be used
as a drop-in replacement).
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "gold_lbma_daily.csv")

MANUAL_STEP = (
    "data/gold_lbma_daily.csv is missing. Manual step: copy Maulin's "
    "supplied gold-price-history.csv (daily LBMA fixes, "
    "https://www.goldprice.com/gold-price-history) to "
    "data/gold_lbma_daily.csv and commit it. Do NOT substitute the "
    "datahub.io monthly gold-prices file — different frequency, "
    "different series."
)


def verify(path=OUT):
    """Return True iff the file parses and covers the expected span."""
    frame = pd.read_csv(path, comment="#", parse_dates=["date"])
    if list(frame.columns) != ["date", "close_usd_per_troy_oz"]:
        print(f"[pull_gold_lbma] unexpected columns: {list(frame.columns)}")
        return False
    if len(frame) < 14000:
        print(f"[pull_gold_lbma] too few rows: {len(frame)}")
        return False
    if frame["date"].min() > pd.Timestamp("1968-05-01"):
        print(f"[pull_gold_lbma] starts too late: {frame['date'].min()}")
        return False
    if frame["close_usd_per_troy_oz"].isna().any():
        print("[pull_gold_lbma] null prices present")
        return False
    print(f"[pull_gold_lbma] OK: {len(frame)} rows, {frame['date'].min().date()} -> {frame['date'].max().date()}")
    return True


def main():
    if not os.path.exists(OUT):
        print(f"[pull_gold_lbma] FAIL: {MANUAL_STEP}", file=sys.stderr)
        return 1
    return 0 if verify() else 1


if __name__ == "__main__":
    sys.exit(main())

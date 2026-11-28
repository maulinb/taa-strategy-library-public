#!/usr/bin/env python3
"""Build data/tnx_daily.csv: daily ^TNX (CBOE 10-Year Treasury Note yield) close.

Consumers: strategy_growthdef.py (Xiong 2026 growth/defensive timing;
rate-relief signal uses 21-day change in TNX). Read with
pd.read_csv(TNX_CSV, parse_dates=["Date"]).set_index("Date").sort_index().

SOURCE: Yahoo Finance ^TNX, start 2000-01-01. Raw close (yield in percent,
e.g. 4.25 = 4.25%); NOT adjusted (yields have no distributions).

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_tnx_daily.py            # no-op if CSV exists
    python3 data/pull_tnx_daily.py --force    # rebuild even if it exists

Idempotent: an existing non-empty tnx_daily.csv is left untouched unless
--force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tnx_daily.csv")
TICKER = "^TNX"
START = "2000-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_tnx_daily] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_tnx_daily] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=False, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        lvl0 = d.columns.get_level_values(0)
        if (lvl0 == "Close").any():
            d = d.xs("Close", axis=1, level=0)
        else:
            d = d.iloc[:, 0].to_frame()
    else:
        d = d[["Close"]] if "Close" in d.columns else d.iloc[:, [0]]
    d = d.rename(columns={d.columns[0]: TICKER})
    d.index.name = "Date"
    d = d.dropna()
    if d.empty:
        raise SystemExit("[pull_tnx_daily] download returned no rows (rate-limited?); not writing an empty cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(d, OUT)
    print(f"[pull_tnx_daily] wrote {OUT} ({len(d)} rows, {d.index[0].date()} -> {d.index[-1].date()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

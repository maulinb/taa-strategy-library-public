#!/usr/bin/env python3
"""Build data/GSPC_daily.csv: daily S&P 500 index closes (^GSPC, Yahoo).

Shared by the Scout-B Oct-27-2026 calendar builds (payday, preelection,
taxday): event studies on the S&P 500 index itself, 1950-01-03 to latest
close. Single column "GSPC", Date index, adjusted closes.

SOURCE: Yahoo Finance (public, no credentials).

Usage:
    python3 data/pull_gspc_daily.py            # no-op if csv exists
    python3 data/pull_gspc_daily.py --force    # rebuild even if exists

Idempotent: an existing non-empty csv is left untouched unless --force
is passed. Fails loudly (no empty file) if the download is empty.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "GSPC_daily.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_gspc_daily] {OUT} exists, skipping.")
        return

    import pandas as pd
    import yfinance as yf

    df = yf.download("^GSPC", start="1950-01-01", progress=False, auto_adjust=True)
    if df is None or df.empty:
        raise RuntimeError("[pull_gspc_daily] yfinance returned no ^GSPC data.")
    if "Close" in df.columns:
        s = df["Close"]
    else:
        s = df.iloc[:, 0]
    # yfinance >= 0.2.40 returns MultiIndex columns, so df["Close"] is a
    # one-column DataFrame, not a Series; flatten before renaming.
    if isinstance(s, pd.DataFrame):
        s = s.iloc[:, 0]
    s = s.rename("GSPC")
    s.index.name = "Date"
    s = s.dropna()
    if s.empty:
        raise RuntimeError("[pull_gspc_daily] ^GSPC series empty after cleaning.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(s, OUT)
    print(f"[pull_gspc_daily] wrote {OUT}: {len(s)} rows, {s.index.min().date()} -> {s.index.max().date()}.")


if __name__ == "__main__":
    main()

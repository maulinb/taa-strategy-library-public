#!/usr/bin/env python3
"""Build data/bil_cache.csv: daily BIL (SPDR Bloomberg 1-3 Month T-Bill ETF) close.

Consumers: strategy_flexshort.py (gated modes park in 100% BIL when the
stress gate is off). Read with
pd.read_csv(BIL_CACHE, index_col=0, parse_dates=True).iloc[:, 0].

SOURCE: Yahoo Finance BIL, start 2007-01-01 (BIL inception 2007-05-25;
pre-inception rows simply absent). Adjusted close (auto_adjust=True) so
distributions are total-return.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_bil_cache.py            # no-op if CSV exists
    python3 data/pull_bil_cache.py --force    # rebuild even if it exists

Idempotent: an existing non-empty bil_cache.csv is left untouched unless
--force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "bil_cache.csv")
TICKER = "BIL"
START = "2007-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_bil_cache] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_bil_cache] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        lvl0 = d.columns.get_level_values(0)
        if (lvl0 == "Close").any():
            px = d.xs("Close", axis=1, level=0)
        else:
            px = d["Close"]
        if isinstance(px, pd.DataFrame):
            px = px.iloc[:, 0]
    else:
        px = d["Close"]
    px = px.astype(float).dropna()
    px.index = pd.to_datetime(px.index)
    px.name = TICKER
    if px.empty:
        raise SystemExit("[pull_bil_cache] download returned no rows (rate-limited?); not writing an empty cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(px.to_frame(), OUT)
    print(f"[pull_bil_cache] wrote {OUT} ({len(px)} rows, {px.index[0].date()} -> {px.index[-1].date()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

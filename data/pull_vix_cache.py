#!/usr/bin/env python3
"""Build data/vix_cache.csv: daily ^VIX close (single column "^VIX").

Consumers: strategy_adapmom.py (_get_vix) and strategy_adaptivemom.py. Both
read it with pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
and, when the file is missing, fall back to yfinance and rewrite the cache
via vix.to_csv(VIX_CACHE, header=True) — i.e. the same recipe this builder
uses. The rebuilt file is a superset in time (1990->) of the committed cache
(which started 2007-04-30, the date of the first strategy run that wrote it);
consumers reindex to their own calendar and ffill, so the longer history is
safe.

SOURCE: Yahoo Finance ^VIX, start 1990-01-01 (VIX inception), daily close
(auto_adjust irrelevant for an index; no splits).

DATA-VINTAGE CAVEAT: the modern VIX series is the CBOE's current
methodology; the pre-2003 values are the old VXO-based backcast. The
strategies use VIX only as a crisis/calm gate (VIX > 30 crisis, < 25 calm),
not as a tradeable return series.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_vix_cache.py            # no-op if CSV exists
    python3 data/pull_vix_cache.py --force    # rebuild even if it exists

Idempotent: an existing non-empty vix_cache.csv is left untouched unless
--force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vix_cache.csv")
TICKER = "^VIX"
START = "1990-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_vix_cache] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_vix_cache] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        lvl0 = d.columns.get_level_values(0)
        vix = d.xs("Close", axis=1, level=0) if (lvl0 == "Close").any() else d["Close"]
        if isinstance(vix, pd.DataFrame):
            vix = vix.iloc[:, 0]
    else:
        vix = d["Close"]
    vix = vix.astype(float).dropna()
    vix.index = pd.to_datetime(vix.index).tz_localize(None)
    vix = vix.sort_index()
    if vix.empty:
        raise RuntimeError(
            "[pull_vix_cache] Yahoo download returned no ^VIX data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_vix_cache.py --force"
        )

    vix.index.name = "Date"  # header line becomes "Date,^VIX"
    from atomic_io import atomic_write_csv

    atomic_write_csv(vix.rename(TICKER), OUT, header=True, date_format="%Y-%m-%d")
    print(f"[pull_vix_cache] wrote {OUT}: {len(vix)} obs, {vix.index[0].date()} -> {vix.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

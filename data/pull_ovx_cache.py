#!/usr/bin/env python3
"""Build data/ovx_cache.csv: daily ^OVX (CBOE Crude Oil Volatility Index) close.

Consumer: strategy_ixtsm.py (Xu, Li, Singh & Park 2025, I-XTSM). The paper
uses past OVX changes as a NEGATIVE predictor for equity time-series
momentum: only go long when past stock returns are positive AND past OVX
changes are negative.

Read by consumers as:
    pd.read_csv(OVX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
If the file is missing, consumers fail LOUDLY naming this script (no silent
fallback to an unrelated volatility series).

SOURCE: Yahoo Finance ^OVX, start 2007-05-10 (series inception), daily close
(auto_adjust irrelevant for an index; no splits).

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_ovx_cache.py            # no-op if CSV exists
    python3 data/pull_ovx_cache.py --force    # rebuild even if it exists

Idempotent: an existing non-empty ovx_cache.csv is left untouched unless
--force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "ovx_cache.csv")
TICKER = "^OVX"
START = "2007-05-10"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_ovx_cache] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_ovx_cache] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        lvl0 = d.columns.get_level_values(0)
        ovx = d.xs("Close", axis=1, level=0) if (lvl0 == "Close").any() else d["Close"]
        ovx = ovx.iloc[:, 0] if isinstance(ovx, pd.DataFrame) else ovx
    else:
        ovx = d["Close"]
    ovx = ovx.dropna()
    ovx.name = "^OVX"
    if ovx.empty:
        raise SystemExit("[pull_ovx_cache] download returned no rows (rate-limited?); not writing an empty cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(ovx.to_frame(), OUT)
    print(f"[pull_ovx_cache] wrote {OUT} ({ovx.index.min().date()} -> {ovx.index.max().date()}, {len(ovx)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

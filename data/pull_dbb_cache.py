#!/usr/bin/env python3
"""Build data/dbb_cache.csv: daily DBB (Invesco DB Base Metals Fund) close.

Consumer: strategy_ixtsm.py (Xu, Li, Singh & Park 2025, I-XTSM) "metals"
mode. The paper documents that the I-XTSM strategy's profitability is
driven by the predictive power of industrial metal assets' past signals;
the "metals" mode requires a long-only, tradeable industrial-metals proxy
and uses DBB's past return as the cross-asset gate.

Read by consumers as:
    pd.read_csv(DBB_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
If the file is missing, consumers fail LOUDLY naming this script (no silent
substitution with a broad-commodities proxy).

SOURCE: Yahoo Finance DBB, start 2007-01-05 (fund inception), daily
adjusted close (auto_adjust=True so the series is total-return comparable
with the repo's other price caches).

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_dbb_cache.py            # no-op if CSV exists
    python3 data/pull_dbb_cache.py --force    # rebuild even if it exists

Idempotent: an existing non-empty dbb_cache.csv is left untouched unless
--force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "dbb_cache.csv")
TICKER = "DBB"
START = "2007-01-05"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_dbb_cache] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_dbb_cache] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        lvl0 = d.columns.get_level_values(0)
        dbb = d.xs("Close", axis=1, level=0) if (lvl0 == "Close").any() else d["Close"]
        dbb = dbb.iloc[:, 0] if isinstance(dbb, pd.DataFrame) else dbb
    else:
        dbb = d["Close"]
    dbb = dbb.dropna()
    dbb.name = "DBB"
    if dbb.empty:
        raise SystemExit("[pull_dbb_cache] download returned no rows (rate-limited?); not writing an empty cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(dbb.to_frame(), OUT)
    print(f"[pull_dbb_cache] wrote {OUT} ({dbb.index.min().date()} -> {dbb.index.max().date()}, {len(dbb)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

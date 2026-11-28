#!/usr/bin/env python3
"""Build data/vixterm_cache.csv: daily VIX-ETN prices (long-vol sleeve source).

Consumer: strategy_vixterm.py (vixterm_longvol mode) reads the VIXM
column for the long-volatility sleeve price series.

Columns: Date, VXX, VIXM (dividend/split-adjusted daily closes).

COVERAGE CAVEAT: Yahoo's VXX series only starts 2018-01-25 (the
pre-2018 VXX ETN series was renamed/delisted around the Feb-2018 vol
blowup; VXXB is delisted). Because of this gap the strategy's term
SLOPE does NOT use the VXX/VIXM ratio — it uses ^VIX3M vs ^VIX
(data/vix3m_cache.csv). This file exists only so the longvol mode has
a tradable mid-curve vol price (VIXM, from 2011-01-04).

SOURCE: Yahoo Finance via yfinance (public; no key). auto_adjust=True
so reverse splits are corrected.

Usage:
    python3 data/pull_vixterm_cache.py            # no-op if CSV exists
    python3 data/pull_vixterm_cache.py --force   # rebuild even if it exists

Idempotent: an existing non-empty vixterm_cache.csv is left untouched
unless --force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vixterm_cache.csv")
TICKERS = ["VXX", "VIXM"]
START = "2009-01-01"


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(
            f"[pull_vixterm_cache] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError(
            "[pull_vixterm_cache] yfinance is not installed (pip install yfinance), cannot fetch ETN prices."
        ) from e

    print(f"[pull_vixterm_cache] downloading {TICKERS} from Yahoo (start={START}, adjusted) ...", flush=True)
    d = yf.download(TICKERS, start=START, auto_adjust=True, progress=False)
    closes = d["Close"] if "Close" in d else d
    if isinstance(closes.columns, pd.MultiIndex):
        closes.columns = closes.columns.get_level_values(-1)
    out = pd.DataFrame({"VXX": closes["VXX"], "VIXM": closes["VIXM"]}).sort_index()
    out.index.name = "Date"
    if out.dropna(how="all").empty:
        raise SystemExit("[pull_vixterm_cache] download returned no rows (rate-limited?); not writing an empty cache.")
    # Refuse header-only / all-NaN columns (would clobber a good cache).
    empty_cols = [c for c in out.columns if out[c].dropna().empty]
    if empty_cols:
        raise SystemExit(f"[pull_vixterm_cache] no data for {empty_cols}; not writing a partial/header-only cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    print(f"[pull_vixterm_cache] wrote {OUT}: {out.shape[0]} rows, {out.index[0].date()} -> {out.index[-1].date()}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    main(force=args.force)

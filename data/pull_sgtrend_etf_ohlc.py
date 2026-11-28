#!/usr/bin/env python3
"""Pull daily OHLC (split/dividend-adjusted) for the SG Trend ETF basket.

Writes data/sgtrend_etf_ohlc.parquet with a (field, ticker) MultiIndex
column layout: Open/High/Low/Close/Adj Close/Volume per ETF.

Basket (liquid ETF proxies for the SG Trend Indicator's four futures
asset classes):
  - Equities:    SPY (US large-cap), EFA (intl developed), EEM (emerging)
  - Bonds:       TLT (long Treasuries), IEF (intermediate Treasuries),
                 LQD (investment-grade credit)
  - Commodities: GLD (gold), USO (WTI crude), DBC (broad commodities)
  - FX:          FXE (euro), FXY (yen), UUP (US dollar index)

Inceptions differ (EFA 2001, TLT/IEF/LQD 2002, EEM 2003, GLD 2004,
FXE 2005, USO/DBC 2006, FXY/UUP/DBA 2007); the parquet simply carries
NaN before inception. Registered in data/ensure_cache.py so
strategy_sgtrend.py regenerates it on demand.

Update semantics (Oct 16, 2026): if the parquet already exists, only the
missing tail is downloaded and appended (top-up to the present day) —
no full rebuild. Pass --force for a full rebuild from 1993.
"""

import argparse
import os
import sys

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sgtrend_etf_ohlc.parquet")

TICKERS = ["SPY", "EFA", "EEM", "TLT", "IEF", "LQD", "GLD", "USO", "DBC", "FXE", "FXY", "UUP"]
START = "1993-01-01"


def _download(start=START):
    """Download + normalize; returns DataFrame or None."""
    px = yf.download(TICKERS, start=start, auto_adjust=False, progress=False)
    if px is None or getattr(px, "empty", True):
        return None
    # yfinance: columns (field, ticker) when multiple tickers
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.swaplevel(0, 1)
        px = px.sort_index(axis=1)
    # After swaplevel, columns are (ticker, field)
    lvl = px.columns.get_level_values(0) if isinstance(px.columns, pd.MultiIndex) else px.columns
    missing = [t for t in TICKERS if t not in set(lvl)]
    if missing:
        return None
    if isinstance(px.columns, pd.MultiIndex):
        closes = px.xs("Close", axis=1, level=1)
        empty_t = [t for t in TICKERS if t not in closes.columns or closes[t].dropna().empty]
        if empty_t:
            return None
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    start = (last - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    new = _download(start=start)
    if new is None or new.empty:
        print(f"[pull_sgtrend_etf_ohlc] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_sgtrend_etf_ohlc] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="full rebuild from 1993 even if the parquet exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    print("Downloading SG Trend ETF OHLC via yfinance...", flush=True)
    px = _download()
    if px is None or px.empty:
        raise SystemExit("[pull_sgtrend_etf_ohlc] download returned no rows; not writing an empty parquet.")
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    print(f"Wrote {OUT} {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")


if __name__ == "__main__":
    main()

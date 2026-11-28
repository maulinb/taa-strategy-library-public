#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builder for data/nordea_cache.parquet (registered in ensure_cache.py).

Downloads daily Yahoo adjusted closes for the Nordea TAA strategy's ETF
set (SPY/TLT/IEF/BIL/SHY/HYG), resamples to month-end (last tradable
day), and stores them alongside the needed FRED monthly series
(DGS10, DGS2, BAMLH0A0HYM2), month-end aligned and forward-filled
(PIT-safe: a missing FRED month reuses the last published value).

The in-progress calendar month is dropped: the strategy is monthly with
month-end signals, so only completed months enter the cache.

Columns: px_<TICKER>, fred_<SERIES>. Index: month-end dates.
"""

import os

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "nordea_cache.parquet")
FRED_CSV = os.path.join(HERE, "fred_cache.csv")

TICKERS = ["SPY", "TLT", "IEF", "BIL", "SHY", "HYG"]
FRED_SERIES = ["DGS10", "DGS2", "BAMLH0A0HYM2"]


def main():
    print(f"pull_nordea_prices: downloading daily adjusted closes for {TICKERS} from Yahoo ...", flush=True)
    d = yf.download(TICKERS, start="1990-01-01", auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        close = d["Close"]
    else:
        close = d[["Close"]]
        close.columns = TICKERS
    close = close[[t for t in TICKERS if t in close.columns]]
    if close.empty:
        raise IOError(f"Yahoo download returned no data for {TICKERS}; cannot build nordea_cache.parquet")
    missing = [t for t in TICKERS if t not in close.columns or close[t].dropna().empty]
    if missing:
        raise IOError(f"Yahoo download returned no data for {missing}; cannot build nordea_cache.parquet")

    # drop the in-progress month: keep only fully completed months
    last_daily = close.index.max()
    if last_daily < (last_daily + pd.offsets.MonthEnd(0)):
        month_end = last_daily + pd.offsets.MonthEnd(0)
        close = close[close.index < month_end.replace(day=1)]
        print(f"  dropping in-progress month (last daily bar {last_daily.date()})")

    m = close.resample("ME").last()
    out = pd.DataFrame(index=m.index)
    for t in TICKERS:
        out[f"px_{t}"] = m[t]

    fred = pd.read_csv(FRED_CSV, index_col=0, parse_dates=True)
    for s in FRED_SERIES:
        if s not in fred.columns:
            raise IOError(f"FRED series {s} missing from {FRED_CSV}; cannot build nordea_cache.parquet")
        fs = fred[s].ffill()
        fs.index = fs.index + pd.offsets.MonthEnd(0)
        out[f"fred_{s}"] = fs.reindex(out.index)
        if out[f"fred_{s}"].isna().all():
            raise IOError(f"FRED series {s} is all-NaN after alignment; cannot build nordea_cache.parquet")

    if out.empty:
        raise SystemExit("[pull_nordea_prices] empty panel; not writing cache.")
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(out, OUT)
    print(f"pull_nordea_prices: wrote {OUT}: shape={out.shape}, {out.index.min().date()} -> {out.index.max().date()}")


if __name__ == "__main__":
    main()

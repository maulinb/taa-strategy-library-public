#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builder for data/mag7breadth_extra_daily.csv (registered in ensure_cache.py).

Downloads daily Yahoo adjusted closes for TSM / ASML / BABA — the
non-S&P-500 names the Mag7 Breadth Gate and Chip Momentum Rotation
strategies need (they are in neither data/sp500_prices.parquet nor
data/taa_prices.csv) — and stores them as a Date-indexed CSV.

Columns: ASML, BABA, TSM (alphabetical, as written by pandas).
Index: trading dates, 2019-01-02 -> latest close. No NaNs: any row
with a missing close is dropped rather than forward-filled, so a
partial download fails loudly instead of silently shortening a
name's history.

Pinned 2026-11-22 by the daily research sweep (yfinance,
2019-01-02 -> 2026-11-20). A rebuild re-fetches the same series;
adjusted closes for past dates are stable barring later corporate
actions, so the validated Chip Momentum figures (panel to
2026-10-09) reproduce on a rebuilt file.
"""

import os

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "mag7breadth_extra_daily.csv")
TICKERS = ["ASML", "BABA", "TSM"]


def main():
    print(f"pull_mag7breadth_extra: downloading daily adjusted closes for {TICKERS} from Yahoo ...", flush=True)
    d = yf.download(TICKERS, start="2019-01-02", auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        close = d["Close"]
    else:
        close = d[["Close"]]
        close.columns = TICKERS
    close = close[[t for t in TICKERS if t in close.columns]]
    if close.empty:
        raise IOError(f"Yahoo download returned no data for {TICKERS}; cannot build mag7breadth_extra_daily.csv")
    missing = [t for t in TICKERS if t not in close.columns or close[t].dropna().empty]
    if missing:
        raise IOError(f"Yahoo download returned no data for {missing}; cannot build mag7breadth_extra_daily.csv")
    close = close.dropna(how="any").sort_index()
    close.index.name = "Date"
    tmp = OUT + ".tmp"
    close.to_csv(tmp)
    os.replace(tmp, OUT)
    print(
        f"pull_mag7breadth_extra: wrote {OUT} "
        f"({len(close)} rows, {close.index.min().date()} -> {close.index.max().date()})",
        flush=True,
    )


if __name__ == "__main__":
    main()

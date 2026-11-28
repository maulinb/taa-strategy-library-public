#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/soxlsoxs_cache.csv for strategy_soxlsoxspair.py.

Daily adjusted-close panel:
  - SOXL (Direxion Daily Semiconductor Bull 3X Shares)
  - SOXS (Direxion Daily Semiconductor Bear 3X Shares)
  - ^VIX (CBOE Volatility Index, close) -- the VIX gate input.

Sources: yfinance only (all tickers liquid).
Run: python3 data/pull_soxlsoxs.py
"""

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "soxlsoxs_cache.csv")

TICKERS = ["SOXL", "SOXS", "^VIX"]
RENAME = {"^VIX": "VIX"}
START = "2010-01-01"


def main():
    import yfinance as yf

    print("pulling SOXL / SOXS / ^VIX ...", flush=True)
    px = yf.download(TICKERS, start=START, auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    out = pd.DataFrame(index=px.index)
    for t in TICKERS:
        s = px[t] if t in px.columns else px.iloc[:, 0]
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        out[RENAME.get(t, t)] = s
    out = out.sort_index().dropna(how="all")
    want = [RENAME.get(t, t) for t in TICKERS]
    empty = [c for c in want if c not in out.columns or out[c].dropna().empty]
    if empty or out.empty:
        # A partial/empty cache is treated as complete by ensure_cache;
        # leave any prior good file intact and fail loudly.
        raise SystemExit(f"pull_soxlsoxs: no data for {empty or ['(all)']}; not writing a partial/empty cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    print(f"wrote {OUT}: {out.shape}, {out.index[0].date()} -> {out.index[-1].date()}")


if __name__ == "__main__":
    main()

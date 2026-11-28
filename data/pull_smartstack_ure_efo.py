#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builder for data/smartstack_ure_efo_daily.csv.

Downloads daily adjusted closes for the two 2x leveraged ETFs used by the
SmartStack overlay ladder (BestFolio, 2026):

  - URE : ProShares Ultra Real Estate (2x daily REITs, inception 2008-06)
  - EFO : ProShares Ultra MSCI EAFE (2x daily EAFE, inception 2007-10)

The main shared price cache (data/taa_prices.csv) does not carry these two
tickers, so the SmartStack sandbox strategy pulls them once via this builder
and registers the cache in data/ensure_cache.py.

Contract: writes data/smartstack_ure_efo_daily.csv (Date index, URE/EFO
adjusted-close columns) next to itself. Fails loudly (nonzero exit) when
Yahoo returns no data so ensure_cache never produces a silently-empty cache.

Usage: python3 data/pull_smartstack_ure_efo.py
"""

import os
import sys

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "smartstack_ure_efo_daily.csv")
TICKERS = ["URE", "EFO"]


def main() -> None:
    print("[pull_smartstack_ure_efo] downloading URE, EFO from Yahoo ...", flush=True)
    df = yf.download(
        TICKERS,
        start="2000-01-01",
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    if df is None or df.empty:
        print("[pull_smartstack_ure_efo] ERROR: yfinance returned no data", file=sys.stderr)
        sys.exit(1)
    closes = df["Close"] if isinstance(df.columns, pd.MultiIndex) else df
    closes = closes.reindex(columns=TICKERS)
    for t in TICKERS:
        n = int(closes[t].dropna().shape[0])
        if n < 20:
            print(f"[pull_smartstack_ure_efo] ERROR: {t} has only {n} rows", file=sys.stderr)
            sys.exit(1)
        print(
            f"[pull_smartstack_ure_efo] {t}: "
            f"{closes[t].dropna().index.min().date()} -> "
            f"{closes[t].dropna().index.max().date()} ({n} rows)"
        )
    closes.index = pd.to_datetime(closes.index)
    closes.index.name = "Date"
    tmp = OUT + ".tmp"
    closes.to_csv(tmp)
    # Strict verify before replacing the live file.
    check = pd.read_csv(tmp, index_col=0, parse_dates=True)
    assert check.shape[1] == 2 and len(check) > 0
    os.replace(tmp, OUT)
    print(f"[pull_smartstack_ure_efo] wrote {OUT}")


if __name__ == "__main__":
    main()

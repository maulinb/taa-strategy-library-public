#!/usr/bin/env python3
"""Download the eight-ETF BCZ validation panel from Yahoo Finance.

This intentionally avoids rebuilding the library-wide TAA union cache.
Prices are Yahoo adjusted closes (total-return adjusted), from 2006 onward.
"""
from pathlib import Path

import pandas as pd
import yfinance as yf

TICKERS = ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]
START = "2006-01-01"
OUT = Path(__file__).with_name("wassdro_bcz_prices.csv")


def main():
    data = yf.download(
        TICKERS, start=START, auto_adjust=True, progress=False,
        threads=True, group_by="column",
    )
    if data.empty:
        raise RuntimeError("Yahoo Finance returned no BCZ price data")
    close = data["Close"] if isinstance(data.columns, pd.MultiIndex) else data[["Close"]]
    if isinstance(close, pd.Series):
        close = close.to_frame()
    close = close.reindex(columns=TICKERS).dropna(how="all").sort_index()
    missing = [ticker for ticker in TICKERS if ticker not in close or close[ticker].notna().sum() == 0]
    if missing:
        raise RuntimeError(f"Missing Yahoo adjusted-close series: {missing}")
    close.index = pd.to_datetime(close.index).tz_localize(None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    close.to_csv(OUT, index_label="Date")
    print(f"Wrote {OUT}: {len(close):,} rows, {close.index.min().date()} -> {close.index.max().date()}")
    print("First valid date by asset:")
    print(close.apply(lambda col: col.first_valid_index()).to_string())


if __name__ == "__main__":
    main()

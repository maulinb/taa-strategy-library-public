#!/usr/bin/env python3
"""Download an independent US-sector ETF panel for BCZ robustness validation."""

import time
from pathlib import Path

import pandas as pd
import yfinance as yf

TICKERS = [
    "XLK", "XLF", "XLI", "XLP", "XLY", "XLU", "XLV", "XLE", "XLB",
    "SPY", "SHY",
]
START = "2002-01-01"
OUT = Path(__file__).with_name("wassdro_bcz_sector_prices.csv")


def _download_one(ticker: str) -> pd.Series:
    last_error = None
    for attempt in range(3):
        try:
            data = yf.download(
                ticker, start=START, auto_adjust=True, progress=False, threads=False
            )
            if not data.empty and "Close" in data:
                close = data["Close"]
                if isinstance(close, pd.DataFrame):
                    close = close.iloc[:, 0]
                close = close.dropna()
                if not close.empty:
                    close.name = ticker
                    return close
            last_error = RuntimeError(f"Yahoo returned no adjusted closes for {ticker}")
        except Exception as exc:
            last_error = exc
        if attempt < 2:
            time.sleep(2**attempt)
    raise RuntimeError(f"Unable to download {ticker} after 3 attempts: {last_error}")


def main():
    frames = []
    for ticker in TICKERS:
        print(f"Downloading {ticker} ...", flush=True)
        frames.append(_download_one(ticker))
    close = pd.concat(frames, axis=1).reindex(columns=TICKERS).sort_index()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    close.to_csv(OUT, index_label="Date")
    print(
        f"Wrote {OUT}: {len(close):,} rows, "
        f"{close.index.min().date()} -> {close.index.max().date()}"
    )


if __name__ == "__main__":
    main()

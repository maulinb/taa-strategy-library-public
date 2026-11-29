#!/usr/bin/env python3
"""Build the daily S&P 500 index close history required by SSRN 5511318.

The paper's first five-year training window starts in January 1966. The
December 31, 1964 close is retained so January 1965 daily/monthly returns can
be formed without look-ahead. Yahoo's ^GSPC Close is a price index (not a
dividend-adjusted total-return series), matching the index-level input used
by the research reconstruction.
"""

from __future__ import annotations

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
OUT = os.path.join(HERE, "ssrn_5511318_sp500_daily.parquet")
START = "1964-12-30"
END = "2024-01-01"


def main():
    import yfinance as yf

    raw = yf.download(
        "^GSPC", start=START, end=END, auto_adjust=False, progress=False, threads=False
    )
    if raw.empty or "Close" not in raw:
        raise RuntimeError("Yahoo Finance returned no daily ^GSPC Close data.")
    close = raw["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close.index = pd.to_datetime(close.index).tz_localize(None)
    frame = pd.DataFrame({"SP500": pd.to_numeric(close, errors="coerce")}).dropna()
    frame = frame.loc[START:"2023-12-31"].sort_index()
    if frame.empty or pd.Timestamp("1964-12-31") not in frame.index:
        raise RuntimeError(
            "Downloaded S&P 500 history lacks the exact 1964-12-31 anchor close."
        )
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(frame, OUT)
    print(
        f"[pull_ssrn_5511318_sp500_daily] wrote {OUT}: "
        f"{len(frame)} rows {frame.index[0].date()}..{frame.index[-1].date()}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

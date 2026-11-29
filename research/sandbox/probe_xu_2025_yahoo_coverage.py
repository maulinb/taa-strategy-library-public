#!/usr/bin/env python3
"""Non-blocking probe of Yahoo's available history for I-XTSM source tickers."""

from __future__ import annotations

import yfinance as yf


def main() -> int:
    tickers = ("^SPGSIN", "^SPGSINP", "^SPGSINTR", "SPGSIN", "^GSPC", "SPY")
    for ticker in tickers:
        try:
            data = yf.download(
                ticker,
                start="1970-01-01",
                auto_adjust=False,
                progress=False,
                threads=False,
            )
            if data is None or data.empty:
                print(f"{ticker}: NO DATA RETURNED")
                continue
            index = data.index
            print(
                f"{ticker}: {index.min().date()} -> {index.max().date()} "
                f"({len(data)} daily rows)"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"{ticker}: probe unavailable ({type(exc).__name__}: {exc})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

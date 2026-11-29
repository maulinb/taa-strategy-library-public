#!/usr/bin/env python3
"""Download adjusted daily OHLC for the live-ETF Olympus universe.

Output: data/olympus_ohlc.parquet with (ticker, field) columns.
Uses actual ETF history only; no synthetic pre-inception proxy chain.
"""
import argparse
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "olympus_ohlc.parquet"
TICKERS = ["TQQQ", "AVUV", "AVDV", "KMLM", "GLD", "IEF", "QQQ"]
FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def download(start="2018-01-01"):
    raw = yf.download(TICKERS, start=start, auto_adjust=True, progress=False, group_by="ticker")
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo returned no Olympus OHLC data.")
    if not isinstance(raw.columns, pd.MultiIndex):
        raise RuntimeError("Expected multi-ticker OHLC response.")
    raw.columns = raw.columns.set_names(["ticker", "field"])
    missing = [t for t in TICKERS if t not in raw.columns.get_level_values(0)]
    if missing:
        raise RuntimeError(f"Missing tickers from OHLC response: {missing}")
    raw = raw.reindex(columns=pd.MultiIndex.from_product([TICKERS, FIELDS]))
    raw.index = pd.to_datetime(raw.index).tz_localize(None)
    raw.index.name = "date"
    return raw.sort_index()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2018-01-01")
    args = parser.parse_args()
    data = download(args.start)
    if data.empty or data.isna().all(axis=None):
        raise RuntimeError("Olympus OHLC download is empty/all-NaN.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data.to_parquet(OUT)
    print(f"Wrote {OUT}: {data.shape}, {data.index.min().date()} -> {data.index.max().date()}")


if __name__ == "__main__":
    main()

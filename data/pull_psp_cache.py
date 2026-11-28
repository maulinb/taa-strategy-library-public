#!/usr/bin/env python3
"""Rebuild data/psp_daily.csv: daily adjusted closes for PSP (Invesco
Global Listed Private Equity ETF, inception 2006-10-24).

Consumer: research/sandbox/sandbox_strategy_matfcma.py (MATF
private-equity premium factor proxy, Sepp/Hansen/Kastenholz 2026
labeled reconstruction). PSP is not part of the shared
data/taa_prices.csv panel, hence this single-ticker cache.

Source: Yahoo Finance via yfinance, auto-adjusted closes (the repo
convention is Yahoo adjusted closes). Layout: Date (YYYY-MM-DD),
Close; sorted ascending, no duplicates, business days only.

Idempotent: an existing non-empty file is left untouched unless
--force. Loud failure if the pull returns no usable data (no silent
substitute ticker or source).

Usage:
    python3 data/pull_psp_cache.py           # no-op if cache exists
    python3 data/pull_psp_cache.py --force   # rebuild
"""

import argparse
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "psp_daily.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"exists, skipping: {OUT}")
        return
    import yfinance as yf

    df = yf.download("PSP", period="max", auto_adjust=True, progress=False)
    if df is None or len(df) == 0:
        raise RuntimeError("yfinance returned no data for PSP")
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    out = close.rename("Close").reset_index()
    out.columns = ["Date", "Close"]
    out["Date"] = pd.to_datetime(out["Date"]).dt.tz_localize(None)
    out = out.dropna().drop_duplicates("Date").sort_values("Date").reset_index(drop=True)
    if len(out) < 1000:
        raise RuntimeError(f"PSP pull suspiciously short: {len(out)} rows")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False, date_format="%Y-%m-%d")
    print(f"wrote {OUT}: {len(out)} rows, {out['Date'].iloc[0].date()} -> {out['Date'].iloc[-1].date()}")


if __name__ == "__main__":
    main()

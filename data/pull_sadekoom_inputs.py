#!/usr/bin/env python3
"""Build data/sadekoom_inputs.csv: daily Yahoo adjusted closes for the
short-term-corporate leg of the Sadek SPY Band Timer + Out-of-Market
(BestFolio, Nov 2026 batch).

Columns: Date, VFSTX, IGSB.
  - VFSTX (Vanguard Short-Term Investment-Grade, mutual fund,
    inception 1982-10-31) is the stand-in BestFolio names for IGSB
    before 2007-01-11 ("IGSB: VFSTX before Jan 11, 2007").
  - IGSB (iShares 1-5 Year Investment Grade Corporate Bond ETF,
    inception 2007-01-11) is the live fund thereafter.

SOURCE: Yahoo Finance (public, no credentials; yfinance, auto_adjust=True
= total-return closes, matching data/taa_prices.csv).

Usage:
    python3 data/pull_sadekoom_inputs.py            # no-op if csv exists
    python3 data/pull_sadekoom_inputs.py --force    # rebuild even if exists

Idempotent: an existing non-empty csv is left untouched unless --force
is passed. Fails loudly (no empty file) if a download is empty.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sadekoom_inputs.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_sadekoom_inputs] {OUT} exists, skipping.")
        return

    import pandas as pd
    import yfinance as yf

    frames = {}
    for t in ("VFSTX", "IGSB"):
        df = yf.download(t, start="1980-01-01", progress=False, auto_adjust=True)
        if df is None or df.empty:
            raise RuntimeError(f"[pull_sadekoom_inputs] yfinance returned no {t} data.")
        if "Close" in df.columns:
            s = df["Close"]
        else:
            s = df.iloc[:, 0]
        if isinstance(s, pd.DataFrame):  # yfinance >=1.7 MultiIndex columns
            s = s.iloc[:, 0]
        s = s.rename(t).dropna()
        if s.empty:
            raise RuntimeError(f"[pull_sadekoom_inputs] {t} series empty after cleaning.")
        frames[t] = s
        print(f"[pull_sadekoom_inputs] {t}: {len(s)} rows, {s.index.min().date()} -> {s.index.max().date()}.")
    out = pd.DataFrame(frames).sort_index()
    out.index.name = "Date"
    tmp = OUT + ".tmp"
    out.to_csv(tmp)
    os.replace(tmp, OUT)
    print(f"[pull_sadekoom_inputs] wrote {OUT}: {len(out)} rows, {out.index.min().date()} -> {out.index.max().date()}.")


if __name__ == "__main__":
    main()

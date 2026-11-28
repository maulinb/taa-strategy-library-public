#!/usr/bin/env python3
"""Build research/sandbox/data/modernfamily_members_daily.csv: daily
adjusted closes for the two MarketGauge Modern Family members that
are NOT in the repo panel (data/taa_prices.csv): KRE and IBB.

Consumer: research/sandbox/sandbox_strategy_modernfamily.py. Read
with pd.read_csv(..., index_col=0, parse_dates=True).

SOURCE: Yahoo Finance, adjusted close (auto_adjust=True) so
distributions/splits are total-return, matching the panel's
convention. KRE inception 2006-06-21 (first trade 2006-06-22); IBB
inception 2001-02-05. Pre-inception rows are simply absent.

No credentials needed (Yahoo is public).

Usage:
    python3 research/sandbox/pull_modernfamily_members.py
    python3 research/sandbox/pull_modernfamily_members.py --force

Idempotent: an existing non-empty CSV is left untouched unless
--force is passed.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "modernfamily_members_daily.csv")
TICKERS = ["KRE", "IBB"]
START = "2000-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_modernfamily_members] {OUT} exists "
            f"({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd
    import yfinance as yf

    cols = {}
    for t in TICKERS:
        h = yf.Ticker(t).history(start=START, auto_adjust=True)
        if h.empty:
            raise RuntimeError(f"Yahoo returned no history for {t}")
        s = h["Close"].copy()
        s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
        cols[t] = s
    df = pd.DataFrame(cols).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    df.to_csv(OUT)
    for t in TICKERS:
        s = df[t].dropna()
        print(f"[pull_modernfamily_members] {t}: {s.index.min().date()} -> {s.index.max().date()} ({len(s)} rows)")
    print(f"[pull_modernfamily_members] wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

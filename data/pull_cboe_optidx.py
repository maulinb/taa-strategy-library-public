#!/usr/bin/env python3
"""Download CBOE options-strategy index daily total-return histories.

Source: CBOE public CDN (no auth):
    https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{T}_History.csv
Writes data/cboe_optidx_cache.csv (Date index, one column per index).

Registered in data/ensure_cache.py as "cboe_optidx_cache.csv".
"""

import csv
import io
import os
import urllib.request
from datetime import datetime

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cboe_optidx_cache.csv")

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
}
BASE = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"

# CBOE strategy indexes pulled (all verified fetchable 2026-10-12).
TICKERS = [
    "BXM",  # S&P 500 BuyWrite (slightly-OTM monthly calls)
    "BXMD",  # S&P 500 30-Delta BuyWrite
    "BXMC",  # S&P 500 Conditional BuyWrite (VIX-gated: full ATM call if VIX>=20 else half)
    "BXY",  # S&P 500 2% OTM BuyWrite
    "PUT",  # S&P 500 PutWrite (ATM monthly, T-bill collateral)
    "WPUT",  # S&P 500 One-Week PutWrite
    "PUTY",  # S&P 500 2% OTM PutWrite
    "PPUT",  # S&P 500 5% Put Protection (long SPX + 5%-OTM monthly puts)
    "CLLZ",  # S&P 500 Zero-Cost Put Spread Collar
    "CLL",  # S&P 500 95-110 Collar
    "VXTH",  # VIX Tail Hedge (SPX TR + long 30-delta VIX calls)
    "CNDR",  # S&P 500 Iron Condor (short 20d strangle + long 5d wings, over T-bills)
    "SMILE",  # S&P 500 SMILE (short 25d puts; call leg flips on put/call price ratio)
    "BFLY",  # S&P 500 Iron Butterfly (short ATM straddle + long 5%-OTM wings)
    "CMBO",  # S&P 500 Covered Combo (50/50 BXY + PUT)
    "RXM",  # S&P 500 Risk Reversal (long 25d calls / short 25d puts + T-bills)
    "LOVOL",  # Low Volatility (40% BXM + 60% VXTH blend)
]


def fetch(ticker: str) -> pd.Series:
    req = urllib.request.Request(BASE.format(ticker), headers=UA)
    raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", errors="replace")
    rows = list(csv.reader(io.StringIO(raw)))
    vals = {}
    for r in rows[1:]:
        if len(r) < 2:
            continue
        try:
            d = datetime.strptime(r[0].strip(), "%m/%d/%Y").date()
            v = float(r[1].strip())  # LOVOL files carry an extra 3rd column; take the 2nd
        except Exception:
            continue
        vals[d] = v
    s = pd.Series(vals, name=ticker).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    return s


def main() -> None:
    series = {}
    for t in TICKERS:
        print(f"  fetching {t}...", flush=True)
        s = fetch(t)
        if s.empty:
            raise RuntimeError(f"CBOE fetch returned no rows for {t}")
        series[t] = s
        print(f"    {t}: {len(s)} rows, {s.index.min()} -> {s.index.max()}", flush=True)
    df = pd.DataFrame(series).sort_index()
    df.index.name = "Date"
    if df.empty:
        raise SystemExit("[pull_cboe_optidx] panel empty; not writing an empty cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(df, OUT)
    print(f"Wrote {OUT}: shape={df.shape}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Rebuild data/yieldcurve_spread.csv: monthly 10Y-2Y Treasury term spread.

Consumer: strategy_yieldcurve.py (load via data/ensure_cache.py).

Construction:
  - spread_10y2y = DGS10 - DGS2, last observation of each calendar month,
    from FRED daily yields via fredgraph.csv (no API key needed).
  - DGS2 starts 1976-06; DGS10 starts 1962-01, so the spread starts 1976-06.
  - FRED daily yields are rarely revised; the spread is effectively
    point-in-time, so there is no lookahead risk from revisions.

Requires: internet (urllib to fred.stlouisfed.org). No credentials needed.

Usage:
    python3 data/pull_yieldcurve_spread.py           # no-op if cache exists
    python3 data/pull_yieldcurve_spread.py --force   # rebuild even if present
"""

import argparse
import os
import urllib.error
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "yieldcurve_spread.csv")


def _fred_daily(sid, timeout=60):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"FRED fetch failed for {sid}: HTTP {e.code}") from e
    lines = text.strip().splitlines()
    dates, vals = [], []
    for line in lines[1:]:
        d, v = line.split(",")
        dates.append(d)
        vals.append(float(v) if v not in ("", ".") else float("nan"))
    s = pd.Series(vals, index=pd.to_datetime(dates), name=sid).sort_index()
    return s


def build(force=False):
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_yieldcurve_spread] {OUT} already exists; skipping (use --force to rebuild).")
        return
    dgs10 = _fred_daily("DGS10")
    dgs2 = _fred_daily("DGS2")
    spread = (dgs10 - dgs2).resample("ME").last().rename("spread_10y2y")
    spread = spread[spread.index >= "1976-01-01"].dropna()
    df = spread.to_frame()
    df.index.name = "date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(df, OUT, date_format="%Y-%m-%d")
    print(f"[pull_yieldcurve_spread] wrote {OUT}: {df.index[0].date()}..{df.index[-1].date()}, {len(df)} months.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    build(force=args.force)

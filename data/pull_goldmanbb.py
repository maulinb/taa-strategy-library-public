#!/usr/bin/env python3
"""Rebuild data/goldmanbb_cache.csv: FRED series for the Goldman Sachs
Bull/Bear Market Indicator reconstruction (strategy_goldmanbb.py).

The shared master panel (data/fred_cache.csv) already carries UNRATE, DGS1,
DGS2, INDPRO and GDP, so this builder only pulls the series missing there:

  - DGS3MO    : 3-month Treasury bill, daily  -> monthly (last obs of month)
  - CPILFESL  : CPI less food & energy (core), monthly -> last obs of month
  - GSAVE     : gross private saving, quarterly -> quarter-start month rows
  - GPDI      : gross private domestic investment, quarterly -> quarter-start rows

Sources:
  - All series: fred.stlouisfed.org/graph/fredgraph.csv?id=<SID> (no API
    key; urllib default User-Agent — custom UAs get throttled to timeout,
    same constraint as data/pull_fred_cache.py).

Layout: DATE (YYYY-MM-DD) + one column per series. Monthly rows; quarterly
series are forward-filled in the strategy, not here (cache holds the raw
quarter-start values). DATE is month-start for monthly series.

DATA-VINTAGE CAVEAT: fredgraph serves REVISED current values, not frozen
vintages — a rebuild embeds all revisions published since the original
cache was built.

No credentials needed (public FRED).

Usage:
    python3 data/pull_goldmanbb.py           # no-op if data/goldmanbb_cache.csv exists
    python3 data/pull_goldmanbb.py --force   # rebuild even if the file exists
"""

import argparse
import io
import os
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "goldmanbb_cache.csv")

# (series id, frequency in FRED)
SERIES = [
    ("DGS3MO", "D"),
    ("CPILFESL", "M"),
    ("GSAVE", "Q"),
    ("GPDI", "Q"),
]

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"


def fetch(sid, timeout=60):
    """Return response text for a FRED series; raise RuntimeError with cause."""
    req = urllib.request.Request(URL.format(sid=sid))  # default UA (see note above)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"FRED fetch failed for {sid}: {e}") from e


def parse_series(text, freq):
    df = pd.read_csv(io.StringIO(text))
    date_col = df.columns[0]
    val_col = df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).set_index(date_col)[val_col].sort_index()
    df.index = df.index.tz_localize(None)
    return df, val_col


def build():
    panel = None
    for sid, freq in SERIES:
        s, _ = parse_series(fetch(sid), freq)
        if freq in ("D", "M"):
            # last observation of each calendar month, stamped month-start
            # (fred_cache.csv convention)
            m = s.resample("ME").last()
            m.index = m.index.to_period("M").to_timestamp(how="start")
        else:  # quarterly: hold the value at the quarter-start month
            # (matches fred_cache.csv's GDP convention)
            m = s.resample("ME").last()
            q_end = m.index.to_period("M").to_timestamp(how="start")
            m.index = q_end - pd.offsets.DateOffset(months=3)
        m = m[~m.index.duplicated(keep="last")].sort_index()
        m.name = sid
        m = m.to_frame()
        panel = m if panel is None else panel.join(m, how="outer")
    panel.index.name = "DATE"
    panel = panel.sort_index()
    return panel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"goldmanbb_cache.csv exists ({os.path.getsize(OUT)} bytes); no-op. Use --force to rebuild.")
        return
    print("Fetching FRED series for goldmanbb_cache.csv (no API key needed)...", flush=True)
    panel = build()
    if panel is None or panel.empty:
        raise SystemExit("[pull_goldmanbb] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT)
    print(
        f"Wrote {OUT}: {panel.shape[0]} months x {panel.shape[1]} series, "
        f"{panel.index[0].date()} -> {panel.index[-1].date()}"
    )


if __name__ == "__main__":
    main()

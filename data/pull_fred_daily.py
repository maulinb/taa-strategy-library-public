#!/usr/bin/env python3
"""Rebuild data/fred_daily_cache.csv: daily FRED series panel.

Consumers:
  - strategy_gh_credit.py: reads column BAMLH0A0HYM2 (ICE BofA US HY OAS,
    percent), dropna, ffilled to daily.
  - strategy_stress_ensemble._fred_daily(): generic daily cache keyed by
    series id (index_col=0, parse_dates=True); merges new pulls into the
    existing columns.

Sources:
  1. Farinelli GitHub mirror (MIT-licensed repo):
     https://raw.githubusercontent.com/SimoneFarinelli10/hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv
     daily 1996-12-31 -> 2026-04-02. Verified identical to FRED on all 650
     overlapping days (max abs diff 0.0) — genuine FRED data.
  2. FRED fredgraph.csv refresh (no API key):
     https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2
     extends the tail past 2026-04-02 to present.

WHY THE MERGE: FRED truncates this ICE-licensed series to the last ~3 years
("Starting in April 2026, this series will only include 3 years of
observations. For more data, go to the source." — FRED series notes). The
committed cache's 2023-10-10 start IS that truncation window; rebuilding
with the mirror restores the full 1996+ history (strictly more data for
the consumers, same values where they overlap). Same merge as
data/pull_baml_spread.py (which writes the monthly version of this series).

Output: daily rows, columns DATE,BAMLH0A0HYM2, DATE = YYYY-MM-DD.

No credentials needed (both sources public).

Usage:
    python3 data/pull_fred_daily.py           # no-op if data/fred_daily_cache.csv exists
    python3 data/pull_fred_daily.py --force   # rebuild even if the file exists
"""

import argparse
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fred_daily_cache.csv")
SERIES = "BAMLH0A0HYM2"
FARINELLI_URL = (
    "https://raw.githubusercontent.com/SimoneFarinelli10/hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv"
)
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES}"

# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def fetch(url, timeout=60):
    """Return response text for url; raise RuntimeError with a clear cause."""
    req = urllib.request.Request(url)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e


def load_daily(text, label):
    from io import StringIO

    import pandas as pd

    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    df = df[~df[date_col].duplicated(keep="last")]
    if df.empty:
        raise RuntimeError(f"{label}: no usable observations")
    return df.set_index(date_col)[val_col]


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_fred_daily] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    far = load_daily(fetch(FARINELLI_URL), "farinelli")
    print(f"[pull_fred_daily] farinelli: {len(far)} daily obs, {far.index.min().date()}..{far.index.max().date()}")
    fred = load_daily(fetch(FRED_URL), "fred")
    print(f"[pull_fred_daily] fred: {len(fred)} daily obs, {fred.index.min().date()}..{fred.index.max().date()}")

    ov = far.index.intersection(fred.index)
    if len(ov):
        maxdiff = (far.loc[ov] - fred.loc[ov]).abs().max()
        print(f"[pull_fred_daily] overlap: {len(ov)} days, max abs diff = {maxdiff:.4f}")
        if maxdiff > 0.005:
            raise RuntimeError(f"[pull_fred_daily] sources disagree (max diff {maxdiff}); refusing to merge.")

    merged = pd.concat([far, fred[fred.index > far.index.max()]]).sort_index()
    out = pd.DataFrame(
        {
            "DATE": merged.index.strftime("%Y-%m-%d"),
            SERIES: merged.values,
        }
    )
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False)
    print(f"[pull_fred_daily] wrote {OUT} ({len(out)} daily rows, {out['DATE'].iloc[0]}..{out['DATE'].iloc[-1]})")
    print(
        "[pull_fred_daily] NOTE: full 1996+ history (mirror + FRED tail); "
        "the previous cache held only the FRED-truncated 2023-10+ window."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

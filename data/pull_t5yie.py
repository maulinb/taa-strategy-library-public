#!/usr/bin/env python3
"""Rebuild data/fred_t5yie.csv: daily FRED T5YIE (5Y breakeven inflation).

Consumers:
  - strategy_sector_compass.load_t5yie_daily(): pd.read_csv(T5YIE_CSV,
    parse_dates=["observation_date"]), column "T5YIE" as float, daily from
    2003-01-02; 60-day level momentum + level read at month-end.
  - strategy_dmscatalyst._load_breakeven(): reads index_col=0 parse_dates,
    first column as float; rewrites the cache with s.to_csv(header=True).

Source: FRED T5YIE (5-Year Breakeven Inflation Rate, percent, daily),
via fred.stlouisfed.org/graph/fredgraph.csv (no API key; urllib default
User-Agent — custom UAs get throttled to timeout).

Output: observation_date,T5YIE — daily rows, native FRED dates, "." / gaps
dropped (FRED uses "." for missing; the consumers dropna/ffill).

No credentials needed (public FRED).

Usage:
    python3 data/pull_t5yie.py           # no-op if data/fred_t5yie.csv exists
    python3 data/pull_t5yie.py --force   # rebuild even if the file exists
"""

import argparse
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fred_t5yie.csv")
SERIES = "T5YIE"
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES}"

# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def main(force=False):
    from io import StringIO

    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_t5yie] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    req = urllib.request.Request(FRED_URL)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"[pull_t5yie] HTTP {e.code} for {FRED_URL}") from e
    except Exception as e:
        raise RuntimeError(f"[pull_t5yie] {type(e).__name__}: {e} for {FRED_URL}") from e

    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    if val_col != SERIES:
        raise RuntimeError(f"[pull_t5yie] unexpected value column {val_col!r}")
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    df = df[~df[date_col].duplicated(keep="last")]
    if df.empty:
        raise RuntimeError("[pull_t5yie] T5YIE: no usable observations")
    out = pd.DataFrame(
        {
            "observation_date": df[date_col].dt.strftime("%Y-%m-%d"),
            SERIES: df[val_col].values,
        }
    )
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False)
    print(
        f"[pull_t5yie] wrote {OUT} ({len(out)} daily rows, "
        f"{out['observation_date'].iloc[0]}..{out['observation_date'].iloc[-1]})"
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

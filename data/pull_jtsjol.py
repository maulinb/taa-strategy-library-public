#!/usr/bin/env python3
"""Rebuild data/jtsjol.csv: FRED JTSJOL (job openings) monthly cache.

Consumer: strategy_gonzalez._load_michaillat_saez():
    jolts = pd.read_csv(JOLTS_CACHE, parse_dates=["DATE"])
    jolts = jolts.set_index("DATE").asfreq("MS").sort_index()
    openings = jolts.iloc[:, 0].astype(float)
vacancy_rate = JTSJOL / (PAYEMS + JTSJOL) * 100 (BLS definition; PAYEMS
from data/fred_cache.csv), combined with the Sahm-rule unemployment leg
into the Michaillat-Saez (2024) recession composite with a 2-month
reporting lag.

Source: FRED JTSJOL (Job Openings: Total Nonfarm, thousands of persons,
monthly, SA) via fred.stlouisfed.org/graph/fredgraph.csv (no API key;
urllib default User-Agent — custom UAs get throttled to timeout).

Output: DATE (YYYY-MM-DD, month-start, native FRED monthly dates),
single value column JTSJOL in thousands.

DATA-VINTAGE CAVEAT: JOLTS is revised monthly; a rebuild embeds current
revised values. The strategy's uniform 2m lag + 12m/3m rolling windows
make small revisions immaterial, but they are not real-time vintages.

No credentials needed (public FRED).

Usage:
    python3 data/pull_jtsjol.py           # no-op if data/jtsjol.csv exists
    python3 data/pull_jtsjol.py --force   # rebuild even if the file exists
"""

import argparse
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "jtsjol.csv")
SERIES = "JTSJOL"
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES}"

# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def main(force=False):
    from io import StringIO

    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_jtsjol] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    req = urllib.request.Request(FRED_URL)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"[pull_jtsjol] HTTP {e.code} for {FRED_URL}") from e
    except Exception as e:
        raise RuntimeError(f"[pull_jtsjol] {type(e).__name__}: {e} for {FRED_URL}") from e

    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    if val_col != SERIES:
        raise RuntimeError(f"[pull_jtsjol] unexpected value column {val_col!r}")
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    df = df[~df[date_col].duplicated(keep="last")]
    if df.empty:
        raise RuntimeError("[pull_jtsjol] JTSJOL: no usable observations")
    out = pd.DataFrame(
        {
            "DATE": df[date_col].dt.strftime("%Y-%m-%d"),
            SERIES: df[val_col].values,
        }
    )
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False)
    print(
        f"[pull_jtsjol] wrote {OUT} ({len(out)} monthly rows, "
        f"{out['DATE'].iloc[0]}..{out['DATE'].iloc[-1]}), thousands of persons"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(
            f"{e}\nManual step: download FRED series JTSJOL "
            f"(https://fred.stlouisfed.org/series/JTSJOL) in a browser as "
            f"CSV and save as {OUT} with columns DATE,JTSJOL.",
            file=sys.stderr,
        )
        sys.exit(1)

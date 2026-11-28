#!/usr/bin/env python3
"""Build data/bamlh0a0hym2_full.csv: full 1996+ ICE BofA HY OAS history.

Consumer: strategy_riskpremia._load_hy_oas(), which expects
first column = date, column "BAMLH0A0HYM2" = ICE BofA US High Yield Index
Option-Adjusted Spread in PERCENT, then resamples to month-end (.last()).
(Sibling strategy_dmscarrier.py reads the same file.)

Sources (merged):
  1. Farinelli GitHub mirror (MIT-licensed repo):
     https://raw.githubusercontent.com/SimoneFarinelli10/hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv
     daily 1996-12-31 -> 2026-04-02. Verified identical to FRED on all 650
     overlapping days (max abs diff 0.0) — genuine FRED data.
  2. FRED fredgraph.csv refresh (no API key):
     https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2
     extends the tail past 2026-04-02 to present.

WHY THE MERGE: FRED truncates this ICE-licensed series to the last ~3 years
("Starting in April 2026, this series will only include 3 years of
observations. For more data, go to the source." — FRED series notes).
The fredgraph endpoint ignores cosd/date-range params for it. The Farinelli
mirror is the only public source of the pre-2023 history.

Output: monthly, last daily observation of each month, dated to month-start
(matching the file's existing convention), columns DATE,BAMLH0A0HYM2.

No credentials needed (both sources public).
"""

import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "bamlh0a0hym2_full.csv")
SERIES = "BAMLH0A0HYM2"
FARINELLI_URL = (
    "https://raw.githubusercontent.com/SimoneFarinelli10/hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv"
)
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES}"


def fetch(url, timeout=60):
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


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


def main():
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_baml_spread] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Delete it to rebuild.")
        return 0

    far = load_daily(fetch(FARINELLI_URL), "farinelli")
    print(f"[pull_baml_spread] farinelli: {len(far)} daily obs, {far.index.min().date()}..{far.index.max().date()}")
    fred = load_daily(fetch(FRED_URL), "fred")
    print(f"[pull_baml_spread] fred: {len(fred)} daily obs, {fred.index.min().date()}..{fred.index.max().date()}")

    # Overlap sanity check: the two sources must agree where they overlap.
    ov = far.index.intersection(fred.index)
    if len(ov):
        maxdiff = (far.loc[ov] - fred.loc[ov]).abs().max()
        print(f"[pull_baml_spread] overlap: {len(ov)} days, max abs diff = {maxdiff:.4f}")
        if maxdiff > 0.005:
            raise RuntimeError(f"[pull_baml_spread] sources disagree (max diff {maxdiff}); refusing to merge.")

    merged = pd.concat([far, fred[fred.index > far.index.max()]]).sort_index()
    m = merged.groupby(merged.index.to_period("M")).last()
    # Month-END date convention: consumers (dmscarrier) reindex onto
    # month-end price bars; month-start labels silently misalign to all-NaN.
    out = pd.DataFrame(
        {
            "DATE": m.index.to_timestamp(how="E").strftime("%Y-%m-%d"),
            SERIES: m.values,
        }
    )
    if out.empty or out[SERIES].dropna().empty:
        raise SystemExit("[pull_baml_spread] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False)
    print(f"[pull_baml_spread] wrote {OUT} ({len(out)} monthly rows, {out['DATE'].iloc[0]}..{out['DATE'].iloc[-1]})")


if __name__ == "__main__":
    main()

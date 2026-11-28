#!/usr/bin/env python3
"""Build data/consolidated_tips_10yr_yield.csv from FRED DFII10.

Consumer: strategy_merton_rule2.load_real_yield_from_csv(), which expects
first column = date, second column = 10Y real yield in PERCENT, then forces
to month-end and does reindex(...).ffill().bfill() over 1950->present.

Source: FRED DFII10 (10-Year Treasury Inflation-Indexed Security, percent),
via fred.stlouisfed.org/graph/fredgraph.csv (no API key). Resampled to
month-end (last observation), FRED-MD convention.

DATA COVERAGE CAVEAT: DFII10 starts 2003-01. The filename says
"consolidated" (the original presumably spliced an academic pre-2003 real
yield series); the strategy backfills pre-2003 via its own bfill, so early
history is flat at the 2003 value — documented here, not hidden. If a proper
pre-2003 consolidated series is ever sourced, replace this file's pre-2003
rows and note it in the strategy docstring.

No credentials needed (public FRED).
"""

import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "consolidated_tips_10yr_yield.csv")


def main():
    from io import StringIO

    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_tips_yield] {OUT} exists; nothing to do.")
        return 0

    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10"
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode("utf-8", errors="replace")
    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    m = df.groupby(df[date_col].dt.to_period("M"))[val_col].last()
    m.index = m.index.to_timestamp("M")
    if m.empty:
        raise RuntimeError("DFII10: no usable observations")
    out = pd.DataFrame({"date": m.index.strftime("%Y-%m-%d"), "real_yield_10y": m.values})
    if out.empty or out["real_yield_10y"].dropna().empty:
        raise SystemExit("[pull_tips_yield] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, index=False)
    print(f"[pull_tips_yield] wrote {OUT} ({len(out)} rows, {out['date'].iloc[0]}..{out['date'].iloc[-1]})")
    print(
        "[pull_tips_yield] CAVEAT: DFII10 starts 2003; pre-2003 backfilled "
        "flat by the strategy's bfill — see docstring."
    )


if __name__ == "__main__":
    main()

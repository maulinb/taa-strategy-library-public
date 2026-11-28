#!/usr/bin/env python3
"""Rebuild data/cape_monthly.csv: monthly Shiller CAPE from multpl.com.

Consumers:
  - strategy_equity_pct.load_cape(): pd.read_csv(CAPE_CSV, index_col=0,
    parse_dates=True)["CAPE"]; month-start indexed; refreshes when >45 days
    stale via the same multpl scrape ported here.
  - strategy_riskpremia.py: Earnings Yield = 1/CAPE (1871 -> present).
  - strategy_capevalue.py documents it as the CAPE source (it actually
    uses a 10y-reversal proxy; the CSV is the true-CAPE reference).

Source: multpl.com Shiller-PE monthly table
(https://www.multpl.com/shiller-pe/table/by-month), scraped with the
exact regex from strategy_equity_pct._refresh_cape_from_multpl (rows
'<tr class="odd|even"><td>Mon D, YYYY</td><td>&#x2002; value</td>').
Cross-validated in the strategy docstring against Robert Shiller's own
ie_data.xls (mean abs diff 0.25 over 1559 common months; spot check
1999-12: 44.19 vs 44.20 published).

Output: index = parsed multpl dates (month-start for most history, as
multpl prints them), single column "CAPE". Matches the committed file's
layout (",CAPE" header, 1871-02-01 first row).

DATA-VINTAGE CAVEAT: multpl republishes the full history; Shiller's
earnings get revised, so a rebuild is the current vintage, not the
vintage the strategy originally validated on. The strategy applies a
1-month publication lag on top (A1), which this file does not bake in.

No credentials needed (public page; browser User-Agent header required —
multpl blocks the urllib default UA).

Usage:
    python3 data/pull_cape_monthly.py           # no-op if data/cape_monthly.csv exists
    python3 data/pull_cape_monthly.py --force   # rebuild even if the file exists
"""

import argparse
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cape_monthly.csv")
URL = "https://www.multpl.com/shiller-pe/table/by-month"

# Exact row pattern from strategy_equity_pct._refresh_cape_from_multpl.
ROW_RE = re.compile(
    r'<tr class="(?:odd|even)">\s*<td>([A-Za-z]+ \d{1,2}, \d{4})</td>'
    r"\s*<td>\s*&#x2002;\s*\n([\d.]+)\n</td>"
)


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(
            f"[pull_cape_monthly] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"[pull_cape_monthly] HTTP {e.code} for {URL}") from e
    except Exception as e:
        raise RuntimeError(f"[pull_cape_monthly] {type(e).__name__}: {e} for {URL}") from e

    rows = ROW_RE.findall(html)
    if len(rows) < 100:
        raise RuntimeError(
            f"[pull_cape_monthly] multpl parse found only {len(rows)} rows "
            f"(expected ~1800+); page layout may have changed. Manual step: "
            f"open {URL} in a browser, copy the Shiller-PE by-month table, "
            f"and save as {OUT} with columns <date>,CAPE."
        )
    s = pd.Series({pd.to_datetime(d): float(v) for d, v in rows}).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    s.name = "CAPE"
    s.index.name = None
    from atomic_io import atomic_write_csv

    atomic_write_csv(s, OUT, header=True)
    print(f"[pull_cape_monthly] wrote {OUT} ({len(s)} months, {s.index[0].date()} -> {s.index[-1].date()})")
    print(
        "[pull_cape_monthly] CAVEAT: current multpl vintage (revised "
        "Shiller earnings); strategy applies its own 1m publication lag."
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

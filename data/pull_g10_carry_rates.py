#!/usr/bin/env python3
"""Rebuild data/fx_g10_carry_rates.csv: monthly 3-month interbank rates
for the G10 carry signal (six tradable currencies vs USD).

Consumer: research/sandbox/sandbox_strategy_matfcma.py (MATF "Carry G10"
factor, Sepp/Hansen/Kastenholz 2026 labeled reconstruction).

Series (FRED, OECD Main Economic Indicators, monthly, percent per annum;
fredgraph.csv, no API key, urllib default User-Agent -- same access
pattern as data/pull_fred_cache.py):
    AU  IR3TIB01AUM156N     GB  IR3TIB01GBM156N
    CA  IR3TIB01CAM156N     EZ  IR3TIB01EZM156N
    CH  IR3TIB01CHM156N     JP  IR3TIB01JPM156N
    US  IR3TIB01USM156N
Verified live 2026-10-20: all seven return data; coverage ends
2026-01 (GB, EZ) to 2026-09 (CA, CH, US) -- OECD MEI publication lag
varies by country and the tail is forward-filled by the consumer, which
is labeled there. A missing series fails loudly (no silent substitute).

Layout: Date (month-start, YYYY-MM-DD) + one column per currency code.

Idempotent: an existing non-empty file is left untouched unless --force.

Usage:
    python3 data/pull_g10_carry_rates.py           # no-op if cache exists
    python3 data/pull_g10_carry_rates.py --force   # rebuild
"""

import argparse
import io
import os
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fx_g10_carry_rates.csv")

SERIES = {
    "AU": "IR3TIB01AUM156N",
    "GB": "IR3TIB01GBM156N",
    "CA": "IR3TIB01CAM156N",
    "EZ": "IR3TIB01EZM156N",
    "CH": "IR3TIB01CHM156N",
    "JP": "IR3TIB01JPM156N",
    "US": "IR3TIB01USM156N",
}


def _fetch(sid: str) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    raw = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "replace")
    if "<html" in raw[:1500].lower():
        raise RuntimeError(f"FRED returned an HTML challenge page for {sid}")
    df = pd.read_csv(io.StringIO(raw))
    df.columns = ["Date", "value"]
    df["Date"] = pd.to_datetime(df["Date"])
    s = pd.to_numeric(df["value"], errors="coerce")
    s.index = df["Date"]
    return s.rename(sid)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"exists, skipping: {OUT}")
        return
    cols = {}
    for code, sid in SERIES.items():
        s = _fetch(sid).dropna()
        if len(s) < 200:
            raise RuntimeError(f"{sid}: only {len(s)} observations")
        cols[code] = s
        print(f"  {code} {sid}: {len(s)} obs, {s.index.min().date()} -> {s.index.max().date()}")
    out = pd.DataFrame(cols).sort_index()
    out.index.name = "Date"
    out.to_csv(OUT, date_format="%Y-%m-%d")
    print(f"wrote {OUT}: {len(out)} rows")


if __name__ == "__main__":
    main()

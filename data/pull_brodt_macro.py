#!/usr/bin/env python3
"""Build data/brodt_macro.parquet — macro inputs for Brodt (2025) rule-based
regime classification.

Sources (all FRED, public fredgraph.csv endpoint, no API key):
  - CPIAUCSL  : CPI All Urban Consumers, NSA (monthly level) -> cpi_yoy
  - ICSA      : Initial Claims for Unemployment Insurance (weekly)
                -> monthly mean of weekly observations

Output: parquet, month-end DatetimeIndex, columns:
  cpi, cpi_yoy, initial_claims.

NOTE: Brodt's repo run.py used ISM Manufacturing PMI (NAPM, threshold 50)
for the growth leg of the rule-based regimes. FRED retired that series
(NAPM now 404s), so we implement the claims-based variant the README's
methodology section describes: growth = 3-month change in Initial Claims
(falling claims = rising growth).

Requires: internet. No credentials.

Usage:
    python3 data/pull_brodt_macro.py            # no-op if cache exists
    python3 data/pull_brodt_macro.py --force    # rebuild even if present
"""

import argparse
import os
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "brodt_macro.parquet")


def _fred(sid, timeout=60):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8")
    lines = text.strip().splitlines()
    dates, vals = [], []
    for line in lines[1:]:
        d, v = line.split(",", 1)
        dates.append(d)
        vals.append(float(v) if v.strip() not in ("", ".") else float("nan"))
    s = pd.Series(vals, index=pd.to_datetime(dates), name=sid).sort_index()
    return s.dropna()


def build(force=False):
    if not force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_brodt_macro] {OUT} exists; nothing to do.")
        return OUT

    print("[pull_brodt_macro] fetching FRED series ...")
    cpi = _fred("CPIAUCSL").resample("ME").last()
    claims = _fred("ICSA").resample("ME").mean()

    macro = pd.DataFrame(
        {
            "cpi": cpi,
            "initial_claims": claims,
        }
    ).sort_index()
    macro["cpi_yoy"] = macro["cpi"].pct_change(12, fill_method=None) * 100.0
    macro.index.name = "Date"
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(macro, OUT)
    print(f"[pull_brodt_macro] wrote {OUT}: {macro.shape}, {macro.index[0].date()} -> {macro.index[-1].date()}")
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    build(force=args.force)

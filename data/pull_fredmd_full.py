#!/usr/bin/env python3
"""Download a broad FRED macro panel and write data/fredmd_full.csv.

Consumer: strategy_taamacro25.py (Oliveira et al. 2025 modified-k-means
regime detection), which needs a wide stationary macro panel as the
clustering input.

Series list: ~66 FRED series spanning Output/Income, Labor, Consumption/
Orders/Inventories, Housing, Money & Credit, Prices, and Stock Market/
Sentiment, with FRED-MD transformation codes (1=level, 2=diff, 4=log,
5=dlog, 6=d2log, 7=delta-of-growth-rate). The series IDs and tcodes follow
FRED-MD conventions (McCracken & Ng 2016); the ID/tcode table was
cross-checked against the MIT-licensed independent replication
klmtseng/regime-conditioned-allocation (regime_pipeline.py FRED_SERIES).

DELIBERATE DEVIATION from the paper: the paper uses the full 127-variable
FRED-MD panel. The official bulk file
(https://files.stlouisfed.org/files/htdocs/fred-md/monthly/current.csv)
is bot-blocked (HTTP 403) from this environment, so this builder pulls
each series individually from fred.stlouisfed.org/graph/fredgraph.csv
(no API key needed). FRED-MD group 6 (Interest Rates & Exchange Rates) is
excluded per the paper ("to focus only on U.S. macroeconomic data").

Output layout: data/fredmd_full.csv
  - index: month-end dates (ME)
  - first body row has index label "TCODE" and holds the integer
    transformation code per column (already applied to the data rows)
  - remaining rows: transformed stationary series

No credentials. Per-series pulls with a small delay; idempotent
(no-op if the file exists unless --force).
Loud failure: raises RuntimeError naming the manual step if fewer than
50 series download successfully.
"""

import argparse
import os
import time
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fredmd_full.csv")

# FRED series ID -> FRED-MD transformation code.
# Group 6 (interest/exchange rates) deliberately excluded per the paper.
SERIES = {
    # --- Output & Income ---
    "INDPRO": 5,
    "RPI": 5,
    "CUMFNS": 2,
    "IPFINAL": 5,
    "IPMANSICS": 5,
    "IPBUSEQ": 5,
    "IPMAT": 5,
    "IPDMAT": 5,
    "IPNMAT": 5,
    # --- Labor Market ---
    "UNRATE": 2,
    "PAYEMS": 5,
    "USGOOD": 5,
    "MANEMP": 5,
    "SRVPRD": 5,
    "USTPU": 5,
    "USFIRE": 5,
    "USGOVT": 5,
    "CES0600000007": 5,
    "CES0600000008": 5,
    "CE16OV": 5,
    "CIVPART": 2,
    "UEMPMEAN": 2,
    "ICSA": 5,
    "CCSA": 5,
    # --- Consumption, Orders & Inventories ---
    "DPCERA3M086SBEA": 5,
    "DGORDER": 5,
    "AMDMNOx": 5,
    "ANDENOx": 5,
    "AMDMUOx": 5,
    "BUSLOANS": 6,
    # --- Housing ---
    "HOUST": 4,
    "HOUSTNE": 4,
    "HOUSTMW": 4,
    "HOUSTS": 4,
    "HOUSTW": 4,
    "PERMIT": 4,
    "PERMITNE": 4,
    "PERMITMW": 4,
    "PERMITS": 4,
    "PERMITW": 4,
    # --- Money & Credit ---
    "M1SL": 6,
    "M2SL": 6,
    "BOGMBASE": 6,
    "TOTRESNS": 6,
    "NONBORRES": 7,
    "REALLN": 6,
    "NONREVSL": 6,
    "CONSPI": 2,
    "DTCOLNVHFNM": 2,
    "DTCTHFNM": 2,
    "INVEST": 5,
    # --- Prices ---
    "CPIAUCSL": 6,
    "CPILFESL": 6,
    "PPIACO": 6,
    "PCEPI": 6,
    "PCEPILFE": 6,
    "CPIULFSL": 6,
    "CUSR0000SA0L2": 6,
    "CUSR0000SA0L5": 6,
    "CPIMEDSL": 6,
    "OILPRICEx": 5,
    "PPICMM": 5,
    # --- Stock Market & Sentiment ---
    "SP500": 5,
    "VIXCLS": 1,
    "UMCSENT": 2,
}

MIN_SERIES = 50


def fetch_series(sid):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=60) as r:
        df = pd.read_csv(r, index_col=0, parse_dates=True)
    s = df.iloc[:, 0].astype(float)
    s.index = pd.to_datetime(s.index)
    # month-end aggregation (handles daily/weekly/monthly natives)
    return s.resample("ME").last().rename(sid)


def apply_tcode(s, tc):
    s = s.astype(float)
    if tc == 1:
        return s
    if tc == 2:
        return s.diff()
    if tc == 3:
        return s.diff().diff()
    if tc == 4:
        return np.log(s.clip(lower=1e-10))
    if tc == 5:
        return np.log(s.clip(lower=1e-10)).diff()
    if tc == 6:
        return np.log(s.clip(lower=1e-10)).diff().diff()
    if tc == 7:
        return (s / s.shift(1) - 1).diff()
    raise ValueError(f"unknown tcode {tc}")


def build():
    raw, tcodes, failed = {}, {}, []
    ids = sorted(SERIES)
    for i, sid in enumerate(ids):
        try:
            raw[sid] = fetch_series(sid)
            tcodes[sid] = SERIES[sid]
        except Exception:  # noqa: BLE001 - per-series tolerance
            failed.append(sid)
        time.sleep(0.2)
        if (i + 1) % 20 == 0:
            print(f"  ... {i + 1}/{len(ids)} attempted", flush=True)
    if failed:
        print(f"  WARNING: {len(failed)} series failed to download: {', '.join(failed)}", flush=True)
    panel = pd.DataFrame(raw).sort_index()
    if panel.shape[1] < MIN_SERIES:
        raise RuntimeError(
            f"Only {panel.shape[1]} FRED series downloaded (< {MIN_SERIES}). "
            f"Manual step: check network access to fred.stlouisfed.org, then "
            f"re-run `python3 data/pull_fredmd_full.py --force`."
        )
    out = pd.DataFrame(index=panel.index)
    for sid in panel.columns:
        out[sid] = apply_tcode(panel[sid], tcodes[sid])
    # align on a common start: earliest month where >= MIN_SERIES columns
    # have >= 98% coverage (FRED series have heterogeneous start dates)
    cands = pd.date_range("1975-01-31", "2000-01-31", freq="5YE-DEC")
    cands = cands.union(pd.DatetimeIndex(["1990-01-31"])).sort_values()
    start = None
    for cs in cands:
        sub = out.loc[out.index >= cs]
        if len(sub) < 60:
            continue
        ok = (sub.notna().mean() >= 0.98).sum()
        if ok >= MIN_SERIES:
            start = cs
            break
    if start is None:
        raise RuntimeError(
            "No common start with >= 50 well-covered series. Manual step: "
            "inspect per-series coverage, then re-run "
            "`python3 data/pull_fredmd_full.py --force`."
        )
    out = out.loc[out.index >= start]
    # drop sparse columns, median-fill the rest (stationary panel)
    out = out.dropna(axis=1, thresh=int(len(out) * 0.95))
    out = out.fillna(out.median())
    out = out.dropna(how="all")
    if out.shape[1] < MIN_SERIES:
        raise RuntimeError(
            f"Only {out.shape[1]} usable series after transforms "
            f"(< {MIN_SERIES}). Manual step: inspect per-series coverage, "
            f"then re-run `python3 data/pull_fredmd_full.py --force`."
        )
    # first body row carries the tcode per column (already applied)
    trow = pd.DataFrame(
        [[tcodes[c] for c in out.columns]],
        index=pd.Index(["TCODE"]),
        columns=out.columns,
    )
    final = pd.concat([trow, out])
    final.index.name = "date"
    if out.empty:
        raise SystemExit("[pull_fredmd_full] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(final, OUT)
    print(f"Wrote {OUT}: {out.shape[0]} months x {out.shape[1]} series ({len(failed)} failed downloads)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"{OUT} exists; no-op (use --force to rebuild)")
        return
    print("Building full FRED macro panel (one-time download, ~1-2 min)...", flush=True)
    build()


if __name__ == "__main__":
    main()

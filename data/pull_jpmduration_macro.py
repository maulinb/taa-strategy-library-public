#!/usr/bin/env python3
"""Rebuild data/jpmduration_macro.csv: ISM Manufacturing PMI panel.

Consumer: strategy_jpmduration.py (PMI momentum vote, 1-month publication lag).

Series:
  - PMI: ISM Manufacturing PMI Composite Index (monthly).

WHY A THIRD-PARTY MIRROR: FRED removed all 22 ISM series in June 2016
(licensing) — fredgraph.csv 404s on every ISM id (verified Oct 2026) and
files.stlouisfed.org is unreachable from this environment. The values below
originate with ISM's monthly Reports on Business (released the 1st business
day of each month) and are mirrored by the public bellwether project
(github.com/realmaxpower/bellwether), which cross-checks its snapshots
against ISM release pages (Wayback) and PRNewswire copies of the releases.

Sources (merged in priority order; all raw.githubusercontent.com, no key):
  1. data/pmi-curated.csv  — hand-transcribed rows that close the Wayback
     structural gap (2015-04 -> 2020-05) plus spot corrections; HIGHEST
     priority on overlap.
  2. data/pmi-wayback.json — 2014-09 -> present from Wayback snapshots of
     ISM monthly Report-on-Business pages.
  3. data/pmi-historical.json — 1948-01 -> 2014-08, Financial Forecast Center
     mirror of NAPM/ISM composite history.

Layout: DATE (month-start, YYYY-MM-DD) + PMI.

DATA-VINTAGE CAVEAT: these are the values as currently mirrored, not frozen
release-day vintages; ISM does not revise the headline PMI after release, so
this caveat is minimal.

No credentials needed (public GitHub raw).

Usage:
    python3 data/pull_jpmduration_macro.py           # no-op if csv exists
    python3 data/pull_jpmduration_macro.py --force    # rebuild even if exists
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "jpmduration_macro.csv")

RAW = "https://raw.githubusercontent.com/realmaxpower/bellwether/main/data/"
SOURCES = [
    ("curated-csv (gap fill + corrections)", RAW + "pmi-curated.csv", "csv"),
    ("wayback (2014-09 -> present)", RAW + "pmi-wayback.json", "json"),
    ("historical mirror (1948 -> 2014-08)", RAW + "pmi-historical.json", "json"),
]


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": "taa-repo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e


def parse_json_obs(text, label):
    import pandas as pd

    try:
        d = json.loads(text)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"{label}: invalid JSON ({e})") from e
    obs = d.get("observations")
    if not obs:
        raise RuntimeError(f"{label}: no observations in payload")
    rows = []
    for o in obs:
        try:
            rows.append((o["date"][:7], float(o["value"])))
        except (KeyError, TypeError, ValueError):
            continue
    if not rows:
        raise RuntimeError(f"{label}: zero parseable observations")
    s = pd.Series({k: v for k, v in rows}).rename("PMI")
    s.index = pd.to_datetime(s.index + "-01")
    return s.sort_index()


def parse_curated_csv(text, label):
    import pandas as pd

    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            continue
        try:
            rows.append((parts[0][:7], float(parts[1])))
        except ValueError:
            continue
    if not rows:
        raise RuntimeError(f"{label}: zero parseable rows")
    s = pd.Series({k: v for k, v in rows}).rename("PMI")
    s.index = pd.to_datetime(s.index + "-01")
    return s.sort_index()


def main(force=False):

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_jpmduration_macro] {OUT} exists; no-op (use --force).")
        return

    merged = None
    for label, url, kind in SOURCES:
        text = fetch(url)
        s = parse_curated_csv(text, label) if kind == "csv" else parse_json_obs(text, label)
        print(f"[pull_jpmduration_macro] {label}: {s.index.min().date()} -> {s.index.max().date()} ({len(s)} months)")
        # first source wins on overlap (curated > wayback > historical)
        merged = s if merged is None else s.combine_first(merged)

    merged = merged.sort_index()
    dup = merged.index.duplicated().sum()
    if dup:
        raise RuntimeError(f"{dup} duplicate months after merge")
    # sanity: PMI lives on a 0-100 diffusion scale
    bad = merged[(merged < 10) | (merged > 100)]
    if len(bad):
        raise RuntimeError(f"{len(bad)} implausible PMI values (e.g. {bad.index[0].date()}={bad.iloc[0]})")

    out = merged.to_frame()
    out.index.name = "DATE"
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    print(
        f"[pull_jpmduration_macro] wrote {OUT} "
        f"({len(out)} months, {out.index.min().date()} -> "
        f"{out.index.max().date()})"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    try:
        main(force=a.force)
    except RuntimeError as e:
        sys.exit(
            f"[pull_jpmduration_macro] FAILED: {e}\n"
            f"Manual step: assemble monthly ISM Manufacturing PMI "
            f"(values originate with ISM Reports on Business; mirrors at "
            f"github.com/realmaxpower/bellwether/tree/main/data) and save "
            f"as data/jpmduration_macro.csv with columns DATE,PMI "
            f"(DATE = month-start YYYY-MM-DD)."
        )

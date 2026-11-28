#!/usr/bin/env python3
"""Adapter: install the AAII sentiment weekly series into data/.

Source provenance (per strategy_sentiment_canary.py docstring and the
master file's own source_note column): AAII sentiment survey, stitched
from Wayback Machine snapshots of aaii.com/sentimentsurvey — AAII blocks
bots via Incapsula, so there is NO automated pull. The master file lives
at ~/workspace/user/files/data/aaii_sentiment.csv (156 weekly rows) and
is itself a MANUAL artifact.

This adapter copies the master into the repo's data/ directory where
strategy_sentiment_canary._load_aaii() expects it. Follows the
data/pull_analyst_grades.py adapter pattern.

MANUAL-ONLY underlying: if the master is missing or needs updating, the
manual step is to stitch new weeks from Wayback snapshots of
https://www.aaii.com/sentimentsurvey (Thursdays) into the master file
and re-run this adapter. Do NOT invent values.

Expected schema: date,bullish,neutral,bearish[,spread,source_note].
The loader needs date, bullish, bearish (>=12 rows or it abstains).

Usage:
    python3 data/pull_aaii.py          # no-op if output exists
    python3 data/pull_aaii.py --force  # re-copy from master
"""

import argparse
import os
import shutil
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MASTER = os.path.expanduser("~/workspace/user/files/data/aaii_sentiment.csv")
OUT = os.path.join(HERE, "aaii_sentiment.csv")
TMP = OUT + ".tmp"


def verify(path):
    df = pd.read_csv(path)
    missing = [c for c in ("date", "bullish", "bearish") if c not in df.columns]
    if missing:
        raise RuntimeError(
            f"[pull_aaii] {path} missing columns: {missing} "
            f"(schema {list(df.columns)}) — expected "
            "date,bullish,neutral,bearish"
        )
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").dropna(subset=["bullish", "bearish"])
    if len(df) < 12:
        raise RuntimeError(
            f"[pull_aaii] {path} has only {len(df)} usable rows (loader needs >=12) — master needs a manual update."
        )
    print(f"[pull_aaii] verified {path}: {len(df)} weeks, {df['date'].min().date()}..{df['date'].max().date()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-copy even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_aaii] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to re-copy.")
        return 0

    if not (os.path.exists(MASTER) and os.path.getsize(MASTER) > 0):
        raise RuntimeError(
            "[pull_aaii] master file missing: "
            f"{MASTER}\nManual step: stitch weekly AAII bull/bear/neutral "
            "from Wayback Machine snapshots of "
            "https://www.aaii.com/sentimentsurvey into that path "
            "(columns: date,bullish,neutral,bearish), then re-run this "
            "adapter. AAII blocks bots (Incapsula) — there is no "
            "automated pull; never invent values."
        )
    verify(MASTER)
    shutil.copyfile(MASTER, TMP)
    os.replace(TMP, OUT)
    print(f"[pull_aaii] wrote {OUT} (copy of manual master)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

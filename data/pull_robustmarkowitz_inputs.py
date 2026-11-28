#!/usr/bin/env python3
"""Build data/robustmarkowitz_daily.csv: pinned daily closes for the
Victoria-Feser robust Markowitz strategy (strategy_robustmarkowitz.py).

Source: data/taa_prices.csv (repo panel — no download, no credentials).
Columns: Date, SPY, EFA, EEM, TLT, GLD, VNQ, DBC, BIL from 2006-02-01
(DBC inception, the binding constraint). Zeros are replaced with NaN,
the same transform the strategy's own refresh path applies, so this
builder reproduces the pinned file byte-for-byte (verified 2026-11-11:
rebuilt file is byte-identical to the sandbox-pinned original,
research/sandbox/data/robustmarkowitz_daily.csv).

Consumer: strategy_robustmarkowitz.py loads it via
ensure_cache("robustmarkowitz_daily.csv") (registered in
data/ensure_cache.py). The strategy also re-reads data/taa_prices.csv
directly when ROBUSTMARKOWITZ_REFRESH=1 is set.

Usage:
    python3 data/pull_robustmarkowitz_inputs.py            # no-op if CSV exists
    python3 data/pull_robustmarkowitz_inputs.py --force    # rebuild even if it exists

Idempotent: an existing non-empty file is left untouched unless --force
is passed. Fails loudly (non-zero exit, no file written) if the source
panel is missing or yields no rows — never writes an empty cache.
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "robustmarkowitz_daily.csv")
SRC = os.path.join(HERE, "taa_prices.csv")

PANEL_TICKERS = ["SPY", "EFA", "EEM", "TLT", "GLD", "VNQ", "DBC", "BIL"]
DATA_START = "2006-02-01"  # DBC inception (binding constraint)


def build() -> pd.DataFrame:
    """Daily closes for the panel tickers from data/taa_prices.csv."""
    if not os.path.exists(SRC):
        raise SystemExit(f"[pull_robustmarkowitz_inputs] source panel missing: {SRC}")
    df = pd.read_csv(
        SRC,
        usecols=["Date"] + PANEL_TICKERS,
        parse_dates=["Date"],
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df.index = pd.to_datetime(df.index)
    df = df.loc[DATA_START:]
    df = df.replace(0, np.nan)
    if df.empty:
        raise SystemExit("[pull_robustmarkowitz_inputs] source panel yielded no rows; not writing an empty cache.")
    return df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_robustmarkowitz_inputs] {OUT} exists ({os.path.getsize(OUT)} bytes); "
            "nothing to do. Use --force to rebuild."
        )
        return 0

    df = build()
    sys.path.insert(0, HERE)
    try:
        from atomic_io import atomic_write_csv

        atomic_write_csv(df, OUT)
    except ImportError:
        tmp = f"{OUT}.tmp.{os.getpid()}"
        df.to_csv(tmp)
        os.replace(tmp, OUT)
    print(f"[pull_robustmarkowitz_inputs] wrote {OUT} ({len(df)} rows, {df.index[0].date()} -> {df.index[-1].date()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

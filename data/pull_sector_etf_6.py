#!/usr/bin/env python3
"""Build data/sector_etf_prices.parquet: daily closes for the 6 defensive/cyclical XL* ETFs.

Consumer: strategy_defcyc.py (DefCycTactical). Its load_sector_etfs() reads
this file with pd.read_parquet(...).sort_index() and, when the file is
missing, falls back to the same recipe this builder uses:
    yf.download(SECTORS_DEF + SECTORS_CYC, start="1998-01-01",
                auto_adjust=True)["Close"], columns in ticker order, .ffill().

This builder does NOT re-download Yahoo: it derives the 6-panel as an exact
subset of data/sector_etf_prices_11.parquet (building that first via
data/pull_sector_etf_11.py if missing), keeping the 11-panel the single
Yahoo-derived source of truth for all sector-ETF prices. Verified Oct 10,
2026: the committed 6-panel is byte-value-identical to the 11-panel subset
(same Yahoo pull, same dates 1998-12-22 -> 2026-10-09).

Tickers: SECTORS_DEF = [XLU, XLP, XLV] (utilities, staples, health care),
SECTORS_CYC = [XLK, XLY, XLI] (tech, discretionary, industrials) — from
strategy_defcyc.py. Column order matches the defcyc loader (DEF + CYC).

No credentials needed (no download at all).

Usage:
    python3 data/pull_sector_etf_6.py            # no-op if panel exists
    python3 data/pull_sector_etf_6.py --force    # rebuild even if it exists

Idempotent: an existing non-empty sector_etf_prices.parquet is left
untouched unless --force is passed.
"""

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sector_etf_prices.parquet")
ELEVEN = os.path.join(HERE, "sector_etf_prices_11.parquet")
BUILDER_11 = os.path.join(HERE, "pull_sector_etf_11.py")

# From strategy_defcyc.py: SECTORS_DEF + SECTORS_CYC (loader column order).
TICKERS = ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI"]


def ensure_eleven():
    if os.path.exists(ELEVEN) and os.path.getsize(ELEVEN) > 0:
        return
    print("[pull_sector_etf_6] 11-panel missing - building it first via data/pull_sector_etf_11.py ...", flush=True)
    proc = subprocess.run([sys.executable, BUILDER_11], capture_output=True, text=True)
    if proc.returncode != 0 or not (os.path.exists(ELEVEN) and os.path.getsize(ELEVEN) > 0):
        raise RuntimeError(
            "[pull_sector_etf_6] could not build data/sector_etf_prices_11.parquet "
            f"(exit {proc.returncode}). Stderr tail: {proc.stderr[-800:]}\n"
            "Manual step: run python3 data/pull_sector_etf_11.py --force "
            "yourself, then re-run this builder."
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_sector_etf_6] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd

    ensure_eleven()
    px = pd.read_parquet(ELEVEN).sort_index()
    missing = [t for t in TICKERS if t not in px.columns]
    if missing:
        raise RuntimeError(
            f"[pull_sector_etf_6] 11-panel lacks tickers: {missing}.\n"
            "Manual step: rebuild the 11-panel with "
            "python3 data/pull_sector_etf_11.py --force, then re-run this builder."
        )
    sub = px[TICKERS].ffill()  # same .ffill() the defcyc loader applies
    print(
        f"[pull_sector_etf_6] derived 6-panel from 11-panel: shape {sub.shape}, "
        f"{sub.index[0].date()} -> {sub.index[-1].date()}"
    )

    from atomic_io import atomic_write_parquet

    atomic_write_parquet(sub, OUT)
    print(f"[pull_sector_etf_6] wrote {OUT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

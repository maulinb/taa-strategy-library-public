#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild data/asymstickynco_monthly.csv for the sandbox Asym-Sticky-NCO.

Monthly month-end closes (Jul 2018-Dec 2025, 90 rows) for the 11 GICS
sector SPDR ETFs + SPY + ^VIX + ^IRX, from the repo's shared
data/taa_prices.csv cache (same Yahoo Finance Adj Close data the
original panel was downloaded from — see _download_monthly() in
research/sandbox/sandbox_strategy_asymstickynco.py, whose taa_prices.csv fallback this mirrors
exactly: select the 14 columns, resample to month-end last, slice
2018-07-01..2026-01-01).

Run: python3 data/pull_asymstickynco_inputs.py
Registered in data/ensure_cache.py as:
    "asymstickynco_monthly.csv": "pull_asymstickynco_inputs.py"

REPRODUCIBILITY CAVEAT (QP sensitivity — see the strategy docstring):
a rebuild reproduces the pinned values only to ~1e-6 relative (float
representation of the same Yahoo closes), and the NCO QPs are sensitive
at that level, so a rebuilt panel may move the headline figures by
~0.5pp. The pinned cache committed in the repo is the exact-reproduction
source; quote its numbers (asym 14.16%/0.78/-15.22%, plain 10.10%/0.55/
-11.64%). If the rebuilt panel ever moves the smoke-test figures, update
the docstring measured-numbers lines — do not delete the published
targets.
"""

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "asymstickynco_monthly.csv")
TAA_PRICES = os.path.join(HERE, "taa_prices.csv")

SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]
TICKERS = SECTORS + ["SPY", "^VIX", "^IRX"]
DATA_START = "2018-07-01"
DATA_END = "2026-01-01"
EXPECTED_ROWS = 90
EXPECTED_FIRST = "2018-07-31"
EXPECTED_LAST = "2025-12-31"


def main():
    if not os.path.exists(TAA_PRICES) or os.path.getsize(TAA_PRICES) == 0:
        raise SystemExit(
            "pull_asymstickynco_inputs: data/taa_prices.csv is missing or empty. "
            "Rebuild it first (python3 data/pull_taa_prices.py) — no partial "
            "asymstickynco_monthly.csv will be written."
        )
    df = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True, usecols=["Date"] + TICKERS)
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[~df.index.isna()].sort_index()
    df.index = df.index.tz_localize(None)
    missing = [t for t in TICKERS if t not in df.columns or df[t].dropna().empty]
    if missing:
        raise SystemExit(
            f"pull_asymstickynco_inputs: no data for {missing} in data/taa_prices.csv — not writing a partial cache."
        )
    # Resample FIRST, then slice the monthly frame: slicing the daily
    # frame to 2026-01-01 first leaves an empty Jan-2026 bin (taa_prices
    # carries a 2026-01-01 calendar row), i.e. a 91st all-NaN row.
    m = df.resample("ME").last()
    m.index = m.index.tz_localize(None)
    m = m.loc[DATA_START:DATA_END]
    # Pinned column order is plain sorted() order (SPY, XLB..XLY, ^IRX, ^VIX).
    m = m.reindex(columns=sorted(m.columns))
    if len(m) != EXPECTED_ROWS or m.isna().sum().sum() > 0:
        raise SystemExit(
            f"pull_asymstickynco_inputs: rebuilt panel has {len(m)} rows "
            f"(expected {EXPECTED_ROWS}) with {int(m.isna().sum().sum())} NaNs — "
            "not writing it."
        )
    if str(m.index[0].date()) != EXPECTED_FIRST or str(m.index[-1].date()) != EXPECTED_LAST:
        raise SystemExit(
            "pull_asymstickynco_inputs: rebuilt panel spans "
            f"{m.index[0].date()}..{m.index[-1].date()} (expected "
            f"{EXPECTED_FIRST}..{EXPECTED_LAST}) — not writing it."
        )
    tmp = OUT + ".tmp"
    m.to_csv(tmp)
    os.replace(tmp, OUT)
    print(f"wrote {OUT} ({len(m)} month-end rows, {m.index[0].date()}..{m.index[-1].date()})")


if __name__ == "__main__":
    main()

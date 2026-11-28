#!/usr/bin/env python3
"""Pull daily OHLC (split/dividend-adjusted) for the Turtle ETF basket.

Writes data/turtle_etf_ohlc.parquet with a (field, ticker) MultiIndex
column layout: Open/High/Low/Close/Adj Close/Volume per ETF.

Basket: SPY (US equity), EFA (intl equity), TLT (long Treasuries),
GLD (gold), USO (oil), VNQ (REITs) -- the diversified cross-asset
basket used by strategy_turtle_multi.py and strategy_turtlesoup.py
(SPY leg). BIL (1-3m T-bills) -- the cash leg for
strategy_lean_examples.py (grot/grot_safety): its TOTAL return is
carried by the Adj Close column (raw Close is flat by construction;
distributions are the yield). Inceptions differ (EFA 2001, TLT 2002,
GLD/VNQ 2004, USO 2006, BIL 2007); the parquet simply carries NaN
before inception.

Update semantics (Oct 16, 2026): if the parquet already exists, only the
missing tail is downloaded and appended (top-up to the present day) —
no full rebuild. Pass --force for a full rebuild from 1993.
"""

import argparse
import os
import sys
import time

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "turtle_etf_ohlc.parquet")

TICKERS = ["SPY", "EFA", "TLT", "GLD", "USO", "VNQ", "BIL"]
START = "1993-01-01"


def _download(start=START, tickers=None):
    """Download + normalize with retry/backoff; returns DataFrame or None."""
    tickers = list(tickers) if tickers is not None else TICKERS
    # Retry with backoff on Yahoo rate limits (429). Per repo rule: never
    # silently skip data — retry, then fail loudly if still blocked.
    px = None
    for attempt in range(5):
        try:
            px = yf.download(tickers, start=start, auto_adjust=False, progress=False)
            if px is not None and not px.empty:
                break
        except Exception as e:  # noqa: BLE001
            print(f"  Attempt {attempt + 1}/5 failed: {e}", flush=True)
        if attempt < 4:
            wait = 60 * (2**attempt)  # 60s, 120s, 240s, 480s
            print(f"  Retrying in {wait}s...", flush=True)
            time.sleep(wait)
    if px is None or px.empty:
        return None
    # yfinance: columns (field, ticker) when multiple tickers; a single
    # ticker comes back with a flat field index -- normalize both to
    # (ticker, field) so callers see one layout.
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.swaplevel(0, 1)
        px = px.sort_index(axis=1)
    else:
        px.columns = pd.MultiIndex.from_product([tickers, px.columns])
        px = px.sort_index(axis=1)
    got = set(px.columns.get_level_values(0)) if isinstance(px.columns, pd.MultiIndex) else set()
    missing = [t for t in tickers if t not in got or px[t].dropna(how="all").empty]
    if missing:
        print(f"[pull_turtle_etf_ohlc] no data for {missing}", flush=True)
        return None
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    start = (last - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    new = _download(start=start)
    if new is None or new.empty:
        print(f"[pull_turtle_etf_ohlc] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    # Backfill for tickers added to TICKERS after the parquet was first
    # built (e.g. BIL, added Nov 2026): the 7-day tail download above
    # cannot supply their history, so download each such ticker's full
    # history once and merge it in. A ticker counts as "new" when the
    # existing parquet holds no data for it at all. Failing loudly
    # here: a partial cache (new ticker, tail only) would silently
    # truncate that ticker's history for every consumer.
    new_tickers = [
        t for t in TICKERS if t not in existing.columns.get_level_values(0) or existing[t].dropna(how="all").empty
    ]
    for t in new_tickers:
        full = _download(start=START, tickers=[t])
        if full is None or full.empty:
            raise SystemExit(
                f"[pull_turtle_etf_ohlc] full-history download for newly added {t} "
                "returned no data after 5 attempts (rate-limited?); not writing a partial cache."
            )
        merged = merged.combine_first(full).sort_index()
        merged = merged[~merged.index.duplicated(keep="last")].sort_index()
        print(
            f"[pull_turtle_etf_ohlc] backfilled {t}: {full.index[0].date()} -> "
            f"{full.index[-1].date()} ({len(full)} rows)",
            flush=True,
        )
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_turtle_etf_ohlc] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="full rebuild from 1993 even if the parquet exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    print("Downloading Turtle ETF OHLC via yfinance...", flush=True)
    px = _download()
    if px is None or px.empty:
        raise SystemExit(
            "pull_turtle_etf_ohlc: download returned no data "
            "after 5 attempts (rate-limited?); not writing an empty cache."
        )
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    print(f"Wrote {OUT} {px.shape} {px.index[0].date()} -> {px.index[-1].date()}")


if __name__ == "__main__":
    main()

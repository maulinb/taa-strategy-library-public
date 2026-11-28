#!/usr/bin/env python3
"""Pull daily OHLC (split/dividend-adjusted) for the overnight strategies.

Downloads Open/High/Low/Close/Volume with auto_adjust=True for the 13
tickers strategy_overnight.py needs (SPY, BIL, and the 11 Select Sector
SPDRs), from 2005-01-01.

Writes data/overnight_ohlc.parquet with a (ticker, field) MultiIndex
column layout (the sgtrend/turtle convention), index = trading-day dates
(tz-naive). Registered in data/ensure_cache.py so strategy_overnight.py
regenerates it on demand.

Why a cached panel (Nov 2026): strategy_overnight.py used to call
yf.download at run time. TAA_OFFLINE=1 only patches socket.connect, and
yfinance via curl_cffi/libcurl bypasses it, so the overnight modes pulled
live data on every run — their End date moved 11-13 -> 11-17 between runs
and the frozen-vintage claim did not hold for them. The panel file is
TRACKED in git (sgtrend_etf_ohlc.parquet precedent) so the vintage is
pinned; this builder exists for the first build and for top-ups.

Update semantics: if the parquet already exists, only the missing tail
is downloaded and appended (top-up to the present day) — no full rebuild.
Pass --force for a full rebuild from 2005-01-01.
"""

import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "overnight_ohlc.parquet")

# Same order as DATA_SOURCES["yahoo"] in strategy_overnight.py.
TICKERS = [
    "SPY",
    "BIL",
    "XLB",
    "XLC",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLRE",
    "XLU",
    "XLV",
    "XLY",
]
FIELDS = ["Open", "High", "Low", "Close", "Volume"]
START = "2005-01-01"


def _download(start=START):
    """Download + normalize; returns DataFrame or None."""
    import yfinance as yf

    px = yf.download(TICKERS, start=start, auto_adjust=True, progress=False)
    if px is None or getattr(px, "empty", True):
        return None
    # yfinance: columns (field, ticker) when multiple tickers.
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.swaplevel(0, 1)
        px = px.sort_index(axis=1)
    else:  # defensive: single-ticker flat columns (not expected for 13)
        px.columns = pd.MultiIndex.from_product([TICKERS, px.columns])
    lvl = px.columns.get_level_values(0)
    missing = [t for t in TICKERS if t not in set(lvl)]
    if missing:
        print(f"[pull_overnight_ohlc] download missing tickers: {missing}", flush=True)
        return None
    # Canonical per-ticker field order; drop anything unexpected.
    px = px.reindex(columns=pd.MultiIndex.from_product([TICKERS, FIELDS]))
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    px = px[~px.index.duplicated(keep="last")]
    return px


def _validate(px):
    """Fail loudly on a partial panel — never write one. Returns None if OK,
    else an error string."""
    if px is None or px.empty:
        return "download returned no rows"
    for t in TICKERS:
        sub = px[t].dropna(how="all")
        if sub.empty:
            return f"ticker {t} has no rows in the download"
        if sub[FIELDS].isna().all(axis=None):
            return f"ticker {t} is all-NaN"
    return None


def _report(px, label):
    firsts = {t: px[t]["Close"].first_valid_index() for t in TICKERS}
    print(
        f"[pull_overnight_ohlc] {label}: {OUT} {px.shape} {px.index[0].date()} -> {px.index[-1].date()}",
        flush=True,
    )
    for t in TICKERS:
        fv = firsts[t]
        print(f"  {t}: first Close {fv.date() if fv is not None else None}", flush=True)


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    start = (last - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    new = _download(start=start)
    err = _validate(new)
    if err is not None:
        print(f"[pull_overnight_ohlc] top-up download invalid ({err}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_overnight_ohlc] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="full rebuild from 2005-01-01 even if the parquet exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    print("Downloading overnight OHLC panel via yfinance (13 tickers, 2005+)...", flush=True)
    px = _download()
    err = _validate(px)
    if err is not None:
        raise SystemExit(f"[pull_overnight_ohlc] download invalid ({err}); not writing an empty/partial parquet.")
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    _report(px, "wrote")


if __name__ == "__main__":
    main()

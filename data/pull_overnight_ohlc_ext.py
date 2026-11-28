#!/usr/bin/env python3
"""Pull daily OHLC (split/dividend-adjusted) for the overnight strategies'
_extended modes (lowdd batch E2, Nov 2026).

Twin of data/pull_overnight_ohlc.py with an earlier START (1993-01-01
instead of 2005-01-01) and a separate output file,
data/overnight_ohlc_ext.parquet. The _ext modes (overnight_momentum_ext,
haghani_overnight_ext, sector_overnight_ls_ext) read this file; the
original modes keep reading data/overnight_ohlc.parquet, byte-identical.

Why a separate file (not a rebuild in place): rebuilding
overnight_ohlc.parquet to 1993 would silently extend the ORIGINAL modes'
windows too. The _ext program keeps originals untouched, so the extended
vintage lives in its own tracked file.

Build semantics (Nov 25, 2026 — the shipped file was built this way):
  * Pre-2005 rows come from a fresh yfinance download (1993-01-01+).
  * The 2005-01-03 -> 2026-11-18 slice is copied VERBATIM from
    data/overnight_ohlc.parquet (max abs diff 0.0, verified from file
    bytes) — a fresh download differs from the pinned file by ~1e-6
    relative (float rounding), which would break the _ext modes'
    overlap bar (reproduce the originals' figures to the digit).
  * The tail (2026-11-19 -> 2026-11-24, last complete close) comes from
    the fresh download; the partial current-day row is dropped.
  * Top-up (no --force): same append-only refresh as the original
    builder — download from just before the last stored date and merge,
    new data wins.

Registered in data/ensure_cache.py so strategy_overnight.py regenerates
it on demand. The file is TRACKED in git (sgtrend precedent) so the
vintage is pinned.
"""

import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "overnight_ohlc_ext.parquet")
ORIG = os.path.join(HERE, "overnight_ohlc.parquet")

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
START = "1993-01-01"
# First date of the pinned original panel: rows from here on are copied
# verbatim from overnight_ohlc.parquet on a full rebuild (see module
# docstring). The seam's overnight leg (2005-01-03) uses the fresh
# download's 2004-12-31 close, consistent to ~1e-6 relative.
ORIG_START = "2005-01-03"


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
        print(f"[pull_overnight_ohlc_ext] download missing tickers: {missing}", flush=True)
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
        f"[pull_overnight_ohlc_ext] {label}: {OUT} {px.shape} {px.index[0].date()} -> {px.index[-1].date()}",
        flush=True,
    )
    for t in TICKERS:
        fv = firsts[t]
        print(f"  {t}: first Close {fv.date() if fv is not None else None}", flush=True)


def _build_full():
    """Full rebuild: fresh 1993+ download, with the original panel's
    window copied verbatim (see module docstring), partial current-day
    row dropped."""
    print("Downloading overnight OHLC panel via yfinance (13 tickers, 1993+)...", flush=True)
    px = _download()
    err = _validate(px)
    if err is not None:
        raise SystemExit(f"[pull_overnight_ohlc_ext] download invalid ({err}); not writing an empty/partial parquet.")
    # Drop a partial current-day row: the last row is only complete once
    # the market has closed. Keep through yesterday (local date).
    today = pd.Timestamp.now().normalize()
    px = px.loc[px.index < today]
    if os.path.exists(ORIG):
        orig = pd.read_parquet(ORIG).sort_index()
        orig.index = pd.to_datetime(orig.index).tz_localize(None)
        lo, hi = pd.Timestamp(ORIG_START), orig.index.max()
        # Replace the overlap slice with the pinned file's verbatim rows.
        px = px.loc[px.index < lo]
        px = pd.concat([px, orig]).sort_index()
        px = px[~px.index.duplicated(keep="last")].sort_index()
        print(f"[pull_overnight_ohlc_ext] verbatim slice {lo.date()} -> {hi.date()} copied from {ORIG}", flush=True)
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    _report(px, "wrote")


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
        print(f"[pull_overnight_ohlc_ext] top-up download invalid ({err}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_overnight_ohlc_ext] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="full rebuild from 1993-01-01 even if the parquet exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    return _build_full()


if __name__ == "__main__":
    main()

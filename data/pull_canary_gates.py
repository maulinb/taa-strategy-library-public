#!/usr/bin/env python3
"""Pull daily closes for the canary-gate panel: TIP, VIX (^VIX), HYG.

Writes data/canary_gates_daily.parquet with columns
TIP_Close/VIX_Close/HYG_Close, DatetimeIndex named 'Date'.

Update semantics (Oct 16, 2026): if the parquet already exists, only the
missing tail is downloaded and appended (top-up to the present day) —
no full rebuild. Pass --force for a full rebuild from START.
"""

import argparse
import os
import sys
import time

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "canary_gates_daily.parquet")
# Yahoo ticker -> output column
TICKERS = {"TIP": "TIP_Close", "^VIX": "VIX_Close", "HYG": "HYG_Close"}
START = "2014-01-01"
COLS = ["TIP_Close", "VIX_Close", "HYG_Close"]


def _download(start=START):
    """Download + normalize; returns DataFrame or None."""
    d = yf.download(list(TICKERS), start=start, auto_adjust=False, progress=False, threads=True)
    if d is None or getattr(d, "empty", True):
        return None
    if isinstance(d.columns, pd.MultiIndex):
        cl = d["Close"]
    else:
        cl = d.to_frame()
    # Map Yahoo tickers -> output columns.
    flat = {}
    for yt, col in TICKERS.items():
        if isinstance(cl.columns, pd.MultiIndex):
            match = [c for c in cl.columns if str(c[0]).strip() == yt or str(c[1]).strip() == yt]
            s = cl[match[0]] if match else None
        else:
            s = cl[yt] if yt in cl.columns else None
        if s is None:
            return None
        flat[col] = s
    out = pd.DataFrame(flat)
    out.index = pd.to_datetime(out.index).tz_localize(None)
    out.index.name = "Date"
    out = out[COLS].sort_index()
    if out.empty or out.dropna(how="all").empty:
        return None
    empty_cols = [c for c in COLS if out[c].dropna().empty]
    if empty_cols:
        return None
    return out


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    start = (last - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    new = None
    for attempt in range(1, 4):
        try:
            new = _download(start=start)
            if new is not None:
                break
        except Exception:  # noqa: BLE001
            pass
        if attempt < 3:
            time.sleep(1.5 * attempt)
    if new is None or new.empty:
        print(f"[pull_canary_gates] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    merged.index.name = "Date"
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged[COLS], OUT)
    print(
        f"[pull_canary_gates] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="full rebuild from START even if the parquet exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    print(f"[pull_canary_gates] downloading TIP/^VIX/HYG from Yahoo (start={START}) ...", flush=True)
    d = _download()
    if d is None or d.empty:
        raise SystemExit("[pull_canary_gates] download returned no data; not writing an empty parquet.")
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(d, OUT)
    print(f"[pull_canary_gates] wrote {OUT} {d.shape} {d.index[0].date()} -> {d.index[-1].date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

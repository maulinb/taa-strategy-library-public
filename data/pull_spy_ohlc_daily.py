#!/usr/bin/env python3
"""Pull daily OHLCV for SPY (Yahoo Finance).

Writes data/spy_ohlc_daily.parquet with lowercase columns
open/high/low/close/volume, DatetimeIndex named 'date'.

Consumers: strategy_bearfade.py, strategy_nr7.py, strategy_sts.py,
strategy_tdseq.py, strategy_nrtz.py (read via read_ohlc_parquet).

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
OUT = os.path.join(HERE, "spy_ohlc_daily.parquet")
TICKER = "SPY"
START = "1999-01-01"
COLS = ["open", "high", "low", "close", "volume"]


def _download(start=START):
    """Download + normalize; returns DataFrame or None."""
    d = yf.download(TICKER, start=start, auto_adjust=False, progress=False, threads=True)
    if d is None or getattr(d, "empty", True):
        return None
    # Flatten MultiIndex columns -> field names, lowercase.
    if isinstance(d.columns, pd.MultiIndex):
        lvl = d.columns.get_level_values(0)
        # yfinance nests as (field, ticker) or (price, ticker, field)
        fields = [str(c).lower() for c in lvl]
        d.columns = fields
    else:
        d.columns = [str(c).lower() for c in d.columns]
    # Keep only OHLCV, drop duplicate field columns if any.
    d = d[[c for c in COLS if c in d.columns]]
    d = d.loc[:, ~d.columns.duplicated(keep="first")]
    d.index = pd.to_datetime(d.index).tz_localize(None)
    d.index.name = "date"
    d = d.sort_index()
    if d.empty or d["close"].dropna().empty:
        return None
    return d[COLS]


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
        print(f"[pull_spy_ohlc_daily] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    merged.index.name = "date"
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged[COLS], OUT)
    print(
        f"[pull_spy_ohlc_daily] topped up {OUT}: {last.date()} -> "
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

    print(f"[pull_spy_ohlc_daily] downloading {TICKER} OHLCV from Yahoo (start={START}) ...", flush=True)
    d = _download()
    if d is None or d.empty:
        raise SystemExit("[pull_spy_ohlc_daily] download returned no data; not writing an empty parquet.")
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(d, OUT)
    print(f"[pull_spy_ohlc_daily] wrote {OUT} {d.shape} {d.index[0].date()} -> {d.index[-1].date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Build data/sector_etf_prices_11.parquet: daily closes for the 11 XL* sector ETFs.

Consumers: strategy_sector_zarattini.py, strategy_sector_hec.py,
strategy_sector_varadi.py, strategy_sector_sarwar.py, strategy_sector_compass.py,
strategy_sector_miao.py, strategy_sector_asalpha.py, strategy_sector_rbi.py,
strategy_sector_andreu.py, strategy_sector_graph.py, strategy_sector_sassetti.py,
strategy_sector_bcm.py, strategy_sector_finimize.py, strategy_sector_dns.py,
strategy_sector_blacklitterman.py, strategy_sectordef.py.
Each reads it with pd.read_parquet(...).sort_index() and slices the tickers
it needs (monthly resample to ME, last close).

SOURCE: Yahoo Finance (yfinance), auto_adjust=True (adjusted = total-return
close: splits AND distributions reinvested), start 1998-12-01 (first common
trade date 1998-12-22, the XLB/XLE/XLF/XLI/XLK/XLP/XLU/XLV/XLY inception week).
XLC starts 2018-06-18, XLRE starts 2015-10-07 — leading NaNs for those two are
honest (ETF did not exist), not gaps; the 6-panel builder (pull_sector_etf_6.py)
derives its subset from this file. Column order matches the universe as
documented in strategy_sector_blacklitterman.py's PAPER-UNIQUE ITEMS.

DATA-VINTAGE CAVEAT: Yahoo adjusted closes are revised for splits/dividends
after the fact (fine for return math) but the panel has no announcement-date
metadata. The strategies resample to month-end closes and use lookback
momentum, so the caveat is directional only, like the other Yahoo panels.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_sector_etf_11.py            # top-up to present day if panel exists
    python3 data/pull_sector_etf_11.py --force    # rebuild even if it exists

Idempotent: an existing non-empty sector_etf_prices_11.parquet is topped
up to the present day (missing tail appended) unless --force is passed,
which rebuilds from START.
"""

import argparse
import os
import sys
import time

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sector_etf_prices_11.parquet")

# Order as documented in strategy_sector_blacklitterman.py PAPER-UNIQUE ITEMS.
TICKERS = ["XLU", "XLP", "XLV", "XLK", "XLY", "XLI", "XLB", "XLC", "XLE", "XLF", "XLRE"]
START = "1998-12-01"


def _from_yahoo(start=START):
    d = yf.download(TICKERS, start=start, auto_adjust=True, progress=False, threads=True)
    if d is None or getattr(d, "empty", True):
        return None
    if isinstance(d.columns, pd.MultiIndex):
        cl = d["Close"]
    else:
        cl = d.to_frame()
        cl.columns = TICKERS
    cl.columns = [c if isinstance(c, str) else c[1] for c in cl.columns]
    missing = [t for t in TICKERS if t not in cl.columns]
    if missing:
        return None
    cl = cl[TICKERS].sort_index()
    cl.index = pd.to_datetime(cl.index).tz_localize(None)
    if cl.empty:
        return None
    empty_cols = [t for t in TICKERS if cl[t].dropna().empty]
    if empty_cols:
        return None
    return cl


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches dividend/split revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    start = (last - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    new = None
    for attempt in range(1, 4):
        try:
            new = _from_yahoo(start=start)
            if new is not None:
                break
        except Exception:  # noqa: BLE001
            pass
        if attempt < 3:
            time.sleep(1.5 * attempt)
    if new is None or new.empty:
        print(f"[pull_sector_etf_11] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_sector_etf_11] topped up {OUT}: {last.date()} -> "
        f"{merged.index.max().date()} "
        f"({len(merged) - len(existing)} rows added)",
        flush=True,
    )
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        return _top_up()

    print(f"[pull_sector_etf_11] downloading {len(TICKERS)} sector ETFs from Yahoo (start={START}) ...", flush=True)

    def _from_taa_prices():
        taa = os.path.join(HERE, "taa_prices.csv")
        if not (os.path.exists(taa) and os.path.getsize(taa) > 0):
            return None
        print("[pull_sector_etf_11] Yahoo empty; falling back to taa_prices.csv", flush=True)
        px = pd.read_csv(taa, index_col=0, parse_dates=True)
        missing = [t for t in TICKERS if t not in px.columns]
        if missing:
            print(f"[pull_sector_etf_11] taa_prices.csv missing columns: {missing}", flush=True)
            return None
        cl = px[TICKERS].sort_index()
        cl.index = pd.to_datetime(cl.index).tz_localize(None)
        # Drop all-NaN rows (taa_prices weekend stubs); keep XL* history.
        cl = cl.dropna(how="all")
        if cl.empty:
            return None
        empty_cols = [t for t in TICKERS if cl[t].dropna().empty]
        if empty_cols:
            print(f"[pull_sector_etf_11] taa_prices empty for {empty_cols}", flush=True)
            return None
        return cl

    cl = None
    last_err = None
    for attempt in range(1, 4):
        try:
            cl = _from_yahoo()
            if cl is not None:
                break
            print(f"[pull_sector_etf_11] Yahoo empty/incomplete (attempt {attempt}/3)", flush=True)
        except Exception as e:
            last_err = e
            print(f"[pull_sector_etf_11] Yahoo error attempt {attempt}/3: {type(e).__name__}: {e}", flush=True)
        if attempt < 3:
            time.sleep(1.5 * attempt)
    if cl is None:
        cl = _from_taa_prices()
    if cl is None:
        detail = f" last Yahoo error: {last_err}" if last_err else ""
        raise RuntimeError(
            "[pull_sector_etf_11] Yahoo download returned no data and "
            "taa_prices.csv fallback also failed." + detail + "\n"
            "Manual step: check network access to query1.finance.yahoo.com "
            "or ensure data/taa_prices.csv has XL* columns, then re-run: "
            "python3 data/pull_sector_etf_11.py --force"
        )
    for t in TICKERS:
        n = cl[t].notna().sum()
        print(
            f"[pull_sector_etf_11]   {t}: {n} obs, "
            f"{cl[t].first_valid_index().date()} -> {cl[t].last_valid_index().date()}"
        )

    from atomic_io import atomic_write_parquet

    atomic_write_parquet(cl, OUT)
    print(f"[pull_sector_etf_11] wrote {OUT}: shape {cl.shape}, {cl.index[0].date()} -> {cl.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

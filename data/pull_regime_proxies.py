#!/usr/bin/env python3
"""Pull daily closes for SPY and QQQ (regime-filter proxies).

Writes data/regime_proxies.parquet with columns SPY, QQQ (dividend/
split-adjusted closes) from 1990-01-01 via yfinance.

Used by strategy_ramp.py for the SPX/NDX 200-day trend-regime filters
(SPY ~ S&P 500, QQQ ~ Nasdaq-100; documented approximation — the paper
uses the indices themselves).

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
OUT = os.path.join(HERE, "regime_proxies.parquet")
TICKERS = ["SPY", "QQQ"]
START = "1990-01-01"


def _from_yahoo(start=START):
    px = yf.download(TICKERS, start=start, auto_adjust=False, progress=False, threads=True)
    if px is None or getattr(px, "empty", True):
        return None
    if isinstance(px.columns, pd.MultiIndex):
        closes = px["Adj Close"].copy()
    else:
        closes = px[["Adj Close"]].copy()
    closes.columns = [str(c) for c in closes.columns]
    missing = [t for t in TICKERS if t not in closes.columns]
    if missing:
        return None
    closes = closes[TICKERS].sort_index()
    closes.index = pd.to_datetime(closes.index).tz_localize(None)
    if closes.empty:
        return None
    empty_cols = [c for c in closes.columns if closes[c].dropna().empty]
    if empty_cols:
        return None
    return closes


def _top_up():
    """Append-only refresh: download from just before the last stored date
    (overlap catches dividend/split revisions) and merge, new data wins."""
    existing = pd.read_parquet(OUT)
    existing.index = pd.to_datetime(existing.index).tz_localize(None)
    last = existing.index.max().normalize()
    # Overlap 7 calendar days so post-hoc adjusted-close revisions land.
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
        print(f"[pull_regime_proxies] top-up download empty (last {last.date()}); keeping existing.", flush=True)
        return 0
    merged = new.combine_first(existing).sort_index()
    merged = merged[~merged.index.duplicated(keep="last")].sort_index()
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(merged, OUT)
    print(
        f"[pull_regime_proxies] topped up {OUT}: {last.date()} -> "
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

    print(f"[pull_regime_proxies] downloading {TICKERS} from Yahoo (start={START}) ...", flush=True)

    def _from_taa_prices():
        taa = os.path.join(HERE, "taa_prices.csv")
        if not (os.path.exists(taa) and os.path.getsize(taa) > 0):
            return None
        print("[pull_regime_proxies] Yahoo empty; falling back to taa_prices.csv", flush=True)
        px = pd.read_csv(taa, index_col=0, parse_dates=True)
        missing = [t for t in TICKERS if t not in px.columns]
        if missing:
            print(f"[pull_regime_proxies] taa_prices.csv missing columns: {missing}", flush=True)
            return None
        closes = px[TICKERS].sort_index()
        closes.index = pd.to_datetime(closes.index).tz_localize(None)
        closes = closes.dropna(how="all")
        if closes.empty:
            return None
        empty_cols = [c for c in closes.columns if closes[c].dropna().empty]
        if empty_cols:
            print(f"[pull_regime_proxies] taa_prices empty for {empty_cols}", flush=True)
            return None
        return closes

    closes = None
    last_err = None
    for attempt in range(1, 4):
        try:
            closes = _from_yahoo()
            if closes is not None:
                break
            print(f"[pull_regime_proxies] Yahoo empty/incomplete (attempt {attempt}/3)", flush=True)
        except Exception as e:
            last_err = e
            print(f"[pull_regime_proxies] Yahoo error attempt {attempt}/3: {type(e).__name__}: {e}", flush=True)
        if attempt < 3:
            time.sleep(1.5 * attempt)
    if closes is None:
        closes = _from_taa_prices()
    if closes is None:
        detail = f" last Yahoo error: {last_err}" if last_err else ""
        raise RuntimeError(
            "[pull_regime_proxies] Yahoo download returned no data and "
            "taa_prices.csv fallback also failed." + detail + "\n"
            "Manual step: check network access to query1.finance.yahoo.com "
            "or ensure data/taa_prices.csv has SPY/QQQ columns, then re-run: "
            "python3 data/pull_regime_proxies.py"
        )

    for t in TICKERS:
        n = closes[t].notna().sum()
        print(
            f"[pull_regime_proxies]   {t}: {n} obs, "
            f"{closes[t].first_valid_index().date()} -> "
            f"{closes[t].last_valid_index().date()}",
            flush=True,
        )

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(closes, OUT)
    print(f"Wrote {OUT} {closes.shape} {closes.index[0].date()} -> {closes.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main() or 0)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

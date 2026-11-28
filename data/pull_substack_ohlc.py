#!/usr/bin/env python3
"""Daily OHLC builder for the Oct-2026 Substack-sourced strategy batch.

Downloads Open/High/Low/Close (split- and dividend-adjusted) for the
tickers used by strategy_cutlerrsi, strategy_rebalflow,
strategy_donchian_ma, strategy_atrtiming, and strategy_vixburst
(via taa_prices.csv closes where OHLC is not needed).

Writes data/substack_ohlc.parquet with columns
<field>_<ticker> (Open/High/Low/Close), index = trading-day dates.
Registered in data/ensure_cache.py BUILDERS so strategies regenerate
it on demand.
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "substack_ohlc.parquet")

TICKERS = [
    "SPY",
    "QQQ",
    "EFA",
    "EEM",
    "GLD",
    "TLT",
    "DBC",
    "^VIX",
    "VIXY",
    "PSQ",
]  # PSQ added 2026-10-23 for sandbox_strategy_ibsmeanrev
FIELDS = ["Open", "High", "Low", "Close"]
START = "1993-01-01"


def main():
    import yfinance as yf

    print(f"pull_substack_ohlc: downloading OHLC for {len(TICKERS)} t tickers since {START} ...", flush=True)
    frames = {}
    for t in TICKERS:
        df = yf.download(t, start=START, auto_adjust=True, progress=False, timeout=60)
        if df is None or df.empty:
            print(f"  WARNING: no data for {t}", file=sys.stderr)
            continue
        # yfinance returns MultiIndex columns when multiple fields requested
        # via this call shape; normalize to plain field names.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] if c[0] else c[1] for c in df.columns]
        name = t.lstrip("^")
        for f in FIELDS:
            if f in df.columns:
                frames[f"{f}_{name}"] = df[f].astype(float)
        print(f"  {t}: {len(df)} rows", flush=True)
    missing = [t for t in TICKERS if f"Close_{t.lstrip('^')}" not in frames]
    if missing:
        # A partial cache is worse than none: ensure_cache would treat it as
        # complete and strategies fail later with KeyError (e.g. High_SPY).
        raise SystemExit(f"pull_substack_ohlc: no data for {missing}; not writing a partial cache.")
    out = pd.DataFrame(frames).sort_index()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    out = out[~out.index.duplicated(keep="first")]
    if out.empty:
        raise SystemExit("pull_substack_ohlc: empty panel after download; not writing an empty cache.")
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(out, OUT)
    print(f"wrote {OUT}: {out.shape}, {out.index.min().date()} -> {out.index.max().date()}")


if __name__ == "__main__":
    main()

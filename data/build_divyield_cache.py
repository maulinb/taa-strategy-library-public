#!/usr/bin/env python3
"""Build data/divyield_ttm.csv: monthly trailing-12m dividend yield panel.

For each ticker and month-end T:
    yield[T] = sum(cash dividends with ex-date in (T - 12m, T]) / close[T]

Cash dividends are never revised, so no PIT filtering is needed. Tickers
with no dividend history are non-payers -> yield 0.0 (meaningful for
ranking, NOT NaN).

Registered in data/ensure_cache.py as "divyield_ttm.csv". If the raw
divhist_cache.csv is missing, pull_divhist.py is run first.

Consumer: strategy_conservative.py (net payout yield leg).
"""

import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DIVHIST = os.path.join(HERE, "divhist_cache.csv")
OUT = os.path.join(HERE, "divyield_ttm.csv")


def main():
    from ensure_cache import ensure_cache

    # sp500_ohlcv.parquet is gitignored (regenerable price cache) and may not
    # exist in a fresh clone; ensure it before reading.
    ensure_cache("sp500_ohlcv.parquet")
    if not os.path.exists(DIVHIST) or os.path.getsize(DIVHIST) == 0:
        print("divhist_cache.csv missing; running pull_divhist.py ...", flush=True)
        subprocess.run([sys.executable, os.path.join(HERE, "pull_divhist.py"), "--workers", "12"], check=True)

    px = pd.read_parquet(os.path.join(REPO, "data", "sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float)
    closes_m = closes.resample("ME").last()
    months = closes_m.index[closes_m.index >= "2015-01-31"]

    dh = pd.read_csv(DIVHIST, parse_dates=["date"])
    dh["ym"] = dh["date"].values.astype("datetime64[M]")

    out = pd.DataFrame(0.0, index=months, columns=closes_m.columns)
    for sym, g in dh.groupby("symbol"):
        if sym not in closes_m.columns:
            continue
        # monthly dividend sums aligned to month-ends
        per = g.groupby("ym")["dividend"].sum()
        per.index = per.index + pd.offsets.MonthEnd(0)
        per = per.reindex(months, fill_value=0.0)
        ttm = per.rolling(12, min_periods=1).sum()
        px_m = closes_m[sym].reindex(months)
        with np.errstate(divide="ignore", invalid="ignore"):
            y = (ttm / px_m).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        out[sym] = y.values
    if out.empty:
        raise SystemExit("[build_divyield_cache] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    print(f"wrote {OUT} {out.shape}", flush=True)


if __name__ == "__main__":
    main()

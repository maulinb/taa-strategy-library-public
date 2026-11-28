#!/usr/bin/env python3
"""Build data/scoutd_oct2026_daily.parquet: daily adjusted OHLC (Yahoo) for
the Scout-D Oct-27-2026 hunt builds.

Tickers: FXI (Kryptera IBS short), TLT/PDBC/GLDM/UUP/FXF/SH (Renevier
Adaptive Hedge), SPY/GLD/IEF/GDE/NTSX (Stacked Trend Allocator),
SPY/EFA/EEM/LQD/TLT/BWX/TIP/DBC/GLD/VNQ (Faber Trinity As Published),
BIL (cash leg). Adjusted OHLC: raw OHLC scaled by AdjClose/Close so
dividends/splits are total-return consistent (IBS uses same-day ranges,
so the scaling barely matters, but it keeps closes consistent).

SOURCE: Yahoo Finance (public, no credentials). FXI starts 2004-10-08;
BWX 2007-10-11; PDBC 2014-11-07; GLDM 2018-06-26; GDE/NTSX per Yahoo.

Usage:
    python3 data/pull_scoutd_oct2026.py            # no-op if parquet exists
    python3 data/pull_scoutd_oct2026.py --force    # rebuild even if exists

Idempotent: an existing non-empty parquet is left untouched unless
--force is passed. Fails loudly (no empty file) if the download is empty.
"""

import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "scoutd_oct2026_daily.parquet")
TICKERS = [
    "FXI",
    "TLT",
    "PDBC",
    "GLDM",
    "UUP",
    "FXF",
    "SH",
    "SPY",
    "GLD",
    "IEF",
    "EFA",
    "EEM",
    "LQD",
    "BWX",
    "TIP",
    "DBC",
    "VNQ",
    "GDE",
    "NTSX",
    "BIL",
]
START = "1993-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_scoutd_oct2026] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_scoutd_oct2026] downloading {len(TICKERS)} tickers from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKERS, start=START, auto_adjust=False, progress=False, group_by="ticker")
    frames = {}
    missing = []
    for t in TICKERS:
        try:
            sub = d[t]
        except KeyError:
            print(f"[pull_scoutd_oct2026] WARNING: no data for {t}")
            missing.append(t)
            continue
        sub = sub.dropna(how="all")
        if sub.empty:
            print(f"[pull_scoutd_oct2026] WARNING: empty data for {t}")
            missing.append(t)
            continue
        adj = sub["Adj Close"].astype(float)
        ratio = (adj / sub["Close"].astype(float)).replace([float("inf"), float("-inf")], float("nan"))
        for field in ("Open", "High", "Low", "Close"):
            frames[f"{field}_{t}"] = sub[field].astype(float) * ratio
        frames[f"AdjClose_{t}"] = adj
    out = pd.DataFrame(frames).sort_index()
    out.index = pd.to_datetime(out.index)
    out = out[~out.index.duplicated(keep="first")]
    if missing:
        raise SystemExit(f"[pull_scoutd_oct2026] no data for {missing}; not writing a partial cache.")
    if out.empty:
        raise SystemExit("[pull_scoutd_oct2026] download returned no rows (rate-limited?); not writing an empty cache.")
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(out, OUT)
    print(
        f"[pull_scoutd_oct2026] wrote {OUT} ({len(out)} rows, "
        f"{out.index[0].date()} -> {out.index[-1].date()}, "
        f"{len(out.columns)} cols)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build data/vfisx_daily.csv: daily VFISX adjusted close (total return).

Consumer: strategy_stockmom2.py (load_vfisx_daily):
    df = pd.read_csv(VFISX_CSV, index_col=0, parse_dates=True)
    col = df.columns[0]
    return df[col].astype(float).sort_index()
VFISX is the cash-slot ticker for the 18 stockmom2 mom3_* modes (the longest-dated
T-bill mutual fund with usable history; inception 1991-10-28; the strategy
docstring documents the rejected alternatives: VUSXX, FSLXX, TBILX, BIL).
The series is reindexed to the equity panel and ffill'ed, then used as the
cash slot's daily price leg.

SOURCE: Yahoo Finance (yfinance) VFISX, start 1991-10-28 (inception),
auto_adjust=True. For a mutual fund, Yahoo's adjusted close reinvests
distributions, so it IS the daily total-return series — exactly what the
strategy docstring describes ("yfinance Adj Close = total return,
1991-10-28 -> 2026-10-09, 8,800 obs").

DATA-VINTAGE CAVEAT: mutual-fund NAVs post after market close; Yahoo stamps
them to the trade date. Adjusted closes are revised when distributions are
declared — fine for return math, not for ex-date event studies.

No credentials needed (Yahoo is public; Yahoo DOES serve VFISX — it is
already present as a column in data/daa_prices.csv).

Usage:
    python3 data/pull_vfisx_daily.py            # no-op if CSV exists
    python3 data/pull_vfisx_daily.py --force    # rebuild even if it exists

Idempotent: an existing non-empty vfisx_daily.csv is left untouched unless
--force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vfisx_daily.csv")
TICKER = "VFISX"
START = "1991-10-28"  # VFISX inception (per strategy_stockmom2.py)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_vfisx_daily] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_vfisx_daily] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        s = d["Close"]
        s = s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s
    else:
        s = d["Close"] if "Close" in d.columns else d.iloc[:, 0]
    s = s.astype(float).dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    s = s.sort_index()
    if s.empty:
        raise RuntimeError(
            "[pull_vfisx_daily] Yahoo returned no VFISX data.\n"
            "Manual step: verify VFISX on finance.yahoo.com (Vanguard "
            "Short-Term Treasury Fund Investor Shares), then re-run: "
            "python3 data/pull_vfisx_daily.py --force"
        )

    s.index.name = "Date"  # header line becomes "Date,VFISX"
    from atomic_io import atomic_write_csv

    atomic_write_csv(s.rename(TICKER), OUT, header=True, date_format="%Y-%m-%d")
    print(f"[pull_vfisx_daily] wrote {OUT}: {len(s)} obs, {s.index[0].date()} -> {s.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

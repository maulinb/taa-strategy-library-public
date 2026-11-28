#!/usr/bin/env python3
"""Build data/tecl_daily.csv for the FinLab #02 mean-reversion strategy.

Consumer: strategy_finlabmeanrev.py (FinLab "Short-Term Mean Reversion",
promoted 2026-11-14 from research/sandbox/sandbox_strategy_finlabmeanrev.py).

The file is a two-column Yahoo Adj Close series for TECL (Direxion Daily
Semiconductor Bull 3X), the leveraged tech leg the shared panel
(data/taa_prices.csv) does not carry. Format matches the validated
sandbox cache exactly: header ``Date,TECL``, one row per trading day from
TECL inception (2008-12-30), values are Yahoo adjusted closes
(auto_adjust=True).

Update-and-append, never rebuild from scratch: an existing non-empty
cache is extended with only the rows after its last date (continuity is
checked — the new rows must start after the cached last date and the
cached rows are never rewritten). Use --force only to rebuild from
scratch (e.g. after a corrupt cache is deleted).

No credentials needed (Yahoo is public). Fails loudly if Yahoo returns
no data — never writes an empty/partial cache.

Usage:
    python3 data/pull_finlabmeanrev_inputs.py            # build if missing, else append new rows
    python3 data/pull_finlabmeanrev_inputs.py --force    # rebuild from scratch

Registered in data/ensure_cache.py as the builder for "tecl_daily.csv";
the strategy calls ensure_cache("tecl_daily.csv") at load.
"""

import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tecl_daily.csv")
TICKER = "TECL"
START = "2008-01-01"  # TECL incepted 2008-12-30; Yahoo returns from inception.


def _download(start: str) -> pd.Series:
    """Download TECL Adj Close from Yahoo starting at `start`."""
    import yfinance as yf

    d = yf.download(TICKER, start=start, auto_adjust=True, progress=False)
    if d is None or len(d) == 0:
        raise RuntimeError(
            f"[pull_finlabmeanrev_inputs] Yahoo returned no data for {TICKER} "
            f"from {start}.\nManual step: verify the ticker on "
            "finance.yahoo.com, then re-run: "
            "python3 data/pull_finlabmeanrev_inputs.py --force"
        )
    close = d["Close"]
    if isinstance(close, pd.DataFrame):
        close = close[TICKER] if TICKER in close.columns else close.iloc[:, 0]
    s = close.dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s.rename(TICKER)


def _read_existing(path: str) -> pd.Series:
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    col = TICKER if TICKER in df.columns else df.columns[0]
    s = df[col].dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s.rename(TICKER).sort_index()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild from scratch even if the cache exists")
    args = ap.parse_args()

    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        existing = _read_existing(OUT)
        last = existing.index[-1]
        print(f"[pull_finlabmeanrev_inputs] cache exists: {len(existing)} rows through {last.date()}")
        new = _download((last + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
        new = new[new.index > last]
        if len(new) == 0:
            print("[pull_finlabmeanrev_inputs] already current; nothing to append.")
            return 0
        combined = pd.concat([existing, new])
        combined = combined[~combined.index.duplicated(keep="last")].sort_index()
        # Continuity check: the cached rows must be untouched by the append.
        assert combined.loc[existing.index].equals(existing), "append rewrote cached rows; refusing to save"
        combined.to_csv(OUT, header=True)
        print(
            f"[pull_finlabmeanrev_inputs] appended {len(new)} rows: "
            f"{new.index[0].date()} -> {new.index[-1].date()} "
            f"({len(combined)} rows total)"
        )
        return 0

    print(f"[pull_finlabmeanrev_inputs] downloading {TICKER} from Yahoo (from {START}) ...", flush=True)
    s = _download(START)
    if len(s) == 0:
        raise RuntimeError(
            f"[pull_finlabmeanrev_inputs] Yahoo returned no data for {TICKER}.\n"
            "Manual step: verify the ticker on finance.yahoo.com, then re-run: "
            "python3 data/pull_finlabmeanrev_inputs.py --force"
        )
    s.to_csv(OUT, header=True)
    print(f"[pull_finlabmeanrev_inputs] wrote {OUT}: {len(s)} obs, {s.index[0].date()} -> {s.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

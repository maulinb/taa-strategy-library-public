#!/usr/bin/env python3
"""Build data/daa_prices.csv: daily Yahoo adjusted-close panel for the DAA universe.

Consumer: strategy_daa3.py main(), which calls
    tickers = get_strategy_tickers("DAA")      # universe8.py
    tickers = list(set(tickers + ["^GSPC"]))   # benchmark for plotting
    load_prices_with_fallback(tickers, "./data/daa_prices.csv")
i.e. yf.download(tickers, start="1980-01-01", auto_adjust=True)["Close"].

This builder runs the same recipe. The ticker list is NOT hardcoded: it is
imported from universe8.py (get_strategy_tickers("DAA") = risky + canary +
cash + gold_proxies) plus "^GSPC", so the builder can never drift from the
strategy. Current universe (Oct 2026): VFINX NAESX FDIVX VEIEX VGSIX VUSTX
VWEHX VBMFX PCRIX VFITX VFISX SCGDX SGGDX + ^GSPC. Note VFISX (the cash leg)
confirms Yahoo serves Vanguard mutual-fund adjusted closes.

Format: CSV, first column "Date", one column per ticker, daily adjusted
closes; read with pd.read_csv(path, index_col=0, parse_dates=True).

DATA-VINTAGE CAVEAT: Yahoo adjusted closes are revised for splits/dividends
after the fact (fine for return math). Mutual-fund NAVs update after close;
the strategies use month-end closes, so the caveat is directional only.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_daa_prices.py            # no-op if CSV exists
    python3 data/pull_daa_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty daa_prices.csv is left untouched unless
--force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root for universe8
OUT = os.path.join(HERE, "daa_prices.csv")
START = "1980-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_daa_prices] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    from universe8 import get_strategy_tickers

    tickers = sorted(set(get_strategy_tickers("DAA") + ["^GSPC"]))
    print(
        f"[pull_daa_prices] {len(tickers)} tickers: {', '.join(tickers)}; downloading from Yahoo (start={START}) ...",
        flush=True,
    )
    d = yf.download(tickers, start=START, auto_adjust=True, progress=False, threads=True)
    if isinstance(d.columns, pd.MultiIndex):
        cl = d["Close"]
    else:
        cl = d.to_frame()
        cl.columns = tickers
    cl.columns = [c if isinstance(c, str) else c[1] for c in cl.columns]
    cl = cl.sort_index()
    cl.index = pd.to_datetime(cl.index).tz_localize(None)
    if cl.empty:
        raise RuntimeError(
            "[pull_daa_prices] Yahoo download returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_daa_prices.py --force"
        )
    # Dead tickers (e.g. SCGDX: "possibly delisted" on Yahoo as of Oct 2026)
    # are kept as all-NaN columns, matching the committed file: the strategy
    # skips them (resolve_gold_fund requires a first_valid_index), so they
    # are harmless, and dropping them would change the CSV's column set.
    missing = [t for t in tickers if t not in cl.columns]
    if missing:
        raise RuntimeError(
            f"[pull_daa_prices] Yahoo returned no column at all for: {missing}.\n"
            "Manual step: verify the tickers on finance.yahoo.com, then re-run "
            "with --force."
        )
    for t in tickers:
        if t not in cl.columns:
            cl[t] = float("nan")
        elif cl[t].notna().sum() == 0:
            print(
                f"[pull_daa_prices] WARNING: {t} is all-NaN on Yahoo (kept as all-NaN column, like the committed file)"
            )
    cl = cl.reindex(columns=tickers)

    cl.index.name = "Date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(cl, OUT, date_format="%Y-%m-%d")
    print(f"[pull_daa_prices] wrote {OUT}: shape {cl.shape}, {cl.index[0].date()} -> {cl.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

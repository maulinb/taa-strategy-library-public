#!/usr/bin/env python3
"""Build data/vaa_deep_mf_prices.csv: daily Yahoo adjusted-close panel for the EAA/VAA universe.

Consumer: strategy_eaa.py __main__:
    universe = ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ"]
    cash = "BIL"
    data = load_prices_with_fallback(universe + [cash],
                                     "./data/vaa_deep_mf_prices.csv",
                                     strict_start=True)
i.e. yf.download(tickers, start="1980-01-01", auto_adjust=True)["Close"],
then strict_start truncates to the bottleneck's first valid date (SPY
inception 1993-01-29 -> panel starts there).

The ticker list is NOT hardcoded: it is parsed (via ast, read-only, no
import) from the `universe` / `cash` assignments in strategy_eaa.py, so the
builder can never drift from the strategy.

Format: CSV, first column "Date", one column per ticker (alphabetical), daily
adjusted closes; read with pd.read_csv(path, index_col=0, parse_dates=True).
Written with full Yahoo history (1980->); the consumer applies strict_start
itself.

DATA-VINTAGE CAVEAT: Yahoo adjusted closes are revised for splits/dividends
after the fact (fine for return math). GLD starts 2004-11-18, BIL 2007-05-30
— leading NaNs are honest (instrument did not exist), not gaps.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_vaa_deep_mf_prices.py            # no-op if CSV exists
    python3 data/pull_vaa_deep_mf_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty vaa_deep_mf_prices.csv is left untouched
unless --force is passed.
"""

import argparse
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "vaa_deep_mf_prices.csv")
STRATEGY = os.path.join(REPO, "strategy_eaa.py")
START = "1980-01-01"


def read_universe_cash(strategy_path=STRATEGY):
    """Parse the universe/cash literals out of strategy_eaa.py (read-only).

    Uses ast so the strategy module is never imported (importing it would
    trigger ensure_cache -> this builder -> infinite regress when the file
    is missing).
    """
    src = open(strategy_path).read()
    tree = ast.parse(src)
    universe = cash = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "universe" in names and isinstance(node.value, ast.List):
                universe = [e.value for e in node.value.elts]
            if "cash" in names and isinstance(node.value, ast.Constant):
                cash = node.value.value
    if not universe or not cash:
        raise RuntimeError(f"universe/cash literals not found in {strategy_path}")
    return sorted(set(universe + [cash]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_vaa_deep_mf_prices] {OUT} exists "
            f"({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd
    import yfinance as yf

    tickers = read_universe_cash()
    print(
        f"[pull_vaa_deep_mf_prices] tickers: {', '.join(tickers)}; downloading from Yahoo (start={START}) ...",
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
            "[pull_vaa_deep_mf_prices] Yahoo download returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_vaa_deep_mf_prices.py --force"
        )
    missing = [t for t in tickers if t not in cl.columns or cl[t].notna().sum() == 0]
    if missing:
        raise RuntimeError(
            f"[pull_vaa_deep_mf_prices] Yahoo returned no data for: {missing}.\n"
            "Manual step: verify the tickers on finance.yahoo.com, then re-run "
            "with --force."
        )

    cl.index.name = "Date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(cl, OUT, date_format="%Y-%m-%d")
    print(f"[pull_vaa_deep_mf_prices] wrote {OUT}: shape {cl.shape}, {cl.index[0].date()} -> {cl.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

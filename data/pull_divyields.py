#!/usr/bin/env python3
"""Rebuild data/carry_divyields.csv: trailing-12m dividend yields, monthly.

Consumer: strategy_carry._load_div_yields() (index_col=0, parse_dates=True;
one column per ticker; equity carry = top-3 country ETFs by 12m div yield).

Construction (faithful to _load_div_yields in strategy_carry.py):
  yield_m = sum(cash dividends paid in prior 12 months) / month-end close,
  per ticker, monthly. Dividends from yfinance (tk.dividends), closes from
  yfinance (auto_adjust=False). rolling(12, min_periods=12), so the first
  11 months are NaN (kept, matching the committed file).

The ticker universe is NOT hardcoded here: it is parsed (via ast,
read-only, no import) from EQUITY_UNIVERSE in strategy_carry.py, so the
builder can never drift from the consumer.

Source: Yahoo Finance via yfinance (public; no key). NOTE the strategy
docstring says these are "fetched once from yfinance" — multpl.com is NOT
involved (it only supplies the CAPE file, data/cape_monthly.csv).

DATA-VINTAGE CAVEAT: none material — cash dividends are not revised, but
yfinance's corporate-action history can change with splits; yields are
ratios so splits cancel. Values should reproduce the committed file
closely.

Requires: yfinance (pip install yfinance).

Usage:
    python3 data/pull_divyields.py           # no-op if data/carry_divyields.csv exists
    python3 data/pull_divyields.py --force   # rebuild even if the file exists
"""

import argparse
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "carry_divyields.csv")
STRATEGY = os.path.join(REPO, "strategy_carry.py")
START = "2000-01-01"


def read_universe(strategy_path=STRATEGY):
    """Parse EQUITY_UNIVERSE out of strategy_carry.py (read-only, ast)."""
    src = open(strategy_path).read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "EQUITY_UNIVERSE" in names:
                return list(ast.literal_eval(node.value))
    raise RuntimeError(f"EQUITY_UNIVERSE not found in {strategy_path}")


def main(force=False):
    import numpy as np
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_divyields] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError(
            "[pull_divyields] yfinance is not installed (pip install yfinance), cannot fetch dividends."
        ) from e

    tickers = read_universe()
    print(f"[pull_divyields] universe ({len(tickers)}): {', '.join(tickers)}")

    px = yf.download(tickers, start=START, auto_adjust=False, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px_m = px.resample("ME").last()
    no_px = [t for t in tickers if t not in px_m.columns or px_m[t].dropna().empty]
    if no_px:
        raise RuntimeError(f"[pull_divyields] Yahoo returned no prices for {no_px}; not writing a partial cache.")

    frames = []
    for t in tickers:
        try:
            div = yf.Ticker(t).dividends
            if div is not None and len(div):
                div = div.copy()
                try:
                    div.index = pd.DatetimeIndex(div.index).tz_localize(None)
                except Exception:
                    pass
                div_m = div.resample("ME").sum().reindex(px_m.index).fillna(0.0)
                ttm = div_m.rolling(12, min_periods=12).sum()
                yld = ttm / px_m[t].replace(0, np.nan)
            else:
                yld = pd.Series(np.nan, index=px_m.index)
        except Exception as e:
            print(f"[pull_divyields]   div yield FAILED for {t}: {e}")
            yld = pd.Series(np.nan, index=px_m.index)
        yld.name = t
        frames.append(yld.to_frame())
        print(f"[pull_divyields]   done: {t}", flush=True)

    out = pd.concat(frames, axis=1).reindex(columns=tickers)
    out.index.name = "Date"
    if out.empty:
        raise RuntimeError("[pull_divyields] empty yield panel")
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    print(f"[pull_divyields] wrote {OUT} ({len(out)} rows, {out.index[0].date()}..{out.index[-1].date()})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(
            f"{e}\nManual step: for each ticker in strategy_carry.py's "
            f"EQUITY_UNIVERSE, compute trailing-12m cash dividends / "
            f"month-end close from Yahoo Finance history and save as "
            f"{OUT} (columns Date,<tickers>).",
            file=sys.stderr,
        )
        sys.exit(1)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/reliefgate_inputs.csv for strategy_reliefgate.py.

Daily panel:
  - QQQ, DIA, SPY, HYG, SHY (adjusted closes, from 1999-01-01)
  - ^VIX, ^TNX (10y yield) with long histories (from 1990-01-01) to feed
    the 756-day VIX percentile and the nested expanding z-scores.

Sources: yfinance only (all tickers liquid).
Run: python3 data/pull_reliefgate.py
"""

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reliefgate_inputs.csv")

ETF_TICKERS = ["QQQ", "DIA", "SPY", "HYG", "SHY"]
ETF_START = "1999-01-01"
MACRO = {"^VIX": "VIX", "^TNX": "TNX"}
MACRO_START = "1990-01-01"


def _dl(tickers, start):
    import yfinance as yf

    px = yf.download(tickers, start=start, auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    out = {}
    for t in tickers:
        s = px[t] if t in px.columns else px.iloc[:, 0]
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        out[t] = s
    return pd.DataFrame(out)


def main():
    print("pulling ETF leg ...", flush=True)
    px = _dl(ETF_TICKERS, ETF_START)
    print("pulling macro leg ...", flush=True)
    for sym, name in MACRO.items():
        s = _dl([sym], MACRO_START).iloc[:, 0].rename(name)
        px = px.join(s, how="outer")
    px = px.sort_index()
    # Drop leading all-NaN rows and any date where every ETF is missing
    # (calendar artifacts from the outer join).
    px = px.dropna(how="all")
    empty = [c for c in list(ETF_TICKERS) + list(MACRO.values()) if c not in px.columns or px[c].dropna().empty]
    if empty:
        # A partial cache is treated as complete by ensure_cache; ReliefGate
        # then fails with "no valid group scores". Fail here instead.
        raise SystemExit(f"pull_reliefgate: no data for {empty} (rate-limited?); not writing a partial cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(px, OUT)
    print(f"wrote {OUT}: {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")


if __name__ == "__main__":
    main()

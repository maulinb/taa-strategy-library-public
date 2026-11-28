#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/networkmom_inputs.csv for strategy_networkmom.py.

Daily panel of liquid multi-asset ETF proxies (adjusted closes,
from 2000-01-01), the tradable stand-in for the paper's 64 continuous
futures contracts:

  Equities:      SPY, QQQ, IWM, EFA, EEM
  Fixed income:  TLT, IEF, SHY, LQD, HYG, TIP
  Commodities:   GLD, DBC, USO
  FX:            UUP, FXE, FXY

Sources: yfinance only (all tickers liquid).
Run: python3 data/pull_networkmom.py
"""

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "networkmom_inputs.csv")

TICKERS = [
    "SPY",
    "QQQ",
    "IWM",
    "EFA",
    "EEM",
    "TLT",
    "IEF",
    "SHY",
    "LQD",
    "HYG",
    "TIP",
    "GLD",
    "DBC",
    "USO",
    "UUP",
    "FXE",
    "FXY",
]
START = "2000-01-01"


def main():
    import yfinance as yf

    print("pulling network momentum ETF panel ...", flush=True)
    px = yf.download(TICKERS, start=START, auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px[TICKERS].sort_index()
    px = px.dropna(how="all")
    if px.empty:
        raise SystemExit("[pull_networkmom] empty panel; not writing cache.")
    empty = [c for c in TICKERS if c not in px.columns or px[c].dropna().empty]
    if empty:
        raise SystemExit(f"[pull_networkmom] no data for {empty}; not writing a partial cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(px, OUT)
    print(f"wrote {OUT}: {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")


if __name__ == "__main__":
    main()

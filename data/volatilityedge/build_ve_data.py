#!/usr/bin/env python3
"""Download sandbox-local daily data for the Volatility Edge (Concretum) build.

Yahoo Finance, adjusted closes for ETNs (split-adjusted), raw index levels
for ^VIX / ^VIX3M. Writes research/sandbox/data/ve_<T>_daily.csv with a
single 'close' column, matching the micromom sandbox convention.

Tickers:
  ^VIX   -> ve_VIX_daily.csv      (signal, 1990+)
  ^VIX3M -> ve_VIX3M_daily.csv    (signal, 2006+)
  SVXY   -> ve_SVXY_daily.csv     (short-vol leg, -0.5x, 2011-10-04+)
  VXX    -> ve_VXX_daily.csv      (long-vol leg, 1x; Yahoo series starts 2018)
  VIXY   -> ve_VIXY_daily.csv     (long-vol leg proxy pre-2018, 1x, 2011+;
                                    also the -0.5x synthetic short-vol base)
  SPY    -> ve_SPY_daily.csv      (eRV30 realized-vol input)
"""

import os
import sys

import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))

SPECS = [
    ("^VIX", "ve_VIX_daily.csv", False),
    ("^VIX3M", "ve_VIX3M_daily.csv", False),
    ("SVXY", "ve_SVXY_daily.csv", True),
    ("VXX", "ve_VXX_daily.csv", True),
    ("VIXY", "ve_VIXY_daily.csv", True),
    ("SPY", "ve_SPY_daily.csv", True),
]


def main():
    for ticker, fname, adjusted in SPECS:
        d = yf.download(ticker, period="max", progress=False, auto_adjust=adjusted)
        if d is None or len(d) == 0:
            raise RuntimeError(f"empty download for {ticker}")
        close = d["Close"]
        if hasattr(close, "columns"):
            close = close.iloc[:, 0]
        close = close.dropna()
        if close.empty:
            raise RuntimeError(f"empty download for {ticker} after cleaning")
        close.index = close.index.tz_localize(None)
        out = close.to_frame("close")
        out = out[~out.index.duplicated(keep="first")]
        path = os.path.join(HERE, fname)
        sys.path.insert(0, os.path.join(HERE, ".."))
        from atomic_io import atomic_write_csv

        atomic_write_csv(out, path)
        print(f"{ticker:6s} -> {fname}  {out.index[0].date()}..{out.index[-1].date()} ({len(out)} rows)")


if __name__ == "__main__":
    main()

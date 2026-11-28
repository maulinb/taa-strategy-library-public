#!/usr/bin/env python3
"""Download the vendored SPY daily series for the Clenow (2015) build.

Yahoo Finance, raw OHLCV for SPY (the strategy uses raw closes for the
200-day market gate, matching the source's index feed). Writes
data/clenow/clenow_SPY_daily.csv in yfinance's two-row-header format
(Price/Ticker), which strategy_clenow._load_spy() reads.
"""

import os

import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    d = yf.download("SPY", period="max", progress=False, auto_adjust=False)
    if d is None or len(d) == 0:
        raise RuntimeError("empty download for SPY")
    d.index = d.index.tz_localize(None)
    d = d[~d.index.duplicated(keep="first")]
    # yfinance two-row header: (Price, Ticker)
    d.columns = ["Adj Close", "Close", "High", "Low", "Open", "Volume"]
    out = d[["Adj Close", "Close", "High", "Low", "Open", "Volume"]]
    path = os.path.join(HERE, "clenow_SPY_daily.csv")
    tmp = path + f".tmp.{os.getpid()}"
    with open(tmp, "w") as f:
        f.write("Price," + ",".join(out.columns) + "\n")
        f.write("Ticker," + ",".join(["SPY"] * len(out.columns)) + "\n")
        f.write("Date," + ",".join([""] * len(out.columns)) + "\n")
        out.to_csv(f, header=False)
    os.replace(tmp, path)
    print(f"SPY -> clenow_SPY_daily.csv  {out.index[0].date()}..{out.index[-1].date()} ({len(out)} rows)")


if __name__ == "__main__":
    main()

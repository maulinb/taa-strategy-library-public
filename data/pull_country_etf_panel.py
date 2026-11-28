#!/usr/bin/env python3
"""Pull daily OHLC for the 19-country-ETF tactical universe + yields.

Writes two caches (one builder, like the FX G10 pair):
  data/country_etf_panel.parquet   — (field, ticker) MultiIndex OHLCV for the
                                     19 country equity ETFs + TLT + BIL,
                                     from 1998-01-01 via yfinance.
  data/country_etf_yields.parquet  — daily TNX_10Y (^TNX) and IRX_3M (^IRX)
                                     closes in percent, same window.

Universe follows Chua (2026) "Breadth Momentum and Hidden Markov Regime
Detection" (SSRN 6965179): 19 country ETFs (SPY, EWC, EWU, EWG, EWQ, EWI,
EWP, EWN, EWD, EWL, EWJ, EWA, EWH, EWS, EWZ, EWW, EWY, EWT, EZA) with a
defensive leg rotating between TLT and BIL. Prices are split/dividend
adjusted (yfinance auto_adjust=False, we keep Adj Close alongside OHLC).

The panel carries NaN before each ETF's inception (EZA Feb 2003 is the
binding constraint); consumers trim to the common valid period.
"""

import os
import time

import pandas as pd
import yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_OUT = os.path.join(HERE, "country_etf_panel.parquet")
YIELDS_OUT = os.path.join(HERE, "country_etf_yields.parquet")

# 19 country equity ETFs (Chua 2026, Table 1) + defensive leg
ETF_TICKERS = [
    "SPY",
    "EWC",
    "EWU",
    "EWG",
    "EWQ",
    "EWI",
    "EWP",
    "EWN",
    "EWD",
    "EWL",
    "EWJ",
    "EWA",
    "EWH",
    "EWS",
    "EWZ",
    "EWW",
    "EWY",
    "EWT",
    "EZA",
    "TLT",
    "BIL",
]
YIELD_TICKERS = ["^TNX", "^IRX"]
START = "1998-01-01"


def _download(tickers, label):
    for attempt in range(3):
        try:
            px = yf.download(tickers, start=START, auto_adjust=False, progress=False, threads=True)
            if px is None or len(px) == 0:
                raise RuntimeError("empty download")
            return px
        except Exception as e:
            print(f"  {label}: attempt {attempt + 1} failed ({e})", flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{label}: yfinance download failed after 3 attempts")


def main():
    print("Downloading 19 country ETFs + TLT + BIL via yfinance...", flush=True)
    px = _download(ETF_TICKERS, "etf panel")
    # yfinance: columns (field, ticker) when multiple tickers; normalize to
    # (field, ticker) with fields first like the other OHLCV panels.
    if isinstance(px.columns, pd.MultiIndex):
        # yfinance >= 0.2 returns (ticker, field); normalize to (field, ticker)
        if px.columns.get_level_values(0)[0] in ETF_TICKERS:
            px.columns = px.columns.swaplevel(0, 1)
        px = px.sort_index(axis=1)
    if px.empty:
        raise SystemExit("[pull_country_etf_panel] empty ETF panel; not writing cache.")
    _close = px["Close"] if isinstance(px.columns, pd.MultiIndex) else px
    _missing = [t for t in ETF_TICKERS if t not in _close.columns or _close[t].dropna(how="all").empty]
    if _missing:
        raise SystemExit(f"[pull_country_etf_panel] no data for {_missing}; not writing a partial cache.")
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, PANEL_OUT)
    print(f"Wrote {PANEL_OUT} {px.shape} {px.index[0].date()} -> {px.index[-1].date()}", flush=True)

    print("Downloading ^TNX / ^IRX daily yields via yfinance...", flush=True)
    y = _download(YIELD_TICKERS, "yields")
    if isinstance(y.columns, pd.MultiIndex):
        closes = y["Close"].copy()
    else:
        closes = y[["Close"]].copy()
    closes.columns = ["TNX_10Y" if "^TNX" in str(c) else "IRX_3M" for c in closes.columns]
    # ^TNX/^IRX are quoted in percent (e.g. 4.25 = 4.25%); keep as-is.
    if closes.empty:
        raise SystemExit("[pull_country_etf_panel] empty yields panel; not writing cache.")
    _empty_y = [c for c in closes.columns if closes[c].dropna().empty]
    if _empty_y:
        raise SystemExit(f"[pull_country_etf_panel] no yield data for {_empty_y}; not writing a partial cache.")
    atomic_write_parquet(closes, YIELDS_OUT)
    print(f"Wrote {YIELDS_OUT} {closes.shape} {closes.index[0].date()} -> {closes.index[-1].date()}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Pull daily spot closes for the crypto TSMOM universe (Yahoo Finance).

Writes data/crypto_spot_cache.csv with columns:
date, BTC, ETH, SOL, XRP, ADA, DOGE, LTC, LINK, DOT, AVAX, ATOM, XLM,
BCH, ETC, NEAR, ALGO, FIL (whichever of the candidate tickers Yahoo
actually serves; see below).

Consumer: research/sandbox/sandbox_strategy_cryptotsmom.py (AvalonQuant
Oct 2026 crypto time-series momentum — LABELED SPOT APPROXIMATION of a
Binance USDT-M perpetuals backtest; spot Yahoo closes are the free-data
stand-in).

Candidate tickers (20): BTC-USD, ETH-USD, SOL-USD, XRP-USD, ADA-USD,
DOGE-USD, LTC-USD, LINK-USD, DOT-USD, AVAX-USD, MATIC-USD, POL-USD,
ATOM-USD, UNI-USD, XLM-USD, BCH-USD, ETC-USD, NEAR-USD, ALGO-USD,
FIL-USD. Verified 2026-10-20 from this environment: 17 return data.
MATIC-USD / POL-USD / UNI-USD return "No data found, symbol may be
delisted" from Yahoo's chart API itself — the builder still attempts
them on every rebuild and keeps whatever Yahoo serves, but does not
fail over their absence. BTC and ETH are REQUIRED: the build fails
loudly without them, and also if fewer than 8 tickers return data
(a partial cache is worse than none).

Prices are auto-adjusted closes (crypto pays no dividends; the
adjustment is split-only and a no-op for these symbols). Crypto trades
7 days a week: the panel keeps weekend rows — do NOT weekday-filter.

Idempotent: an existing non-empty data/crypto_spot_cache.csv is left
untouched unless --force is passed. Loud failure (no silent substitute)
if the pull returns no usable data. No FMP (rate-limited Oct 2026 and
FMP crypto spot history is not a substitute for Yahoo here).
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "crypto_spot_cache.csv")

# base symbol -> Yahoo ticker. Insertion order = column order.
CANDIDATES = {
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "SOL": "SOL-USD",
    "XRP": "XRP-USD",
    "ADA": "ADA-USD",
    "DOGE": "DOGE-USD",
    "LTC": "LTC-USD",
    "LINK": "LINK-USD",
    "DOT": "DOT-USD",
    "AVAX": "AVAX-USD",
    "MATIC": "MATIC-USD",
    "POL": "POL-USD",
    "ATOM": "ATOM-USD",
    "UNI": "UNI-USD",
    "XLM": "XLM-USD",
    "BCH": "BCH-USD",
    "ETC": "ETC-USD",
    "NEAR": "NEAR-USD",
    "ALGO": "ALGO-USD",
    "FIL": "FIL-USD",
}
REQUIRED = ["BTC", "ETH"]
MIN_TICKERS = 8
MIN_ROWS = 100
START = "2014-01-01"


def main(force: bool = False):
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_crypto_spot] {OUT} exists; skipping (use --force to rebuild)")
        return
    import warnings

    warnings.filterwarnings("ignore")
    import pandas as pd
    import yfinance as yf

    print(f"[pull_crypto_spot] pulling {len(CANDIDATES)} candidate tickers from Yahoo Finance ...", flush=True)
    frames = {}
    missing = []
    for base, yahoo_t in CANDIDATES.items():
        try:
            df = yf.download(yahoo_t, start=START, auto_adjust=True, progress=False, timeout=60)
        except Exception as e:  # noqa: BLE001 - per-ticker isolation
            print(f"  WARNING: {yahoo_t} raised {e}", file=sys.stderr)
            df = None
        if df is None or df.empty or "Close" not in df.columns:
            missing.append(base)
            print(f"  {yahoo_t}: no data (skipped)", flush=True)
            continue
        s = df["Close"]
        if hasattr(s, "columns"):  # yfinance MultiIndex shape
            s = s.iloc[:, 0]
        s = s.astype(float).dropna()
        s = s[~s.index.duplicated(keep="last")].sort_index()
        if len(s) < MIN_ROWS:
            missing.append(base)
            print(f"  {yahoo_t}: only {len(s)} rows (skipped)", flush=True)
            continue
        frames[base] = s.rename(base)
        print(f"  {yahoo_t}: {len(s)} rows {s.index.min().date()} -> {s.index.max().date()}", flush=True)

    absent_required = [t for t in REQUIRED if t not in frames]
    if absent_required or len(frames) < MIN_TICKERS:
        raise SystemExit(
            f"[pull_crypto_spot] unusable pull: got {len(frames)} tickers "
            f"{sorted(frames)}, missing required {absent_required}; "
            f"not writing a partial cache. Manual step: download daily "
            f"spot closes for the CANDIDATES tickers and save as "
            f"data/crypto_spot_cache.csv (columns date,BTC,ETH,...)."
        )
    if missing:
        print(f"[pull_crypto_spot] Yahoo served no data for: {', '.join(missing)} (kept {len(frames)} tickers)")

    closes = pd.DataFrame(frames).sort_index()
    closes.index = pd.to_datetime(closes.index).tz_localize(None)
    closes = closes[~closes.index.duplicated(keep="first")]
    closes = closes.dropna(how="all")
    if closes.empty:
        raise SystemExit("[pull_crypto_spot] empty panel after download; not writing an empty cache.")

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(closes, OUT, index_label="date")
    print(
        f"[pull_crypto_spot] wrote {OUT} "
        f"({closes.index.min().date()} -> {closes.index.max().date()}, "
        f"{len(closes)} rows x {len(closes.columns)} tickers: "
        f"{', '.join(closes.columns)})"
    )


if __name__ == "__main__":
    main(force="--force" in sys.argv)

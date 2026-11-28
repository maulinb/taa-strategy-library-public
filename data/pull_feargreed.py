#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/feargreed_cache.csv for strategy_feargreed.py.

Daily CNN Fear & Greed index (2011-01-03 -> present) plus total-return
(adjusted) closes for SPY, SSO and SHY, used by the CNN Fear & Greed
momentum / contrarian systems.

Sources
-------
1. CNN's public dataviz endpoint (the same JSON CNN's own Fear & Greed
   page calls; no auth). Requires browser-like headers -- bare clients
   get "I'm a teapot. You're a bot." (HTTP 418). The undated endpoint
   returns ~1 year of daily history at full precision; the dated
   `graphdata/{YYYY-MM-DD}` variant's pre-2025 history is a stale cache
   (flat 50.0 "neutral" days) and is NOT used.
       https://production.dataviz.cnn.io/index/fearandgreed/graphdata
   Date convention: timestamps are exactly midnight UTC; the market
   date is the UTC date of the timestamp (matches the archive below).
2. whit3rabbit/fear-greed-data (fear-greed.csv, updated daily via
   GitHub Actions) -- fills 2011-01-03 up to the start of the live
   CNN window. Verified to agree with CNN at full precision on the
   overlap (mean |diff| ~0.003); pre-2024 values are integer-rounded
   by the archive. Used ONLY for dates not covered by the live
   endpoint; live CNN wins wherever both exist.
3. yfinance: SPY / SSO / SHY adjusted closes (total return) for the
   same date range.

Output: data/feargreed_cache.csv
    date,fear_greed,rating,SPY,SSO,SHY

Run: python3 data/pull_feargreed.py
"""

import os
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "feargreed_cache.csv")

CNN_URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
ARCHIVE_URL = "https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed.csv"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Referer": "https://www.cnn.com/markets/fear-and-greed",
    "Origin": "https://www.cnn.com",
    "Accept": "application/json,text/plain,*/*",
}
TICKERS = ["SPY", "SSO", "SHY"]
START = "2010-12-01"

# --- Static gap patch -------------------------------------------------
# The GitHub-Actions archive (source 2) is missing 2020-06-08 ->
# 2020-07-08 and 2026-03-12. The June-July 2020 gap is filled from two
# INDEPENDENT third-party snapshots of CNN's feed that agree exactly
# on every gap day (whit3rabbit/fear-greed-data comparison sets):
#   datasets/alexey-formalmethods_fear_greed_data.csv
#   datasets/hackingthemarkets_fear_greed_data.csv
# (2020-07-03 was a market holiday -- correctly absent everywhere.)
# 2026-03-12 comes from a single source (macromicro snapshot); its
# vintage differs slightly from the archive on adjacent days, so treat
# that one reading as approximate. Values are embedded (not fetched)
# because they are static historical facts.
GAP_PATCH = {
    "2020-06-08": 67.0,
    "2020-06-09": 67.0,
    "2020-06-10": 67.0,
    "2020-06-11": 56.0,
    "2020-06-12": 54.0,
    "2020-06-15": 53.0,
    "2020-06-16": 52.0,
    "2020-06-17": 52.0,
    "2020-06-18": 51.0,
    "2020-06-19": 52.0,
    "2020-06-22": 52.0,
    "2020-06-23": 52.0,
    "2020-06-24": 48.0,
    "2020-06-25": 49.0,
    "2020-06-26": 45.0,
    "2020-06-29": 48.0,
    "2020-06-30": 47.0,
    "2020-07-01": 48.0,
    "2020-07-02": 50.0,
    "2020-07-06": 51.0,
    "2020-07-07": 49.0,
    "2020-07-08": 52.0,
    "2026-03-12": 21.1464,  # single-source; approximate
}


def _rating(v):
    if v <= 24:
        return "extreme fear"
    if v <= 44:
        return "fear"
    if v <= 55:
        return "neutral"
    if v <= 75:
        return "greed"
    return "extreme greed"


def _fetch_live_cnn():
    """Last ~1 year of F&G closes straight from CNN (full precision)."""
    import requests

    last_err = None
    for attempt in range(3):
        try:
            r = requests.get(CNN_URL, headers=HEADERS, timeout=30)
            r.raise_for_status()
            payload = r.json()
            pts = payload["fear_and_greed_historical"]["data"]
            rows = []
            for p in pts:
                d = pd.to_datetime(p["x"], unit="ms", utc=True)
                rows.append((d.strftime("%Y-%m-%d"), float(p["y"]), str(p.get("rating", ""))))
            df = pd.DataFrame(rows, columns=["date", "fear_greed", "rating"])
            df = df.sort_values("date").drop_duplicates("date")
            return df
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"live CNN fetch failed after 3 attempts: {last_err}")


def _fetch_archive():
    """2011-01-03 -> recent daily F&G closes (GitHub Actions archive)."""
    df = pd.read_csv(ARCHIVE_URL)
    df = df.rename(columns={"Date": "date", "Fear Greed": "fear_greed", "Rating": "rating"})
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["fear_greed"] = df["fear_greed"].astype(float)
    return df[["date", "fear_greed", "rating"]].sort_values("date")


def _fetch_prices():
    import yfinance as yf

    print("pulling SPY / SSO / SHY adjusted closes ...", flush=True)
    last_err = None
    for attempt in range(4):
        try:
            px = yf.download(TICKERS, start=START, auto_adjust=True, progress=False)["Close"]
            if isinstance(px.columns, pd.MultiIndex):
                # yfinance is inconsistent: sometimes (Ticker, Symbol),
                # sometimes flat. Take the symbol level either way.
                lvl = px.columns.get_level_values(-1)
                if set(TICKERS) & set(lvl):
                    px.columns = lvl
                else:
                    px.columns = px.columns.get_level_values(0)
            out = pd.DataFrame(index=pd.to_datetime(px.index))
            for t in TICKERS:
                if t not in px.columns:
                    raise KeyError(f"{t} not in downloaded columns {list(px.columns)}")
                s = px[t]
                if isinstance(s, pd.DataFrame):
                    s = s.iloc[:, 0]
                out[t] = s.astype(float)
            out.index.name = "date"
            n_bad = int(out.isna().all().sum())
            if len(out) > 1000 and n_bad == 0 and out["SPY"].notna().sum() > 1000:
                return out
            last_err = f"download returned {len(out)} rows, {n_bad} all-NaN columns"
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"yfinance price pull failed: {last_err}. Run manually: python3 data/pull_feargreed.py")


def main():
    live = _fetch_live_cnn()
    print(f"CNN live: {len(live)} rows, {live['date'].iloc[0]} -> {live['date'].iloc[-1]}")
    arch = _fetch_archive()
    print(f"archive: {len(arch)} rows, {arch['date'].iloc[0]} -> {arch['date'].iloc[-1]}")

    # Live CNN wins on overlap; the archive fills 2011 -> live start.
    live_dates = set(live["date"])
    fg = pd.concat([live, arch[~arch["date"].isin(live_dates)]], ignore_index=True)
    # Static patch for the archive's known gaps (see GAP_PATCH).
    have = set(fg["date"])
    patch_rows = [{"date": d, "fear_greed": v, "rating": _rating(v)} for d, v in GAP_PATCH.items() if d not in have]
    if patch_rows:
        print(f"gap patch: filling {len(patch_rows)} missing F&G days from static snapshots")
        fg = pd.concat([fg, pd.DataFrame(patch_rows)], ignore_index=True)
    fg = fg.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    px = _fetch_prices()
    out = fg.set_index("date")
    out.index = pd.to_datetime(out.index)  # match the price DatetimeIndex
    out = out.join(px, how="left")
    out = out.dropna(subset=["fear_greed"])
    # Prices before SPY history starts stay NaN (strategy drops them;
    # no zero-filling of the warmup here or downstream).
    out = out[["fear_greed", "rating", "SPY", "SSO", "SHY"]]
    out.index.name = "date"
    if out.empty or out["fear_greed"].dropna().empty:
        raise SystemExit("[pull_feargreed] empty fear_greed panel; not writing cache.")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT)
    first, last = out.index[0], out.index[-1]
    print(f"wrote {OUT}: {out.shape}, {first} -> {last}")
    if pd.to_datetime(first) > pd.to_datetime("2011-02-01"):
        raise SystemExit(f"FAIL: feargreed_cache.csv starts at {first}; expected ~2011-01-03. Check the archive fetch.")


if __name__ == "__main__":
    main()

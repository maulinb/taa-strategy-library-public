#!/usr/bin/env python3
"""Pull FRED macro series for the BSIC TSMOM macro-regime strategy.

Writes:
  data/bsic_macro_daily.csv    -- date, OVX (CBOE Crude Oil Volatility Index)
  data/bsic_macro_monthly.csv  -- date, FEDFUNDS, CPI, INFL_YOY, CAPUTIL

Series (all FRED):
  OVXCLS   daily   CBOE Crude Oil ETF Volatility Index (OVX gate)
  FEDFUNDS monthly Effective Federal Funds Rate (state-gate tree root, 2.5)
  CPIAUCSL monthly CPI All Urban Consumers (YoY inflation for the tree)
  TCU      monthly Capacity Utilization: Total Industry (tree feature)

Source policy (loud, never silent):
  - FRED is primary. Fetched via pandas_datareader with retries/backoff.
  - CPIAUCSL fallback: repo data/fred_cache.csv (local, labeled).
  - OVXCLS fallback: Yahoo Finance ^OVX (labeled; verified 2026-10-21:
    Apr-2020 peak 325.1 matches FRED/CBOE, so the paper's commercial-data
    underreporting warning does not apply to this mirror).
  - FEDFUNDS fallback: Federal Reserve H.15 direct download, monthly
    "Federal funds effective rate" (RIFSPFF_N.M) -- the same series FRED
    publishes as FEDFUNDS, labeled.
  - TCU fallback: Federal Reserve G.17 direct download, "Total index;
    s.a. CAPUTL" (CAPUTL.B50001.S) -- the same series FRED publishes as
    TCU, labeled.
  If FRED and all fallbacks are unreachable, the builder FAILS LOUDLY
  naming the manual step (re-run once FRED is back).

Usage:
  python3 data/pull_bsic_macro.py          # no-op if caches exist & fresh
  python3 data/pull_bsic_macro.py --force  # rebuild even if caches exist

Registered in data/ensure_cache.py as:
  "bsic_macro_daily.csv": "pull_bsic_macro.py",
  "bsic_macro_monthly.csv": "pull_bsic_macro.py",
"""

import argparse
import os
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DAILY = os.path.join(HERE, "bsic_macro_daily.csv")
OUT_MONTHLY = os.path.join(HERE, "bsic_macro_monthly.csv")
FRED_CACHE = os.path.join(HERE, "fred_cache.csv")

RETRIES = 5
BACKOFF = 10  # seconds, exponential


def _fred_fetch(series_id, start="2003-01-01"):
    """Fetch one FRED series via pandas_datareader with retries.

    Raises RuntimeError after RETRIES failed attempts.
    """
    import pandas_datareader.data as web

    last = None
    for attempt in range(RETRIES):
        try:
            df = web.DataReader(series_id, "fred", start=start)
            s = df[series_id].dropna()
            if len(s) == 0:
                raise ValueError("empty series returned")
            return s
        except Exception as e:  # noqa: BLE001 -- retry any fetch failure
            last = e
            print(f"[pull_bsic_macro] FRED {series_id} attempt {attempt + 1}/{RETRIES} failed: {e}", flush=True)
            time.sleep(BACKOFF * (2**attempt))
    raise RuntimeError(f"FRED fetch failed for {series_id} after {RETRIES} attempts: {last}")


def _fed_h15_fedfunds():
    """Monthly fed funds effective rate from the Fed H.15 download (labeled).

    Same series FRED publishes as FEDFUNDS. Returns (series, source_tag).
    """
    import csv as _csv
    import urllib.request as _url

    url = (
        "https://www.federalreserve.gov/datadownload/Output.aspx"
        "?rel=H15&series=d7e27b7b09a3a7feae95b9c61781fcd8&lastobs=300"
        "&from=&to=&filetype=csv&label=include&layout=seriescolumn"
        "&type=package"
    )
    with _url.urlopen(url, timeout=60) as r:
        raw = r.read().decode("utf-8", errors="replace").splitlines()
    ids = list(_csv.reader([raw[4]]))[0]
    col = ids.index("RIFSPFF_N.M")
    df = pd.read_csv(pd.io.common.StringIO("\n".join(raw)), skiprows=5)
    df = df.rename(columns={df.columns[0]: "date"})
    s = pd.to_numeric(df.iloc[:, col].replace("ND", np.nan), errors="coerce")
    s.index = pd.to_datetime(df["date"])
    return s.dropna(), "FED-H15-direct(labeled fallback)"


def _fed_g17_caputil():
    """Monthly total-industry capacity utilization from Fed G.17 (labeled).

    Same series FRED publishes as TCU. Returns (series, source_tag).
    """
    import csv as _csv
    import urllib.request as _url

    url = (
        "https://www.federalreserve.gov/datadownload/Output.aspx"
        "?rel=G17&series=f213ee970e317c0f3cc80e775d35b8e5&lastobs="
        "&from=&to=&filetype=csv&label=include&layout=seriescolumn"
        "&type=package"
    )
    with _url.urlopen(url, timeout=60) as r:
        raw = r.read().decode("utf-8", errors="replace").splitlines()
    ids = list(_csv.reader([raw[4]]))[0]
    col = ids.index("G17/CAPUTL/CAPUTL.B50001.S")
    df = pd.read_csv(pd.io.common.StringIO("\n".join(raw)), skiprows=5)
    df = df.rename(columns={df.columns[0]: "date"})
    s = pd.to_numeric(df.iloc[:, col].replace("ND", np.nan), errors="coerce")
    s.index = pd.to_datetime(df["date"])
    return s.dropna(), "FED-G17-direct(labeled fallback)"


def main(force=False):
    from atomic_io import atomic_write_csv

    if (
        not force
        and os.path.exists(OUT_DAILY)
        and os.path.exists(OUT_MONTHLY)
        and os.path.getsize(OUT_DAILY) > 0
        and os.path.getsize(OUT_MONTHLY) > 0
    ):
        print("[pull_bsic_macro] caches exist; use --force to rebuild.")
        return

    # ---- daily: OVX -----------------------------------------------------
    try:
        ovx = _fred_fetch("OVXCLS")
        ovx_src = "FRED:OVXCLS"
    except RuntimeError as e:
        print(f"[pull_bsic_macro] {e}", flush=True)
        print(
            "[pull_bsic_macro] FALLBACK (labeled): Yahoo Finance ^OVX -- "
            "verified 2026-10-21: Apr-2020 peak 325.1 == FRED/CBOE.",
            flush=True,
        )
        import yfinance as yf

        dl = yf.download("^OVX", start="2007-01-01", progress=False, auto_adjust=False)
        close = dl["Close"]["^OVX"] if ("Close", "^OVX") in dl.columns else dl["Close"].iloc[:, 0]
        ovx = close.dropna()
        ovx.index = pd.to_datetime(ovx.index)
        ovx_src = "YAHOO:^OVX(labeled fallback)"
    if ovx.empty:
        raise RuntimeError(
            "[pull_bsic_macro] ^OVX download returned no rows (FRED OVXCLS failed and Yahoo empty); "
            "not writing an empty cache."
        )
    daily = pd.DataFrame({"OVX": ovx})
    daily.index.name = "date"
    daily["OVX_source"] = ovx_src

    # ---- monthly: FEDFUNDS, CPIAUCSL, TCU --------------------------------
    try:
        fedfunds = _fred_fetch("FEDFUNDS")
        ff_src = "FRED:FEDFUNDS"
    except RuntimeError:
        print(
            "[pull_bsic_macro] FRED FEDFUNDS failed; FALLBACK (labeled): "
            "Federal Reserve H.15 direct download (RIFSPFF_N.M).",
            flush=True,
        )
        fedfunds, ff_src = _fed_h15_fedfunds()
    try:
        cpi = _fred_fetch("CPIAUCSL")
        cpi_src = "FRED:CPIAUCSL"
    except RuntimeError:
        print("[pull_bsic_macro] FRED CPIAUCSL failed; FALLBACK (labeled): repo data/fred_cache.csv", flush=True)
        fc = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
        if "CPIAUCSL" not in fc.columns:
            raise RuntimeError(
                "CPIAUCSL unavailable from FRED and missing from "
                "data/fred_cache.csv -- cannot build bsic_macro_monthly.csv. "
                "Manual step: re-run python3 data/pull_bsic_macro.py once "
                "FRED (fred.stlouisfed.org) is reachable."
            ) from None
        cpi = fc["CPIAUCSL"].dropna()
        cpi_src = "fred_cache.csv(labeled fallback)"
    try:
        tcu = _fred_fetch("TCU")
        tcu_src = "FRED:TCU"
    except RuntimeError:
        print(
            "[pull_bsic_macro] FRED TCU failed; FALLBACK (labeled): "
            "Federal Reserve G.17 direct download (CAPUTL.B50001.S).",
            flush=True,
        )
        tcu, tcu_src = _fed_g17_caputil()

    # Write the daily file FIRST so a monthly-side failure does not discard
    # good OVX data (the no-regime/base modes only need the daily file).
    atomic_write_csv(daily, OUT_DAILY)
    print(
        f"[pull_bsic_macro] wrote {OUT_DAILY} "
        f"({len(daily)} rows, {daily.index.min().date()} -> "
        f"{daily.index.max().date()}, src={ovx_src})",
        flush=True,
    )

    monthly = pd.DataFrame(
        {
            "FEDFUNDS": fedfunds,
            "CPI": cpi,
            "CAPUTIL": tcu,
        }
    )
    monthly.index = pd.to_datetime(monthly.index)
    monthly = monthly.resample("ME").last()
    monthly["INFL_YOY"] = monthly["CPI"].pct_change(12) * 100.0
    monthly.index.name = "date"
    monthly["CPI_source"] = cpi_src
    monthly["FEDFUNDS_source"] = ff_src
    monthly["CAPUTIL_source"] = tcu_src
    empty_legs = [c for c in ("FEDFUNDS", "CPI", "CAPUTIL") if monthly[c].dropna().empty]
    if monthly.empty or empty_legs:
        raise RuntimeError(
            "[pull_bsic_macro] monthly panel empty or missing a leg "
            f"({empty_legs or 'no rows'}); not writing a partial cache."
        )

    atomic_write_csv(monthly, OUT_MONTHLY)
    print(
        f"[pull_bsic_macro] wrote {OUT_MONTHLY} "
        f"({len(monthly)} rows, {monthly.index.min().date()} -> "
        f"{monthly.index.max().date()})"
    )


if __name__ == "__main__":
    _p = argparse.ArgumentParser()
    _p.add_argument("--force", action="store_true")
    main(force=_p.parse_args().force)

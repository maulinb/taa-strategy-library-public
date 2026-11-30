#!/usr/bin/env python3
"""Build lagged GDP/CPI macro-quadrant inputs for the 42 Macro KISS proxy.

Downloads Real GDP (GDPC1) and headline CPI (CPIAUCSL) from public FRED
graph CSV endpoints. The output is an independently reconstructed
bottom-up macro regime proxy, NOT 42 Macro's proprietary top-down GRID
confirming-market regime.

GDP observations are shifted by three calendar months and CPI by one month
before monthly alignment. This is a conservative publication-lag proxy,
not an ALFRED vintage reconstruction: historical GDP revisions remain a
known point-in-time limitation.
"""

import argparse
import os
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "42macro_kiss_macro.csv")


def fetch_fred(series_id):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    last_error = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                frame = pd.read_csv(response, index_col=0, parse_dates=True)
            break
        except (TimeoutError, urllib.error.URLError, OSError) as exc:
            last_error = exc
            if attempt == 4:
                raise RuntimeError(
                    f"FRED download failed for {series_id} after 5 attempts: {last_error}"
                ) from exc
            delay = min(30, 2 ** (attempt + 1))
            print(f"[42macro] FRED {series_id} attempt {attempt + 1} failed: {exc}; retrying in {delay}s", flush=True)
            time.sleep(delay)
    values = pd.to_numeric(frame.iloc[:, 0], errors="coerce")
    values.index = pd.to_datetime(values.index)
    return values.dropna().sort_index()


def available_monthly(series, lag_months):
    shifted = series.copy()
    shifted.index = (shifted.index + pd.DateOffset(months=lag_months)) + pd.offsets.MonthEnd(0)
    shifted = shifted.groupby(shifted.index).last()
    return shifted.resample("ME").last().ffill()


def classify(growth_delta, inflation_delta):
    if not np.isfinite(growth_delta) or not np.isfinite(inflation_delta):
        return None
    growth_up = growth_delta >= 0
    inflation_up = inflation_delta >= 0
    if growth_up and not inflation_up:
        return "GOLDILOCKS"
    if growth_up and inflation_up:
        return "REFLATION"
    if not growth_up and inflation_up:
        return "INFLATION"
    return "DEFLATION"


def build():
    real_gdp = fetch_fred("GDPC1")
    headline_cpi = fetch_fred("CPIAUCSL")
    gdp_yoy = real_gdp.pct_change(4) * 100.0
    cpi_yoy = headline_cpi.pct_change(12) * 100.0

    gdp_available = available_monthly(gdp_yoy, lag_months=3).rename("real_gdp_yoy")
    cpi_available = available_monthly(cpi_yoy, lag_months=1).rename("headline_cpi_yoy")
    panel = pd.concat([gdp_available, cpi_available], axis=1).sort_index().ffill()
    panel["growth_delta_3m"] = panel["real_gdp_yoy"].diff(3)
    panel["inflation_delta_3m"] = panel["headline_cpi_yoy"].diff(3)
    panel["regime"] = [
        classify(g, p) for g, p in zip(panel["growth_delta_3m"], panel["inflation_delta_3m"], strict=True)
    ]
    panel = panel.dropna(subset=["growth_delta_3m", "inflation_delta_3m", "regime"])
    if panel.empty or panel["regime"].nunique() < 2:
        raise RuntimeError("FRED GDP/CPI panel is insufficient to build a usable 42 Macro macro-regime proxy.")
    panel.index.name = "date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT)
    print(f"Wrote {OUT}: {len(panel)} monthly observations, {panel.index.min().date()} -> {panel.index.max().date()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"{OUT} exists; no-op (use --force to rebuild)")
        return
    build()


if __name__ == "__main__":
    main()

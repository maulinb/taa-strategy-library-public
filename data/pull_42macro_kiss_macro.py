#!/usr/bin/env python3
"""Build lagged GDP/CPI macro-quadrant inputs for the 42 Macro KISS proxy.

Primary sources:
Primary reproducible inputs:
- Activity: committed data/fred_cache.csv, INDPRO (industrial production)
  as a real-activity proxy; this is NOT GDP.
- Inflation: committed data/fred_cache.csv, CPIAUCSL (CPI-U level).
- Optional network fallback: BEA/DBnomics real GDP and BLS CPI, then FRED.

The output is an independently reconstructed bottom-up macro regime proxy,
NOT 42 Macro's proprietary top-down GRID confirming-market regime.

The bundled INDPRO and CPI series are lagged one month before monthly
alignment. The shared cache contains revised current-vintage observations,
not frozen ALFRED vintages; this remains a point-in-time limitation.
"""

import argparse
import io
import json
import os
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "42macro_kiss_macro.csv")
DBNOMICS_GDP_URL = (
    "https://api.db.nomics.world/v22/series/BEA/NIPA-T10206/A191RX-Q"
    "?observations=1&metadata=0"
)
BLS_CPI_URL = "https://download.bls.gov/pub/time.series/cu/cu.data.1.AllItems"
BLS_CPI_SERIES = "CUSR0000SA0"


def fetch_bytes(url, label, attempts=3, timeout=45):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; taa-strategy-library/1.0)"},
    )
    last_error = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (TimeoutError, urllib.error.URLError, OSError) as exc:
            last_error = exc
            if attempt == attempts - 1:
                break
            delay = min(12, 2 ** (attempt + 1))
            print(
                f"[42macro] {label} attempt {attempt + 1} failed: {exc}; "
                f"retrying in {delay}s",
                flush=True,
            )
            time.sleep(delay)
    raise RuntimeError(f"{label} download failed after {attempts} attempts: {last_error}")


def parse_dbnomics_gdp(payload):
    """Parse BEA NIPA Table 1.2.6 quarterly real-GDP observations."""
    data = json.loads(payload.decode("utf-8") if isinstance(payload, bytes) else payload)
    docs = data.get("series", {}).get("docs", [])
    doc = next(
        (item for item in docs if item.get("series_code", "").startswith("A191RX-Q")),
        None,
    )
    if doc is None:
        raise ValueError("DBnomics response does not contain BEA series A191RX-Q")
    periods = doc.get("period", [])
    values = doc.get("value", [])
    if not periods or len(periods) != len(values):
        raise ValueError("DBnomics GDP period/value arrays are empty or misaligned")
    dates, numeric = [], []
    for period, value in zip(periods, values, strict=True):
        if value is None or value == "NA":
            continue
        dates.append(pd.Period(str(period), freq="Q").end_time.normalize())
        numeric.append(float(value))
    result = pd.Series(numeric, index=pd.DatetimeIndex(dates), name="real_gdp")
    return result[~result.index.duplicated(keep="last")].sort_index()


def parse_bls_cpi(payload, series_id=BLS_CPI_SERIES):
    """Parse the BLS whitespace-delimited CPI flat file for one SA series."""
    frame = pd.read_csv(
        io.BytesIO(payload) if isinstance(payload, bytes) else io.StringIO(payload),
        sep=r"\s+",
        dtype={"series_id": str, "year": str, "period": str, "value": str},
        engine="python",
    )
    required = {"series_id", "year", "period", "value"}
    if not required.issubset(frame.columns):
        raise ValueError(f"BLS CPI file missing columns: {sorted(required - set(frame.columns))}")
    frame = frame.loc[
        (frame["series_id"].str.strip() == series_id)
        & frame["period"].str.match(r"^M(0[1-9]|1[0-2])$")
    ].copy()
    if frame.empty:
        raise ValueError(f"BLS CPI file contains no observations for {series_id}")
    frame["date"] = pd.to_datetime(
        frame["year"].str.strip() + "-" + frame["period"].str.strip().str[1:] + "-01"
    )
    values = pd.to_numeric(frame["value"].str.strip(), errors="coerce")
    result = pd.Series(values.to_numpy(), index=frame["date"], name="headline_cpi")
    return result.dropna().sort_index()


def fetch_dbnomics_gdp():
    payload = fetch_bytes(DBNOMICS_GDP_URL, "BEA/DBnomics GDP")
    return parse_dbnomics_gdp(payload)


def fetch_bls_cpi():
    payload = fetch_bytes(BLS_CPI_URL, "BLS CPI")
    return parse_bls_cpi(payload)


def fetch_fred(series_id):
    """Fallback for environments where the direct agency/mirror sources fail."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    payload = fetch_bytes(url, f"FRED {series_id}", attempts=2, timeout=45)
    frame = pd.read_csv(io.BytesIO(payload), index_col=0, parse_dates=True)
    values = pd.to_numeric(frame.iloc[:, 0], errors="coerce")
    values.index = pd.to_datetime(values.index)
    return values.dropna().sort_index()


def load_bundled_fred_macro():
    """Use the repository's committed FRED panel; avoids fragile live downloads.

    INDPRO is used as a transparent real-activity proxy because the shared
    panel does not contain real GDP. CPIAUCSL is the monthly CPI-U level.
    Both are lagged one month before they can affect a regime label.
    """
    cache_path = os.path.join(HERE, "fred_cache.csv")
    if not os.path.isfile(cache_path) or os.path.getsize(cache_path) == 0:
        raise FileNotFoundError(f"Bundled macro panel is unavailable: {cache_path}")
    frame = pd.read_csv(cache_path, index_col=0, parse_dates=True)
    required = {"INDPRO", "CPIAUCSL"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Bundled FRED panel lacks {sorted(required - set(frame.columns))}")
    activity = pd.to_numeric(frame["INDPRO"], errors="coerce").dropna()
    cpi = pd.to_numeric(frame["CPIAUCSL"], errors="coerce").dropna()
    if len(activity) < 24 or len(cpi) < 24:
        raise ValueError("Bundled INDPRO/CPIAUCSL history is too short")
    activity.name = "industrial_production"
    cpi.name = "headline_cpi"
    return activity.sort_index(), cpi.sort_index()


def fetch_macro_series():
    errors = []
    try:
        gdp = fetch_dbnomics_gdp()
    except Exception as exc:
        errors.append(f"BEA/DBnomics GDP: {exc}")
        try:
            gdp = fetch_fred("GDPC1")
        except Exception as fallback_exc:
            errors.append(f"FRED GDP fallback: {fallback_exc}")
            raise RuntimeError("Unable to retrieve real GDP. " + " | ".join(errors)) from fallback_exc

    try:
        cpi = fetch_bls_cpi()
    except Exception as exc:
        errors.append(f"BLS CPI: {exc}")
        try:
            cpi = fetch_fred("CPIAUCSL")
        except Exception as fallback_exc:
            errors.append(f"FRED CPI fallback: {fallback_exc}")
            raise RuntimeError("Unable to retrieve headline CPI. " + " | ".join(errors)) from fallback_exc

    print(
        f"[42macro] GDP source={gdp.name or 'BEA real GDP'} "
        f"({gdp.index.min().date()} to {gdp.index.max().date()}); "
        f"CPI source={cpi.name or 'BLS CPI'} "
        f"({cpi.index.min().date()} to {cpi.index.max().date()})",
        flush=True,
    )
    return gdp, cpi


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
    try:
        activity, headline_cpi = load_bundled_fred_macro()
        activity_source = "bundled FRED INDPRO (industrial-production activity proxy)"
        activity_yoy = activity.pct_change(12) * 100.0
        activity_available = available_monthly(activity_yoy, lag_months=1).rename("activity_yoy")
    except (FileNotFoundError, ValueError, KeyError) as cache_error:
        print(f"[42macro] Bundled macro cache unavailable ({cache_error}); using live sources", flush=True)
        real_gdp, headline_cpi = fetch_macro_series()
        activity_source = "BEA real GDP"
        activity_yoy = real_gdp.pct_change(4) * 100.0
        activity_available = available_monthly(activity_yoy, lag_months=3).rename("activity_yoy")

    cpi_yoy = headline_cpi.pct_change(12) * 100.0
    cpi_available = available_monthly(cpi_yoy, lag_months=1).rename("headline_cpi_yoy")
    panel = pd.concat([activity_available, cpi_available], axis=1).sort_index().ffill()
    panel["growth_delta_3m"] = panel["activity_yoy"].diff(3)
    panel["inflation_delta_3m"] = panel["headline_cpi_yoy"].diff(3)
    panel["regime"] = [
        classify(g, p)
        for g, p in zip(panel["growth_delta_3m"], panel["inflation_delta_3m"], strict=True)
    ]
    panel = panel.dropna(subset=["growth_delta_3m", "inflation_delta_3m", "regime"])
    if panel.empty or panel["regime"].nunique() < 2:
        raise RuntimeError("BEA/BLS GDP/CPI panel is insufficient to build a usable macro-regime proxy.")
    panel.index.name = "date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT)
    panel["activity_source"] = activity_source
    print(
        f"Wrote {OUT}: {len(panel)} monthly observations, "
        f"{panel.index.min().date()} -> {panel.index.max().date()}; "
        f"activity input={activity_source}"
    )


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

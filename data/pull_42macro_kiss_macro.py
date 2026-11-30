#!/usr/bin/env python3
"""Build lagged GDP/CPI macro-quadrant inputs for the 42 Macro KISS proxy.

Primary sources:
- Real GDP: BEA NIPA Table 1.2.6 via the public DBnomics API (A191RX-Q).
- CPI-U, seasonally adjusted: BLS public flat file (CUSR0000SA0).

FRED remains a fallback source. The output is an independently reconstructed
bottom-up macro regime proxy, NOT 42 Macro's proprietary top-down GRID
confirming-market regime.

GDP observations are shifted by three calendar months and CPI by one month
before monthly alignment. This is a conservative publication-lag proxy,
not an ALFRED vintage reconstruction: historical GDP revisions remain a
known point-in-time limitation.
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
        sep=r"\\s+",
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
    real_gdp, headline_cpi = fetch_macro_series()
    gdp_yoy = real_gdp.pct_change(4) * 100.0
    cpi_yoy = headline_cpi.pct_change(12) * 100.0

    gdp_available = available_monthly(gdp_yoy, lag_months=3).rename("real_gdp_yoy")
    cpi_available = available_monthly(cpi_yoy, lag_months=1).rename("headline_cpi_yoy")
    panel = pd.concat([gdp_available, cpi_available], axis=1).sort_index().ffill()
    panel["growth_delta_3m"] = panel["real_gdp_yoy"].diff(3)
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
    print(
        f"Wrote {OUT}: {len(panel)} monthly observations, "
        f"{panel.index.min().date()} -> {panel.index.max().date()}"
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

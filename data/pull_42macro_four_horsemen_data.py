#!/usr/bin/env python3
"""Download public UN, BIS, ILOSTAT, and World Bank data for Four Horsemen."""
import argparse
import gzip
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data", "four_horsemen")
CURRENT_YEAR = 2026
WPP_URL = (
    "https://population.un.org/wpp/assets/Excel%20Files/"
    "1_Indicator%20(Standard)/CSV_FILES/"
    "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz"
)
ILO_URL = (
    "https://rplumber.ilo.org/data/indicator/?"
    "id=EMP_DWAP_SEX_AGE_RT_A&sex=SEX_T&"
    "classif1=AGE_AGGREGATE_Y25-54&format=.csv&timefrom=2015&timeto=2026"
)
WORLD_BANK_INDICATORS = (
    "SI.POV.GINI",
    "BN.CAB.XOKA.GD.ZS",
    "GC.NLD.TOTL.GD.ZS",
)
ISO2_TO_ISO3 = {
    "US": "USA", "JP": "JPN", "DE": "DEU", "CN": "CHN", "IN": "IND",
    "KR": "KOR", "RU": "RUS", "GB": "GBR", "FR": "FRA", "IT": "ITA",
    "BR": "BRA", "MX": "MEX", "ID": "IDN", "CA": "CAN", "ES": "ESP",
    "ZA": "ZAF", "IE": "IRL", "AU": "AUS", "NO": "NOR", "SE": "SWE",
    "CH": "CHE", "DK": "DNK", "FI": "FIN", "BE": "BEL", "NL": "NLD",
    "CL": "CHL", "AT": "AUT", "IL": "ISR", "TR": "TUR", "PL": "POL",
    "PT": "PRT", "GR": "GRC", "NZ": "NZL", "SG": "SGP", "HK": "HKG",
    "MY": "MYS", "TH": "THA", "AR": "ARG", "CO": "COL", "PE": "PER",
    "CZ": "CZE", "HU": "HUN", "SK": "SVK", "RO": "ROU", "BG": "BGR",
    "HR": "HRV", "EE": "EST", "LV": "LVA", "LT": "LTU",
}


def _request(url, attempts=3, timeout=120):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "TAA Strategy Library public research (https://github.com/maulinb/taa-strategy-library-public)",
            "Accept": "text/csv,application/json,*/*",
        },
    )
    last_error = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (TimeoutError, urllib.error.URLError, OSError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"Unable to download {url}: {last_error}")


def _save(frame, name):
    path = os.path.join(DATA_DIR, name)
    frame.to_csv(path, index=False)
    print(f"Saved {len(frame):,} rows to {path}", flush=True)


def pull_wpp():
    payload = _request(WPP_URL)
    with gzip.GzipFile(fileobj=io.BytesIO(payload)) as handle:
        frame = pd.read_csv(
            handle,
            usecols=[
                "ISO3_code", "Location", "LocTypeName", "Time",
                "AgeGrpStart", "PopTotal",
            ],
        )
    frame = frame[
        (frame["LocTypeName"] == "Country/Area")
        & frame["ISO3_code"].notna()
        & frame["Time"].isin([CURRENT_YEAR, CURRENT_YEAR + 5])
    ].copy()
    frame = frame.rename(
        columns={
            "ISO3_code": "iso3",
            "Location": "country",
            "Time": "year",
            "AgeGrpStart": "age_start",
            "PopTotal": "population",
        }
    )
    frame = frame[["iso3", "country", "year", "age_start", "population"]]
    _save(frame, "wpp_population.csv")


def pull_bis(flow, version, key, output_name):
    query = urllib.parse.urlencode(
        {"format": "csv", "startPeriod": "2010-01-01"}
    )
    url = (
        f"https://stats.bis.org/api/v2/data/dataflow/BIS/{flow}/{version}/"
        f"{urllib.parse.quote(key, safe='.+')}?{query}"
    )
    payload = _request(url)
    frame = pd.read_csv(io.BytesIO(payload))
    if frame.empty:
        raise RuntimeError(f"BIS returned no data for {flow} {key}")
    country_col = next(
        (name for name in ("BORROWERS_CTY", "REF_AREA") if name in frame.columns),
        None,
    )
    if country_col is None or not {"TIME_PERIOD", "OBS_VALUE"}.issubset(frame.columns):
        raise ValueError(
            f"Unexpected BIS {flow} schema: {list(frame.columns)}"
        )
    output = pd.DataFrame(
        {
            "iso3": frame[country_col].map(ISO2_TO_ISO3),
            "period": frame["TIME_PERIOD"].astype(str),
            "value": pd.to_numeric(frame["OBS_VALUE"], errors="coerce"),
        }
    ).dropna(subset=["iso3", "period", "value"])
    _save(output, output_name)


def pull_ilo():
    payload = _request(ILO_URL)
    frame = pd.read_csv(io.BytesIO(payload))
    required = {"ref_area", "time", "obs_value"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Unexpected ILOSTAT schema: {list(frame.columns)}")
    frame = frame.rename(
        columns={
            "ref_area": "iso3",
            "ref_area.label": "country",
            "time": "year",
            "obs_value": "value",
            "source": "source_code",
            "source.label": "source",
            "obs_status": "obs_status",
        }
    )
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["iso3", "year", "value"])
    frame = frame[frame["year"].between(2015, CURRENT_YEAR)]
    if "obs_status" in frame.columns:
        frame = frame[~frame["obs_status"].fillna("").astype(str).str.contains("U")]
    if "source" in frame.columns:
        modelled = frame["source"].fillna("").astype(str).str.contains(
            "modelled estimates", case=False
        )
        if modelled.any():
            frame = frame[modelled]
    columns = [
        column for column in
        ("iso3", "country", "year", "value", "source_code", "source", "obs_status")
        if column in frame.columns
    ]
    _save(frame[columns], "ilo_prime_age_epr.csv")


def pull_world_bank():
    rows = []
    for indicator in WORLD_BANK_INDICATORS:
        url = (
            "https://api.worldbank.org/v2/country/all/indicator/"
            f"{indicator}?format=json&date=2015:2025&per_page=20000"
        )
        payload = json.loads(_request(url).decode("utf-8"))
        if len(payload) < 2 or payload[1] is None:
            continue
        for item in payload[1]:
            iso3 = item.get("countryiso3code")
            if not iso3:
                continue
            rows.append(
                {
                    "iso3": iso3,
                    "country": item.get("country", {}).get("value"),
                    "indicator": indicator,
                    "year": item.get("date"),
                    "value": item.get("value"),
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise RuntimeError("World Bank API returned no Four Horsemen observations")
    _save(frame, "world_bank.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    os.makedirs(DATA_DIR, exist_ok=True)
    expected = (
        "wpp_population.csv",
        "bis_credit.csv",
        "bis_dsr.csv",
        "ilo_prime_age_epr.csv",
        "world_bank.csv",
    )
    if not args.force and all(
        os.path.exists(os.path.join(DATA_DIR, name)) for name in expected
    ):
        print(f"Using cached Four Horsemen inputs in {DATA_DIR}")
        return
    pull_wpp()
    pull_bis("WS_TC", "2.0", "Q..P.A.M.770.A", "bis_credit.csv")
    pull_bis("WS_DSR", "1.0", "Q..P", "bis_dsr.csv")
    pull_ilo()
    pull_world_bank()


if __name__ == "__main__":
    main()

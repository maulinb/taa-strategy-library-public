#!/usr/bin/env python3
"""Download G6 BIS central-bank assets, World Bank money/reserves, and MOVE."""

import argparse
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
import zipfile

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data", "global_liquidity")
BIS_CBTA_URL = "https://data.bis.org/static/bulk/WS_CBTA_csv_flat.zip"
G6_BIS = {"US", "XM", "GB", "JP", "CN", "CH"}
EURO_AREA_MEMBERS = {
    "AUT",
    "BEL",
    "HRV",
    "CYP",
    "EST",
    "FIN",
    "FRA",
    "DEU",
    "GRC",
    "IRL",
    "ITA",
    "LVA",
    "LTU",
    "LUX",
    "MLT",
    "NLD",
    "PRT",
    "SVK",
    "SVN",
    "ESP",
}
G6_WB = {"USA", "EMU", "GBR", "JPN", "CHN", "CHE"} | EURO_AREA_MEMBERS
ECB_M3_SERIES = "M.U2.Y.V.M30.X.1.U2.2300.Z01.E"
ECB_USD_EUR_SERIES = "M.USD.EUR.SP00.A"
WORLD_BANK_INDICATORS = (
    "FM.LBL.BMNY.GD.ZS",
    "NY.GDP.MKTP.CD",
    "FI.RES.XGLD.CD",
    "PA.NUS.FCRF",
)


def _request(url, attempts=3, timeout=120):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "TAA Strategy Library public research (https://github.com/maulinb/taa-strategy-library-public)",
            "Accept": "application/zip,text/csv,application/json,*/*",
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


def pull_bis_cbta():
    payload = _request(BIS_CBTA_URL)
    archive = zipfile.ZipFile(io.BytesIO(payload))
    csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
    if not csv_names:
        raise RuntimeError("BIS CBTA bulk ZIP contains no CSV file")
    frame = pd.read_csv(archive.open(csv_names[0]))
    frame.columns = [str(column).split(":")[0].strip().lower() for column in frame.columns]
    for dimension in (
        "freq",
        "ref_area",
        "comp_method",
        "unit_measure",
        "currency",
        "transformation",
    ):
        if dimension in frame.columns:
            frame[dimension] = frame[dimension].astype(str).str.split(":").str[0].str.strip()
    print(f"BIS_CBTA_COLUMNS={list(frame.columns)}", flush=True)
    if "series_key" in frame.columns:
        keys = frame["series_key"].dropna().astype(str)
        print(f"BIS_CBTA_SAMPLE_KEYS={keys.head(8).tolist()}", flush=True)
    required = {"time_period", "obs_value"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Unexpected BIS CBTA schema: {list(frame.columns)}")

    def key_parts(value):
        parts = str(value).split(":")
        return parts[1:] if parts and parts[0] == "WS_CBTA" else parts

    if "ref_area" in frame.columns:
        area = frame["ref_area"].astype(str)
    elif "series_key" in frame.columns:
        area = frame["series_key"].map(lambda value: key_parts(value)[1] if len(key_parts(value)) >= 2 else None)
    else:
        raise ValueError("BIS CBTA data has no reference-area dimension")
    selected = frame.copy()
    selected["iso2"] = area
    if "freq" in selected.columns:
        selected = selected[selected["freq"].astype(str).str.upper() == "Q"]
    elif "series_key" in selected.columns:
        selected = selected[
            selected["series_key"].map(lambda value: bool(key_parts(value)) and key_parts(value)[0] == "Q")
        ]
    selected = selected[selected["iso2"].isin(G6_BIS)]
    dimension_filters = {
        "comp_method": {"B"},
        "transformation": {"B"},
    }
    for column, allowed in dimension_filters.items():
        if column in selected.columns:
            selected = selected[selected[column].astype(str).isin(allowed)]
    if {"unit_measure", "currency"}.issubset(selected.columns):
        us_series = selected["ref_area"].eq("US") & selected["unit_measure"].eq("XDC") & selected["currency"].eq("USD")
        non_us_series = (
            selected["ref_area"].isin(G6_BIS - {"US"})
            & selected["unit_measure"].eq("USD")
            & selected["currency"].eq("_Z")
        )
        selected = selected[us_series | non_us_series]
    if selected.empty and "series_key" in frame.columns:
        keys = frame["series_key"].astype(str).str.split(":")
        mask = keys.map(
            lambda raw_parts: (
                (parts := raw_parts[1:] if raw_parts and raw_parts[0] == "WS_CBTA" else raw_parts)
                and len(parts) >= 6
                and parts[0] == "Q"
                and parts[1] in G6_BIS
                and parts[2] == "B"
                and parts[3] == "XDC"
                and parts[4] == "USD"
                and parts[5] == "B"
            )
        )
        selected = frame[mask].copy()
        selected["iso2"] = selected["series_key"].map(lambda value: key_parts(value)[1])
    if selected.empty:
        for column in dimension_filters:
            if column in frame.columns:
                print(
                    f"BIS_CBTA_VALUES_{column}={frame[column].dropna().astype(str).unique()[:20].tolist()}",
                    flush=True,
                )
        raise RuntimeError("No G6 break-adjusted quarterly USD CBTA observations")
    if "unit_mult" not in selected.columns:
        raise ValueError("BIS CBTA data has no unit multiplier for USD conversion")
    selected["unit_mult"] = selected["unit_mult"].astype(str).str.split(":").str[0].str.strip()
    print(f"BIS_CBTA_SELECTED_ROWS={len(selected)}", flush=True)
    print(
        f"BIS_CBTA_UNIT_MULT={selected['unit_mult'].dropna().unique().tolist()}",
        flush=True,
    )
    print(
        f"BIS_CBTA_G6_AREAS={selected['iso2'].dropna().unique().tolist()}",
        flush=True,
    )
    unit_multiplier = pd.to_numeric(selected["unit_mult"], errors="coerce")
    value_usd_bn = pd.to_numeric(selected["obs_value"], errors="coerce") * (10.0 ** (unit_multiplier - 9.0))
    output = pd.DataFrame(
        {
            "iso2": selected["iso2"],
            "period": selected["time_period"].astype(str),
            "value_usd_bn": value_usd_bn,
        }
    ).dropna(subset=["iso2", "period", "value_usd_bn"])
    _save(output, "bis_cbta.csv")


def pull_world_bank():
    rows = []
    for indicator in WORLD_BANK_INDICATORS:
        url = (
            f"https://api.worldbank.org/v2/country/all/indicator/{indicator}?format=json&date=1990:2025&per_page=20000"
        )
        payload = json.loads(_request(url).decode("utf-8"))
        if len(payload) < 2 or payload[1] is None:
            continue
        for item in payload[1]:
            iso3 = item.get("countryiso3code")
            if iso3 not in G6_WB:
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
        raise RuntimeError("World Bank returned no G6 liquidity observations")
    for indicator, group in frame.groupby("indicator"):
        valid = group.dropna(subset=["value"])
        country_coverage = {
            iso3: f"{country['year'].min()}-{country['year'].max()}" for iso3, country in valid.groupby("iso3")
        }
        print(
            f"WORLD_BANK_G6_COVERAGE={indicator}:"
            f"countries={sorted(valid['iso3'].unique().tolist())},"
            f"years={valid['year'].min()}-{valid['year'].max()},"
            f"by_country={country_coverage}",
            flush=True,
        )
    _save(frame, "world_bank.csv")


def _pull_ecb_series(dataset, key, start_period="1990-01", end_period="2025-12"):
    url = (
        f"https://data-api.ecb.europa.eu/service/data/{dataset}/{key}"
        f"?startPeriod={start_period}&endPeriod={end_period}&format=csvdata"
    )
    payload = _request(url, timeout=120)
    frame = pd.read_csv(io.BytesIO(payload))
    required = {"TIME_PERIOD", "OBS_VALUE"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Unexpected ECB CSV schema for {key}: {list(frame.columns)}")
    result = frame[["TIME_PERIOD", "OBS_VALUE"]].rename(columns={"TIME_PERIOD": "date", "OBS_VALUE": "value"})
    result["date"] = pd.to_datetime(result["date"], errors="coerce")
    result["value"] = pd.to_numeric(result["value"], errors="coerce")
    return result.dropna(subset=["date", "value"])


def pull_ecb_euro_area_m3():
    m3 = _pull_ecb_series("BSI", ECB_M3_SERIES)
    fx = _pull_ecb_series("EXR", ECB_USD_EUR_SERIES)
    m3 = m3.rename(columns={"value": "m3_eur_mn"})
    fx = fx.rename(columns={"value": "usd_per_eur"})
    output = m3.merge(fx, on="date", how="inner")
    if output.empty:
        raise RuntimeError("ECB returned no overlapping euro-area M3 and EUR/USD observations")
    _save(output, "ecb_euro_area_m3.csv")


def pull_snb_swiss_m3():
    url = "https://data.snb.ch/api/cube/snbmonagg/data/csv/en?dimSel=D0(B),D1(GM3)&fromDate=1990-01&toDate=2025-12"
    payload = _request(url, timeout=120)
    frame = pd.read_csv(io.BytesIO(payload), sep=None, engine="python", encoding="utf-8-sig")
    frame = frame.reset_index()
    if len(frame.columns) < 4:
        raise ValueError(f"Unexpected SNB M3 CSV schema: {list(frame.columns)}")
    date_column, dimension_column, cube_column, value_column = frame.columns[:4]
    selected = frame[frame[dimension_column].astype(str).eq("B") & frame[cube_column].astype(str).eq("GM3")]
    output = selected[[date_column, value_column]].rename(columns={date_column: "date", value_column: "m3_chf_mn"})
    output["date"] = pd.to_datetime(output["date"], format="%Y-%m", errors="coerce")
    output["m3_chf_mn"] = pd.to_numeric(
        output["m3_chf_mn"].astype(str).str.replace("'", "", regex=False).str.replace(" ", "", regex=False),
        errors="coerce",
    )
    output = output.dropna(subset=["date", "m3_chf_mn"])
    if output.empty:
        raise RuntimeError(f"SNB returned no Swiss M3 observations; parsed columns={list(frame.columns)}")
    _save(output, "snb_swiss_m3.csv")


def pull_china_m2():
    url = "https://ebs.publicnow.com/view/FC7581B127F8E07209B218508CE44AEA1C2FBBA8"
    payload = _request(url, timeout=120)
    html = payload.decode("utf-8", errors="replace")
    match = re.search(r"M2.{0,80}?余额\s*([0-9.]+)\s*万亿元", html, flags=re.DOTALL)
    if match is None:
        raise RuntimeError(
            "Could not extract 2025 year-end China M2 from the PBOC 2025 financial-statistics release mirror"
        )
    output = pd.DataFrame(
        [{"date": "2025-12-31", "m2_cny_trn": float(match.group(1)), "source": "PBOC_2025_financial_statistics"}]
    )
    _save(output, "china_m2.csv")


def pull_boe_uk_m4():
    url = (
        "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
        "?csv.x=yes&Datefrom=01/Jan/1990&Dateto=31/Dec/2025&SeriesCodes=LPMAUYN"
        "&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N"
    )
    payload = _request(url, timeout=120)
    frame = pd.read_csv(io.BytesIO(payload))
    date_column = next(
        (column for column in frame.columns if str(column).strip().lower() in {"date", "observation_date"}),
        frame.columns[0],
    )
    value_columns = [column for column in frame.columns if column != date_column]
    if len(value_columns) != 1:
        raise ValueError(f"Unexpected Bank of England M4 CSV schema: {list(frame.columns)}")
    output = frame[[date_column, value_columns[0]]].rename(columns={date_column: "date", value_columns[0]: "m4_gbp_mn"})
    output["date"] = pd.to_datetime(output["date"], errors="coerce", dayfirst=True)
    output["m4_gbp_mn"] = pd.to_numeric(output["m4_gbp_mn"], errors="coerce")
    output = output.dropna(subset=["date", "m4_gbp_mn"])
    if output.empty:
        raise RuntimeError("Bank of England returned no M4 observations")
    _save(output, "boe_uk_m4.csv")


def pull_move():
    try:
        import yfinance as yf

        history = yf.download(
            "^MOVE",
            start="1996-01-01",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
        if history.empty:
            raise RuntimeError("Yahoo returned no MOVE history")
        close = history["Close"]
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        frame = close.rename("value").dropna().rename_axis("date").reset_index()
        _save(frame, "move.csv")
    except Exception as exc:
        print(f"MOVE_DOWNLOAD_WARNING={exc}", flush=True)
        _save(pd.DataFrame(columns=["date", "value"]), "move.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    os.makedirs(DATA_DIR, exist_ok=True)
    expected = (
        "bis_cbta.csv",
        "world_bank.csv",
        "ecb_euro_area_m3.csv",
        "snb_swiss_m3.csv",
        "china_m2.csv",
        "boe_uk_m4.csv",
        "move.csv",
    )
    if not args.force and all(os.path.exists(os.path.join(DATA_DIR, name)) for name in expected):
        print(f"Using cached Global Liquidity inputs in {DATA_DIR}")
        return
    pull_bis_cbta()
    pull_world_bank()
    pull_ecb_euro_area_m3()
    pull_snb_swiss_m3()
    pull_china_m2()
    pull_boe_uk_m4()
    pull_move()


if __name__ == "__main__":
    main()

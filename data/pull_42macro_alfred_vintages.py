#!/usr/bin/env python3
"""Download ALFRED real-time-period vintages for the KISS macro proxy.

Requires FRED_API_KEY in the environment. The API key is never written to disk.
Output is a long-form Parquet panel with one row per observation/revision:
series_id, observation_date, value, realtime_start, realtime_end.

ALFRED real-time periods preserve when each value was actually available.
See https://alfred.stlouisfed.org/help/downloaddata and the FRED
series/observations API documentation.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "42macro_alfred_vintages.parquet"
API_URL = "https://api.stlouisfed.org/fred/series/observations"
SERIES = ("GDPC1", "CPIAUCSL")
PERIOD_FREQUENCY = {"GDPC1": "Q", "CPIAUCSL": "M"}
PERIODS_PER_YEAR = {"GDPC1": 4, "CPIAUCSL": 12}
DELTA_PERIODS = {"GDPC1": 1, "CPIAUCSL": 3}


def conservative_month_end_asof_dates(decision_dates) -> pd.DatetimeIndex:
    """Use the prior calendar day as the information cutoff for close decisions.

    ALFRED exposes vintage dates, not intraday release timestamps. A release
    stamped on the same date as a month-end close may have arrived after that
    close, so excluding the decision date avoids same-day release look-ahead.
    The returned dates remain aligned one-for-one with the decision dates.
    """
    dates = pd.DatetimeIndex(pd.to_datetime(decision_dates))
    return dates - pd.Timedelta(days=1)


def parse_observations(payload: str | bytes, series_id: str) -> pd.DataFrame:
    """Parse FRED output_type=1 observations, preserving real-time validity."""
    data = json.loads(payload.decode("utf-8") if isinstance(payload, bytes) else payload)
    observations = data.get("observations")
    if not isinstance(observations, list):
        raise ValueError(f"{series_id}: response has no observations array")
    rows = []
    for item in observations:
        raw_value = item.get("value")
        if raw_value in (None, "", ".", "NA"):
            continue
        start = item.get("realtime_start")
        end = item.get("realtime_end")
        date = item.get("date")
        if not start or not end or not date:
            raise ValueError(f"{series_id}: observation missing real-time metadata: {item}")
        value = float(raw_value)
        if not pd.notna(value):
            continue
        rows.append(
            {
                "series_id": series_id,
                "observation_date": pd.Timestamp(date),
                "value": value,
                "realtime_start": str(start),
                "realtime_end": str(end),
            }
        )
    if not rows:
        raise ValueError(f"{series_id}: no numeric vintage observations returned")
    frame = pd.DataFrame(rows)
    return frame.sort_values(
        ["observation_date", "realtime_start"], kind="stable"
    ).reset_index(drop=True)


def fetch_series(series_id: str, api_key: str, observation_start: str) -> pd.DataFrame:
    """Fetch every real-time-period row, following FRED pagination."""
    rows = []
    offset = 0
    limit = 100000
    while True:
        params = {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "output_type": 1,
            "observation_start": observation_start,
            "realtime_start": "1776-07-04",
            "realtime_end": "9999-12-31",
            "sort_order": "asc",
            "limit": limit,
            "offset": offset,
        }
        url = API_URL + "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(
            url, headers={"User-Agent": "taa-strategy-library/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = response.read()
        except Exception as exc:
            # Do not echo the request URL: it contains the user's API key.
            raise RuntimeError(
                f"{series_id}: ALFRED download failed ({type(exc).__name__})"
            ) from None
        data = json.loads(payload.decode("utf-8"))
        batch = parse_observations(payload, series_id)
        rows.append(batch)
        count = int(data.get("count", len(batch)))
        offset += len(data.get("observations", []))
        if offset >= count or not data.get("observations"):
            break
    return pd.concat(rows, ignore_index=True).drop_duplicates(
        ["series_id", "observation_date", "realtime_start", "realtime_end"]
    )


def build_asof_macro_panel(
    vintages: pd.DataFrame,
    asof_dates: pd.DatetimeIndex | list[str],
) -> pd.DataFrame:
    """Reconstruct monthly growth/inflation quadrants using only vintage-known data.

    For each decision date, choose each observation's value whose ALFRED
    real-time period contains that date. GDP is quarterly (4-quarter growth,
    change versus the prior quarter); CPI is monthly (12-month growth, change
    versus three months prior). No fixed release lag or current-vintage
    backfill is used.
    """
    required = {
        "series_id", "observation_date", "value", "realtime_start", "realtime_end"
    }
    missing = required - set(vintages.columns)
    if missing:
        raise ValueError(f"Vintage panel missing columns: {sorted(missing)}")

    frame = vintages.copy()
    frame["observation_date"] = pd.to_datetime(frame["observation_date"])
    frame["realtime_start"] = frame["realtime_start"].astype(str)
    frame["realtime_end"] = frame["realtime_end"].astype(str)
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    dates = pd.DatetimeIndex(pd.to_datetime(asof_dates)).sort_values().unique()
    rows = []

    for asof in dates:
        asof_text = asof.strftime("%Y-%m-%d")
        chosen = frame.loc[
            (frame["realtime_start"] <= asof_text)
            & (frame["realtime_end"] >= asof_text)
            & frame["series_id"].isin(SERIES)
        ]
        series_values = {}
        observation_dates = {}
        for series_id in SERIES:
            sub = chosen.loc[chosen["series_id"] == series_id].sort_values(
                ["observation_date", "realtime_start"], kind="stable"
            )
            sub = sub.drop_duplicates("observation_date", keep="last")
            values = sub.set_index("observation_date")["value"].dropna().sort_index()
            frequency = PERIOD_FREQUENCY[series_id]
            periods_per_year = PERIODS_PER_YEAR[series_id]
            delta_periods = DELTA_PERIODS[series_id]
            values.index = values.index.to_period(frequency)
            values = values[~values.index.duplicated(keep="last")]
            if values.empty:
                series_values[series_id] = None
                observation_dates[series_id] = None
                continue
            full_periods = pd.period_range(
                values.index.min(), values.index.max(), freq=frequency
            )
            values = values.reindex(full_periods)
            if len(values) < periods_per_year + delta_periods + 1:
                series_values[series_id] = None
                observation_dates[series_id] = None
                continue
            yoy = values.pct_change(periods_per_year, fill_method=None)
            latest_period = values.last_valid_index()
            prior_period = latest_period - delta_periods
            if latest_period not in yoy.index or prior_period not in yoy.index:
                series_values[series_id] = None
                observation_dates[series_id] = (
                    latest_period.to_timestamp() if latest_period is not None else None
                )
                continue
            latest_yoy = yoy.loc[latest_period]
            prior_yoy = yoy.loc[prior_period]
            latest_date = latest_period.to_timestamp()
            if pd.isna(latest_yoy) or pd.isna(prior_yoy):
                series_values[series_id] = None
                observation_dates[series_id] = latest_date
                continue
            series_values[series_id] = (
                float(latest_yoy * 100.0),
                float((latest_yoy - prior_yoy) * 100.0),
            )
            observation_dates[series_id] = latest_date

        activity = series_values["GDPC1"]
        inflation = series_values["CPIAUCSL"]
        growth_delta = activity[1] if activity is not None else float("nan")
        inflation_delta = inflation[1] if inflation is not None else float("nan")
        regime = None
        if pd.notna(growth_delta) and pd.notna(inflation_delta):
            growth_up = growth_delta >= 0.0
            inflation_up = inflation_delta >= 0.0
            if growth_up and not inflation_up:
                regime = "GOLDILOCKS"
            elif growth_up and inflation_up:
                regime = "REFLATION"
            elif not growth_up and inflation_up:
                regime = "INFLATION"
            else:
                regime = "DEFLATION"
        rows.append(
            {
                "asof_date": asof,
                "activity_yoy": activity[0] if activity is not None else float("nan"),
                "headline_cpi_yoy": inflation[0] if inflation is not None else float("nan"),
                "growth_delta_3m": growth_delta,
                "inflation_delta_3m": inflation_delta,
                "activity_observation_date": observation_dates["GDPC1"],
                "inflation_observation_date": observation_dates["CPIAUCSL"],
                "regime": regime,
                "macro_source": "ALFRED real-time-period vintages",
            }
        )
    return pd.DataFrame(rows).set_index("asof_date").sort_index()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", default="1947-01-01")
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args()
    api_key = os.environ.get("FRED_API_KEY", "").strip()
    if not api_key:
        parser.error("FRED_API_KEY is required; no current-vintage fallback is performed")

    panels = []
    for series_id in SERIES:
        print(f"[ALFRED] fetching {series_id} real-time periods", flush=True)
        panel = fetch_series(series_id, api_key, args.start_date)
        print(
            f"[ALFRED] {series_id}: {len(panel):,} revisions, "
            f"{panel['observation_date'].min().date()} to {panel['observation_date'].max().date()}",
            flush=True,
        )
        panels.append(panel)

    combined = pd.concat(panels, ignore_index=True).sort_values(
        ["series_id", "observation_date", "realtime_start"], kind="stable"
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        prefix=output.stem + "_", suffix=".parquet", dir=output.parent, delete=False
    ) as temp:
        temp_path = Path(temp.name)
    try:
        combined.to_parquet(temp_path, index=False)
        temp_path.replace(output)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    print(f"[ALFRED] wrote {len(combined):,} rows to {output}", flush=True)


if __name__ == "__main__":
    main()

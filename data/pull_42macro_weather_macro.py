#!/usr/bin/env python3
"""Download public FRED inputs for the independent Macro Weather proxy."""
import argparse
import io
import os
import time
import urllib.error
import urllib.request

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(ROOT, "data", "42macro_weather_macro.csv")
SERIES = [
    "INDPRO", "RSAFS", "CPIAUCSL", "PCEPI", "UNRATE", "PAYEMS",
    "CPATAX", "A466RD3Q052SBEA", "FGEXPND", "FGRECPT", "WALCL",
    "M2SL", "BAMLH0A0HYM2", "NFCI", "DGS10", "T10Y2Y", "VIXCLS",
    "STLFSI4",
]


def fetch_series(series_id, attempts=3):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    request = urllib.request.Request(
        url, headers={"User-Agent": "taa-strategy-library/1.0"}
    )
    last_error = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                frame = pd.read_csv(io.BytesIO(response.read()), index_col=0)
            if frame.empty or frame.shape[1] < 1:
                raise ValueError(f"FRED returned no observations for {series_id}")
            values = pd.to_numeric(frame.iloc[:, 0], errors="coerce")
            values.index = pd.to_datetime(values.index)
            values = values.dropna().sort_index()
            if values.empty:
                raise ValueError(f"FRED series {series_id} has no numeric observations")
            values.name = series_id
            return values
        except (TimeoutError, urllib.error.URLError, OSError, ValueError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"Unable to download {series_id}: {last_error}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if os.path.exists(OUTPUT) and not args.force:
        existing = pd.read_csv(OUTPUT, index_col=0, parse_dates=True)
        if set(SERIES).issubset(existing.columns):
            print(f"Using cached Macro Weather panel: {OUTPUT}")
            return
    columns = {}
    for series_id in SERIES:
        columns[series_id] = fetch_series(series_id)
        print(
            f"{series_id}: {columns[series_id].index.min().date()} to "
            f"{columns[series_id].index.max().date()} ({len(columns[series_id])})",
            flush=True,
        )
    panel = pd.concat(columns.values(), axis=1).sort_index()
    panel.to_csv(OUTPUT, float_format="%.10g")
    print(f"Saved {panel.shape[0]} dates x {panel.shape[1]} series to {OUTPUT}")


if __name__ == "__main__":
    main()

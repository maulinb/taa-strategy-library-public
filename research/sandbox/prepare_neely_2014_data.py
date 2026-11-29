#!/usr/bin/env python3
"""Download a public SPY/TB3MS proxy panel for the Neely 2014 PC-TECH sandbox."""
from __future__ import annotations

import os
import pandas as pd


def build_panel(output_path: str) -> pd.DataFrame:
    import yfinance as yf

    raw = yf.download("SPY", start="1993-01-01", auto_adjust=False, progress=False)
    if raw.empty:
        raise RuntimeError("Yahoo returned no SPY history.")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    if "Adj Close" not in raw or "Volume" not in raw:
        raise RuntimeError("Yahoo SPY download must include Adj Close and Volume.")
    tb3ms = pd.read_csv(
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=TB3MS", parse_dates=["observation_date"]
    ).set_index("observation_date")["TB3MS"]
    tb3ms = pd.to_numeric(tb3ms, errors="coerce").dropna()
    rf_monthly = tb3ms / 1200.0  # monthly simple-return approximation from annualized percent yield
    daily = pd.DataFrame({"SPY": raw["Adj Close"], "Volume": raw["Volume"]}).dropna()
    periods = daily.index.to_period("M")
    rf_by_period = rf_monthly.groupby(rf_monthly.index.to_period("M")).last()
    daily["RF_MONTHLY"] = periods.map(rf_by_period)
    daily = daily.dropna()
    if daily.empty:
        raise RuntimeError("SPY and TB3MS did not align.")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    daily.to_csv(output_path, index_label="Date")
    print(f"Wrote {output_path}: {daily.shape}, {daily.index[0].date()} -> {daily.index[-1].date()}")
    return daily


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build_panel(os.path.join(here, "data", "neely_2014_spy_daily.csv"))

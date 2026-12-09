#!/usr/bin/env python3
"""Build the historical monthly U.S. risk-free return series.

For 1857-1919, use the paper's fitted Treasury-bill / New York commercial-
paper relationship: annual T-bill yield = -0.00039 + 0.9156 * CP yield,
with both yields expressed as decimals. The coefficients are reported in
Zakamulin's historical-data source specification (1920-1971 fit; R-squared
0.957). From 1920-1933 use the NBER short-term Treasury yield; from 1934
onward use FRED's monthly 3-month Treasury bill rate.

The output retains source and annual-yield columns for auditability. Monthly
returns are the annual yield divided by 12, matching the repository's
historical monthly cash-return convention.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "historical_us_rf_monthly.parquet"
HISTORICAL_RF_START = "1857-01-31"
HISTORICAL_RF_END = "2020-12-31"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

SERIES = {
    "commercial_paper": "M13002US35620M156NNBR",
    "treasury_1920_1933": "M1329AUSM193NNBR",
    "treasury_1934_onward": "TB3MS",
}


def load_fred_series(series_id: str, column: str) -> pd.Series:
    """Fetch a public monthly FRED CSV series and return numeric observations."""
    frame = pd.read_csv(FRED_CSV.format(series_id=series_id))
    date_column = "observation_date" if "observation_date" in frame.columns else frame.columns[0]
    value_column = next(name for name in frame.columns if name != date_column)
    dates = pd.to_datetime(frame[date_column], errors="coerce")
    values = pd.to_numeric(frame[value_column], errors="coerce")
    series = pd.Series(values.to_numpy(), index=dates, name=column).dropna()
    series.index = series.index.to_period("M").to_timestamp("M")
    series = series.sort_index()
    if series.index.has_duplicates:
        raise ValueError(f"{series_id} contains duplicate monthly dates.")
    return series


def build_historical_rf() -> pd.DataFrame:
    """Combine instrumented pre-1920 and observed Treasury yields into returns."""
    commercial_paper = load_fred_series(SERIES["commercial_paper"], "commercial_paper_percent")
    treasury_1920 = load_fred_series(SERIES["treasury_1920_1933"], "treasury_percent")
    treasury_1934 = load_fred_series(SERIES["treasury_1934_onward"], "treasury_percent")

    idx = pd.date_range(HISTORICAL_RF_START, HISTORICAL_RF_END, freq="ME")
    output = pd.DataFrame(index=idx)
    output.index.name = "date"
    output["annual_yield_decimal"] = pd.Series(index=idx, dtype=float)
    output["source"] = pd.Series(index=idx, dtype="object")

    cp = commercial_paper.reindex(idx)
    pre_1920 = idx < pd.Timestamp("1920-01-31")
    if cp.loc[pre_1920].isna().any():
        missing = cp.loc[pre_1920].index[cp.loc[pre_1920].isna()]
        raise ValueError(f"Commercial-paper series has missing pre-1920 months: {missing[:5].tolist()}")
    # Zakamulin's reported 1920-1971 regression coefficients; CP is in percent.
    output.loc[pre_1920, "annual_yield_decimal"] = (
        -0.00039 + 0.9156 * cp.loc[pre_1920] / 100.0
    )
    output.loc[pre_1920, "source"] = "Paper-regression estimate from New York commercial paper"

    middle = (idx >= pd.Timestamp("1920-01-31")) & (idx < pd.Timestamp("1934-01-31"))
    treasury_middle = treasury_1920.reindex(idx)
    if treasury_middle.loc[middle].isna().any():
        missing = treasury_middle.loc[middle].index[treasury_middle.loc[middle].isna()]
        raise ValueError(f"NBER Treasury series has missing 1920-1933 months: {missing[:5].tolist()}")
    output.loc[middle, "annual_yield_decimal"] = treasury_middle.loc[middle] / 100.0
    output.loc[middle, "source"] = "NBER Macrohistory short-term Treasury securities"

    post = idx >= pd.Timestamp("1934-01-31")
    treasury_post = treasury_1934.reindex(idx)
    if treasury_post.loc[post].isna().any():
        missing = treasury_post.loc[post].index[treasury_post.loc[post].isna()]
        raise ValueError(f"TB3MS has missing 1934-2020 months: {missing[:5].tolist()}")
    output.loc[post, "annual_yield_decimal"] = treasury_post.loc[post] / 100.0
    output.loc[post, "source"] = "FRED TB3MS 3-month Treasury bill"

    output["risk_free_return"] = output["annual_yield_decimal"] / 12.0
    if output.isna().any().any():
        raise ValueError("Historical U.S. risk-free panel contains missing values.")
    return output


def main() -> None:
    frame = build_historical_rf()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(OUTPUT)
    print(f"Wrote {OUTPUT.name}: {frame.shape}, {frame.index[0].date()} -> {frame.index[-1].date()}")
    print(frame.groupby("source")["risk_free_return"].agg(["count", "mean", "std"]).to_string())


if __name__ == "__main__":
    main()

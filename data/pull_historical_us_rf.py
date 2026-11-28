#!/usr/bin/env python3
"""Build the historical monthly U.S. risk-free return series for SSRN 4217513.

Pre-1920 risk-free returns follow Welch & Goyal (2008):
    annual T-bill rate = -0.004 + 0.886 * New York commercial-paper rate
where rates are decimals. The CP input is available from NBER Macrohistory
through FRED. From 1920-1933 use the NBER short-term Treasury yield; from
1934 onward use FRED's monthly 3-month Treasury bill rate.

This is a research replication proxy. The series source and conversion are
retained in columns for auditability.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "historical_us_rf_monthly.parquet"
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

    idx = pd.date_range("1875-01-31", "2020-12-31", freq="ME")
    output = pd.DataFrame(index=idx)
    output.index.name = "date"
    output["annual_yield_decimal"] = pd.Series(index=idx, dtype=float)
    output["source"] = pd.Series(index=idx, dtype="object")

    cp = commercial_paper.reindex(idx)
    pre_1920 = idx < pd.Timestamp("1920-01-31")
    if cp.loc[pre_1920].isna().any():
        missing = cp.loc[pre_1920].index[cp.loc[pre_1920].isna()]
        raise ValueError(f"Commercial-paper series has missing pre-1920 months: {missing[:5].tolist()}")
    # Welch-Goyal regression is expressed in decimal annual yields.
    output.loc[pre_1920, "annual_yield_decimal"] = (
        -0.004 + 0.886 * cp.loc[pre_1920] / 100.0
    )
    output.loc[pre_1920, "source"] = "Welch-Goyal instrumented New York commercial paper"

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
    print(
        f"Wrote {OUTPUT.name}: {frame.shape}, "
        f"{frame.index[0].date()} -> {frame.index[-1].date()}"
    )
    print(frame.groupby("source")["risk_free_return"].agg(["count", "mean", "std"]).to_string())


if __name__ == "__main__":
    main()

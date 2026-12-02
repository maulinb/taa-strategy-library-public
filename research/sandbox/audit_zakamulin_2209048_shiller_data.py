#!/usr/bin/env python3
"""Audit the Shiller source series required by Zakamulin (2015), SSRN 2209048.

This is a data-provenance gate, not a strategy approximation. The paper uses
annual log real dividend-adjusted S&P Composite returns. We only accept the
official Shiller Real Total Return Price field; a price-only index or a
reconstructed dividend series is not silently substituted.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = ROOT / "data" / "shiller_ie_monthly.parquet"
OUTPUT_DIR = ROOT / "research" / "sandbox" / "results"
AUDIT_PATH = OUTPUT_DIR / "zakamulin_2209048_shiller_data_audit.json"
RETURNS_PATH = OUTPUT_DIR / "zakamulin_2209048_shiller_annual_returns.csv"

PAPER_MOMENTS = {
    "1871-2011": {"mean_pct": 6.28, "std_pct": 17.14, "skew": -0.57, "kurtosis": 3.41, "n": 141},
    "1871-1956": {"mean_pct": 6.91, "std_pct": 17.76, "skew": -0.48, "kurtosis": 3.32, "n": 86},
    "1926-2011": {"mean_pct": 6.24, "std_pct": 18.77, "skew": -0.59, "kurtosis": 3.24, "n": 86},
}


def normalize_column_name(value: object) -> str:
    """Normalize a source column label for robust, explicit field matching."""
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def find_real_total_return_column(columns: object) -> str | None:
    """Return only a recognized Shiller real total-return index field."""
    normalized = {normalize_column_name(column): str(column) for column in columns}
    for candidate in (
        "realtotalreturnprice",
        "realtotalreturnindex",
        "realtrprice",
    ):
        if candidate in normalized:
            return normalized[candidate]
    return None


def prepare_shiller_monthly(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a sorted monthly frame with a DatetimeIndex."""
    data = frame.copy()
    if not isinstance(data.index, pd.DatetimeIndex):
        date_col = next(
            (column for column in data.columns if normalize_column_name(column) in {"date", "month", "datetime"}),
            None,
        )
        if date_col is None:
            raise ValueError("Shiller parquet must have a DatetimeIndex or explicit date column.")
        data[date_col] = pd.to_datetime(data[date_col], errors="coerce")
        data = data.set_index(date_col)
    data.index = pd.to_datetime(data.index, errors="coerce")
    data = data.loc[data.index.notna()].sort_index()
    if data.index.has_duplicates:
        raise ValueError("Shiller monthly index contains duplicate dates.")
    return data


def annual_log_returns_from_january_levels(levels: pd.Series) -> pd.Series:
    """Compute Jan-to-Jan annual log total returns, labeled by starting year."""
    series = pd.to_numeric(levels, errors="coerce").dropna().sort_index()
    if not isinstance(series.index, pd.DatetimeIndex):
        raise TypeError("Total-return levels must have a DatetimeIndex.")
    january = series.loc[series.index.month == 1]
    by_year = january.groupby(january.index.year).last()
    if (by_year <= 0).any():
        raise ValueError("Real total-return price levels must be strictly positive.")
    years = by_year.index.to_numpy(dtype=int)
    values = by_year.to_numpy(dtype=float)
    result: dict[int, float] = {}
    for i in range(len(years) - 1):
        if years[i + 1] == years[i] + 1:
            result[int(years[i])] = float(np.log(values[i + 1] / values[i]))
    return pd.Series(result, name="annual_log_real_total_return", dtype=float).sort_index()


def summarize_moments(returns: pd.Series) -> dict[str, float | int]:
    """Compute paper-style annual log-return moments; kurtosis is Pearson."""
    sample = pd.to_numeric(returns, errors="coerce").dropna()
    return {
        "n": int(sample.size),
        "mean_pct": float(sample.mean() * 100.0),
        "std_pct": float(sample.std(ddof=1) * 100.0),
        "skew": float(sample.skew()),
        "kurtosis": float(sample.kurt() + 3.0),
    }


def compare_paper_moments(returns: pd.Series) -> dict[str, object]:
    """Compare the exact paper windows without changing data or parameters."""
    output: dict[str, object] = {}
    for window, expected in PAPER_MOMENTS.items():
        start, end = (int(value) for value in window.split("-"))
        actual = summarize_moments(returns.loc[start:end])
        deltas = {
            key: float(actual[key] - expected[key])
            for key in ("mean_pct", "std_pct", "skew", "kurtosis")
        }
        output[window] = {"paper": expected, "actual": actual, "delta": deltas}
    return output


def run_audit(source_path: Path = SOURCE_PATH) -> dict[str, object]:
    """Inspect the cached Shiller data and validate the paper's annual moments."""
    if not source_path.exists():
        return {
            "status": "BLOCKED_MISSING_CACHE",
            "source_path": str(source_path),
            "message": "No Shiller monthly parquet is present; do not substitute price-only returns.",
        }

    monthly = prepare_shiller_monthly(pd.read_parquet(source_path))
    total_return_column = find_real_total_return_column(monthly.columns)
    source_used = str(source_path.relative_to(ROOT))

    # The legacy cached parquet contains only P/D/E/CPI. Refresh from the
    # official Shiller workbook, preserving its published Real Total Return
    # Price field. The price-only CSV mirror is deliberately rejected here.
    refresh_message = None
    if total_return_column is None:
        try:
            import sys

            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            from data.pull_shiller_sp500_price_monthly import fetch_shiller_monthly

            refreshed = prepare_shiller_monthly(fetch_shiller_monthly())
            refreshed_column = find_real_total_return_column(refreshed.columns)
            if refreshed_column is not None:
                monthly = refreshed
                total_return_column = refreshed_column
                source_used = "official Shiller workbook via data/pull_shiller_sp500_price_monthly.py"
            else:
                refresh_message = (
                    "The official workbook was unavailable and the builder fell back to the "
                    "price-only CSV mirror, which has no real total-return field."
                )
        except Exception as exc:  # noqa: BLE001 - preserve the precise data blocker in the report
            refresh_message = f"Official Shiller refresh failed: {type(exc).__name__}: {exc}"

    report: dict[str, object] = {
        "source_used": source_used,
        "rows": int(len(monthly)),
        "first_date": str(monthly.index.min().date()),
        "last_date": str(monthly.index.max().date()),
        "columns": [str(column) for column in monthly.columns],
        "real_total_return_column": total_return_column,
    }
    if total_return_column is None:
        report.update(
            {
                "status": "BLOCKED_NO_REAL_TOTAL_RETURN_FIELD",
                "message": (
                    "Neither the cached Shiller panel nor a fresh official-workbook read exposes "
                    "the required real dividend-adjusted total-return price field. "
                    + (refresh_message or "No P/D/CPI-only reconstruction was attempted.")
                ),
            }
        )
        return report

    levels = pd.to_numeric(monthly[total_return_column], errors="coerce")
    annual_returns = annual_log_returns_from_january_levels(levels)
    annual_returns = annual_returns.loc[1871:2011]
    comparisons = compare_paper_moments(annual_returns)
    full = comparisons["1871-2011"]
    actual = full["actual"]
    expected = full["paper"]
    close = (
        actual["n"] == expected["n"]
        and abs(full["delta"]["mean_pct"]) <= 0.15
        and abs(full["delta"]["std_pct"]) <= 0.15
        and abs(full["delta"]["skew"]) <= 0.05
        and abs(full["delta"]["kurtosis"]) <= 0.10
    )
    report.update(
        {
            "status": "SOURCE_MOMENTS_CLOSE" if close else "SOURCE_MOMENTS_DISCREPANT",
            "annual_return_observations": int(len(annual_returns)),
            "moments": comparisons,
            "interpretation": (
                "Source field and annual-return construction are close to the paper's Table 1; "
                "proceed to forecast replication." if close else
                "The cached source series or annual sampling convention does not yet reproduce Table 1; "
                "audit source vintage/date alignment before model implementation."
            ),
        }
    )
    annual_returns.rename("annual_log_real_total_return").to_csv(RETURNS_PATH, index_label="start_year")
    return report


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report = run_audit()
    AUDIT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"Saved audit: {AUDIT_PATH}")
    if report["status"] == "SOURCE_MOMENTS_CLOSE":
        print(f"Saved annual return series: {RETURNS_PATH}")


if __name__ == "__main__":
    main()

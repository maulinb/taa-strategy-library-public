#!/usr/bin/env python3
"""Audit the annual Shiller return series required by Zakamulin (2015), SSRN 2209048.

This is a data-provenance gate, not a strategy approximation. The paper points
to Shiller's Chapter 26 annual workbook. Use its published simple real Return
field and convert it to log returns; do not substitute the newer monthly total-
return-price index or a reconstructed price/dividend series.
"""
from __future__ import annotations

import hashlib
import json
from io import BytesIO, StringIO
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = ROOT / "data" / "shiller_ie_monthly.parquet"
OUTPUT_DIR = ROOT / "research" / "sandbox" / "results"
AUDIT_PATH = OUTPUT_DIR / "zakamulin_2209048_shiller_data_audit.json"
RETURNS_PATH = OUTPUT_DIR / "zakamulin_2209048_shiller_annual_returns.csv"
CHAPTER26_PANEL_PATH = OUTPUT_DIR / "zakamulin_2209048_chapter26_annual_panel.csv"
CHAPTER26_XLSX_URLS = (
    "https://www.econ.yale.edu/~shiller/data/chapt26.xlsx",
    "http://www.econ.yale.edu/~shiller/data/chapt26.xlsx",
)
CHAPTER26_CSV_URL = (
    "https://raw.githubusercontent.com/atamalfuzi/econ_mini_projects/main/"
    "long_horizon_portfolio/data/shiller_annual.csv"
)
CHAPTER26_SOURCE_CODE_URL = (
    "https://github.com/atamalfuzi/econ_mini_projects/blob/main/"
    "long_horizon_portfolio/data.py"
)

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


def _normalize_chapter26_return_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize Shiller's published simple real-return field by calendar year."""
    normalized = {normalize_column_name(column): str(column) for column in frame.columns}
    year_col = next((name for key, name in normalized.items() if key in {"year", "yr"}), None)
    return_col = next(
        (name for key, name in normalized.items() if key in {"realreturn", "return", "shillerreturn"}),
        None,
    )
    if year_col is None or return_col is None:
        raise ValueError(
            "Shiller Chapter 26 source must expose year and published Return fields; "
            f"columns={list(frame.columns)!r}"
        )
    panel = pd.DataFrame(
        {
            "Year": pd.to_numeric(frame[year_col], errors="coerce"),
            "Real_Return": pd.to_numeric(frame[return_col], errors="coerce"),
        }
    ).dropna(subset=["Year", "Real_Return"])
    panel["Year"] = panel["Year"].astype(int)
    panel = panel.sort_values("Year").drop_duplicates("Year").reset_index(drop=True)
    if len(panel) < 140 or panel["Year"].min() > 1871 or panel["Year"].max() < 2011:
        raise ValueError(
            "Shiller Chapter 26 return series must cover at least 1871–2011; "
            f"rows={len(panel)}, years={panel['Year'].min()}–{panel['Year'].max()}"
        )
    if (panel["Real_Return"] <= -1.0).any():
        raise ValueError("Shiller simple real returns must be greater than -100%.")
    return panel


def fetch_chapter26_annual_panel() -> tuple[pd.DataFrame, dict[str, object]]:
    """Fetch the original Chapter 26 workbook, with a source-coded CSV mirror fallback."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; TAA-research/1.0)"}
    errors: list[str] = []
    for url in CHAPTER26_XLSX_URLS:
        try:
            response = requests.get(url, timeout=60, headers=headers)
            response.raise_for_status()
            workbook = BytesIO(response.content)
            header = pd.read_excel(
                workbook,
                sheet_name="Data",
                header=None,
                nrows=3,
                engine="openpyxl",
            )
            if str(header.iat[2, 15]).strip() != "Return":
                raise ValueError(
                    f"Chapter 26 Data!P3 label is {header.iat[2, 15]!r}, expected 'Return'."
                )
            workbook.seek(0)
            raw = pd.read_excel(
                workbook,
                sheet_name="Data",
                header=None,
                skiprows=8,
                usecols=[0, 15],
                engine="openpyxl",
            )
            raw.columns = ["Year", "Real_Return"]
            panel = _normalize_chapter26_return_frame(raw)
            return panel, {
                "source": "official Shiller Chapter 26 workbook",
                "url": url,
                "sha256": hashlib.sha256(response.content).hexdigest(),
                "bytes": len(response.content),
                "worksheet": "Data",
                "return_field": "column 15 / Return",
            }
        except Exception as exc:  # noqa: BLE001 - try next official URL, then documented mirror
            errors.append(f"{url}: {type(exc).__name__}: {exc}")

    response = requests.get(CHAPTER26_CSV_URL, timeout=45, headers=headers)
    response.raise_for_status()
    mirror = pd.read_csv(StringIO(response.text))
    panel = _normalize_chapter26_return_frame(mirror)
    return panel, {
        "source": "third-party CSV mirror of Shiller Chapter 26 workbook",
        "url": CHAPTER26_CSV_URL,
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "bytes": len(response.content),
        "source_code_url": CHAPTER26_SOURCE_CODE_URL,
        "source_code_mapping": "Data worksheet column 15, labelled Return",
        "official_workbook_attempts": errors,
    }


def annual_log_real_returns_from_chapter26(panel: pd.DataFrame) -> pd.Series:
    """Convert Shiller's published simple real total return to annual log return."""
    normalized = _normalize_chapter26_return_frame(panel)
    returns = np.log1p(normalized.set_index("Year")["Real_Return"])
    returns.name = "annual_log_real_total_return"
    return returns.sort_index()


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
    """Compute the paper's raw-moment skew/kurtosis and sample standard deviation.

    The paper's Table 1 matches the uncorrected central-moment estimators
    m3 / m2**1.5 and m4 / m2**2 (Pearson kurtosis), while its standard
    deviation uses the usual n-1 denominator. Pandas' bias-corrected skew and
    kurtosis differ by finite-sample adjustments and do not reproduce Table 1.
    """
    values = pd.to_numeric(returns, errors="coerce").dropna().to_numpy(dtype=float)
    if values.size < 2:
        raise ValueError("At least two finite annual returns are required.")
    centered = values - float(np.mean(values))
    second = float(np.mean(centered**2))
    if second <= 0.0:
        skew_value = float("nan")
        kurtosis_value = float("nan")
    else:
        skew_value = float(np.mean(centered**3) / second**1.5)
        kurtosis_value = float(np.mean(centered**4) / second**2)
    return {
        "n": int(values.size),
        "mean_pct": float(np.mean(values) * 100.0),
        "std_pct": float(np.std(values, ddof=1) * 100.0),
        "skew": skew_value,
        "kurtosis": kurtosis_value,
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
    """Validate the paper's annual moments from the cited Chapter 26 data first."""
    chapter26_error = None
    try:
        panel, source_metadata = fetch_chapter26_annual_panel()
        annual_returns = annual_log_real_returns_from_chapter26(panel).loc[1871:2011]
        comparisons = compare_paper_moments(annual_returns)
        tolerances = {
            "mean_pct": 0.05,
            "std_pct": 0.05,
            "skew": 0.02,
            "kurtosis": 0.05,
        }
        windows_close = all(
            comparisons[window]["actual"]["n"] == comparisons[window]["paper"]["n"]
            and all(
                abs(comparisons[window]["delta"][metric]) <= tolerance
                for metric, tolerance in tolerances.items()
            )
            for window in PAPER_MOMENTS
        )
        panel.to_csv(CHAPTER26_PANEL_PATH, index=False)
        annual_returns.rename("annual_log_real_total_return").to_csv(
            RETURNS_PATH, index_label="start_year"
        )
        return {
            "status": "SOURCE_MOMENTS_CLOSE" if windows_close else "SOURCE_MOMENTS_DISCREPANT",
            "source_used": source_metadata["source"],
            "source_metadata": source_metadata,
            "return_formula": "log1p(Shiller Chapter 26 Data worksheet Return column; simple real total return)",
            "annual_return_observations": int(len(annual_returns)),
            "first_year": int(panel["Year"].min()),
            "last_year": int(panel["Year"].max()),
            "moments": comparisons,
            "interpretation": (
                "Shiller's published Chapter 26 Return series matches Table 1 within rounding tolerances; "
                "proceed to the recursive forecast replication."
                if windows_close
                else "Shiller's published Chapter 26 Return series is available, but Table 1 moments differ. "
                "Audit the source vintage or moment convention before implementing forecasts."
            ),
        }
    except Exception as exc:  # noqa: BLE001 - preserve exact source blocker for the progress log
        chapter26_error = f"{type(exc).__name__}: {exc}"

    if not source_path.exists():
        return {
            "status": "BLOCKED_CHAPTER26_SOURCE_UNAVAILABLE",
            "chapter26_error": chapter26_error,
            "source_path": str(source_path),
            "message": "Chapter 26 annual source could not be fetched/parsed and no cached Shiller panel is present.",
        }

    monthly = prepare_shiller_monthly(pd.read_parquet(source_path))
    total_return_column = find_real_total_return_column(monthly.columns)
    source_used = str(source_path.relative_to(ROOT))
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
                source_used = "official Shiller monthly workbook (diagnostic only)"
            else:
                refresh_message = "Official monthly workbook refresh returned no recognized real total-return field."
        except Exception as exc:  # noqa: BLE001 - preserve precise fallback error
            refresh_message = f"Official monthly Shiller refresh failed: {type(exc).__name__}: {exc}"

    report: dict[str, object] = {
        "status": "BLOCKED_CHAPTER26_SOURCE_UNAVAILABLE",
        "chapter26_error": chapter26_error,
        "monthly_diagnostic_source": source_used,
        "monthly_rows": int(len(monthly)),
        "monthly_first_date": str(monthly.index.min().date()),
        "monthly_last_date": str(monthly.index.max().date()),
        "monthly_columns": [str(column) for column in monthly.columns],
        "monthly_real_total_return_column": total_return_column,
        "monthly_refresh_message": refresh_message,
        "message": "The cited annual Chapter 26 source is required for paper parity; the monthly workbook is diagnostic only.",
    }
    if total_return_column is not None:
        diagnostic = annual_log_returns_from_january_levels(monthly[total_return_column]).loc[1871:2011]
        report["monthly_january_to_january_diagnostic_moments"] = compare_paper_moments(diagnostic)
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

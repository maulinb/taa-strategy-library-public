#!/usr/bin/env python3
"""Audit the Shiller source series required by Zakamulin (2015), SSRN 2209048.

This is a data-provenance gate, not a strategy approximation. The paper uses
annual log real dividend-adjusted S&P Composite returns. We only accept the
official Shiller Real Total Return Price field; a price-only index or a
reconstructed dividend series is not silently substituted.
"""
from __future__ import annotations

import hashlib
import json
from io import StringIO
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
CHAPTER26_URL = "https://users.econ.umn.edu/~erm/data/qrf00/data/shiller/market.html"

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


def find_chapter26_columns(frame: pd.DataFrame) -> dict[str, str]:
    """Identify the annual Chapter 26 price, dividend, and January-PPI columns."""
    normalized = {normalize_column_name(column): str(column) for column in frame.columns}
    year_col = next((name for key, name in normalized.items() if "year" in key), None)
    price_col = next(
        (name for key, name in normalized.items() if "series1" in key and "stock" in key and "price" in key),
        None,
    )
    dividend_col = next(
        (name for key, name in normalized.items() if "series2" in key and "dividend" in key),
        None,
    )
    ppi_col = next(
        (
            name
            for key, name in normalized.items()
            if "series5" in key and "ppi" in key and "january" in key
        ),
        None,
    )
    selected = {"year": year_col, "price_january": price_col, "dividend_annual": dividend_col, "ppi_january": ppi_col}
    missing = [name for name, column in selected.items() if column is None]
    if missing:
        raise ValueError(
            "Shiller Chapter 26 table is missing required series columns "
            f"{missing}; available columns={list(frame.columns)!r}"
        )
    return {name: str(column) for name, column in selected.items()}


def parse_chapter26_annual_panel(tables: list[pd.DataFrame]) -> pd.DataFrame:
    """Select and normalize the Shiller Chapter 26 annual basic-data table."""
    errors: list[str] = []
    for table_index, source_table in enumerate(tables):
        table = source_table.copy()
        if all(isinstance(column, int) for column in table.columns) and not table.empty:
            # The mirrored HTML table uses <td> for its header row, so read_html
            # initially assigns integer column labels. Promote that first row.
            candidate_headers = [str(value).strip() for value in table.iloc[0].tolist()]
            if any("year" in normalize_column_name(value) for value in candidate_headers):
                table.columns = candidate_headers
                table = table.iloc[1:].reset_index(drop=True)
        try:
            columns = find_chapter26_columns(table)
            selected = {
                "Year": table[columns["year"]],
                "Price_January": table[columns["price_january"]],
                "Dividend_Annual": table[columns["dividend_annual"]],
                "PPI_January": table[columns["ppi_january"]],
            }
        except ValueError as exc:
            # On the UMN mirror, the multi-line series headings are rendered in
            # a separate one-column table and the 10-column data table has no
            # header cells. Its documented order is Year, Series 1..Series 9;
            # Series 1/2/5 are therefore columns 1/2/5 after the year column.
            if table.shape[1] == 10:
                years = pd.to_numeric(table.iloc[:, 0], errors="coerce")
                valid_years = years.between(1800, 2100).sum()
                if valid_years >= 100:
                    selected = {
                        "Year": table.iloc[:, 0],
                        "Price_January": table.iloc[:, 1],
                        "Dividend_Annual": table.iloc[:, 2],
                        "PPI_January": table.iloc[:, 5],
                    }
                else:
                    errors.append(str(exc))
                    continue
            else:
                errors.append(str(exc))
                continue
        panel = pd.DataFrame(
            {
                name: pd.to_numeric(values, errors="coerce")
                for name, values in selected.items()
            }
        ).dropna(subset=["Year", "Price_January", "Dividend_Annual", "PPI_January"])
        panel["Year"] = panel["Year"].astype(int)
        panel = panel.sort_values("Year").drop_duplicates("Year").reset_index(drop=True)
        if len(panel) < 100 and table.shape[1] == 10:
            positional_years = pd.to_numeric(table.iloc[:, 0], errors="coerce")
            if positional_years.between(1800, 2100).sum() >= 100:
                panel = pd.DataFrame(
                    {
                        "Year": positional_years,
                        "Price_January": pd.to_numeric(table.iloc[:, 1], errors="coerce"),
                        "Dividend_Annual": pd.to_numeric(table.iloc[:, 2], errors="coerce"),
                        "PPI_January": pd.to_numeric(table.iloc[:, 5], errors="coerce"),
                    }
                ).dropna(subset=["Year", "Price_January", "Dividend_Annual", "PPI_January"])
        if len(panel) < 100:
            errors.append(
                f"Candidate table {table_index} shape={table.shape} has only {len(panel)} "
                f"complete annual rows; columns={list(table.columns)!r}; "
                f"head={table.head(3).to_dict(orient='records')!r}"
            )
            continue
        if (panel[["Price_January", "PPI_January"]] <= 0).any().any():
            raise ValueError("Chapter 26 January prices and PPI values must be positive.")
        return panel
    raise ValueError("Could not identify the Shiller Chapter 26 annual table. " + " | ".join(errors[:3]))


def fetch_chapter26_annual_panel() -> tuple[pd.DataFrame, dict[str, object]]:
    """Fetch Shiller's Chapter 26 annual data mirror and record its content hash."""
    response = requests.get(
        CHAPTER26_URL,
        timeout=45,
        headers={"User-Agent": "Mozilla/5.0 (compatible; TAA-research/1.0)"},
    )
    response.raise_for_status()
    tables = pd.read_html(StringIO(response.text))
    panel = parse_chapter26_annual_panel(tables)
    metadata = {
        "url": CHAPTER26_URL,
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "html_bytes": len(response.content),
        "tables_found": len(tables),
        "selected_table_rows": len(panel),
    }
    return panel, metadata


def annual_log_real_returns_from_chapter26(panel: pd.DataFrame) -> pd.Series:
    """Compute Jan-to-Jan log real returns with annual dividends not reinvested.

    Shiller's Chapter 26 notes explicitly state that returns are computed from
    January to January and dividends are not reinvested during the year:
    log((P[y+1] + D[y]) / P[y]) - log(PPI[y+1] / PPI[y]).
    """
    required = {"Year", "Price_January", "Dividend_Annual", "PPI_January"}
    if not required.issubset(panel.columns):
        raise ValueError(f"Chapter 26 panel must contain {sorted(required)}")
    data = panel.set_index("Year").sort_index()
    rows: dict[int, float] = {}
    for year, current in data.iterrows():
        next_year = int(year) + 1
        if next_year not in data.index:
            continue
        following = data.loc[next_year]
        gross_nominal = (float(following["Price_January"]) + float(current["Dividend_Annual"])) / float(
            current["Price_January"]
        )
        inflation_gross = float(following["PPI_January"]) / float(current["PPI_January"])
        gross_real = gross_nominal / inflation_gross
        if not np.isfinite(gross_real) or gross_real <= 0.0:
            raise ValueError(f"Invalid Chapter 26 gross real return for {year}: {gross_real}")
        rows[int(year)] = float(np.log(gross_real))
    result = pd.Series(rows, name="annual_log_real_total_return", dtype=float).sort_index()
    return result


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
            "source_used": "Shiller Chapter 26 annual basic data (UMN-hosted mirror)",
            "source_metadata": source_metadata,
            "return_formula": (
                "log((Price_January[y+1] + Dividend_Annual[y]) / Price_January[y]) "
                "- log(PPI_January[y+1] / PPI_January[y]); dividends are not reinvested"
            ),
            "annual_return_observations": int(len(annual_returns)),
            "first_year": int(panel["Year"].min()),
            "last_year": int(panel["Year"].max()),
            "moments": comparisons,
            "interpretation": (
                "Chapter 26 annual returns match Table 1 within rounding tolerances; proceed to "
                "the recursive forecast replication."
                if windows_close
                else "Chapter 26 data are now parsed using Shiller's documented January-to-January, "
                "non-reinvested-dividend convention, but Table 1 moments still differ. Audit the "
                "source vintage or series construction before implementing forecasts."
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

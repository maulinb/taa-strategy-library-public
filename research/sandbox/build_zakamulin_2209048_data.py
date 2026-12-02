#!/usr/bin/env python3
"""Build the paper-specific annual data panel for Zakamulin (2015), SSRN 2209048.

Annual real log returns come from the published Shiller Chapter 26 Return
series. Predictors are January observations from Shiller's official monthly
workbook: log(CAPE), log(P/D), and log(GS10). Missing early CAPE/yield values
remain missing; the builder never forward-fills or substitutes a proxy.
"""
from __future__ import annotations

import hashlib
import json
from io import BytesIO
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.pull_shiller_sp500_price_monthly import (
    SHILLER_DATA_PAGE_URL,
    discover_shiller_workbook_url,
    parse_shiller_monthly_frame,
)
from research.sandbox.audit_zakamulin_2209048_shiller_data import (
    annual_log_real_returns_from_chapter26,
    annual_log_returns_from_january_levels,
    fetch_chapter26_annual_panel,
)

OUTPUT_DIR = ROOT / "research" / "sandbox" / "results"
PANEL_PATH = OUTPUT_DIR / "zakamulin_2209048_annual_panel.csv"
METADATA_PATH = OUTPUT_DIR / "zakamulin_2209048_data_metadata.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TAA-research/1.0)"}


def fetch_official_shiller_monthly() -> tuple[pd.DataFrame, dict[str, object]]:
    """Fetch and hash the official monthly workbook; do not use price-only mirrors."""
    page = requests.get(SHILLER_DATA_PAGE_URL, timeout=45, headers=HEADERS)
    page.raise_for_status()
    workbook_url = discover_shiller_workbook_url(page.text, SHILLER_DATA_PAGE_URL)
    response = requests.get(
        workbook_url,
        timeout=90,
        headers={
            **HEADERS,
            "Accept": "application/vnd.ms-excel, application/octet-stream, */*",
            "Referer": SHILLER_DATA_PAGE_URL,
        },
    )
    response.raise_for_status()
    raw = pd.read_excel(
        BytesIO(response.content),
        sheet_name="Data",
        header=7,
        engine="xlrd",
    )
    monthly = parse_shiller_monthly_frame(raw)
    required = {"P", "D", "CAPE", "Rate"}
    missing = required.difference(monthly.columns)
    if missing:
        raise ValueError(
            "Official Shiller monthly workbook lacks required paper predictors: "
            f"{sorted(missing)}; available={list(monthly.columns)}"
        )
    metadata = {
        "source": "official Shiller monthly workbook",
        "source_page_url": SHILLER_DATA_PAGE_URL,
        "workbook_url": response.url,
        "worksheet": "Data",
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "bytes": len(response.content),
        "columns_used": [
            "P",
            "D",
            "CAPE",
            "Rate",
            *(
                ["Real Total Return Price"]
                if "Real Total Return Price" in monthly.columns
                else []
            ),
        ],
        "first_month": str(monthly.index.min().date()),
        "last_month": str(monthly.index.max().date()),
        "rows": int(len(monthly)),
    }
    return monthly, metadata


def annual_january_predictors(monthly: pd.DataFrame) -> pd.DataFrame:
    """Create the paper's annual predictor panel from January observations only."""
    frame = monthly.copy().sort_index()
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("Monthly Shiller data must have a DatetimeIndex.")
    required = {"P", "D", "CAPE", "Rate"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Monthly Shiller data missing required columns: {sorted(missing)}")

    january_columns = ["P", "D", "CAPE", "Rate"]
    if "Real Total Return Price" in frame.columns:
        january_columns.append("Real Total Return Price")
    january = frame.loc[frame.index.month == 1, january_columns].copy()
    january["year"] = january.index.year.astype(int)
    if january["year"].duplicated().any():
        raise ValueError("More than one January observation exists for a calendar year.")
    january = january.set_index("year").sort_index()

    price = pd.to_numeric(january["P"], errors="coerce")
    dividend = pd.to_numeric(january["D"], errors="coerce")
    cape = pd.to_numeric(january["CAPE"], errors="coerce")
    long_rate = pd.to_numeric(january["Rate"], errors="coerce")
    pd_ratio = price.div(dividend.where(dividend > 0.0))

    result = pd.DataFrame(
        {
            "price_january": price,
            "dividend_january": dividend,
            "cape_january": cape,
            "pd_ratio_january": pd_ratio,
            "long_rate_january": long_rate,
            "real_total_return_price_january": (
                pd.to_numeric(january["Real Total Return Price"], errors="coerce")
                if "Real Total Return Price" in january.columns
                else np.nan
            ),
            "log_pe10": np.log(cape.where(cape > 0.0)),
            "log_pd": np.log(pd_ratio.where(pd_ratio > 0.0)),
            "log_lty": np.log(long_rate.where(long_rate > 0.0)),
        },
        index=january.index,
    )
    result.index.name = "year"
    return result


def build_annual_panel(
    monthly: pd.DataFrame,
    chapter26: pd.DataFrame,
) -> pd.DataFrame:
    """Join published annual log real returns to January Shiller predictors."""
    january = annual_january_predictors(monthly)
    returns = annual_log_real_returns_from_chapter26(chapter26)

    # Chapter 26 Return is indexed by the start year of the annual return
    # interval. The monthly Shiller total-return-price series confirms this:
    # same-year January-to-January log returns match the published Return field.
    predictors = january.copy()
    panel = predictors.join(returns, how="inner")
    if "Real Total Return Price" in monthly.columns:
        jan_index_returns = annual_log_returns_from_january_levels(
            monthly["Real Total Return Price"]
        )
        panel["monthly_index_log_return_start_year"] = jan_index_returns
    panel = panel.loc[1871:2011].copy()
    if len(panel) != 141 or panel.index.min() != 1871 or panel.index.max() != 2011:
        raise ValueError(
            "Paper annual panel must contain 141 return years, 1871–2011; "
            f"got {len(panel)} rows, {panel.index.min()}–{panel.index.max()}."
        )
    if not np.isfinite(panel["annual_log_real_total_return"]).all():
        raise ValueError("Annual Chapter 26 log real returns contain missing/non-finite values.")
    return panel


def _return_alignment_diagnostics(panel: pd.DataFrame) -> dict[str, object]:
    """Compare the Chapter 26 return-year label with Jan-to-Jan index changes."""
    if "monthly_index_log_return_start_year" not in panel.columns:
        return {"monthly_total_return_price_available": False}
    target = panel["annual_log_real_total_return"]
    index_returns = panel["monthly_index_log_return_start_year"]
    diagnostics: dict[str, object] = {"monthly_total_return_price_available": True}
    for label, candidate in (
        ("same_year", index_returns),
        ("previous_year", index_returns.shift(1)),
        ("next_year", index_returns.shift(-1)),
    ):
        joined = pd.concat([target, candidate], axis=1).dropna()
        difference = joined.iloc[:, 0] - joined.iloc[:, 1]
        diagnostics[label] = {
            "n": int(len(joined)),
            "rmse": float(np.sqrt(np.mean(difference.to_numpy() ** 2))),
            "correlation": float(joined.corr().iloc[0, 1]),
        }
    return diagnostics


def run_builder() -> tuple[pd.DataFrame, dict[str, object]]:
    """Build the official annual panel and preserve both source fingerprints."""
    monthly, monthly_metadata = fetch_official_shiller_monthly()
    chapter26, annual_metadata = fetch_chapter26_annual_panel()
    panel = build_annual_panel(monthly, chapter26)
    alignment = _return_alignment_diagnostics(panel)
    if alignment.get("monthly_total_return_price_available"):
        same_year_rmse = alignment["same_year"]["rmse"]
        previous_year_rmse = alignment["previous_year"]["rmse"]
        if same_year_rmse >= previous_year_rmse:
            raise ValueError(
                "Chapter 26 Return year labels do not align with same-year January "
                "total-return observations; refusing an ambiguous predictor panel."
            )
    metadata = {
        "paper": "Zakamulin (2015), SSRN 2209048",
        "annual_return_source": annual_metadata,
        "annual_return_definition": "log1p(Shiller Chapter 26 Data worksheet Return field)",
        "predictor_source": monthly_metadata,
        "predictor_definitions": {
            "log_pe10": "natural log of Shiller CAPE",
            "log_pd": "natural log of January price divided by annualized dividend",
            "log_lty": "natural log of Shiller long-term government bond yield (GS10)",
        },
        "annual_rows": int(len(panel)),
        "year_start": int(panel.index.min()),
        "year_end": int(panel.index.max()),
        "predictor_nonmissing": {
            column: int(panel[column].notna().sum())
            for column in ("log_pe10", "log_pd", "log_lty")
        },
        "missing_predictors_are_preserved": True,
        "predictor_timing": (
            "January observation in the same start-year as the Chapter 26 annual "
            "return; the return is realized from that January through the next January"
        ),
        "annual_return_alignment": alignment,
    }
    return panel, metadata


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    panel, metadata = run_builder()
    panel.to_csv(PANEL_PATH, index_label="year", float_format="%.12g")
    METADATA_PATH.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(panel[["annual_log_real_total_return", "log_pe10", "log_pd", "log_lty"]].describe().to_string())
    print(json.dumps(metadata, indent=2, sort_keys=True))
    print(f"Saved {PANEL_PATH} and {METADATA_PATH}")


if __name__ == "__main__":
    main()

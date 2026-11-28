#!/usr/bin/env python3
"""Download the ten daily French value-weighted portfolio datasets used by SSRN 7318318.

The source files are the U.S. Research Returns daily files in the Kenneth French
Data Library. Four univariate files contain ten decile portfolios; six bivariate
files contain twenty-five 5x5 portfolios. The downloader reuses the fetch helper from the existing French daily industry
builder; this module parses only the value-weighted daily section.
"""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import numpy as np

try:
    from .atomic_io import atomic_write_parquet
    from .pull_french_industry_daily import _fetch
except ImportError:  # executed directly as python data/pull_french_tsmom_daily.py
    from atomic_io import atomic_write_parquet
    from pull_french_industry_daily import _fetch

BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
DATA_DIR = Path(__file__).resolve().parent
FORCE_REFRESH = os.environ.get("FRENCH_TSMOM_FORCE_REFRESH", "0") == "1"

# Dataset identifiers and exact French Data Library daily archive names.
DATASET_SPECS = {
    "size": {
        "file": "french_tsmom_size_vw_daily.parquet",
        "archive": "Portfolios_Formed_on_ME_Daily_CSV.zip",
        "n_portfolios": 10,
    },
    "book_to_market": {
        "file": "french_tsmom_beme_vw_daily.parquet",
        "archive": "Portfolios_Formed_on_BE-ME_Daily_CSV.zip",
        "n_portfolios": 10,
    },
    "operating_profitability": {
        "file": "french_tsmom_op_vw_daily.parquet",
        "archive": "Portfolios_Formed_on_OP_Daily_CSV.zip",
        "n_portfolios": 10,
    },
    "investment": {
        "file": "french_tsmom_inv_vw_daily.parquet",
        "archive": "Portfolios_Formed_on_INV_Daily_CSV.zip",
        "n_portfolios": 10,
    },
    "size_book_to_market": {
        "file": "french_tsmom_size_beme_vw_daily.parquet",
        "archive": "25_Portfolios_5x5_Daily_CSV.zip",
        "n_portfolios": 25,
    },
    "size_operating_profitability": {
        "file": "french_tsmom_size_op_vw_daily.parquet",
        "archive": "25_Portfolios_ME_OP_5x5_daily_CSV.zip",
        "n_portfolios": 25,
    },
    "size_investment": {
        "file": "french_tsmom_size_inv_vw_daily.parquet",
        "archive": "25_Portfolios_ME_INV_5x5_daily_CSV.zip",
        "n_portfolios": 25,
    },
    "book_to_market_operating_profitability": {
        "file": "french_tsmom_beme_op_vw_daily.parquet",
        "archive": "25_Portfolios_BEME_OP_5x5_daily_CSV.zip",
        "n_portfolios": 25,
    },
    "book_to_market_investment": {
        "file": "french_tsmom_beme_inv_vw_daily.parquet",
        "archive": "25_Portfolios_BEME_INV_5x5_daily_CSV.zip",
        "n_portfolios": 25,
    },
    "operating_profitability_investment": {
        "file": "french_tsmom_op_inv_vw_daily.parquet",
        "archive": "25_Portfolios_OP_INV_5x5_daily_CSV.zip",
        "n_portfolios": 25,
    },
}


def parse_value_weighted_daily_archive(
    archive_bytes: bytes,
    expected_portfolios: int,
) -> "pd.DataFrame":
    """Extract and validate the Average Value Weighted Returns -- Daily panel."""
    import pandas as pd

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(csv_names) != 1:
            raise ValueError(f"Expected one CSV in French archive, found {csv_names!r}")
        raw_text = archive.read(csv_names[0]).decode("utf-8", errors="replace")

    lines = raw_text.replace("\r", "").splitlines()
    marker = next(
        (i for i, line in enumerate(lines) if "Average Value Weighted Returns -- Daily" in line),
        None,
    )
    if marker is None or marker + 1 >= len(lines):
        raise ValueError("French archive has no Average Value Weighted Returns -- Daily section.")
    header = [column.strip() for column in lines[marker + 1].split(",")[1:]]
    while header and not header[-1]:
        header.pop()

    # The French Data Library's univariate archives can publish several
    # portfolio partitions in one table (e.g. 3-, 5-, and 10-way sorts).
    # For the paper's ten-decile universe, select the exact decile columns
    # rather than rejecting the expanded 19-column schema or mixing sorts.
    decile_columns = [
        "Lo 10", "Dec 2", "Dec 3", "Dec 4", "Dec 5",
        "Dec 6", "Dec 7", "Dec 8", "Dec 9", "Hi 10",
    ]
    if expected_portfolios == 10 and all(name in header for name in decile_columns):
        selected_positions = [header.index(name) for name in decile_columns]
        header = decile_columns
    else:
        selected_positions = list(range(len(header)))

    rows = []
    for line in lines[marker + 2:]:
        date_text = line[:8].strip()
        if date_text.isdigit():
            parts = line.split(",")
            date = pd.to_datetime(date_text, format="%Y%m%d")
            all_values = parts[1:1 + max(selected_positions, default=-1) + 1]
            if len(all_values) <= max(selected_positions, default=-1):
                raise ValueError(f"Malformed daily row for {date.date()}: {line!r}")
            raw_values = [all_values[position] for position in selected_positions]
            values = [
                float(value) if value.strip() else np.nan
                for value in raw_values
            ]
            rows.append((date, values))
        elif rows:
            # The next section marker or a blank line terminates this return block.
            break
    if not rows:
        raise ValueError("French daily value-weighted section parsed as empty.")
    value_weighted = pd.DataFrame(
        [row[1] for row in rows],
        index=[row[0] for row in rows],
        columns=header,
    )
    if value_weighted.shape[1] != expected_portfolios:
        raise ValueError(
            f"Expected {expected_portfolios} portfolios, parsed {value_weighted.shape[1]} "
            f"columns: {list(value_weighted.columns)!r}"
        )
    value_weighted = value_weighted.replace([-99.99, -999.0, -99.9], np.nan)
    value_weighted.index.name = "date"
    return value_weighted


def main() -> None:
    written = 0
    for dataset, spec in DATASET_SPECS.items():
        output_path = DATA_DIR / spec["file"]
        if output_path.exists() and output_path.stat().st_size > 0 and not FORCE_REFRESH:
            print(f"cache exists: {output_path.name}")
            continue
        url = BASE_URL + spec["archive"]
        print(f"downloading {dataset}: {url}")
        panel = parse_value_weighted_daily_archive(
            _fetch(url), expected_portfolios=spec["n_portfolios"]
        )
        if panel.index.has_duplicates or not panel.index.is_monotonic_increasing:
            raise ValueError(f"{dataset}: daily dates are duplicated or unsorted.")
        atomic_write_parquet(panel, output_path)
        print(
            f"wrote {output_path.name}: {panel.shape}, "
            f"{panel.index[0].date()} -> {panel.index[-1].date()}"
        )
        written += 1
    print(f"French SSRN 7318318 daily panels ready; newly written={written}.")


if __name__ == "__main__":
    main()

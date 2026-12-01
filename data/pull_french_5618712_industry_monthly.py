#!/usr/bin/env python3
"""Build the exact 12 value-weighted monthly French industry panel for SSRN 5618712."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch, parse_archive

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent
OUT = HERE / "french_5618712_industry_12_vw_monthly.parquet"
ARCHIVE = "12_Industry_Portfolios_CSV.zip"
EXPECTED_COLUMNS = (
    "NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq",
    "Telcm", "Utils", "Shops", "Hlth", "Money", "Other",
)


def parse_12_industry_archive(payload: bytes) -> pd.DataFrame:
    """Parse the monthly value-weighted 12-industry block; return decimal returns."""
    panel = parse_archive(
        payload,
        n_portfolios=12,
        expected_start="192607",
        name="Zakamulin 5618712 French 12-industry VW monthly",
    )
    if tuple(panel.columns) != EXPECTED_COLUMNS:
        raise ValueError(
            "French 12-industry archive columns do not match the paper universe: "
            f"{tuple(panel.columns)!r}"
        )
    if panel.index[0] != pd.Timestamp("1926-07-31"):
        raise ValueError(f"French 12-industry history must start 1926-07; got {panel.index[0]}.")
    if panel.index.has_duplicates or not panel.index.is_monotonic_increasing:
        raise ValueError("French 12-industry monthly dates must be unique and sorted.")
    if panel.loc["1926-07-31":"2024-12-31"].isna().any().any():
        raise ValueError("French 12-industry monthly panel contains missing sample returns.")
    return panel


def main() -> None:
    if OUT.exists() and OUT.stat().st_size:
        try:
            cached = pd.read_parquet(OUT)
            if (
                tuple(cached.columns) == EXPECTED_COLUMNS
                and len(cached)
                and cached.index[0] == pd.Timestamp("1926-07-31")
            ):
                print(
                    f"REUSE {OUT.name}: {cached.shape} "
                    f"{cached.index.min().date()}..{cached.index.max().date()}"
                )
                return
        except Exception as exc:
            print(f"REFRESH {OUT.name}: unreadable cache: {exc}", flush=True)

    print(f"FETCH {ARCHIVE}", flush=True)
    panel = parse_12_industry_archive(fetch(BASE + ARCHIVE))
    atomic_parquet(panel, OUT)
    print(
        f"WRITE {OUT.name}: {panel.shape} "
        f"{panel.index.min().date()}..{panel.index.max().date()}",
        flush=True,
    )


if __name__ == "__main__":
    main()

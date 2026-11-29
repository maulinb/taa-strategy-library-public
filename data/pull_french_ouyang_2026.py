#!/usr/bin/env python3
"""Download the two 100-portfolio monthly panels used by Ouyang et al. (2026)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch, parse_archive

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent
DATASETS = {
    "size_bm": (
        "french_ouyang_2026_size_bm_100_monthly.parquet",
        "100_Portfolios_10x10_CSV.zip",
        "192607",
    ),
    "size_investment": (
        "french_ouyang_2026_size_investment_100_monthly.parquet",
        "100_Portfolios_ME_INV_10x10_CSV.zip",
        "196307",
    ),
}


def main() -> int:
    for key, (filename, archive, first_month) in DATASETS.items():
        destination = HERE / filename
        if destination.exists() and destination.stat().st_size:
            try:
                cached = pd.read_parquet(destination)
                expected_start = pd.Period(first_month, freq="M").to_timestamp("M")
                if (
                    cached.shape[1] == 100
                    and len(cached)
                    and cached.index.is_unique
                    and cached.index.is_monotonic_increasing
                    and pd.Timestamp(cached.index.min()) == expected_start
                    and not cached.isna().any().any()
                ):
                    print(
                        f"REUSE {key}: {cached.shape}, "
                        f"{cached.index.min().date()}..{cached.index.max().date()}"
                    )
                    continue
            except Exception as exc:
                print(f"REFRESH {key}: unreadable cache: {exc}")
        print(f"FETCH {key}: {BASE + archive}", flush=True)
        frame = parse_archive(fetch(BASE + archive), 100, first_month, key)
        expected_start = pd.Period(first_month, freq="M").to_timestamp("M")
        if frame.shape[1] != 100:
            raise RuntimeError(f"{key}: expected 100 portfolios, got {frame.shape[1]}")
        if frame.empty or pd.Timestamp(frame.index.min()) != expected_start:
            first = frame.index.min() if len(frame) else "empty panel"
            raise RuntimeError(
                f"{key}: expected first month {expected_start.date()}, got {first}"
            )
        if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
            raise RuntimeError(f"{key}: monthly index must be unique and increasing")
        if frame.isna().any().any():
            raise RuntimeError(f"{key}: parsed portfolio panel contains missing values")
        atomic_parquet(frame, destination)
        print(
            f"WRITE {key}: {frame.shape}, "
            f"{frame.index.min().date()}..{frame.index.max().date()}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

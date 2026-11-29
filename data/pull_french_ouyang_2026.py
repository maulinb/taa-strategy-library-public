#!/usr/bin/env python3
"""Download the two 100-portfolio monthly panels used by Ouyang et al. (2026)."""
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
                if cached.shape[1] == 100 and len(cached):
                    print(
                        f"REUSE {key}: {cached.shape}, "
                        f"{cached.index.min().date()}..{cached.index.max().date()}"
                    )
                    continue
            except Exception as exc:
                print(f"REFRESH {key}: unreadable cache: {exc}")
        print(f"FETCH {key}: {BASE + archive}", flush=True)
        frame = parse_archive(fetch(BASE + archive), 100, first_month, key)
        if frame.shape[1] != 100:
            raise RuntimeError(f"{key}: expected 100 portfolios, got {frame.shape[1]}")
        atomic_parquet(frame, destination)
        print(
            f"WRITE {key}: {frame.shape}, "
            f"{frame.index.min().date()}..{frame.index.max().date()}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

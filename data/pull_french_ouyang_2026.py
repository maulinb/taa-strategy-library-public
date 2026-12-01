#!/usr/bin/env python3
"""Download the two 100-portfolio monthly panels used by Ouyang et al. (2026)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch, parse_archive

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent
REQUIRED_SIZE_BM_FIRST_MONTH = pd.Timestamp("1943-07-31")
MIN_SAMPLE_END = pd.Timestamp("2025-12-31")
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


def _monthly_index_is_contiguous(frame: pd.DataFrame) -> bool:
    """Return whether a month-end panel contains every month in its span."""
    if frame.empty or not isinstance(frame.index, pd.DatetimeIndex):
        return False
    expected = pd.date_range(frame.index[0], frame.index[-1], freq="ME")
    return frame.index.equals(expected)


def _validate_and_trim_panel(
    frame: pd.DataFrame,
    key: str,
    first_month: str,
    *,
    minimum_end: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Validate a French panel; trim only unusable leading Size/BM months.

    Size/BM must retain at least 240 complete months before the paper's
    July-1963 U.S. out-of-sample start. Internal missing months are never
    dropped or imputed because doing so would turn a rolling monthly window
    into a non-consecutive sample.
    """
    expected_archive_start = pd.Period(first_month, freq="M").to_timestamp("M")
    if frame.empty:
        raise RuntimeError(f"{key}: empty panel")
    actual_start = pd.Timestamp(frame.index.min())
    if actual_start < expected_archive_start:
        raise RuntimeError(
            f"{key}: data begins before the source archive start "
            f"{expected_archive_start.date()}, got {actual_start.date()}"
        )
    # The French 100 Size/BM file may begin with its first fully populated
    # portfolio month (July 1943), even though the archive metadata dates to
    # July 1926. Permit that source convention, but the first complete row
    # must still leave 240 consecutive pre-OOS observations through June 1963.
    if key != "size_bm" and actual_start != expected_archive_start:
        raise RuntimeError(
            f"{key}: expected archive start {expected_archive_start.date()}, got {actual_start}"
        )
    if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise RuntimeError(f"{key}: monthly index must be unique and increasing")

    if key == "size_bm":
        complete_rows = frame.notna().all(axis=1)
        if not complete_rows.any():
            raise RuntimeError(f"{key}: no complete 100-portfolio month exists")
        first_complete_position = int(complete_rows.to_numpy().argmax())
        later_incomplete = ~complete_rows.iloc[first_complete_position:]
        if later_incomplete.any():
            bad_date = later_incomplete.index[later_incomplete][0]
            missing_columns = frame.columns[frame.loc[bad_date].isna()].tolist()
            raise RuntimeError(
                f"{key}: incomplete month remains after first complete month "
                f"{frame.index[first_complete_position].date()}; first later "
                f"incomplete month {bad_date.date()}, missing columns={missing_columns[:10]}"
            )
        dropped = first_complete_position
        frame = frame.iloc[first_complete_position:].copy()
        if frame.index[0] > REQUIRED_SIZE_BM_FIRST_MONTH:
            raise RuntimeError(
                f"{key}: first complete month {frame.index[0].date()} is later than "
                f"{REQUIRED_SIZE_BM_FIRST_MONTH.date()}; fewer than 240 consecutive "
                "monthly observations would be available before July 1963"
            )
        if dropped:
            print(
                f"TRIM {key}: dropped {dropped} leading incomplete months; "
                f"first complete month={frame.index[0].date()}",
                flush=True,
            )
    elif frame.isna().any().any():
        incomplete = frame.index[frame.isna().any(axis=1)]
        first_bad = incomplete[0]
        missing_columns = frame.columns[frame.loc[first_bad].isna()].tolist()
        raise RuntimeError(
            f"{key}: parsed portfolio panel contains missing values; "
            f"first incomplete month={first_bad.date()}, "
            f"missing columns={missing_columns[:10]}"
        )

    if not _monthly_index_is_contiguous(frame):
        expected = pd.date_range(frame.index[0], frame.index[-1], freq="ME")
        missing_months = expected.difference(frame.index)
        raise RuntimeError(
            f"{key}: monthly index is not contiguous; "
            f"first missing months={[str(x.date()) for x in missing_months[:5]]}"
        )
    if minimum_end is not None and frame.index[-1] < minimum_end:
        raise RuntimeError(f"{key}: data ends {frame.index[-1].date()}, before required {minimum_end.date()}")
    return frame


def _cached_panel_is_valid(
    cached: pd.DataFrame,
    key: str,
    first_month: str,
) -> bool:
    """Check that an existing cache satisfies the current sample contract."""
    if cached.empty or cached.shape[1] != 100:
        return False
    if not isinstance(cached.index, pd.DatetimeIndex):
        return False
    if not cached.index.is_unique or not cached.index.is_monotonic_increasing:
        return False
    expected_archive_start = pd.Period(first_month, freq="M").to_timestamp("M")
    first_cached_month = pd.Timestamp(cached.index.min())
    if key == "size_bm":
        if not (expected_archive_start <= first_cached_month <= REQUIRED_SIZE_BM_FIRST_MONTH):
            return False
    elif first_cached_month != expected_archive_start:
        return False
    return (
        not cached.isna().any().any()
        and _monthly_index_is_contiguous(cached)
        and pd.Timestamp(cached.index.max()) >= MIN_SAMPLE_END
    )


def main(dataset_keys: list[str] | None = None) -> int:
    selected = DATASETS if dataset_keys is None else {key: DATASETS[key] for key in dataset_keys}
    for key, (filename, archive, first_month) in selected.items():
        destination = HERE / filename
        if destination.exists() and destination.stat().st_size:
            try:
                cached = pd.read_parquet(destination)
                if _cached_panel_is_valid(cached, key, first_month):
                    print(f"REUSE {key}: {cached.shape}, {cached.index.min().date()}..{cached.index.max().date()}")
                    continue
                print(f"REFRESH {key}: cached panel failed the current sample contract")
            except Exception as exc:
                print(f"REFRESH {key}: unreadable cache: {exc}")
        print(f"FETCH {key}: {BASE + archive}", flush=True)
        frame = parse_archive(fetch(BASE + archive), 100, first_month, key)
        frame = _validate_and_trim_panel(
            frame,
            key,
            first_month,
            minimum_end=MIN_SAMPLE_END,
        )
        atomic_parquet(frame, destination)
        print(
            f"WRITE {key}: {frame.shape}, {frame.index.min().date()}..{frame.index.max().date()}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        action="append",
        choices=tuple(DATASETS),
        help="Build only the named dataset; may be supplied more than once.",
    )
    args = parser.parse_args()
    raise SystemExit(main(args.dataset))

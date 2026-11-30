#!/usr/bin/env python3
"""Download the eight regional 32-portfolio panels used in Ouyang et al. (2026).

Archive URLs are discovered from the official Ken French Data Library HTML
rather than guessed. The two constructions are Size/BM/OP and Size/OP/Inv.
"""

from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch, parse_archive

LIBRARY_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"
HERE = Path(__file__).resolve().parent
REGIONS = {
    "europe": "European",
    "japan": "Japanese",
    "asia_pacific_ex_japan": "Asia Pacific ex Japan",
    "north_america": "North American",
}
ARCHIVE_PREFIXES = {
    "europe": "Europe",
    "japan": "Japan",
    "asia_pacific_ex_japan": "Asia_Pacific_ex_Japan",
    "north_america": "North_America",
}
ARCHIVE_SUFFIXES = {
    "size_bm_op": "_32_Portfolios_ME_BE-ME_OP_2x4x4_TXT.zip",
    "size_op_inv": "_32_Portfolios_ME_INV(TA)_OP_2x4x4_TXT.zip",
}
FIRST_MONTH = "199007"


class _Links(HTMLParser):
    """Collect hrefs from the official French data-library page."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def discover_archive(region: str, construction: str, html: str) -> str:
    """Resolve a verified official regional 32-portfolio archive by exact filename.

    The current French library page uses flat archive names such as
    Europe_32_Portfolios_ME_BE-ME_OP_2x4x4_TXT.zip. Row-text parsing is
    brittle because the page's table markup nests rows; exact link matching
    avoids accidentally collecting every ZIP link in a table.
    """
    if region not in ARCHIVE_PREFIXES or construction not in ARCHIVE_SUFFIXES:
        raise ValueError(f"Unsupported regional panel: {region}/{construction}")
    expected = ARCHIVE_PREFIXES[region] + ARCHIVE_SUFFIXES[construction]
    parser = _Links()
    parser.feed(html)
    matches = [link for link in parser.links if link.split("?", 1)[0].rsplit("/", 1)[-1] == expected]
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one official ZIP link {expected!r} for {region}/{construction}; found {matches!r}"
        )
    return urljoin(LIBRARY_URL, matches[0])


def main() -> int:
    html = fetch(LIBRARY_URL).decode("utf-8", errors="replace")
    for region in REGIONS:
        for construction in ARCHIVE_SUFFIXES:
            key = f"{region}_{construction}"
            filename = f"french_ouyang_2026_international_{key}_32_monthly.parquet"
            destination = HERE / filename
            expected_start = pd.Period(FIRST_MONTH, freq="M").to_timestamp("M")
            if destination.exists() and destination.stat().st_size:
                try:
                    cached = pd.read_parquet(destination)
                    if (
                        cached.shape[1] == 32
                        and len(cached)
                        and cached.index.is_unique
                        and cached.index.is_monotonic_increasing
                        and pd.Timestamp(cached.index.min()) == expected_start
                        and not cached.isna().any().any()
                    ):
                        print(f"REUSE {key}: {cached.shape}, {cached.index.min().date()}..{cached.index.max().date()}")
                        continue
                except Exception as exc:
                    print(f"REFRESH {key}: unreadable cache: {exc}")
            url = discover_archive(region, construction, html)
            print(f"FETCH {key}: {url}", flush=True)
            frame = parse_archive(
                fetch(url),
                32,
                FIRST_MONTH,
                key,
                rename_duplicate_columns=True,
            )
            if frame.shape[1] != 32 or frame.empty:
                raise RuntimeError(f"{key}: expected nonempty 32-column panel")
            if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
                raise RuntimeError(f"{key}: dates must be unique and increasing")
            if frame.isna().any().any():
                raise RuntimeError(f"{key}: parsed panel contains missing values")
            if pd.Timestamp(frame.index.min()) != expected_start:
                raise RuntimeError(f"{key}: expected start {expected_start.date()}, got {frame.index.min().date()}")
            atomic_parquet(frame, destination)
            print(
                f"WRITE {key}: {frame.shape}, {frame.index.min().date()}..{frame.index.max().date()}",
                flush=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

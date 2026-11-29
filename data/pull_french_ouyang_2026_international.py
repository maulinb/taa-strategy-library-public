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
CONSTRUCTIONS = {
    "size_bm_op": "Size, Book-to-Market, and Operating Profitability",
    "size_op_inv": "Size, Operating Profitability, and Investment",
}
FIRST_MONTH = "199007"


class _Rows(HTMLParser):
    """Collect links and visible text within each HTML table row."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self._depth = 0
        self._text = []
        self._links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "tr":
            self._depth += 1
            if self._depth == 1:
                self._text, self._links = [], []
        elif self._depth and tag.lower() == "a" and attrs.get("href"):
            self._links.append(attrs["href"])

    def handle_data(self, data):
        if self._depth:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "tr" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                row_text = " ".join(" ".join(self._text).split())
                self.rows.append((row_text, list(self._links)))


def discover_archive(region: str, construction: str, html: str) -> str:
    """Resolve the official ZIP link for one named regional portfolio panel."""
    parser = _Rows()
    parser.feed(html)
    region_label = REGIONS[region].casefold()
    construction_label = CONSTRUCTIONS[construction].casefold()
    matches = []
    for row_text, links in parser.rows:
        normalized = row_text.casefold()
        if region_label not in normalized or construction_label not in normalized:
            continue
        matches.extend(
            link for link in links
            if link.lower().split("?", 1)[0].endswith(".zip")
        )
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one official ZIP link for {region}/{construction}; "
            f"found {matches!r}"
        )
    return urljoin(LIBRARY_URL, matches[0])


def main() -> int:
    html = fetch(LIBRARY_URL).decode("utf-8", errors="replace")
    for region in REGIONS:
        for construction in CONSTRUCTIONS:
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
                        print(
                            f"REUSE {key}: {cached.shape}, "
                            f"{cached.index.min().date()}..{cached.index.max().date()}"
                        )
                        continue
                except Exception as exc:
                    print(f"REFRESH {key}: unreadable cache: {exc}")
            url = discover_archive(region, construction, html)
            print(f"FETCH {key}: {url}", flush=True)
            frame = parse_archive(fetch(url), 32, FIRST_MONTH, key)
            if frame.shape[1] != 32 or frame.empty:
                raise RuntimeError(f"{key}: expected nonempty 32-column panel")
            if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
                raise RuntimeError(f"{key}: dates must be unique and increasing")
            if frame.isna().any().any():
                raise RuntimeError(f"{key}: parsed panel contains missing values")
            if pd.Timestamp(frame.index.min()) != expected_start:
                raise RuntimeError(
                    f"{key}: expected start {expected_start.date()}, "
                    f"got {frame.index.min().date()}"
                )
            atomic_parquet(frame, destination)
            print(
                f"WRITE {key}: {frame.shape}, "
                f"{frame.index.min().date()}..{frame.index.max().date()}",
                flush=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

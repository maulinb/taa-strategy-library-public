#!/usr/bin/env python3
"""Build the 12 monthly French value-weighted panels used in SSRN 5539560.

The paper's universes are monthly-formed portfolios. Daily-formed French
portfolios are NOT aggregated as substitutes: formation/reconstitution differs.
Existing matching monthly outputs are reused unchanged; only missing outputs
are downloaded. All output values are decimals; French sentinels -> NaN.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent
MONTH_RE = re.compile(r"^\s*(\d{6}),")
WHITESPACE_MONTH_RE = re.compile(r"^\s*(\d{6})\s+(.+)$")

# Archive names follow the official French Data Library download links.
# Univariate files may include multiple portfolio partitions; select the
# ten-decile columns by their published labels.
DATASETS = {
    "size_10": ("french_softmax_size_10_vw_monthly.parquet", "Portfolios_Formed_on_ME_CSV.zip", 10, "192607"),
    "book_to_market_10": ("french_softmax_beme_10_vw_monthly.parquet", "Portfolios_Formed_on_BE-ME_CSV.zip", 10, "192607"),
    "size_beme_25": ("french_softmax_size_beme_25_vw_monthly.parquet", "25_Portfolios_5x5_CSV.zip", 25, "192607"),
    "size_short_reversal_25": ("french_softmax_size_strev_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_1_0_CSV.zip", 25, "192602"),
    "size_long_reversal_25": ("french_softmax_size_ltrev_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_60_13_CSV.zip", 25, "193101"),
    # French detail page: monthly returns begin July 1927 (annual returns 1928+).
    "dividend_yield_10": ("french_softmax_dp_10_vw_monthly.parquet", "Portfolios_Formed_on_D-P_CSV.zip", 10, "192707"),
    "earnings_price_10": ("french_softmax_ep_10_vw_monthly.parquet", "Portfolios_Formed_on_E-P_CSV.zip", 10, "195107"),
    "cashflow_price_10": ("french_softmax_cfp_10_vw_monthly.parquet", "Portfolios_Formed_on_CF-P_TXT.zip", 10, "195107"),
    "net_share_issues_10": ("french_softmax_ni_10_vw_monthly.parquet", "Portfolios_Formed_on_NI_CSV.zip", 10, "196307"),
    "variance_10": ("french_softmax_var_10_vw_monthly.parquet", "Portfolios_Formed_on_VAR_CSV.zip", 10, "196307"),
    "beme_op_25": ("french_softmax_beme_op_25_vw_monthly.parquet", "25_Portfolios_BEME_OP_5x5_CSV.zip", 25, "196307"),
    "beme_inv_25": ("french_softmax_beme_inv_25_vw_monthly.parquet", "25_Portfolios_BEME_INV_5x5_CSV.zip", 25, "196307"),
}

DECILE_ALIASES = [
    ("Lo 10",),
    ("2-Dec", "Dec 2"),
    ("3-Dec", "Dec 3"),
    ("4-Dec", "Dec 4"),
    ("5-Dec", "Dec 5"),
    ("6-Dec", "Dec 6"),
    ("7-Dec", "Dec 7"),
    ("8-Dec", "Dec 8"),
    ("9-Dec", "Dec 9"),
    ("Hi 10",),
]
DECILES = [aliases[0] for aliases in DECILE_ALIASES]


def fetch(url: str, attempts: int = 3) -> bytes:
    last = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404):
                raise RuntimeError(f"French archive unavailable (HTTP {exc.code}): {url}") from exc
            last = exc
        except Exception as exc:
            last = exc
        if attempt + 1 < attempts:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last}") from last


def parse_archive(
    payload: bytes,
    n_portfolios: int,
    expected_start: str,
    name: str,
    rename_duplicate_columns: bool = False,
) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = [x for x in archive.namelist() if x.lower().endswith((".csv", ".txt"))]
        if len(members) != 1:
            raise RuntimeError(f"{name}: expected one CSV/TXT member, found {members!r}")
        raw = archive.read(members[0]).decode("utf-8", errors="replace")
    lines = raw.replace("\r", "").splitlines()

    # French CSV and TXT versions label the monthly value-weighted table
    # differently; select the monthly VW section, never the equal-weighted one.
    monthly_vw_marker = re.compile(
        r"^\s*(?:Average\s+)?Value\s+Weight(?:ed)?\s+Returns\s+--\s+Monthly\b",
        re.IGNORECASE,
    )
    start = next(
        (i for i, line in enumerate(lines) if monthly_vw_marker.match(line)),
        None,
    )
    if start is not None:
        lines = lines[start + 1 :]

    header_idx = next(
        (
            i
            for i, line in enumerate(lines)
            if line.strip() and line.lstrip().startswith(",")
        ),
        None,
    )
    whitespace_header = False
    expected = str(expected_start)
    if header_idx is None:
        # Legacy reversal CSV archives omit the prose table marker and may use
        # a plain CSV header. Identify it by the expected first data month.
        for i, line in enumerate(lines[:-1]):
            if not line.strip() or MONTH_RE.match(line) or "," not in line:
                continue
            header_cells = [cell.strip() for cell in line.split(",")]
            if len(header_cells) - 1 != n_portfolios:
                continue
            next_data = next(
                (candidate for candidate in lines[i + 1 :] if candidate.strip()),
                "",
            )
            match = MONTH_RE.match(next_data)
            if match and match.group(1) == expected:
                header_idx = i
                break

    if header_idx is None:
        # The French CF/P TXT archive is fixed-width rather than comma-
        # delimited. Its labels contain single spaces (e.g. "Lo 10"), while
        # adjacent fields are separated by two or more spaces. Pair the
        # candidate header with the exact expected first month to avoid
        # mistaking descriptive text or an annual/equal-weighted section.
        for i, line in enumerate(lines[:-1]):
            if (
                not line.strip()
                or MONTH_RE.match(line)
                or WHITESPACE_MONTH_RE.match(line)
                or "," in line
            ):
                continue
            header_cells = [
                cell.strip() for cell in re.split(r"\s{2,}", line.strip())
            ]
            if len(header_cells) < n_portfolios:
                continue
            next_data = next(
                (candidate for candidate in lines[i + 1 :] if candidate.strip()),
                "",
            )
            match = WHITESPACE_MONTH_RE.match(next_data)
            if not match or match.group(1) != expected:
                continue
            if len(match.group(2).split()) != len(header_cells):
                continue
            header_idx = i
            whitespace_header = True
            break

    if header_idx is None:
        preview = "\n".join(lines[:35])
        raise RuntimeError(
            f"{name}: monthly value-weighted header not found; archive preview:\n{preview}"
        )
    if whitespace_header:
        header = [
            cell.strip()
            for cell in re.split(r"\s{2,}", lines[header_idx].strip())
        ]
    else:
        header = [x.strip() for x in lines[header_idx].split(",")[1:]]
    while header and not header[-1]:
        header.pop()

    # Match the two published spellings used by French archives (2-Dec / Dec 2)
    # after whitespace and case normalization. The current 19-column archives
    # combine several sorts; always extract the ten deciles by label, not position.
    normalized_header = {value.strip().casefold(): i for i, value in enumerate(header)}
    if n_portfolios == 10 and all(
        any(alias.casefold() in normalized_header for alias in aliases)
        for aliases in DECILE_ALIASES
    ):
        positions = [
            next(
                normalized_header[alias.casefold()]
                for alias in aliases
                if alias.casefold() in normalized_header
            )
            for aliases in DECILE_ALIASES
        ]
        columns = DECILES
    elif n_portfolios == 25 and len(header) == 35:
        # The current French ME x NI archive includes two additional special
        # categories (negative and zero net issuance) beside the five published
        # NI quintiles. The 5x5 portfolio panel is the five quintiles only.
        ni_quintiles = ("LoNI", "NI2", "NI3", "NI4", "HiNI")
        positions = [
            i
            for i, label in enumerate(header)
            if any(label.casefold().endswith(bucket.casefold()) for bucket in ni_quintiles)
        ]
        bucket_counts = {
            bucket: sum(header[i].casefold().endswith(bucket.casefold()) for i in positions)
            for bucket in ni_quintiles
        }
        if len(positions) != 25 or any(count != 5 for count in bucket_counts.values()):
            raise RuntimeError(
                f"{name}: expanded size/net-issues header does not contain five "
                f"quintiles across five size groups: {bucket_counts}"
            )
        columns = [header[i] for i in positions]
    else:
        positions = list(range(len(header)))
        columns = header
    if len(set(columns)) != len(columns):
        if not rename_duplicate_columns:
            raise ValueError(f"{name}: duplicate column names found: {columns}")
        # Some 32-portfolio international French archives split the sort
        # hierarchy across header rows, leaving repeated final-level labels.
        # Preserve the published column order with stable positional names.
        columns = [f"P{i:02d}" for i in range(1, len(columns) + 1)]
    if len(columns) != n_portfolios:
        raise RuntimeError(f"{name}: expected {n_portfolios} columns, got {len(columns)}: {columns}")

    dates, values = [], []
    for line in lines[header_idx + 1 :]:
        match = MONTH_RE.match(line)
        if match:
            date = match.group(1)
            cells = line.split(",")[1:]
        else:
            whitespace_match = WHITESPACE_MONTH_RE.match(line)
            if not whitespace_match:
                if dates:
                    break
                continue
            date = whitespace_match.group(1)
            cells = whitespace_match.group(2).split()
        if len(cells) < max(positions, default=-1) + 1:
            raise RuntimeError(f"{name}: malformed row {date}")
        try:
            row = [float(cells[j].strip()) for j in positions]
        except ValueError as exc:
            raise RuntimeError(f"{name}: invalid numeric row {date}") from exc
        dates.append(date)
        values.append(row)
    if not dates:
        raise RuntimeError(f"{name}: parsed no monthly observations")
    if dates[0] != expected_start:
        raise RuntimeError(f"{name}: starts {dates[0]}, expected {expected_start}; check archive/section")
    if len(set(dates)) != len(dates) or dates != sorted(dates):
        raise RuntimeError(f"{name}: duplicate or unsorted monthly dates")

    index = pd.to_datetime(dates, format="%Y%m") + pd.offsets.MonthEnd(0)
    frame = pd.DataFrame(values, index=index, columns=columns, dtype="float64")
    frame = frame.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    frame.index.name = "Date"
    return frame


def atomic_parquet(frame: pd.DataFrame, destination: Path) -> None:
    fd, tmp = tempfile.mkstemp(dir=destination.parent, suffix=".tmp")
    os.close(fd)
    try:
        frame.to_parquet(tmp)
        os.replace(tmp, destination)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="refresh all 12 French monthly panels")
    args = parser.parse_args()
    created = reused = 0
    for key, (filename, archive, n, first_month) in DATASETS.items():
        path = HERE / filename
        if path.exists() and path.stat().st_size > 0 and not args.force:
            try:
                cached = pd.read_parquet(path)
                if cached.shape[1] == n and len(cached) > 0:
                    print(f"REUSE {key}: {filename} {cached.shape} {cached.index.min()}..{cached.index.max()}")
                    reused += 1
                    continue
            except Exception as exc:
                print(f"REFRESH {key}: existing cache unreadable: {exc}")
        url = BASE + archive
        print(f"FETCH {key}: {url}", flush=True)
        panel = parse_archive(fetch(url), n, first_month, key)
        atomic_parquet(panel, path)
        print(f"WRITE {key}: {filename} {panel.shape} {panel.index.min()}..{panel.index.max()}", flush=True)
        created += 1
    print(f"READY: reused={reused}, downloaded={created}, total={len(DATASETS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

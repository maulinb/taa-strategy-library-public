#!/usr/bin/env python3
"""Audit CSV caches for rows whose field count != header length.

Read-only: never rewrites files. Exit 1 if any corrupt file is found.
Leading '# ...' preamble comment lines (e.g. data/pull_pcr.py output) are
skipped before the header, matching data/ensure_cache.py's validator.

Default scope is ensure_cache BUILDERS CSVs plus shared price/FRED caches
(not prose maps like paper_algorithm_map.csv). Use --all for every
data/*.csv, or pass explicit paths.

Usage:
  python3 tools/check_csv_columns.py
  python3 tools/check_csv_columns.py --all
  python3 tools/check_csv_columns.py data/taa_prices.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data")

# Shared caches not always listed in BUILDERS but historically corruptible.
EXTRA_CACHES = ("taa_prices.csv", "fred_cache.csv", "required_tickers.csv")


def builder_csv_names() -> list[str]:
    """CSV filenames registered in data/ensure_cache.BUILDERS."""
    sys.path.insert(0, REPO)
    from data.ensure_cache import BUILDERS  # noqa: WPS433

    return sorted(n for n in BUILDERS if n.endswith(".csv"))


def check_csv(path: str, max_rows: int = 0) -> list[tuple[int, int, int]]:
    """Return (line_no, field_count, header_len) for mismatched rows.

    max_rows=0 scans the whole file; otherwise stops after that many data rows.
    """
    bad: list[tuple[int, int, int]] = []
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        # FX-PCR-COLS-01: skip leading '# ...' preamble comment lines, exactly
        # like data/ensure_cache.py's validator. Builders such as
        # data/pull_pcr.py write a commented provenance header via
        # atomic_write_preamble_csv and every reader parses with comment="#";
        # treating the first comment line as the header flagged good
        # pcr.csv / pcr_equity.csv as corrupt.
        header = None
        for row in reader:
            if row and not (row[0] or "").lstrip().startswith("#"):
                header = row
                break
        if header is None:
            return [(1, 0, 0)]
        n_header = len(header)
        for i, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) != n_header:
                bad.append((reader.line_num, len(row), n_header))
                if len(bad) >= 20:
                    break
            if max_rows and (i - 1) >= max_rows:
                break
    return bad


def default_paths() -> list[str]:
    names = set(builder_csv_names())
    names.update(EXTRA_CACHES)
    out = []
    for n in sorted(names):
        p = os.path.join(DATA, n)
        if os.path.isfile(p):
            out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*", help="CSV paths (default: cache CSVs)")
    ap.add_argument(
        "--all",
        action="store_true",
        help="Scan every data/*.csv (includes prose maps)",
    )
    ap.add_argument(
        "--max-rows",
        type=int,
        default=0,
        help="Max data rows to scan per file (0=all)",
    )
    args = ap.parse_args()
    if args.paths:
        paths = args.paths
    elif args.all:
        paths = sorted(
            os.path.join(DATA, n)
            for n in os.listdir(DATA)
            if n.endswith(".csv") and os.path.isfile(os.path.join(DATA, n))
        )
    else:
        paths = default_paths()

    failed = 0
    for path in paths:
        try:
            bad = check_csv(path, max_rows=args.max_rows)
        except OSError as e:
            print(f"ERROR {path}: {e}", flush=True)
            failed += 1
            continue
        if bad:
            failed += 1
            samples = "; ".join(f"line {ln}: {fc} fields (header {hn})" for ln, fc, hn in bad[:5])
            more = f" (+{len(bad) - 5} more)" if len(bad) > 5 else ""
            print(f"CORRUPT {path}: {samples}{more}", flush=True)
        else:
            print(f"ok {os.path.relpath(path, REPO)}", flush=True)
    if failed:
        print(f"FAILED: {failed} file(s) with column-count mismatches", flush=True)
        return 1
    print(f"OK: {len(paths)} CSV file(s) consistent", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

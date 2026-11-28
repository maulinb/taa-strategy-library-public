#!/usr/bin/env python3
"""Download the GAT vendored dataset from the source replication repo.

Consumer: strategy_gat.py (Garcia Martin, Mases Campos & Prior Sanz,
"Momentum, Breadth, and Correlation in Tactical Asset Allocation").
The strategy does NOT rebuild this dataset from repo taa_prices.csv:
the source repo's own monthly price file (2003-01 -> 2025-12, 15 ETFs
+ BIL, with pre-ETF proxy/underlying-index fills documented in the
metadata file) is the paper's dataset and the only way to reproduce
its published numbers.

Files (both vendored verbatim from the source repo, branch `main`):
    data/gat_dataset_extended.csv  <- data/prices/dataset_extended.csv
    data/gat_dataset_metadata.csv <- data/prices/dataset_metadata.csv

SOURCE (verified live 2026-10-26 — head, tail and row counts match the
vendored files byte-for-byte in content):
    https://github.com/ignasigarciamartine-arch/systematic-taa-paper
    https://raw.githubusercontent.com/ignasigarciamartine-arch/
        systematic-taa-paper/main/data/prices/dataset_extended.csv
    https://raw.githubusercontent.com/ignasigarciamartine-arch/
        systematic-taa-paper/main/data/prices/dataset_metadata.csv

No credentials needed (public GitHub repo). Fails loudly if either
download fails or the content does not look like the expected file —
never writes an empty/partial cache (writes go to a temp file and are
moved into place only after validation).

Usage:
    python3 data/pull_gat_inputs.py            # build only missing files
    python3 data/pull_gat_inputs.py --force    # re-download both files

Idempotent: existing non-empty files are left untouched unless
--force is passed.
"""

import argparse
import os
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

BASE = "https://raw.githubusercontent.com/ignasigarciamartine-arch/systematic-taa-paper/main/data/prices/"

FILES = {
    "gat_dataset_extended.csv": BASE + "dataset_extended.csv",
    "gat_dataset_metadata.csv": BASE + "dataset_metadata.csv",
}

# Expected first-column headers (fail loudly on anything else — a
# redirect to an HTML error page must never land in the cache).
EXPECTED_HEADER = {
    "gat_dataset_extended.csv": "Date,SPY,QQQ,VGK,EWJ,SCZ,EEM,VNQ,REM,GLD,IEF,TLT,TIP,DBC,BWX,RWX,BIL",
    "gat_dataset_metadata.csv": "asset,source_pre_etf,period_pre_etf,source_etf,period_etf,quality,",
}

# Sanity floor on data rows (the validated files carry 276 price rows
# and 16 metadata rows; anything far below that is a truncated pull).
MIN_ROWS = {
    "gat_dataset_extended.csv": 200,
    "gat_dataset_metadata.csv": 10,
}


def _download(name: str, url: str, force: bool) -> None:
    out = os.path.join(HERE, name)
    if os.path.exists(out) and os.path.getsize(out) > 0 and not force:
        print(
            f"[pull_gat_inputs] {out} exists ({os.path.getsize(out)} bytes); nothing to do. Use --force to re-download."
        )
        return
    print(f"[pull_gat_inputs] downloading {name} from {url} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "taa-repo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    except Exception as exc:  # noqa: BLE001 - fail loudly, no fallback
        raise RuntimeError(
            f"[pull_gat_inputs] download failed for {name} ({url}): {exc}. "
            f"Manual step: download the file from the source repo and save "
            f"it as data/{name}."
        ) from exc
    text = raw.decode("utf-8", errors="strict")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith(EXPECTED_HEADER[name]):
        raise RuntimeError(
            f"[pull_gat_inputs] {name}: unexpected header "
            f"({lines[0][:80] if lines else '<empty>'}); refusing to write. "
            f"The source repo layout may have changed — check {url}."
        )
    if len(lines) - 1 < MIN_ROWS[name]:
        raise RuntimeError(
            f"[pull_gat_inputs] {name}: only {len(lines) - 1} data rows "
            f"(expected >= {MIN_ROWS[name]}); refusing to write a "
            f"truncated file."
        )
    fd, tmp = tempfile.mkstemp(dir=HERE, prefix=name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, out)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    print(f"[pull_gat_inputs] wrote {out} ({os.path.getsize(out)} bytes, {len(lines) - 1} data rows).")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download even if the output files exist")
    args = ap.parse_args()
    for name, url in FILES.items():
        _download(name, url, args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())

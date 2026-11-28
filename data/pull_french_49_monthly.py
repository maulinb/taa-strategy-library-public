#!/usr/bin/env python3
"""Build the Ken French 49-industry VALUE-WEIGHTED monthly panel:

    data/french_49_industry_vw_monthly.parquet

Consumer:
  - strategy_momentum2.py (AlgoEdge "Momentum 2.0") — reads with
    pd.read_parquet; values are DECIMALS with French's missing-data
    sentinels already converted to NaN (see format contract below).

Source (Ken French data library, no credentials, public):
  - "49 Industry Portfolios" monthly CSV (the value-weighted monthly
    section of the file):
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip

Format contract (must stay format-identical to the file first built
2026-11-17 from the 202609 CRSP vintage for the sandbox validation of
strategy_momentum2):
  - Index: DatetimeIndex of month-START timestamps (YYYY-MM-01),
    name='yyyymm', datetime64[ns]
  - Columns: the 49 French industry abbreviations in file order —
    the 48-industry list with Comps split into Hardw / Softw
  - Values in DECIMALS (percent / 100); French's missing-data
    sentinels (-99.99, -999) converted to NaN
  - Coverage: 1926-07 -> latest published month

This panel is NOT interchangeable with data/french_48_industry_vw.parquet
(different universe — Comps unsplit — and a different format contract:
percent with raw sentinels). strategy_momentum2's validated numbers
are on the 49 panel; never substitute the 48 panel for it.

DATA-VINTAGE CAVEAT: French revises history when the CRSP database is
rebuilt, so a rebuild on a later date can differ slightly from the
current file on early months. The file header ("This file was created
using the YYYYMM CRSP database") is printed at build time.

Usage:
    python3 data/pull_french_49_monthly.py              # no-op if the output exists
    python3 data/pull_french_49_monthly.py --force      # rebuild
    python3 data/pull_french_49_monthly.py --local-dir DIR
        # parse a CSV already on disk (manual fallback): DIR must
        # contain 49_Industry_Portfolios.csv

Idempotent: an existing non-empty output is left untouched unless
--force is passed. Partial writes are impossible: the parquet is
written to a temp file in the same directory and atomically renamed.
"""

import argparse
import os
import re
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

OUT = os.path.join(HERE, "french_49_industry_vw_monthly.parquet")

URL_INDUSTRY = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"
DATA_LIBRARY_PAGE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"

MONTHLY_ROW = re.compile(r"^(\d{6}),")  # YYYYMM,  (excludes the annual  YYYY,  rows)

EXPECTED_COLS_49 = [
    "Agric",
    "Food",
    "Soda",
    "Beer",
    "Smoke",
    "Toys",
    "Fun",
    "Books",
    "Hshld",
    "Clths",
    "Hlth",
    "MedEq",
    "Drugs",
    "Chems",
    "Rubbr",
    "Txtls",
    "BldMt",
    "Cnstr",
    "Steel",
    "FabPr",
    "Mach",
    "ElcEq",
    "Autos",
    "Aero",
    "Ships",
    "Guns",
    "Gold",
    "Mines",
    "Coal",
    "Oil",
    "Util",
    "Telcm",
    "PerSv",
    "BusSv",
    "Hardw",
    "Softw",
    "Chips",
    "LabEq",
    "Paper",
    "Boxes",
    "Trans",
    "Whlsl",
    "Rtail",
    "Meals",
    "Banks",
    "Insur",
    "RlEst",
    "Fin",
    "Other",
]

SENTINELS = (-99.99, -999.0)


def fetch_zip(url, timeout=120, attempts=3):
    """Download a zip from French's library; raise RuntimeError with the cause.

    Retried up to `attempts` times: the server (via this network) has
    been observed truncating the transfer mid-stream (IncompleteRead)
    on some attempts while completing cleanly on others (2026-11-18).
    """
    import time

    last = None
    for i in range(attempts):
        req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), r.status
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code} for {url}") from e
        except Exception as e:
            last = e
            print(f"[pull_french_49_monthly] download attempt {i + 1}/{attempts} failed: {type(e).__name__}: {e}")
            if i + 1 < attempts:
                time.sleep(2)
    raise RuntimeError(f"{type(last).__name__}: {last} for {url} (after {attempts} attempts)") from last


def read_zip_member(zip_bytes, member_suffix):
    """Extract the single CSV member from a downloaded zip."""
    import io

    try:
        z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise RuntimeError(f"downloaded file is not a valid zip: {e}") from e
    members = [n for n in z.namelist() if n.endswith(member_suffix)]
    if not members:
        raise RuntimeError(f"zip has no {member_suffix!r} member (members: {z.namelist()})")
    text = z.read(members[0]).decode("utf-8", errors="replace")
    print(f"[pull_french_49_monthly] using zip member {members[0]}")
    return text


def parse_monthly_section(text, section_marker):
    """Parse one monthly section of a French CSV.

    Returns (columns, dates, rows): columns = file-order header names,
    dates = ['192607', ...], rows = list of float lists in percent (raw,
    sentinels kept). Same parsing discipline as data/pull_french_panels.py.
    """
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if section_marker in l), None)
    if start is None:
        raise RuntimeError(f"section marker not found: {section_marker!r}")
    lines = lines[start + 1 :]
    header_idx = next((i for i, l in enumerate(lines) if l.strip()), None)
    if header_idx is None:
        raise RuntimeError("no header line found")
    header = lines[header_idx]
    cols = [c.strip() for c in header.split(",")[1:]]
    dates, rows = [], []
    for line in lines[header_idx + 1 :]:
        m = MONTHLY_ROW.match(line)
        if not m:
            # blank line or the next section (annual/firm size/etc.) -> stop
            if rows:
                break
            continue
        cells = line.split(",")[1 : 1 + len(cols)]
        try:
            vals = [float(c.strip()) for c in cells]
        except ValueError as e:
            raise RuntimeError(f"non-numeric cell in row {m.group(1)}: {e}") from e
        if len(vals) != len(cols):
            raise RuntimeError(f"row {m.group(1)}: {len(vals)} values, {len(cols)} columns")
        dates.append(m.group(1))
        rows.append(vals)
    if not rows:
        raise RuntimeError("no monthly data rows parsed")
    print(f"[pull_french_49_monthly] parsed {len(rows)} rows x {len(cols)} cols ({dates[0]}..{dates[-1]})")
    return cols, dates, rows


def build_frame(cols, dates, rows):
    """Assemble the parquet-format DataFrame (decimals, sentinels -> NaN)."""
    import numpy as np
    import pandas as pd

    if list(cols) != EXPECTED_COLS_49:
        raise RuntimeError(f"column mismatch:\n  got: {list(cols)}\n  want: {EXPECTED_COLS_49}")
    if dates[0] != "192607":
        raise RuntimeError(f"first month {dates[0]}, expected 192607")
    df = pd.DataFrame(rows, columns=cols, dtype="float64")
    df.index = pd.to_datetime(dates, format="%Y%m")  # month-start timestamps
    df.index.name = "yyyymm"  # matches the validated sandbox-built file
    df = df.sort_index()
    n_sentinel = int(df.isin(SENTINELS).sum().sum())
    df = df.replace(list(SENTINELS), np.nan) / 100.0  # percent -> decimal
    print(
        f"[pull_french_49_monthly] panel: {df.shape}, "
        f"{df.index[0].date()}..{df.index[-1].date()}, "
        f"{n_sentinel} sentinel cells -> NaN, max|val|={df.abs().max().max():.4f}"
    )
    return df


def atomic_write_parquet(df, out_path):
    """Write df to out_path via temp file + atomic rename (never partial)."""
    tmp = out_path + ".tmp"
    df.to_parquet(tmp)
    os.replace(tmp, out_path)
    print(f"[pull_french_49_monthly] wrote {out_path} ({os.path.getsize(out_path)} bytes)")


def vintage_note(text):
    for line in text.splitlines()[:3]:
        if "CRSP database" in line:
            print(f"[pull_french_49_monthly] source note: {line.strip()}")
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    ap.add_argument(
        "--local-dir", default=None, help="parse CSVs from this directory instead of downloading (manual fallback)"
    )
    args = ap.parse_args()

    if not args.force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(
            f"[pull_french_49_monthly] output exists ({os.path.getsize(OUT)}B); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd  # noqa: F401  (needed by parse/build helpers at runtime)

    if args.local_dir:
        print(f"[pull_french_49_monthly] parsing local CSV from {args.local_dir}")
        ind_path = os.path.join(args.local_dir, "49_Industry_Portfolios.csv")
        if not os.path.exists(ind_path):
            raise RuntimeError(f"local file not found: {ind_path}")
        with open(ind_path) as f:
            ind_text = f.read()
    else:
        print(f"[pull_french_49_monthly] downloading {URL_INDUSTRY}")
        try:
            ind_bytes, ind_status = fetch_zip(URL_INDUSTRY)
        except RuntimeError as e:
            raise RuntimeError(
                f"[pull_french_49_monthly] download failed: {e}\n"
                f"Manual step: open {DATA_LIBRARY_PAGE} in a browser, download "
                f"'49 Industry Portfolios' (CSV), unzip it into one directory, then run\n"
                f"  python3 data/pull_french_49_monthly.py --force --local-dir <dir>"
            ) from e
        print(f"[pull_french_49_monthly] zip: HTTP {ind_status}, {len(ind_bytes)} bytes")
        ind_text = read_zip_member(ind_bytes, "49_Industry_Portfolios.csv")

    vintage_note(ind_text)

    cols, dates, rows = parse_monthly_section(ind_text, "Average Value Weighted Returns -- Monthly")
    df = build_frame(cols, dates, rows)

    atomic_write_parquet(df, OUT)

    # Re-read through the consumer's exact load path as a final check.
    chk = pd.read_parquet(OUT)
    assert list(chk.columns) == EXPECTED_COLS_49, f"{OUT}: columns changed"
    assert str(chk.index.dtype) == "datetime64[ns]", f"{OUT}: index dtype"
    assert chk.index.name == "yyyymm", f"{OUT}: index name"
    print(
        f"[pull_french_49_monthly] verified {os.path.basename(OUT)}: "
        f"{chk.shape}, {chk.index[0].date()}..{chk.index[-1].date()}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

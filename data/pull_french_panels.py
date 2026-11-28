#!/usr/bin/env python3
"""Build the Ken French data-library panels used by the sector strategies:

    data/french_48_industry_vw.parquet   (48 industry portfolios, value-weighted)
    data/french_48_industry_ew.parquet   (48 industry portfolios, equal-weighted)
    data/french_ff5_monthly.parquet      (Fama/French 5 factors + RF)

Consumers (read with pd.read_parquet, no conversion):
  - strategy_sector_dorsey.py    loads the VW panel, treats -99.99 as missing,
    divides by 100 (values are in PERCENT in this file)
  - strategy_sector_sarwar.py    loads the FF5 panel (month-start index -> month-end)
  - strategy_sector_asalpha.py   loads the FF5 panel
  - other strategy_sector_*.py files read the industry panels / FF5 factors

Sources (Ken French data library, no credentials, public):
  - "48 Industry Portfolios" monthly CSV (value-weight AND equal-weight
    monthly sections live in one file):
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/48_Industry_Portfolios_CSV.zip
  - "Fama/French 5 Factors (2x3)" monthly CSV:
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip

Format contract (must stay format-identical to the current files):
  - Index: DatetimeIndex of month-START timestamps (YYYY-MM-01), name='',
    no freq, datetime64[ns]
  - Columns: the 48 French industry abbreviations in file order
    (Agric..Other); FF5 = Mkt-RF, SMB, HML, RMW, CMA, RF
  - Values in PERCENT as published by French (float64); French's missing-data
    sentinels (-99.99, -999) are kept RAW — consumers convert them
    (e.g. dorsey: rets.replace(-99.99, np.nan)/100.0)
  - Industry panels: 1926-07 -> latest; FF5: 1963-07 -> latest

DATA-VINTAGE CAVEAT: French revises history when the CRSP database is
rebuilt, so a rebuild on a later date can differ slightly from the current
file on early months (values, and occasionally the latest month's
availability). Backtests over the full window are therefore not frozen
replications. The file header ("This file was created using the YYYYMM
CRSP database") is printed at build time; its vintage is recorded below.

No credentials or API keys: the French data library is public.

Usage:
    python3 data/pull_french_panels.py              # no-op if all 3 exist
    python3 data/pull_french_panels.py --force      # rebuild all 3
    python3 data/pull_french_panels.py --local-dir DIR
        # parse CSVs already on disk (manual fallback): DIR must contain
        # 48_Industry_Portfolios.csv and F-F_Research_Data_5_Factors_2x3.csv

Idempotent: existing non-empty outputs are left untouched unless --force
is passed. Partial writes are impossible: each parquet is written to a
temp file in the same directory and atomically renamed.
"""

import argparse
import os
import re
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

OUT_VW = os.path.join(HERE, "french_48_industry_vw.parquet")
OUT_EW = os.path.join(HERE, "french_48_industry_ew.parquet")
OUT_FF5 = os.path.join(HERE, "french_ff5_monthly.parquet")

URL_INDUSTRY = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/48_Industry_Portfolios_CSV.zip"
URL_FF5 = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip"
DATA_LIBRARY_PAGE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"

MONTHLY_ROW = re.compile(r"^(\d{6}),")  # YYYYMM,  (excludes the annual  YYYY,  rows)

EXPECTED_INDUSTRY_COLS = [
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
    "Comps",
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
EXPECTED_FF5_COLS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]


def fetch_zip(url, timeout=120):
    """Download a zip from French's library; raise RuntimeError with the cause."""
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), r.status
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e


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
    print(f"[pull_french_panels] using zip member {members[0]}")
    return text


def parse_monthly_section(text, section_marker):
    """Parse one monthly section of a French CSV.

    Returns (columns, dates, rows): columns = file-order header names,
    dates = ['192607', ...], rows = list of float lists in percent (raw,
    sentinels kept).
    """

    lines = text.splitlines()
    if section_marker is not None:
        start = next((i for i, l in enumerate(lines) if section_marker in l), None)
        if start is None:
            raise RuntimeError(f"section marker not found: {section_marker!r}")
        lines = lines[start + 1 :]
    # Header = first non-blank line after the marker (the date-column header
    # is empty, so it starts with ','); for marker-less files skip the
    # free-text preamble and take the first line that starts with ','.
    header_idx = next(
        (i for i, l in enumerate(lines) if l.strip() and (section_marker is not None or l.startswith(","))), None
    )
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
    print(f"[pull_french_panels] parsed {len(rows)} rows x {len(cols)} cols ({dates[0]}..{dates[-1]})")
    return cols, dates, rows


def build_frame(cols, dates, rows, expected_cols, start_ym, name):
    """Assemble the parquet-format DataFrame (percent, month-start index)."""
    import pandas as pd

    if list(cols) != list(expected_cols):
        raise RuntimeError(f"{name}: column mismatch:\n  got: {list(cols)}\n  want: {list(expected_cols)}")
    if dates[0] != start_ym:
        raise RuntimeError(f"{name}: first month {dates[0]}, expected {start_ym}")
    df = pd.DataFrame(rows, columns=cols)
    df.index = pd.to_datetime(dates, format="%Y%m")  # month-start timestamps
    df.index.name = ""  # matches current files
    df = df.sort_index()
    if df.isna().any().any():
        raise RuntimeError(f"{name}: NaNs present (French uses -99.99/-999, never NaN)")
    n_sentinel = int(((df.values == -99.99) | (df.values == -999)).sum())
    print(
        f"[pull_french_panels] {name}: {df.shape}, "
        f"{df.index[0].date()}..{df.index[-1].date()}, "
        f"{n_sentinel} sentinel cells, max|val|={df.abs().max().max():.2f}"
    )
    return df


def atomic_write_parquet(df, out_path):
    """Write df to out_path via temp file + atomic rename (never partial)."""
    tmp = out_path + ".tmp"
    df.to_parquet(tmp)
    os.replace(tmp, out_path)
    print(f"[pull_french_panels] wrote {out_path} ({os.path.getsize(out_path)} bytes)")


def vintage_note(text):
    for line in text.splitlines()[:3]:
        if "CRSP database" in line:
            print(f"[pull_french_panels] source note: {line.strip()}")
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output files exist")
    ap.add_argument(
        "--local-dir", default=None, help="parse CSVs from this directory instead of downloading (manual fallback)"
    )
    args = ap.parse_args()

    outs = [OUT_VW, OUT_EW, OUT_FF5]
    if not args.force and all(os.path.exists(p) and os.path.getsize(p) > 0 for p in outs):
        sizes = ", ".join(f"{os.path.basename(p)}={os.path.getsize(p)}B" for p in outs)
        print(f"[pull_french_panels] all outputs exist ({sizes}); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd  # noqa: F401  (needed by parse/build helpers at runtime)

    if args.local_dir:
        print(f"[pull_french_panels] parsing local CSVs from {args.local_dir}")
        ind_path = os.path.join(args.local_dir, "48_Industry_Portfolios.csv")
        ff5_path = os.path.join(args.local_dir, "F-F_Research_Data_5_Factors_2x3.csv")
        for p in (ind_path, ff5_path):
            if not os.path.exists(p):
                raise RuntimeError(f"local file not found: {p}")
        with open(ind_path) as f:
            ind_text = f.read()
        with open(ff5_path) as f:
            ff5_text = f.read()
    else:
        print(f"[pull_french_panels] downloading {URL_INDUSTRY}")
        try:
            ind_bytes, ind_status = fetch_zip(URL_INDUSTRY)
        except RuntimeError as e:
            raise RuntimeError(
                f"[pull_french_panels] industry download failed: {e}\n"
                f"Manual step: open {DATA_LIBRARY_PAGE} in a browser, download "
                f"'48 Industry Portfolios' (CSV) and 'Fama/French 5 Factors "
                f"(2x3)' (CSV), unzip both into one directory, then run\n"
                f"  python3 data/pull_french_panels.py --force --local-dir <dir>"
            ) from e
        print(f"[pull_french_panels] industry zip: HTTP {ind_status}, {len(ind_bytes)} bytes")
        print(f"[pull_french_panels] downloading {URL_FF5}")
        try:
            ff5_bytes, ff5_status = fetch_zip(URL_FF5)
        except RuntimeError as e:
            raise RuntimeError(
                f"[pull_french_panels] FF5 download failed: {e}\n"
                f"Manual step: open {DATA_LIBRARY_PAGE} in a browser, download "
                f"'48 Industry Portfolios' (CSV) and 'Fama/French 5 Factors "
                f"(2x3)' (CSV), unzip both into one directory, then run\n"
                f"  python3 data/pull_french_panels.py --force --local-dir <dir>"
            ) from e
        print(f"[pull_french_panels] FF5 zip: HTTP {ff5_status}, {len(ff5_bytes)} bytes")
        ind_text = read_zip_member(ind_bytes, "48_Industry_Portfolios.csv")
        ff5_text = read_zip_member(ff5_bytes, "F-F_Research_Data_5_Factors_2x3.csv")

    vintage_note(ind_text)
    vintage_note(ff5_text)

    cols, dates, rows = parse_monthly_section(ind_text, "Average Value Weighted Returns -- Monthly")
    vw = build_frame(cols, dates, rows, EXPECTED_INDUSTRY_COLS, "192607", "industry VW")

    cols, dates, rows = parse_monthly_section(ind_text, "Average Equal Weighted Returns -- Monthly")
    ew = build_frame(cols, dates, rows, EXPECTED_INDUSTRY_COLS, "192607", "industry EW")

    # FF5 CSV has no section titles; monthly rows are the ^YYYYMM, lines
    # (annual rows are '  YYYY,' and are excluded by MONTHLY_ROW).
    cols, dates, rows = parse_monthly_section(ff5_text, None)
    ff5 = build_frame(cols, dates, rows, EXPECTED_FF5_COLS, "196307", "FF5")

    atomic_write_parquet(vw, OUT_VW)
    atomic_write_parquet(ew, OUT_EW)
    atomic_write_parquet(ff5, OUT_FF5)

    # Re-read through the consumer's exact load path as a final check.
    for path, want_cols in [
        (OUT_VW, EXPECTED_INDUSTRY_COLS),
        (OUT_EW, EXPECTED_INDUSTRY_COLS),
        (OUT_FF5, EXPECTED_FF5_COLS),
    ]:
        df = pd.read_parquet(path)
        assert list(df.columns) == want_cols, f"{path}: columns changed"
        assert str(df.index.dtype) == "datetime64[ns]", f"{path}: index dtype"
        assert df.index.name == "", f"{path}: index name"
        print(
            f"[pull_french_panels] verified {os.path.basename(path)}: "
            f"{df.shape}, {df.index[0].date()}..{df.index[-1].date()}"
        )
    print("[pull_french_panels] all three panels built and verified.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

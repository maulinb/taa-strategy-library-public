#!/usr/bin/env python3
"""Pull the NAAIM Exposure Index weekly series into data/naaim_exposure.csv.

The NAAIM Exposure Index is the weekly survey of active-manager equity
exposure published by the National Association of Active Investment
Managers (https://www.naaim.org/programs/naaim-exposure-index/).

Sources used (both official NAAIM):
  1. HISTORY: the weekly "USE_Data-since-Inception_YYYY-MM-DD.xlsx" file
     NAAIM posts on naaim.org, retrieved via the Internet Archive (the
     naaim.org page no longer links the file directly). The xlsx holds
     the full since-inception series (2006-07-05 -> file date). The
     latest archived file is chosen automatically via the CDX API.
  2. EXTENSION: the live https://index.naaim.org/embeddable/chart page,
     which embeds the current NAAIM Number series as JSON (verified
     byte-identical against the xlsx on 95 overlapping weeks). This
     extends the series past the latest archived xlsx.

Output schema: data/naaim_exposure.csv with columns date,exposure.
The "NAAIM Number" (headline index, = mean manager response, range
roughly -200..+200) is used as `exposure`.

MANUAL STEP (only if automated pull fails): download the current
"USE_Data-since-Inception" xlsx from the NAAIM exposure-index page,
save it as data/naaim_exposure_manual.xlsx, then re-run this script —
it prefers a manual xlsx when present. Never invent values.

Usage:
    python3 data/pull_naaim.py          # no-op if output exists
    python3 data/pull_naaim.py --force  # rebuild from sources
"""

import argparse
import html
import json
import os
import re
import sys
import tempfile

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "naaim_exposure.csv")
MANUAL_XLSX = os.path.join(HERE, "naaim_exposure_manual.xlsx")

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}

CHART_URL = "https://index.naaim.org/embeddable/chart"


def _fetch_history_xlsx():
    """Return (DataFrame with date/exposure, provenance) from the latest
    archived official xlsx, or a manual xlsx if present."""
    if os.path.exists(MANUAL_XLSX) and os.path.getsize(MANUAL_XLSX) > 0:
        print(f"[pull_naaim] using manual xlsx {MANUAL_XLSX}")
        df = _parse_xlsx(MANUAL_XLSX)
        return df, f"manual:{os.path.basename(MANUAL_XLSX)}"

    # Find the latest archived USE_Data-since-Inception xlsx via CDX.
    # (filter kept loose — the filename match happens in Python, because
    # CDX regex filters are finicky about escaping.)
    cdx = (
        "https://web.archive.org/cdx/search/cdx"
        "?url=naaim.org/wp-content/uploads/*"
        "&filter=urlkey:.*xlsx.*"
        "&output=json&fl=original,timestamp,statuscode"
        "&collapse=urlkey&limit=200"
    )
    rows = None
    for attempt in range(4):
        try:
            r = requests.get(cdx, headers=UA, timeout=90)
            r.raise_for_status()
            rows = r.json()[1:]  # drop header row
            break
        except Exception as e:
            print(f"[pull_naaim] CDX attempt {attempt + 1} failed ({e})", file=sys.stderr)
            if attempt == 3:
                raise RuntimeError(
                    "CDX unavailable after 4 attempts — the Internet "
                    "Archive may be temporarily offline. Retry later, or "
                    "use the manual-xlsx path below."
                ) from e
            import time

            time.sleep(8)
    rows = [x for x in rows if x[2] == "200" and "USE_Data-since-Inception" in x[0] and x[0].lower().endswith(".xlsx")]
    if not rows:
        raise RuntimeError("CDX returned no archived NAAIM xlsx snapshots")

    def _filedate(original):
        m = re.search(r"(\d{4}-\d{1,2}-\d{1,2})\.xlsx$", original)
        return m.group(1) if m else ""

    rows.sort(key=lambda x: _filedate(x[0]))
    original, ts, _ = rows[-1]
    url = f"https://web.archive.org/web/{ts}id_/{original}"
    print(f"[pull_naaim] fetching archived official xlsx: {original} (snapshot {ts})")
    # Retry with exponential backoff on 429 (Oct 14, 2026: web.archive.org rate-limits)
    import time

    resp = None
    for attempt in range(5):
        resp = requests.get(url, headers=UA, timeout=180)
        if resp.status_code != 429:
            break
        wait = 2**attempt * 10
        try:  # honour the archive's Retry-After when it sends one
            wait = max(wait, min(int(resp.headers.get("Retry-After", 0)), 300))
        except ValueError:
            pass
        print(f"[pull_naaim] 429 rate-limited, waiting {wait}s (attempt {attempt + 1}/5)...")
        time.sleep(wait)
    if resp.status_code == 429:
        # RuntimeError -> clean exit 1 with the MANUAL STEP hint (__main__),
        # not a bare HTTPError traceback.
        raise RuntimeError(
            "[pull_naaim] web.archive.org still rate-limiting (429) after 5 "
            f"attempts for {url}. Retry later, or use the manual xlsx."
        )
    resp.raise_for_status()
    if len(resp.content) < 10000:
        raise RuntimeError(f"archived xlsx too small ({len(resp.content)} bytes) — archive may be corrupt")
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        f.write(resp.content)
        tmp = f.name
    try:
        df = _parse_xlsx(tmp)
    finally:
        os.unlink(tmp)
    return df, f"archive:{original}@{ts}"


def _parse_xlsx(path):
    raw = pd.read_excel(path, header=0)
    cols = {c: str(c).strip().lower() for c in raw.columns}
    date_col = next((c for c, s in cols.items() if s == "date"), None)
    num_col = next((c for c, s in cols.items() if "naaim number" in s), None)
    if date_col is None or num_col is None:
        raise RuntimeError(f"[pull_naaim] unexpected xlsx columns in {path}: {list(raw.columns)}")
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(raw[date_col], errors="coerce"),
            "exposure": pd.to_numeric(raw[num_col], errors="coerce"),
        }
    ).dropna(subset=["date", "exposure"])
    df = df.sort_values("date").drop_duplicates("date", keep="first")
    return df


def _fetch_current_extension():
    """NAAIM Number series from the live official chart embed."""
    r = requests.get(CHART_URL, headers=UA, timeout=60)
    r.raise_for_status()
    m = re.search(r'data-symfony--ux-chartjs--chart-view-value="([^"]+)"', r.text)
    if not m:
        raise RuntimeError("[pull_naaim] chart JSON not found in embed page")
    view = json.loads(html.unescape(m.group(1)))
    labels = view["data"]["labels"]
    ds = next((d for d in view["data"]["datasets"] if d.get("label") == "NAAIM Number"), None)
    if ds is None:
        raise RuntimeError("[pull_naaim] NAAIM Number dataset missing in chart JSON")
    df = (
        pd.DataFrame(
            {
                "date": pd.to_datetime(labels, errors="coerce"),
                "exposure": pd.to_numeric(ds["data"], errors="coerce"),
            }
        )
        .dropna()
        .sort_values("date")
        .drop_duplicates("date", keep="last")
    )
    return df


def verify(df):
    if len(df) < 500:
        raise RuntimeError(f"[pull_naaim] only {len(df)} rows — expected the full since-2006 history (>=500 weeks)")
    bad = df[(df["exposure"] < -250) | (df["exposure"] > 250)]
    if len(bad):
        raise RuntimeError(f"[pull_naaim] {len(bad)} exposure values outside [-250, 250]")
    if df["date"].min() > pd.Timestamp("2007-01-01"):
        raise RuntimeError(f"[pull_naaim] history starts {df['date'].min().date()} — expected 2006")
    print(f"[pull_naaim] verified: {len(df)} weeks, {df['date'].min().date()}..{df['date'].max().date()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_naaim] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    hist, prov = _fetch_history_xlsx()
    print(f"[pull_naaim] history: {len(hist)} weeks {hist['date'].min().date()}..{hist['date'].max().date()} ({prov})")

    try:
        cur = _fetch_current_extension()
        overlap = pd.merge(hist, cur, on="date", suffixes=("_h", "_c"))
        if len(overlap):
            maxdiff = (overlap["exposure_h"] - overlap["exposure_c"]).abs().max()
            print(f"[pull_naaim] overlap check: {len(overlap)} weeks, max abs diff {maxdiff:.4f}")
            if maxdiff > 0.01:
                print(
                    "[pull_naaim] WARNING: live series disagrees with history — keeping history values on overlap",
                    file=sys.stderr,
                )
        extra = cur[~cur["date"].isin(hist["date"])]
        print(
            f"[pull_naaim] live extension: {len(extra)} new weeks, "
            f"latest {extra['date'].max().date() if len(extra) else 'n/a'}"
        )
        df = pd.concat([hist, extra], ignore_index=True)
    except Exception as e:
        print(f"[pull_naaim] live extension failed ({e}) — using history only", file=sys.stderr)
        df = hist

    df = df.sort_values("date").drop_duplicates("date", keep="first")
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    verify(df.assign(date=pd.to_datetime(df["date"])))
    from atomic_io import atomic_write_csv

    atomic_write_csv(df, OUT, index=False)
    print(f"[pull_naaim] wrote {OUT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        print(
            "MANUAL STEP: download the current "
            "'USE_Data-since-Inception_YYYY-MM-DD.xlsx' from "
            "https://www.naaim.org/programs/naaim-exposure-index/ "
            "(or an archived copy), save it as "
            "data/naaim_exposure_manual.xlsx, then re-run "
            "python3 data/pull_naaim.py. Never invent values.",
            file=sys.stderr,
        )
        sys.exit(1)

#!/usr/bin/env python3
"""Download the FRED-MD monthly macro panel and write data/fredmd_current.csv.

Consumer: strategy_consensus_canary._load_panel(), which reads the file with
    pd.read_csv(FREDMD_PANEL, index_col=0, skiprows=[1])
    p.index = pd.to_datetime(p.index).to_period("M")
so the CSV must keep FRED-MD's native layout: first column = date index,
SECOND ROW = series descriptions (skipped on load), remaining rows = data.

The 14 required series are NOT hardcoded here: they are parsed (via ast,
read-only, no import) from the SID dict in strategy_consensus_canary.py, so
the builder can never drift from the consumer.

Source cascade (first success wins):
  1. FRED-MD 2024-07 vintage:
     https://files.stlouisfed.org/files/htdocs/fred-md/monthly/2024-07.csv
     (matches the "frozen panel (1959-2024-07)" the strategy docstring
     describes — a true vintage: values as known in July 2024, no later
     revisions leaking in).
  2. FRED-MD current.csv from the same directory (latest vintage). DATA-VINTAGE
     CAVEAT: current.csv embeds all revisions published after 2024-07, so
     results built on it are NOT a pure frozen-vintage replication. This is
     the same class of caveat as the growthcycle real-time-data issue: using
     revised macro data can overstate (or understate) what was knowable at
     each signal date. Prefer the 2024-07 vintage whenever reachable.
  3. Per-series pulls from fred.stlouisfed.org/graph/fredgraph.csv (no API
     key needed; verified reachable). Same DATA-VINTAGE CAVEAT as (2):
     FRED serves revised current values, not the frozen 2024-07 vintage.
  4. Loud failure: RuntimeError naming the manual step
     (download the vintage in a browser, save as data/fredmd_current.csv).
     The builder never silently substitutes a different data source.

No credentials or API keys: FRED-MD is public.

Usage:
    python3 data/pull_fredmd.py            # no-op if data/fredmd_current.csv exists
    python3 data/pull_fredmd.py --force    # rebuild even if the file exists

Idempotent: an existing non-empty data/fredmd_current.csv is left untouched
unless --force is passed.
"""

import argparse
import ast
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "fredmd_current.csv")
STRATEGY = os.path.join(REPO, "strategy_consensus_canary.py")

BASE = "https://files.stlouisfed.org/files/htdocs/fred-md/monthly/"
CANDIDATES = [
    ("2024-07 vintage (frozen panel)", BASE + "2024-07.csv"),
    ("current vintage", BASE + "current.csv"),
]
# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def read_sid_series(strategy_path=STRATEGY):
    """Parse the SID dict out of strategy_consensus_canary.py (read-only).

    Uses ast so the strategy module is never imported (importing it would
    trigger ensure_cache -> this builder -> infinite regress when the file
    is missing).
    """
    src = open(strategy_path).read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "SID" in names:
                sid = ast.literal_eval(node.value)
                return sorted(set(sid.values()))
    raise RuntimeError(f"SID dict not found in {strategy_path}")


def fetch(url, timeout=60):
    """Return response text for url; raise RuntimeError with a clear cause."""
    req = urllib.request.Request(url)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace"), r.status
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e


def parse_fredmd(text):
    """Split a FRED-MD CSV into (header, descriptions, data_lines)."""
    lines = text.splitlines()
    if len(lines) < 3:
        raise RuntimeError("FRED-MD file too short to parse")
    return lines[0], lines[1], lines[2:]


def build_panel(text, want, source_label):
    """Return (csv_text, first_date, last_date, n_rows) for the wanted series."""

    header, desc_row, data_lines = parse_fredmd(text)
    cols = [c.strip() for c in header.split(",")]
    descs = [c.strip() for c in desc_row.split(",")]
    if cols[0].lower() not in ("sasdate", "date"):
        raise RuntimeError(f"unexpected first column {cols[0]!r} in {source_label}")
    missing = [s for s in want if s not in cols]
    if missing:
        raise RuntimeError(f"{source_label} lacks series: {missing}")
    keep = [0] + [cols.index(s) for s in want]
    desc_map = dict(zip(cols, descs, strict=False))
    out_lines = [
        ",".join([cols[0]] + want),
        ",".join([desc_map.get(cols[0], "")] + [desc_map.get(s, "") for s in want]),
    ]
    first = last = None
    n = 0
    for ln in data_lines:
        if not ln.strip():
            continue
        cells = ln.split(",")
        row = [cells[i] if i < len(cells) else "" for i in keep]
        if not row[0].strip():
            continue
        out_lines.append(",".join(row))
        first = first or row[0]
        last = row[0]
        n += 1
    if n == 0:
        raise RuntimeError(f"{source_label}: no data rows parsed")
    return "\n".join(out_lines) + "\n", first, last, n


# FRED-MD "x"-suffixed IDs have no native FRED series; map to the native
# counterpart for the fredgraph fallback. Panel columns keep the FRED-MD
# names so the consumer's SID dict still matches.
# Coverage note: DGORDER starts 1992-02 (FRED-MD's AMDMNOx is spliced back to
# 1959); the strategy's validation window (2000-01 -> 2024-07) is unaffected.
FREDGRAPH_ID_MAP = {
    "AMDMNOx": "DGORDER",  # new orders, durable goods
    "CLAIMSx": "ICSA",  # initial unemployment claims
    "CMRMTSPLx": "CMRMTSPL",  # real manufacturing & trade sales
}


def build_panel_fredgraph(want):
    """Per-series fredgraph.csv pulls (no API key). Returns (csv_text, first, last, n).

    FRED serves revised current values here, not the frozen 2024-07 vintage —
    same data-vintage caveat as the current.csv cascade step.
    """
    from io import StringIO

    import pandas as pd

    series_data = {}
    for s in want:
        native = FREDGRAPH_ID_MAP.get(s, s)
        text, _ = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={native}")
        df = pd.read_csv(StringIO(text))
        # Real format: observation_date,<SERIES_ID> ("." = missing).
        # Resample to monthly (last obs of month = FRED-MD convention) since
        # sources mix frequencies (ICSA is weekly, the rest monthly).
        date_col, val_col = df.columns[0], df.columns[1]
        df[date_col] = pd.to_datetime(df[date_col])
        df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
        df = df.dropna(subset=[val_col]).sort_values(date_col)
        df["ym"] = df[date_col].dt.strftime("%Y-%m-01")
        m = df.groupby("ym")[val_col].last()
        if m.empty:
            raise RuntimeError(f"fredgraph:{s}: no usable observations")
        series_data[s] = {d: repr(float(v)) for d, v in m.items()}
    dates = sorted(set().union(*[set(d) for d in series_data.values()]))
    out_lines = [
        ",".join(["sasdate"] + want),
        ",".join([""] + want),  # description row (consumer skips it)
    ]
    for d in dates:
        out_lines.append(",".join([d] + [series_data[s].get(d, "") for s in want]))
    return "\n".join(out_lines) + "\n", dates[0], dates[-1], len(dates)


def verify(path, want):
    """Load with the exact _load_panel() read pattern and check the panel."""
    import pandas as pd

    p = pd.read_csv(path, index_col=0, skiprows=[1])
    p.index = pd.to_datetime(p.index).to_period("M")
    missing_cols = [s for s in want if s not in p.columns]
    print(f"[verify] rows={len(p)} range={p.index.min()}..{p.index.max()}")
    if missing_cols:
        raise RuntimeError(f"[verify] missing columns: {missing_cols}")
    bad = []
    for s in want:
        col = pd.to_numeric(p[s], errors="coerce")
        miss = col.isna().mean()
        flag = ""
        if col.isna().all():
            flag = "ALL-NaN"
            bad.append(s)
        elif miss > 0.05:
            flag = f"{miss:.1%} missing"
        print(f"[verify]   {s:10s} missing={miss:.2%}{('  <-- ' + flag) if flag else ''}")
    if bad:
        raise RuntimeError(f"[verify] all-NaN columns: {bad}")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_fredmd] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    want = read_sid_series()
    print(f"[pull_fredmd] need {len(want)} series: {', '.join(want)}")

    errors = []
    for label, url in CANDIDATES:
        print(f"[pull_fredmd] trying {label}: {url}")
        try:
            text, status = fetch(url)
        except RuntimeError as e:
            print(f"[pull_fredmd]   failed: {e}")
            errors.append(f"{label}: {e}")
            continue
        try:
            csv_text, first, last, n = build_panel(text, want, label)
        except RuntimeError as e:
            print(f"[pull_fredmd]   parse failed: {e}")
            errors.append(f"{label}: {e}")
            continue
        with open(OUT, "w") as f:
            f.write(csv_text)
        print(f"[pull_fredmd] wrote {OUT} ({n} rows, {first}..{last}) from {label}")
        if "current" in label:
            print(
                "[pull_fredmd] CAVEAT: built from current.csv (latest vintage), NOT "
                "the frozen 2024-07 vintage — revised macro values leak in; see docstring."
            )
        verify(OUT, want)
        print("[pull_fredmd] verification passed.")
        return 0

    # Cascade step 3: per-series fredgraph.csv (no API key; revised values).
    print("[pull_fredmd] trying per-series fredgraph.csv pulls (no API key)")
    try:
        csv_text, first, last, n = build_panel_fredgraph(want)
    except RuntimeError as e:
        errors.append(f"fredgraph per-series: {e}")
    else:
        with open(OUT, "w") as f:
            f.write(csv_text)
        print(f"[pull_fredmd] wrote {OUT} ({n} rows, {first}..{last}) from fredgraph per-series pulls")
        print(
            "[pull_fredmd] CAVEAT: per-series pulls serve REVISED current "
            "values, NOT the frozen 2024-07 vintage — revised macro values "
            "leak in; see docstring."
        )
        verify(OUT, want)
        print("[pull_fredmd] verification passed.")
        return 0

    raise RuntimeError(
        "[pull_fredmd] all FRED-MD sources failed:\n  - "
        + "\n  - ".join(errors)
        + "\nManual step: download the 2024-07 vintage (or current.csv) from\n"
        "  https://files.stlouisfed.org/files/htdocs/fred-md/monthly/\n"
        f"in a browser and save it (FRED-MD layout: date col + description row) as\n  {OUT}\n"
        "then re-run the strategy."
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

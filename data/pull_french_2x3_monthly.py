#!/usr/bin/env python3
"""Build the Ken French MONTHLY 6-portfolio (2x3 size/B-M) panel used by
sandbox_strategy_qlambda.py (El Khatib & Mukhamedova 2026):

    data/french_6port_2x3_monthly.parquet

Source (Ken French data library, no credentials, public):
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/6_Portfolios_2x3_CSV.zip

Format contract (must stay format-identical to the current file):
  - Index: DatetimeIndex named "Date", datetime64[ns], no freq, sorted,
    month-END labels (French publishes YYYYMM; we map to month end).
  - Columns: ["SMALL LoBM", "ME1 BM2", "SMALL HiBM",
              "BIG LoBM", "ME2 BM2", "BIG HiBM"]
  - Values in DECIMAL (French publishes percent; we divide by 100).
  - French missing-data sentinels (-99.99 / -999) become NaN.
  - RF is NOT duplicated here; read it from french_ff5_monthly.parquet.

DATA-VINTAGE CAVEAT: French revises history when the CRSP database is
rebuilt, so a rebuild on a later date can differ slightly from the current
file on early months. Per the repo's data-freshness rule we update-and-append
(new months only) rather than rewriting history.

Run directly: python3 data/pull_french_2x3_monthly.py [--force]
"""

import argparse
import io
import os
import tempfile
import zipfile

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "french_6port_2x3_monthly.parquet")
URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/6_Portfolios_2x3_CSV.zip"
EXPECTED = ["SMALL LoBM", "ME1 BM2", "SMALL HiBM", "BIG LoBM", "ME2 BM2", "BIG HiBM"]


def _fetch(url):
    print(f"[pull_french_2x3_monthly] downloading {url.split('/')[-1]} ...", flush=True)
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    return r.content


def _parse(zip_bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        text = z.read(name).decode("utf-8", errors="replace")
    lines = [l.replace("\r", "") for l in text.splitlines()]
    hdr = next(i for i, l in enumerate(lines) if all(c in l for c in ("LoBM", "BM2", "HiBM")))
    cols = [c.strip() for c in lines[hdr].split(",") if c.strip()]
    if cols != EXPECTED:
        raise RuntimeError(f"Unexpected 2x3 header {cols!r}; builder contract broken.")
    rows = []
    for l in lines[hdr + 1 :]:
        if not l.strip() or not l[:6].strip().isdigit():
            break  # French files end with blank line + copyright
        parts = l.split(",")
        yyyymm = parts[0].strip()
        dt = pd.Period(yyyymm, freq="M").to_timestamp(how="end")
        vals = [float(x) for x in parts[1 : 1 + len(cols)]]
        rows.append((dt, vals))
    df = pd.DataFrame([r[1] for r in rows], index=pd.DatetimeIndex([r[0] for r in rows]), columns=cols)
    df = df.replace([-99.99, -999.0, -99.9], float("nan")) / 100.0
    df.index.name = "Date"
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index = df.index.as_unit("ns")
    return df


def _atomic_write(df, path):
    fd, tmp = tempfile.mkstemp(dir=HERE, suffix=".tmp")
    os.close(fd)
    df.to_parquet(tmp)
    os.replace(tmp, path)


def main(force=False):
    if os.path.exists(OUT) and not force:
        cur = pd.read_parquet(OUT)
        cur.index = pd.to_datetime(cur.index).as_unit("ns")
        print(
            f"[pull_french_2x3_monthly] cache exists "
            f"({cur.index[0].date()} -> {cur.index[-1].date()}, "
            f"{len(cur)} months); appending new months only.",
            flush=True,
        )
        fresh = _parse(_fetch(URL))
        new = fresh[fresh.index > cur.index[-1]]
        if new.empty:
            print("[pull_french_2x3_monthly] no new months; nothing to do.", flush=True)
            return
        _atomic_write(pd.concat([cur, new]).sort_index(), OUT)
        print(f"[pull_french_2x3_monthly] appended {len(new)} months -> {new.index[-1].date()}", flush=True)
        return
    df = _parse(_fetch(URL))
    _atomic_write(df, OUT)
    print(
        f"[pull_french_2x3_monthly] wrote {len(df)} months ({df.index[0].date()} -> {df.index[-1].date()})", flush=True
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(force=ap.parse_args().force)

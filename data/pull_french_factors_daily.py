#!/usr/bin/env python3
"""Build the Ken French DAILY factor panels used by strategy_schwarzvol.py:

    data/french_ff5_daily.parquet   (Mkt-RF, SMB, HML, RMW, CMA, RF)
    data/french_mom_daily.parquet   (Mom)

Sources (Ken French data library, no credentials, public):
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip
    https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip

Format contract (must stay format-identical to the current files):
  - Index: DatetimeIndex named "Date", datetime64[ns], no freq, sorted.
  - Values in DECIMAL (French publishes percent; we divide by 100).
  - FF5: columns [Mkt-RF, SMB, HML, RMW, CMA, RF], 1963-07-01 -> latest.
  - Mom: column [Mom], 1926-11-03 -> latest.
  - French's missing-data sentinels (-99.99 / -999) become NaN.

DATA-VINTAGE CAVEAT: French revises history when the CRSP database is
rebuilt, so a rebuild on a later date can differ slightly from the current
file on early months. Backtests over the full window are therefore not
frozen replications.

Run directly: python3 data/pull_french_factors_daily.py [--force]
"""

import argparse
import io
import os
import sys
import zipfile

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_FF5 = os.path.join(HERE, "french_ff5_daily.parquet")
OUT_MOM = os.path.join(HERE, "french_mom_daily.parquet")

URL_FF5 = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"
URL_MOM = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip"


def _fetch(url):
    print(f"[pull_french_factors_daily] downloading {url.split('/')[-1]} ...", flush=True)
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    return r.content


def _read_first_csv(zip_bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        return z.read(name).decode("utf-8", errors="replace")


def _parse_daily_factor_csv(text, expected_cols, tag):
    """Parse a French daily factor CSV into a decimal DataFrame."""
    lines = [l.replace("\r", "") for l in text.splitlines()]
    hdr = next(i for i, l in enumerate(lines) if all(c in l for c in expected_cols))
    cols = [c.strip() for c in lines[hdr].split(",") if c.strip()]
    rows = []
    for l in lines[hdr + 1 :]:
        if not l.strip() or not l[:8].strip().isdigit():
            continue
        parts = l.split(",")
        dt = pd.to_datetime(parts[0].strip(), format="%Y%m%d")
        vals = [float(x) for x in parts[1 : 1 + len(cols)]]
        rows.append((dt, vals))
    idx = pd.DatetimeIndex([r[0] for r in rows])
    df = pd.DataFrame([r[1] for r in rows], index=idx, columns=cols)
    df = df[expected_cols]
    # French missing-data sentinels -> NaN; percent -> decimal.
    df = df.replace([-99.99, -999.0, -99.9], float("nan")) / 100.0
    df.index.name = "Date"
    df.sort_index(inplace=True)
    df = df[~df.index.duplicated(keep="last")]
    print(f"[pull_french_factors_daily] {tag}: {df.shape}, {df.index[0].date()} -> {df.index[-1].date()}", flush=True)
    return df


def _vintage_note(text):
    for l in text.splitlines()[:6]:
        if "CRSP" in l and "database" in l:
            print(f"[pull_french_factors_daily] vintage: {l.strip()[:100]}", flush=True)
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the outputs exist")
    args = ap.parse_args()

    have = (
        os.path.exists(OUT_FF5)
        and os.path.getsize(OUT_FF5) > 0
        and os.path.exists(OUT_MOM)
        and os.path.getsize(OUT_MOM) > 0
    )
    if have and not args.force:
        print("[pull_french_factors_daily] outputs exist; nothing to do. Use --force to rebuild.")
        return 0

    ff5_text = _read_first_csv(_fetch(URL_FF5))
    _vintage_note(ff5_text)
    ff5 = _parse_daily_factor_csv(ff5_text, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"], "FF5")

    mom_text = _read_first_csv(_fetch(URL_MOM))
    mom = _parse_daily_factor_csv(mom_text, ["Mom"], "Mom")

    for df, out in ((ff5, OUT_FF5), (mom, OUT_MOM)):
        tmp = out + ".tmp"
        df.to_parquet(tmp)
        os.replace(tmp, out)
        print(f"[pull_french_factors_daily] wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

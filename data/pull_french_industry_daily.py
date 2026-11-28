#!/usr/bin/env python3
"""Download Kenneth French daily 30/48-industry portfolios + daily risk-free rate.

Outputs (next to this script):
  - french_30_industry_vw_daily.parquet  (daily % returns, value-weighted)
  - french_30_industry_ew_daily.parquet  (daily % returns, equal-weighted)
  - french_48_industry_vw_daily.parquet  (daily % returns, value-weighted)
  - french_48_industry_ew_daily.parquet  (daily % returns, equal-weighted)
  - french_rf_daily.parquet              (daily RF % from FF daily factors)
  - french_mkt_rf_daily.parquet           (daily Mkt-RF % from FF daily factors)

Sources:
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/30_Industry_Portfolios_daily_CSV.zip
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/48_Industry_Portfolios_daily_CSV.zip
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip

Missing values (-99.99 / -999) are kept as-is in the raw cache; strategies
replace them with NaN. Returns are in PERCENT (divide by 100 for decimals).
"""

import io
import os
import zipfile

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))

IND30_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/30_Industry_Portfolios_daily_CSV.zip"
IND_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/48_Industry_Portfolios_daily_CSV.zip"
FF_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"


def _fetch(url):
    print(f"  downloading {url.split('/')[-1]} ...", flush=True)
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    return r.content


def _parse_industry_sections(text):
    """Split the raw CSV text into (vw_df, ew_df) of daily % returns."""
    lines = text.splitlines()
    vw_start = next(i for i, l in enumerate(lines) if "Average Value Weighted Returns -- Daily" in l)
    ew_start = next(i for i, l in enumerate(lines) if "Average Equal Weighted Returns -- Daily" in l)
    header = [c.strip() for c in lines[vw_start + 1].split(",")][1:]

    def _block(a, b):
        rows = []
        for l in lines[a:b]:
            if not l.strip() or not l[:8].strip().isdigit():
                continue
            parts = l.split(",")
            dt = pd.to_datetime(parts[0].strip(), format="%Y%m%d")
            vals = [float(x) for x in parts[1 : 1 + len(header)]]
            rows.append((dt, vals))
        idx = [r[0] for r in rows]
        return pd.DataFrame([r[1] for r in rows], index=idx, columns=header)

    vw = _block(vw_start + 2, ew_start)
    ew = _block(ew_start + 2, len(lines))
    for df in (vw, ew):
        df.index.name = "date"
        df.sort_index(inplace=True)
    return vw, ew


def _parse_ff_rf(text):
    lines = [l.replace("\r", "") for l in text.splitlines()]
    hdr = next(i for i, l in enumerate(lines) if "Mkt-RF" in l and "SMB" in l)
    cols = [c.strip() for c in lines[hdr].split(",") if c.strip()]
    rows = []
    for l in lines[hdr + 1 :]:
        if not l.strip() or not l[:8].strip().isdigit():
            continue
        parts = l.split(",")
        dt = pd.to_datetime(parts[0].strip(), format="%Y%m%d")
        vals = [float(x) for x in parts[1 : 1 + len(cols)]]
        rows.append((dt, vals))
    idx = [r[0] for r in rows]
    df = pd.DataFrame([r[1] for r in rows], index=idx, columns=cols)
    df.index.name = "date"
    df.sort_index(inplace=True)
    return df[["Mkt-RF", "RF"]]


def main():
    ind_zip = _fetch(IND_URL)
    with zipfile.ZipFile(io.BytesIO(ind_zip)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        ind_text = z.read(name).decode("utf-8", errors="replace")
    vw, ew = _parse_industry_sections(ind_text)

    ind30_zip = _fetch(IND30_URL)
    with zipfile.ZipFile(io.BytesIO(ind30_zip)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        ind30_text = z.read(name).decode("utf-8", errors="replace")
    vw30, ew30 = _parse_industry_sections(ind30_text)

    ff_zip = _fetch(FF_URL)
    with zipfile.ZipFile(io.BytesIO(ff_zip)) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        ff_text = z.read(name).decode("utf-8", errors="replace")
    ff = _parse_ff_rf(ff_text)
    mkt_rf = ff[["Mkt-RF"]]
    rf = ff[["RF"]]

    out_vw30 = os.path.join(HERE, "french_30_industry_vw_daily.parquet")
    out_ew30 = os.path.join(HERE, "french_30_industry_ew_daily.parquet")
    out_vw = os.path.join(HERE, "french_48_industry_vw_daily.parquet")
    out_ew = os.path.join(HERE, "french_48_industry_ew_daily.parquet")
    out_rf = os.path.join(HERE, "french_rf_daily.parquet")
    out_mkt_rf = os.path.join(HERE, "french_mkt_rf_daily.parquet")
    if vw.empty or ew.empty or vw30.empty or ew30.empty or rf.empty:
        raise SystemExit("[pull_french_industry_daily] empty panel(s); not writing cache.")
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(vw30, out_vw30)
    atomic_write_parquet(ew30, out_ew30)
    atomic_write_parquet(vw, out_vw)
    atomic_write_parquet(ew, out_ew)
    atomic_write_parquet(rf, out_rf)
    atomic_write_parquet(mkt_rf, out_mkt_rf)
    print(f"wrote {out_vw30} {vw30.shape} {vw30.index[0].date()}->{vw30.index[-1].date()}")
    print(f"wrote {out_ew30} {ew30.shape} {ew30.index[0].date()}->{ew30.index[-1].date()}")
    print(f"wrote {out_vw} {vw.shape} {vw.index[0].date()}->{vw.index[-1].date()}")
    print(f"wrote {out_ew} {ew.shape} {ew.index[0].date()}->{ew.index[-1].date()}")
    print(f"wrote {out_rf} {rf.shape} {rf.index[0].date()}->{rf.index[-1].date()}")
    print(f"wrote {out_mkt_rf} {mkt_rf.shape} {mkt_rf.index[0].date()}->{mkt_rf.index[-1].date()}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build data/brodt_factors.parquet — 10-factor panel for Brodt (2025)
macro regime-based factor timing.

Sources:
  - French Data Library (percent units -> decimal):
      F-F_Research_Data_5_Factors_2x3      -> Mkt-RF, SMB, HML, RMW, CMA
      F-F_Momentum_Factor                  -> Mom
      F-F_ST_Reversal_Factor               -> ST_Rev
    Reuses the repo's registered French caches (french_ff5_monthly,
    french_mom_monthly) and downloads the ST-reversal file directly.
  - AQR Data Library (decimal units, USA column):
      Betting-Against-Beta-Equity-Factors-Monthly.xlsx -> BAB
      Quality-Minus-Junk-Factors-Monthly.xlsx          -> QMJ
      Time-Series-Momentum-Factors-Monthly.xlsx        -> TSMOM

Output: parquet, DECIMAL monthly returns, month-start DatetimeIndex,
columns [Mkt-RF, SMB, HML, RMW, CMA, Mom, ST_Rev, BAB, QMJ, TSMOM],
sample from 1963-07 (French FF5 start) to latest. French sentinels
(-99.99/-999) masked to NaN.

Requires: internet. No credentials.

Usage:
    python3 data/pull_brodt_factors.py            # no-op if cache exists
    python3 data/pull_brodt_factors.py --force    # rebuild even if present
"""

import argparse
import io
import os
import sys
import urllib.request
import zipfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "brodt_factors.parquet")

FRENCH_FTP = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
STR_URL = FRENCH_FTP + "F-F_ST_Reversal_Factor_CSV.zip"
STR_MEMBER = "F-F_ST_Reversal_Factor.csv"

AQR = "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/"
AQR_URLS = {
    "BAB": AQR + "Betting-Against-Beta-Equity-Factors-Monthly.xlsx",
    "QMJ": AQR + "Quality-Minus-Junk-Factors-Monthly.xlsx",
    "TSMOM": AQR + "Time-Series-Momentum-Factors-Monthly.xlsx",
}
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def _parse_french_csv(text, expected):
    """Parse a French monthly CSV section into a percent-unit DataFrame."""
    lines = [ln for ln in text.replace("\r\n", "\n").split("\n")]
    # find header row
    hdr = None
    for i, ln in enumerate(lines):
        cells = [c.strip() for c in ln.split(",")]
        if cells and cells[0].lower() in ("", "date") or "mkt" in cells[0].lower():
            pass
        if len(cells) > 1 and any(
            c.replace("-", "").replace(" ", "") in ("MktRF", "Mkt-RF", "ST_Rev", "Mom", "STRev")
            or c.strip() in ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "Mom", "ST_Rev")
            for c in cells
        ):
            hdr = i
            break
    if hdr is None:
        raise RuntimeError("header row not found in French CSV")
    cols = [c.strip() for c in lines[hdr].split(",")]
    rows = []
    for ln in lines[hdr + 1 :]:
        if not ln.strip():
            break
        cells = [c.strip() for c in ln.split(",")]
        if len(cells) < len(cols) or not cells[0].isdigit():
            break
        rows.append(cells)
    df = pd.DataFrame(rows, columns=cols)
    df = df.rename(columns={df.columns[0]: "Date"})
    df["Date"] = pd.to_datetime(df["Date"], format="%Y%m")
    df = df.set_index("Date").sort_index()
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[[c for c in expected if c in df.columns]]


def _fetch_st_rev():
    req = urllib.request.Request(STR_URL, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        text = z.read(STR_MEMBER).decode("utf-8", errors="replace")
    df = _parse_french_csv(text, ["ST_Rev"])
    s = df["ST_Rev"] / 100.0
    s = s.mask(s.abs() > 1.0)  # sentinel guard
    s.name = "ST_Rev"
    return s


def _fetch_aqr(name):
    req = urllib.request.Request(AQR_URLS[name], headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read()
    if name == "TSMOM":
        df = pd.read_excel(io.BytesIO(raw), sheet_name="TSMOM Factors", header=17)
        date_col, val_col = df.columns[0], "TSMOM"
        if val_col not in df.columns:
            val_col = df.columns[1]
        out = df[[date_col, val_col]].copy()
        out.columns = ["date", name]
    else:
        sheet = "BAB Factors" if name == "BAB" else "QMJ Factors"
        df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, header=18)
        if "DATE" not in df.columns or "USA" not in df.columns:
            raise RuntimeError(f"{name}: unexpected AQR columns {list(df.columns)[:8]}")
        out = df[["DATE", "USA"]].copy()
        out.columns = ["date", name]
    out["date"] = pd.to_datetime(out["date"], format="mixed", dayfirst=False)
    out[name] = pd.to_numeric(out[name], errors="coerce")
    out = out.dropna().set_index("date").sort_index()
    out.index = out.index.to_period("M").to_timestamp()
    s = out[name]
    if s.abs().mean() < 1:  # AQR ships decimals
        pass
    else:
        s = s / 100.0
    return s


def build(force=False):
    if not force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_brodt_factors] {OUT} exists; nothing to do.")
        return OUT
    sys.path.insert(0, HERE)
    from ensure_cache import ensure_cache

    print("[pull_brodt_factors] loading French FF5 + Mom caches ...")
    ff5 = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet")) / 100.0
    mom = pd.read_parquet(ensure_cache("french_mom_monthly.parquet")) / 100.0
    panel = pd.DataFrame(index=ff5.index)
    for c in ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]:
        panel[c] = ff5[c]
    panel["Mom"] = mom["Mom"]

    print("[pull_brodt_factors] downloading French ST reversal ...")
    panel["ST_Rev"] = _fetch_st_rev()

    for name in ["BAB", "QMJ", "TSMOM"]:
        print(f"[pull_brodt_factors] downloading AQR {name} ...")
        panel[name] = _fetch_aqr(name)

    panel = panel.mask(panel.abs() > 1.0)  # sentinel guard
    panel = panel.sort_index()
    panel = panel[panel.index >= pd.Timestamp("1963-07-01")]
    panel.index.name = "Date"
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(panel, OUT)
    print(f"[pull_brodt_factors] wrote {OUT}: {panel.shape}, {panel.index[0].date()} -> {panel.index[-1].date()}")
    for c in panel.columns:
        print(
            f"    {c}: {panel[c].notna().sum()} months "
            f"({panel[c].first_valid_index().date()} -> "
            f"{panel[c].last_valid_index().date()})"
        )
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    build(force=args.force)

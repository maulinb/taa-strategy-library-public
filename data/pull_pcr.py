#!/usr/bin/env python3
"""Builder: CBOE put/call ratio daily cache (free, no login).

Downloads the free CBOE historical put/call CSVs, stitches the archive
vintages with the current series, and writes:
  data/pcr.csv         — TOTAL exchange volume P/C ratio, 1995-09-27 -> 2019-10-04
  data/pcr_equity.csv  — EQUITY-only volume P/C ratio,     2003-10-17 -> 2019-10-04

Source (verified 2026-10-11, no login/paywall on these links):
  https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/totalpc.csv
  https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/totalpcarchive.csv
  https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/pcratioarchive.csv
  https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/equitypc.csv
  https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/equitypcarchive.csv

Stitch rule: the main (non-archive) file takes precedence wherever it has
coverage (2006-11-01 onward); archive rows extend the series backward only.
Overlap 2006-11-01..2012-06-07 differs by mean ~0.01 (volume revisions).

KNOWN LIMITS (do not silently work around):
  - Series END at 2019-10-04. CBOE paywalls post-2019 history (DataShop).
    Yahoo does NOT carry ^CPC (verified 2026-10-11: chart API "Not Found").
    To extend past 2019: manual top-up from
    https://www.cboe.com/us/options/market_statistics/daily/ (TOTAL PUT/CALL RATIO)
    or a paid CBOE DataShop pull.
  - 2012-06-11 equity DEFINITION CHANGE: equity volume excludes exchange-traded
    products from that date (per CBOE disclaimer). Pre/post-2012 equity levels
    are not strictly comparable.

Usage:
    python3 data/pull_pcr.py          # no-op if outputs exist and are populated
    python3 data/pull_pcr.py --force  # re-download and rebuild
"""

import argparse
import io
import os
import sys
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_TOTAL = os.path.join(HERE, "pcr.csv")
OUT_EQUITY = os.path.join(HERE, "pcr_equity.csv")

CDN = "https://cdn.cboe.com/resources/options/volume_and_call_put_ratios"
URLS = {
    "total_main": f"{CDN}/totalpc.csv",
    "total_arch": f"{CDN}/totalpcarchive.csv",
    "total_arch95": f"{CDN}/pcratioarchive.csv",
    "equity_main": f"{CDN}/equitypc.csv",
    "equity_arch": f"{CDN}/equitypcarchive.csv",
}

HDR_TOTAL = """# CBOE Put/Call Ratio — TOTAL exchange volume P/C ratio, daily
# ================================================================
# Built by data/pull_pcr.py from free CBOE historical CSVs (no login), verified 2026-10-11.
# Stitch: main file takes precedence from 2006-11-01; archive rows extend backward only.
# CAVEATS: (1) series ENDS 2019-10-04 — CBOE paywalls post-2019 history (DataShop);
# (2) post-May-2012 volume is preliminary (not cleared) per CBOE disclaimer;
# (3) loader in strategy_sentiment_canary.py reads date,pcr with comment="#".
# Manual top-up past 2019: https://www.cboe.com/us/options/market_statistics/daily/ (TOTAL PUT/CALL RATIO).
"""

HDR_EQUITY = """# CBOE Put/Call Ratio — EQUITY-ONLY volume P/C ratio, daily
# =============================================================
# Built by data/pull_pcr.py from free CBOE historical CSVs (no login), verified 2026-10-11.
# Stitch: main file takes precedence from 2006-11-01; archive rows extend backward only.
# CAVEATS: (1) series ENDS 2019-10-04 — post-2019 history is CBOE-paywalled (DataShop);
# (2) DEFINITION CHANGE: as of 2012-06-11 equity volume EXCLUDES exchange-traded
# products (per CBOE disclaimer) — pre/post-2012 levels are not strictly comparable;
# (3) for Scheler (2022) put/call contrarian: Fear = PCR > 1.0, Greed = PCR < 0.4.
"""


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"[pull_pcr] could not decode {url}")


def _parse_main(text):
    lines = text.splitlines()
    hdr = next(i for i, l in enumerate(lines) if l.startswith("DATE,"))
    df = pd.read_csv(io.StringIO("\n".join(lines[hdr:])))
    df["DATE"] = pd.to_datetime(df["DATE"])
    rcol = [c for c in df.columns if "P/C" in c][0]
    return df.sort_values("DATE")[["DATE", rcol]].rename(columns={rcol: "PCR"})


def _parse_arch(text):
    lines = [l for l in text.splitlines() if l.strip()]
    # archive layout: disclaimer, title row, header row, data rows
    df = pd.read_csv(io.StringIO("\n".join(lines[2:])))
    df.columns = [c.strip() for c in df.columns]
    dcol = [c for c in df.columns if "date" in c.lower()][0]
    rcol = [c for c in df.columns if "p/c" in c.lower()][0]
    df[dcol] = pd.to_datetime(df[dcol])
    return df.dropna(subset=[dcol]).sort_values(dcol)[[dcol, rcol]].rename(columns={dcol: "DATE", rcol: "PCR"})


def _stitch(main, arch, cutoff="2006-11-01"):
    out = pd.concat([arch[arch.DATE < cutoff], main[main.DATE >= cutoff]])
    return out.drop_duplicates("DATE").sort_values("DATE").reset_index(drop=True)


def _write(df, path, header):
    out = df.rename(columns={"DATE": "date", "PCR": "pcr"}).copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out["pcr"] = out["pcr"].round(4)
    from atomic_io import atomic_write_preamble_csv

    atomic_write_preamble_csv(out, path, header, index=False)


def _populated(path, minimum=30):
    if not (os.path.exists(path) and os.path.getsize(path) > 0):
        return False
    try:
        df = pd.read_csv(path, comment="#")
        return len(df.dropna()) >= minimum
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if _populated(OUT_TOTAL) and _populated(OUT_EQUITY) and not args.force:
        print("[pull_pcr] pcr.csv + pcr_equity.csv populated; nothing to do. Use --force to rebuild.")
        return 0

    try:
        total_main = _parse_main(_fetch(URLS["total_main"]))
        total_arch = _parse_arch(_fetch(URLS["total_arch"]))
        total_95 = _parse_arch(_fetch(URLS["total_arch95"]))
        equity_main = _parse_main(_fetch(URLS["equity_main"]))
        equity_arch = _parse_arch(_fetch(URLS["equity_arch"]))
    except Exception as e:
        raise RuntimeError(
            "[pull_pcr] CBOE download failed — manual step required:\n"
            "  1. Go to https://www.cboe.com/us/options/market_statistics/daily/\n"
            "  2. Record the TOTAL put/call volume ratio for each trading day.\n"
            "  3. Append rows to data/pcr.csv in date,pcr format (date = YYYY-MM-DD).\n"
            f"Underlying error: {e}"
        ) from e

    total = (
        pd.concat(
            [
                total_95[total_95.DATE <= "2003-12-31"],
                total_arch[(total_arch.DATE > "2003-12-31") & (total_arch.DATE < "2006-11-01")],
                total_main[total_main.DATE >= "2006-11-01"],
            ]
        )
        .drop_duplicates("DATE")
        .sort_values("DATE")
        .reset_index(drop=True)
    )
    equity = _stitch(equity_main, equity_arch)

    _write(total, OUT_TOTAL, HDR_TOTAL)
    _write(equity, OUT_EQUITY, HDR_EQUITY)
    print(f"[pull_pcr] wrote {OUT_TOTAL}: {len(total)} rows {total.DATE.min().date()} -> {total.DATE.max().date()}")
    print(f"[pull_pcr] wrote {OUT_EQUITY}: {len(equity)} rows {equity.DATE.min().date()} -> {equity.DATE.max().date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

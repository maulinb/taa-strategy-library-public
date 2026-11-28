#!/usr/bin/env python3
"""Rebuild data/sacevs_earnings.csv: S&P 500 trailing earnings yield.

Consumer: strategy_sacevs._load_premiums():
    ey = pd.read_csv(EY_CACHE, index_col=0, parse_dates=True)["ey"].astype(float)
resampled to month-end; equity premium = ey - GS10 (from fred_cache).

Construction (per the strategy docstring, [A1]): CXO's SACEVS uses S&P
OPERATING earnings yield. We use multpl.com S&P 500 TTM earnings
(as-reported) / ^GSPC month-end level. Operating vs reported shifts the
level of the premium; z-scores vs trailing 120m history absorb most of
the difference (documented, not corrected).

Sources:
  - Earnings: multpl.com S&P 500 earnings by-month table
    (https://www.multpl.com/s-p-500-earnings/table/by-month), TTM
    as-reported earnings in index points (same row pattern as the CAPE
    scraper; browser User-Agent required).
  - ^GSPC month-end close: Yahoo Finance via yfinance (public; no key).

Output: month-end DatetimeIndex, single column "ey" = E / P.

UNIT NOTE (fixed Oct 2026): multpl's earnings table is 12-month REAL
(inflation-adjusted, constant 2026 dollars) earnings per share, NOT nominal
as-reported dollars. Dividing real earnings by the nominal ^GSPC level
overstates historical ey by the CPI ratio (1927 printed 1.21 vs true ~0.05).
This builder converts to nominal via FRED CPIAUCSL:
nominal_t = real_t * CPI_t / CPI_latest, so ey = E_nominal / P_nominal is a
proper as-reported earnings yield per the strategy's [A1] spec.

DATA-VINTAGE CAVEAT: multpl republishes history with revised earnings;
^GSPC history is point-in-time prices (not revised). The strategy applies
a 1-month publication lag on top [A2].

Requires: yfinance (pip install yfinance). No credentials needed.

Usage:
    python3 data/pull_sacevs_earnings.py           # no-op if data/sacevs_earnings.csv exists
    python3 data/pull_sacevs_earnings.py --force   # rebuild even if the file exists
"""

import argparse
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sacevs_earnings.csv")
EARNINGS_URL = "https://www.multpl.com/s-p-500-earnings/table/by-month"

ROW_RE = re.compile(
    r'<tr class="(?:odd|even)">\s*<td>([A-Za-z]+ \d{1,2}, \d{4})</td>'
    r"\s*<td>\s*&#x2002;\s*\n([\d.]+)\n</td>"
)


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(
            f"[pull_sacevs_earnings] {OUT} exists "
            f"({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError(
            "[pull_sacevs_earnings] yfinance is not installed (pip install yfinance), cannot fetch ^GSPC."
        ) from e

    req = urllib.request.Request(EARNINGS_URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"[pull_sacevs_earnings] HTTP {e.code} for {EARNINGS_URL}") from e
    except Exception as e:
        raise RuntimeError(f"[pull_sacevs_earnings] {type(e).__name__}: {e} for {EARNINGS_URL}") from e

    rows = ROW_RE.findall(html)
    if len(rows) < 100:
        raise RuntimeError(
            f"[pull_sacevs_earnings] multpl earnings parse found only "
            f"{len(rows)} rows (expected ~1800+); page layout may have "
            f"changed. Manual step: open {EARNINGS_URL} in a browser and "
            f"copy the S&P 500 earnings by-month table."
        )
    earn = pd.Series({pd.to_datetime(d): float(v) for d, v in rows}).sort_index()
    earn = earn[~earn.index.duplicated(keep="last")]
    print(
        f"[pull_sacevs_earnings] multpl earnings: {len(earn)} months, {earn.index[0].date()} -> {earn.index[-1].date()}"
    )

    px = yf.download("^GSPC", start="1871-01-01", auto_adjust=False, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.iloc[:, 0] if isinstance(px, pd.DataFrame) else px
    px_m = px.resample("ME").last()
    px_m.index = px_m.index.tz_localize(None) if px_m.index.tz is not None else px_m.index

    earn_m = earn.resample("ME").last()

    # Real->nominal: multpl quotes constant-2026-dollar earnings; convert with
    # FRED CPIAUCSL (public, no key) so ey is a proper nominal earnings yield.
    # NOTE: urllib default UA (custom UAs get throttled by FRED).
    from io import StringIO

    cpi_req = urllib.request.Request("https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL")
    with urllib.request.urlopen(cpi_req, timeout=60) as r:
        cpi_txt = r.read().decode("utf-8", errors="replace")
    cpi = pd.read_csv(StringIO(cpi_txt), parse_dates=["observation_date"])
    cpi["CPIAUCSL"] = pd.to_numeric(cpi["CPIAUCSL"], errors="coerce")
    cpi = cpi.dropna().set_index("observation_date").sort_index()["CPIAUCSL"]
    cpi_m = cpi.resample("ME").last().ffill()
    cpi_ref = cpi_m.iloc[-1]
    earn_nom = earn_m * (cpi_m.reindex(earn_m.index).ffill() / cpi_ref)
    print(f"[pull_sacevs_earnings] CPI-adjusted real->nominal (ref {cpi_m.index[-1].date()}, CPI={cpi_ref:.1f})")

    common = earn_nom.index.intersection(px_m.index)
    ey = (earn_nom.reindex(common) / px_m.reindex(common)).dropna()
    ey.name = "ey"
    if ey.empty:
        raise RuntimeError("[pull_sacevs_earnings] empty earnings-yield series")
    from atomic_io import atomic_write_csv

    atomic_write_csv(ey, OUT, header=True)
    print(f"[pull_sacevs_earnings] wrote {OUT} ({len(ey)} rows, {ey.index[0].date()}..{ey.index[-1].date()})")
    print(
        "[pull_sacevs_earnings] CAVEAT: as-reported (not operating) "
        "earnings per [A1]; current multpl vintage (revised)."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

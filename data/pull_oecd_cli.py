#!/usr/bin/env python3
"""Rebuild data/oecd_cli_monthly.csv + data/oecd_cli_diffusion_monthly.csv.

Consumer: strategy_ggce.GlobalGrowthCycleEnhanced._load_diffusion(), which
reads data/oecd_cli_diffusion_monthly.csv with
    pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
(month-end DatetimeIndex, diffusion share in [0,1]).

What is built:
  1. data/oecd_cli_monthly.csv — raw panel: month-end rows (TIME_PERIOD),
     one column per OECD area code, amplitude-adjusted monthly Composite
     Leading Indicator (CLI), index units.
  2. data/oecd_cli_diffusion_monthly.csv — diffusion index:
     diffusion_m = (# areas with CLI_m > CLI_{m-1})
                   / (# areas with data in both months),
     month-end from 1970-01 on (matches the committed file's window;
     full raw panel starts earlier). Single column "diffusion".

Source: OECD SDMX REST API v1 (public, no key):
  https://sdmx.oecd.org/public/rest/v1/data/DSD_STES%40DF_CLI/
      {AREA}.M.LI.IX._Z.AA.IX._Z.H
(dataflow DSD_STES@DF_CLI v4.1; MEASURE=LI, UNIT_MEASURE=IX,
ADJUSTMENT=AA (amplitude-adjusted), TRANSFORMATION=IX, monthly).
Verified reachable Oct 2026 with urllib default User-Agent (the v2
endpoints 400/403 from this network; the v1 data endpoint works).

The 17 areas are the 16 G20 members with OECD CLI data + Spain
(verified Oct 2026: rebuilding the diffusion from exactly this set
reproduces the committed oecd_cli_diffusion_monthly.csv EXACTLY on all
680 common months, 1970-02 -> 2026-09, max abs diff 1.1e-16):
  AUS BRA CAN CHN DEU ESP FRA GBR IDN IND ITA JPN KOR MEX TUR USA ZAF
(G20 members without OECD CLI: ARG, RUS, SAU.)

DATA-VINTAGE CAVEAT: the OECD revises CLI history; a rebuild embeds the
current vintage. The strategy docstring already flags this: "REVISED (not
real-time vintage) OECD data — ... revised OECD data flatters the
backtest vs what was knowable." Early history is stable; recent months
move most.

No credentials needed (public OECD API).

Usage:
    python3 data/pull_oecd_cli.py           # no-op if data/oecd_cli_monthly.csv exists
    python3 data/pull_oecd_cli.py --force   # rebuild even if the file exists
"""

import argparse
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_RAW = os.path.join(HERE, "oecd_cli_monthly.csv")
OUT_DIFF = os.path.join(HERE, "oecd_cli_diffusion_monthly.csv")

# 16 G20 members with OECD CLI + Spain (verified set; see docstring).
AREAS = [
    "AUS",
    "BRA",
    "CAN",
    "CHN",
    "DEU",
    "ESP",
    "FRA",
    "GBR",
    "IDN",
    "IND",
    "ITA",
    "JPN",
    "KOR",
    "MEX",
    "TUR",
    "USA",
    "ZAF",
]

BASE = "https://sdmx.oecd.org/public/rest/v1/data/DSD_STES%40DF_CLI"
KEY_TAIL = "M.LI.IX._Z.AA.IX._Z.H"  # monthly, amplitude-adjusted CLI


def fetch_area(area, timeout=120):
    """Pull one area's CLI series -> {Period[M]: value}."""
    url = f"{BASE}/{area}.{KEY_TAIL}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"[pull_oecd_cli] HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"[pull_oecd_cli] {type(e).__name__}: {e} for {url}") from e
    obs = re.findall(r'ObsDimension[^>]*value="([^"]+)".*?ObsValue value="([^"]+)"', text, re.S)
    if not obs:
        raise RuntimeError(f"[pull_oecd_cli] no observations parsed for {area}")
    import pandas as pd

    return pd.Series({pd.Period(o[0].strip(), freq="M"): float(o[1]) for o in obs}).sort_index()


def main(force=False):
    import pandas as pd

    raw_ok = os.path.exists(OUT_RAW) and os.path.getsize(OUT_RAW) > 0
    diff_ok = os.path.exists(OUT_DIFF) and os.path.getsize(OUT_DIFF) > 0
    if raw_ok and diff_ok and not force:
        print(f"[pull_oecd_cli] {OUT_RAW} and {OUT_DIFF} exist; nothing to do. Use --force to rebuild.")
        return 0

    if raw_ok and not force:
        panel = pd.read_csv(OUT_RAW, index_col=0, parse_dates=True)
        panel.index = pd.to_datetime(panel.index).to_period("M")
        print(f"[pull_oecd_cli] raw exists; rebuilding diffusion only ({panel.shape}).")
    else:
        panel = pd.DataFrame({a: fetch_area(a) for a in AREAS})
        print(f"[pull_oecd_cli] panel: {panel.shape}, {panel.index.min()}..{panel.index.max()}", flush=True)
        if panel.empty:
            raise RuntimeError("[pull_oecd_cli] empty CLI panel")

        # Raw panel: month-end rows, one column per area.
        raw = panel.copy()
        raw.index = raw.index.to_timestamp("M")
        raw.index.name = "TIME_PERIOD"
        from atomic_io import atomic_write_csv

        atomic_write_csv(raw, OUT_RAW)
        print(f"[pull_oecd_cli] wrote {OUT_RAW} ({len(raw)} rows)")

    # Diffusion: share of areas with CLI up m/m, over areas with data both months.
    sub = panel.loc[pd.Period("1970-01", freq="M") :]
    up = sub > sub.shift(1)
    both = sub.notna() & sub.shift(1).notna()
    diff = ((up & both).sum(axis=1) / both.sum(axis=1)).dropna()
    diff.index = diff.index.to_timestamp("M")
    diff.index.name = "TIME_PERIOD"
    out = pd.DataFrame({"diffusion": diff.values}, index=diff.index)
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT_DIFF)
    print(f"[pull_oecd_cli] wrote {OUT_DIFF} ({len(out)} rows, {out.index[0].date()}..{out.index[-1].date()})")
    print(
        "[pull_oecd_cli] CAVEAT: REVISED current-vintage OECD CLI "
        "(see docstring); recent months may differ from older builds."
    )
    print(
        "[pull_oecd_cli] NOTE: diffusion column renamed 'diffusion' "
        "(committed file used '0'); consumer reads iloc[:, 0], unaffected."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(
            f"{e}\nManual step: download the amplitude-adjusted monthly CLI "
            f"for the 17 areas ({', '.join(AREAS)}) from the OECD Data "
            f"Explorer (https://data-explorer.oecd.org, dataflow "
            f"DSD_STES@DF_CLI) in a browser and save the panel as "
            f"{OUT_RAW}, then re-run.",
            file=sys.stderr,
        )
        sys.exit(1)

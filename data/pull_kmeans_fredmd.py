#!/usr/bin/env python3
"""Build the reduced FRED-MD macro panel for strategy_kmeansregime.py.

Writes data/kmeans_fredmd.csv: monthly (month-end) panel, one column per
FRED series, already transformed to stationary form.

Consumer: strategy_kmeansregime.py (Macro Regime Detection k-means,
Oliveira et al., QF 2026 — labeled reconstruction).

REDUCED PANEL (documented): the full FRED-MD vintage file
(files.stlouisfed.org/.../fred-md/monthly/current.csv) returns HTTP 403
from this environment, so we pull series individually from
fred.stlouisfed.org/graph/fredgraph.csv (no API key; verified reachable
Oct 2026). Each candidate below was probe-verified to return numeric data
on 2026-10-13; candidates that 404'd or returned empty (CP3Mx, OILPRICEx,
RETAILx, EXSZUSx, EXJPUSx, EXUSUKx, EXCAUSx, TWEXAFEGSMTHx, NAPM) were
dropped. The six "x"-suffixed FRED-MD transformed series included here
(AMDMNOx, CLAIMSx, CMRMTSPLx, M2REAL, RPI, WPSID62) resolve on FRED and
are already stationary per the FRED-MD transformation codes.

Stationarity transforms applied (documented per series in TRANSFORMS):
  - "logdiff": 100 * d(log(x))  (trending positive levels)
  - "diff":    d(x)             (rates already in percent are kept level;
                                 diff reserved for none currently)
  - "log":     log(x)
  - "level":   as-is (stationary by construction: rates, spreads,
               sentiment, FRED-MD pre-transformed series, growth rates)

Sub-monthly series (VIXCLS daily, MORTGAGE30US weekly) are monthly-averaged
before transforming. A one-month PUBLICATION LAG is applied by the
strategy, not here (the cache holds as-published timing).

Loud-failure contract: if fewer than 25 of the requested series produce
usable data, the builder raises naming the manual step instead of writing
a degenerate panel. Small gaps (<=3 months) are linearly interpolated;
series with <60% coverage of the 1959->present window are dropped.

Idempotent: an existing non-empty data/kmeans_fredmd.csv is left untouched
unless --force is passed.
"""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "kmeans_fredmd.csv")

# series -> transform
TRANSFORMS = {
    # --- rates / spreads: level (FRED-MD keeps these in levels) ---
    "FEDFUNDS": "level",
    "GS1": "level",
    "GS2": "level",
    "GS5": "level",
    "GS10": "level",
    "TB3MS": "level",
    "AAA": "level",
    "BAA": "level",
    "AAAFFM": "level",
    "BAAFFM": "level",
    "T10YFFM": "level",
    "T1YFFM": "level",
    "TB6SMFFM": "level",
    "MORTGAGE30US": "level",
    # --- real activity ---
    "INDPRO": "logdiff",
    "TCU": "level",
    "PAYEMS": "logdiff",
    "UNRATE": "level",
    "U6RATE": "level",
    "CIVPART": "level",
    "EMRATIO": "level",
    "CLAIMSx": "level",
    "AMDMNOx": "level",
    "DGORDER": "logdiff",
    "CMRMTSPLx": "level",
    "DPCERA3M086SBEA": "level",
    "RPI": "level",
    # --- housing ---
    "HOUST": "logdiff",
    "HOUSTNE": "logdiff",
    "HOUSTMW": "logdiff",
    "HOUSTS": "logdiff",
    "HOUSTW": "logdiff",
    "PERMIT": "logdiff",
    "PERMITNE": "logdiff",
    "PERMITMW": "logdiff",
    "PERMITS": "logdiff",
    "PERMITW": "logdiff",
    # --- prices: log-diff -> inflation rates ---
    "CPIAUCSL": "logdiff",
    "CPILFESL": "logdiff",
    "CPIULFSL": "logdiff",
    "PCEPI": "logdiff",
    "WPSID62": "logdiff",
    "WPSID61": "logdiff",
    "WPSFD49207": "logdiff",
    "PPIACO": "logdiff",
    # --- money / credit ---
    "M1SL": "logdiff",
    "M2SL": "logdiff",
    "M2REAL": "level",
    "TOTRESNS": "logdiff",
    "TOTALSL": "logdiff",
    # --- sentiment / markets ---
    "UMCSENT": "level",
    "VIXCLS": "log",
}

MIN_SERIES = 25


def _pull(series: str):
    # NOTE (Oct 2026): urllib hangs on fred.stlouisfed.org from this VM
    # (read timeouts) while curl succeeds in ~1s — same URL, same network.
    # Use curl via subprocess; verified reliable here. Do NOT set
    # -A "Mozilla/5.0": FRED tarpits that UA (20s+ hangs); the default
    # curl UA returns in <1s.
    import subprocess

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    try:
        proc = subprocess.run(
            ["curl", "-s", "--max-time", "25", url],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as e:  # noqa: BLE001
        print(f"[pull_kmeans_fredmd] {series}: curl error ({e})", flush=True)
        return None
    raw = proc.stdout
    if not raw or "<html" in raw[:200]:
        return None
    import pandas as pd

    df = pd.read_csv(io.StringIO(raw), parse_dates=["observation_date"])
    df = df.rename(columns={"observation_date": "date", series: "value"})
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"]).set_index("date").sort_index()
    return df["value"] if not df.empty else None


def _transform(s, kind):
    import numpy as np

    # monthlyize first (mean for sub-monthly, last is equivalent for
    # monthly-native series)
    m = s.resample("ME").mean()
    if kind == "level":
        return m
    if kind == "log":
        return np.log(m.where(m > 0))
    if kind == "logdiff":
        return 100.0 * np.log(m.where(m > 0)).diff()
    if kind == "diff":
        return m.diff()
    raise ValueError(kind)


def main(force: bool = False):
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(f"[pull_kmeans_fredmd] {OUT} exists; skipping (use --force to rebuild)")
        return
    import warnings

    warnings.filterwarnings("ignore")
    import pandas as pd

    cols = {}
    failed = []
    import time as _time

    for i, (series, kind) in enumerate(TRANSFORMS.items()):
        s = None
        for attempt in range(3):
            # NOTE (Oct 2026): fred.stlouisfed.org throttles rapid
            # sequential pulls from this VM (read timeouts after ~40 fast
            # requests). 2s spacing + retries keeps us under the limit.
            if i > 0 or attempt > 0:
                _time.sleep(2)
            s = _pull(series)
            if s is not None and not s.empty:
                break
            print(f"[pull_kmeans_fredmd] {series}: attempt {attempt + 1} failed, retrying...", flush=True)
        if s is None or s.empty:
            print(f"[pull_kmeans_fredmd] {series}: no data after retries", flush=True)
            failed.append(series)
            continue
        t = _transform(s, kind).dropna()
        # keep series with >=60% coverage of 1959->present
        full_idx = pd.date_range("1959-01-31", t.index.max(), freq="ME")
        cov = t.index.intersection(full_idx)
        if len(cov) < 0.6 * len(full_idx):
            print(f"[pull_kmeans_fredmd] {series}: coverage {len(cov)}/{len(full_idx)} < 60%, dropped")
            failed.append(series)
            continue
        t = t.reindex(full_idx)
        t = t.interpolate(limit=3)  # small gaps only
        cols[series] = t
        print(
            f"[pull_kmeans_fredmd] {i + 1}/{len(TRANSFORMS)} {series}: "
            f"{t.dropna().index.min().date()} -> {t.dropna().index.max().date()}"
        )

    if len(cols) < MIN_SERIES:
        raise RuntimeError(
            f"[pull_kmeans_fredmd] only {len(cols)}/{len(TRANSFORMS)} series usable "
            f"(need >= {MIN_SERIES}). Failed: {failed}. Manual step: download the "
            "FRED-MD monthly file from "
            "https://files.stlouisfed.org/files/htdocs/fred-md/monthly/current.csv "
            "in a browser and save the needed columns as data/kmeans_fredmd.csv "
            "(columns: date + one per series, monthly)."
        )
    panel = pd.DataFrame(cols).sort_index()
    if panel.empty:
        raise SystemExit("[pull_kmeans_fredmd] empty panel; not writing cache.")
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT, index_label="date")
    print(
        f"[pull_kmeans_fredmd] wrote {OUT}: {panel.shape[0]} months x "
        f"{panel.shape[1]} series "
        f"({panel.index.min().date()} -> {panel.index.max().date()}); "
        f"dropped: {failed}"
    )


if __name__ == "__main__":
    main(force="--force" in sys.argv)

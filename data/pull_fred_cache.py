#!/usr/bin/env python3
"""Rebuild data/fred_cache.csv: the shared monthly FRED panel.

Consumers: data_loader.load_fred_series() / load_fred_with_fallback()
(index_col=0, parse_dates=True, then .ffill()), used by
strategy_delongis.py (INDPRO/UNRATE/GS10/TB3MS/BAA),
strategy_riskpremia.py (DFII10/CPIAUCSL/...), strategy_gonzalez.py
(UNRATE/PAYEMS via fred_cache), strategy_sacevs.py (GS10/TB3MS/BAA), and
anything else calling load_fred_series/load_fred_with_fallback.

The 23 series are the union already present in the committed cache
(listed in SERIES below) — the cache is a shared master panel, not
per-strategy, so the column set itself is the spec.

Sources:
  - All series: fred.stlouisfed.org/graph/fredgraph.csv?id=<SID> (no API
    key; urllib default User-Agent — custom UAs get throttled to timeout).
  - BAMLH0A0HYM2: FRED truncates this ICE-licensed series to ~3 years, so
    the pre-2023 history is merged from the MIT-licensed Farinelli mirror
    (https://raw.githubusercontent.com/SimoneFarinelli10/
    hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv), verified
    identical to FRED on all overlapping days (max abs diff 0.0) — same
    merge as data/pull_baml_spread.py.

Layout: DATE (month-start, YYYY-MM-DD) + one column per series, monthly =
last observation of the month (FRED-MD convention; verified against the
committed file: all daily/monthly series match exactly under this rule,
except DGS1 which uses first-of-month — verified quirk, see FIRST_OF_MONTH).

DATA-VINTAGE CAVEAT: fredgraph serves REVISED current values, not frozen
vintages — a rebuild embeds all revisions published since the original
cache was built. Early-history values should be near-identical; the tail
may differ where FRED revised recent months.

No credentials needed (public FRED + public GitHub mirror).

Usage:
    python3 data/pull_fred_cache.py           # no-op if data/fred_cache.csv exists
    python3 data/pull_fred_cache.py --force   # rebuild even if the file exists
"""

import argparse
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fred_cache.csv")

# The committed cache's column set (shared master panel; see docstring).
# NOTE (Oct 2026): DGS2 genuinely starts 1976-06 on FRED (2-year CMT series
# inception). Pre-1976 NaNs are correct, not a pull bug. Strategies using
# DGS2 must handle pre-1976 NaNs (e.g. start backtest after 1976-06).
SERIES = [
    "AAA",
    "BAA",
    "GS10",
    "INDPRO",
    "M2REAL",
    "PAYEMS",
    "PERMIT",
    "RPI",
    "TB3MS",
    "UNRATE",
    "WPSID62",
    "DFF",
    "DFII10",
    "CPIAUCSL",
    "KCFSI",
    "IPDCONGD",
    "RRSFS",
    "HOUST",
    "DGS10",
    "DTB3",
    "BAMLH0A0HYM2",
    "DGS1",
    "DGS2",
    "M1346BUSM156NNBR",
    "GDP",
]

FARINELLI_URL = (
    "https://raw.githubusercontent.com/SimoneFarinelli10/hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv"
)

# Quirk verified Oct 2026 against the committed cache: every series uses
# the LAST observation of the month EXCEPT DGS1, which uses the FIRST
# (DGS1-first matches the old file on 90.3% of months vs 3.5% for
# monthly-last, e.g. 1980-04: 15.85 first vs 11.12 last). Faithful to the
# original; do not "fix" without checking strategy_newfound_duration.py
# and strategy_vrba.py, the two DGS1 consumers.
FIRST_OF_MONTH = {"DGS1"}

# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def fetch(url, timeout=60):
    """Return response text for url; raise RuntimeError with a clear cause."""
    req = urllib.request.Request(url)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e


def load_daily(text, label):
    """Parse fredgraph/Farinelli daily CSV text -> DatetimeIndex Series."""
    from io import StringIO

    import pandas as pd

    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    df = df[~df[date_col].duplicated(keep="last")]
    if df.empty:
        raise RuntimeError(f"{label}: no usable observations")
    return df.set_index(date_col)[val_col]


def main(force=False):
    import pandas as pd

    existing = None
    todo = list(SERIES)
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        # Oct 15, 2026: a partial master (e.g. created by
        # data_loader.load_fred_series with only DFF/DGS10/...) used to make
        # this a no-op, so ensure_cache never added UNRATE/GS10/DTB3 and
        # creditime/riskpremia/sacems/vixbackreentry SKIPped with KeyError.
        # Now fill only the missing SERIES columns; existing ones are kept.
        existing = pd.read_csv(OUT, index_col=0)
        todo = [s for s in SERIES if s not in existing.columns]
        if not todo:
            print(
                f"[pull_fred_cache] {OUT} exists with all {len(SERIES)} series; nothing to do. Use --force to rebuild."
            )
            return 0
        print(f"[pull_fred_cache] {OUT} is missing {todo}; pulling them", flush=True)

    monthly = {}
    for sid in todo:
        if sid == "BAMLH0A0HYM2":
            # FRED truncation workaround: mirror for history, FRED for tail.
            far = load_daily(fetch(FARINELLI_URL), "farinelli")
            fred = load_daily(
                fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"),
                "fred",
            )
            ov = far.index.intersection(fred.index)
            if len(ov):
                maxdiff = (far.loc[ov] - fred.loc[ov]).abs().max()
                print(f"[pull_fred_cache] BAMLH0A0HYM2 overlap: {len(ov)} days, max abs diff = {maxdiff:.4f}")
                if maxdiff > 0.005:
                    raise RuntimeError(
                        f"[pull_fred_cache] BAMLH0A0HYM2 sources disagree (max diff {maxdiff}); refusing to merge."
                    )
            s = pd.concat([far, fred[fred.index > far.index.max()]]).sort_index()
        else:
            s = load_daily(
                fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"),
                f"fred:{sid}",
            )
        m = s.resample("ME").last()
        if sid in FIRST_OF_MONTH:
            m = s.resample("ME").first()  # verified quirk (see above)
        m.index = m.index.strftime("%Y-%m-01")  # month-start stamp (file convention)
        monthly[sid] = m
        print(f"[pull_fred_cache] {sid}: {len(m)} months, {m.index[0]}..{m.index[-1]}", flush=True)

    panel = pd.DataFrame(monthly).sort_index()
    if existing is not None:
        existing.index = pd.to_datetime(existing.index).strftime("%Y-%m-%d")
        panel = existing.join(panel, how="outer").sort_index()
        panel = panel[[c for c in existing.columns] + todo]
    panel.index.name = "DATE"
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT)
    print(f"[pull_fred_cache] wrote {OUT} ({len(panel)} rows, {panel.index[0]}..{panel.index[-1]})")
    print(
        "[pull_fred_cache] CAVEAT: rebuilt from REVISED current FRED "
        "values (see docstring); tail months may differ from the previous "
        "cache where FRED revised them."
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

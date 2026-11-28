#!/usr/bin/env python3
"""Rebuild data/fred_cache.csv: the shared monthly FRED panel.

Consumers: data_loader.load_fred_series() / load_fred_with_fallback()
(index_col=0, parse_dates=True, then .ffill()), used by
strategy_delongis.py (INDPRO/UNRATE/GS10/TB3MS/BAA),
strategy_riskpremia.py (DFII10/CPIAUCSL/...), strategy_gonzalez.py
(UNRATE/PAYEMS via fred_cache), strategy_sacevs.py (GS10/TB3MS/BAA), and
anything else calling load_fred_series/load_fred_with_fallback.

The 29 series are the union of the 25 already present in the committed cache
plus ICSA, AMDMNOx, CLAIMSx, CMRMTSPLx (audit D1/D13, Nov 2026 — the cache
lacked all four: ICSA's absence forced vrba's live FRED bypass, and the
other three were silently swallowed by consensus_canary's extension step).
The cache is a shared master panel, not per-strategy, so the column set
itself is the spec.

Sources:
  - All series: fred.stlouisfed.org/graph/fredgraph.csv?id=<SID> (no API
    key; urllib default User-Agent — custom UAs get throttled to timeout).
  - BAMLH0A0HYM2: FRED truncates this ICE-licensed series to ~3 years, so
    the pre-2023 history is merged from the MIT-licensed Farinelli mirror
    (https://raw.githubusercontent.com/SimoneFarinelli10/
    hierarchical-copula-aggregation/main/BAMLH0A0HYM2.csv), verified
    identical to FRED on all overlapping days (max abs diff 0.0) — same
    merge as data/pull_baml_spread.py.

Layout: DATE (YYYY-MM-DD) + one column per series. The panel index is
the UNION of the series' native observation dates (sparse — no ffill);
each series is populated only on its own observation dates and consumers
ffill. Per-series frequency (see NATIVE_DAILY / NATIVE_FREQUENCY /
to_panel_column):
  - DFF, DTB3: NATIVE daily (DFF is calendar-daily on FRED, weekends
    included; DTB3 business days).
  - ICSA: NATIVE weekly (FRED week-ending Saturdays); vrba resamples
    the cached weekly series to W-FRI itself, exactly as the old live
    DataReader path did. CLAIMSx is the FRED-MD monthly-last of ICSA
    and takes the monthly path.
  - Everything else: monthly-last at a MONTH-START stamp (YYYY-MM-01,
    FRED-MD convention; verified against the committed file: all
    daily/monthly series match exactly under this rule, except DGS1
    which uses first-of-month — verified quirk, see FIRST_OF_MONTH).
    GDP is quarterly, stamped on its quarter's month-start.
Stamps are NEVER re-stamped onto trading days (see DAILY GRID below).

DAILY GRID (2026-11-20 — reversal of the 2026-11-17 trading-day grid):
commit 435c4959 added a to_trading_grid() final step that re-stamped
every observation to the first trading day on/after its date. That broke
the cache in two compounding ways, proven by the Nov 20 --force retry
(record: goals/.../your_call_items_2026-11-20.md item 3; rebuilt copy
retained in worktree taa-yc3-fred, sha256 aebf1282…):
  1. The monthly resample in main() already collapses daily series to
     monthly-last — DFF 26,427 daily obs -> 869, DTB3 18,204 -> 875 —
     and the panel shrank 26,978 -> 4,105 rows (-84.8%, 0 weekend rows).
  2. Re-stamping moved month-start stamps onto trading days (e.g. a
     2026-11-01 Sunday stamp -> Mon 2026-11-02; a monthly-last value
     labeled Sat 2026-10-31 -> Mon 2026-11-02), shifting as-of lookups:
     DTB3 as-of 2026-10-15 read the stale September value (4.10 vs
     3.99) and as-of 2026-11-06 read a November value visible from Nov 2
     (4.01 vs 4.16). Label-based consumers broke hardest: gonzalez reads
     the cache via .asfreq("MS"), and the stamp shift turned UNRATE
     NaN-months since 2000 from 2 -> 95 (PAYEMS 241 -> 556) while the
     values themselves are identical — gonzalez_sharpe 13.64% -> 11.31%,
     MaxDD -33.72% -> -51.48%, a pure grid artifact, not new data.
The live 26,978-row file (sha256 00ac39ac…) is the layout of record:
it got daily DFF/DTB3 from data_loader.load_fred_series' runtime
fallback, which assigns a downloaded daily series straight onto the
panel (no resample) and writes the cache back. This builder now owns
that layout directly: DFF/DTB3 stay daily, monthly stamps stay on the
1st. The three 435c4959 consumer fixes (data/sahm_gate.py,
strategy_verdad_countercyclical.py, strategy_vixbackreentry.py) are
stamp-agnostic by construction — month-end bound / Period selection
select the same rows under month-start stamps and under the trading-day
grid alike — so they keep working unchanged on the restored layout.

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
    # Audit D1/D13 (Nov 2026): the cache lacked all four. ICSA is vrba's
    # WLI-proxy claims leg (weekly, native frequency); AMDMNOx/CLAIMSx/
    # CMRMTSPLx are consensus_canary's FRED-MD legs. The three "x" IDs
    # have NO native FRED series (fredgraph.csv 404s) — they are pulled
    # under their native counterparts, see FREDGRAPH_ID_MAP below
    # (same mapping as data/pull_fredmd.py).
    "ICSA",
    "AMDMNOx",
    "CLAIMSx",
    "CMRMTSPLx",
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

# Audit D1 (Nov 2026): weekly FRED series kept at NATIVE frequency.
# ICSA (initial claims) is weekly; a monthly-last resample would collapse
# it to a month-end step and change vrba's claims component vs the live
# weekly series it used before. Stored with its FRED observation dates
# (Saturdays, week-ending); consumers resample/ffill as needed.
# (CLAIMSx is the FRED-MD monthly-last of ICSA, so it takes the monthly
# path below — same convention as data/pull_fredmd.py.)
NATIVE_FREQUENCY = {"ICSA"}

# Daily-grid fix (2026-11-20): daily FRED series kept at NATIVE daily
# frequency. DFF and DTB3 are the only two daily series in the live
# 26,978-row cache (26,427 and 18,204 obs; every other non-ICSA series
# is monthly at a month-start stamp — DGS1/DGS2/DGS10/DFII10/BAMLH0A0HYM2
# and KCFSI are daily on FRED but the library stores them monthly-last,
# per the verified-Oct-2026 convention above). The pre-fix builder
# resampled them to monthly-last (DFF 26,427 -> 869) and then re-stamped
# them onto trading days; a --force rebuild clobbered the daily grid and
# moved gonzalez_sharpe 13.64% -> 11.31% (see module docstring). Stored
# with FRED's native observation dates (DFF calendar-daily, weekends
# included; DTB3 business days); consumers ffill as needed. Add a series
# here — not to NATIVE_FREQUENCY — only if the live cache carries it
# daily; a natively-daily FRED series the library stores monthly stays
# on the monthly path.
NATIVE_DAILY = {"DFF", "DTB3"}

# FRED-MD "x"-suffixed IDs have no native FRED series (fredgraph.csv
# returns 404 for the "x" ID itself); map to the native counterpart for
# the fredgraph pull. Panel columns keep the FRED-MD names so consumers
# (consensus_canary's SID dict) still match. Same mapping as
# data/pull_fredmd.py FREDGRAPH_ID_MAP.
# Coverage note: DGORDER starts 1992-02 (FRED-MD's AMDMNOx is spliced back
# to 1959); the strategy's validation window (2000-01 -> 2024-07) is
# unaffected. CLAIMSx is the monthly-last of ICSA (FRED-MD convention).
FREDGRAPH_ID_MAP = {
    "AMDMNOx": "DGORDER",  # new orders, durable goods
    "CLAIMSx": "ICSA",  # initial unemployment claims
    "CMRMTSPLx": "CMRMTSPL",  # real manufacturing & trade sales
}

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


def to_panel_column(s, sid):
    """Convert one fetched FRED series to its panel column (pure).

    - NATIVE_DAILY / NATIVE_FREQUENCY: keep FRED's native observation
      dates (daily DFF/DTB3, weekly ICSA) — never resample, never
      re-stamp. DFF keeps its calendar-daily stamps, weekends included.
    - Everything else: monthly-last at a MONTH-START stamp (YYYY-MM-01,
      FRED-MD convention), except DGS1 first-of-month (verified quirk,
      see FIRST_OF_MONTH). GDP, being quarterly, lands on its quarter's
      month-start; other months stay NaN (sparse panel).
    Stamps are left exactly as observed: a monthly value stamped on the
    1st stays on the 1st even when the 1st is a weekend — re-stamping
    onto trading days broke .asfreq("MS") consumers (see module
    docstring). Returns a Series with a "%Y-%m-%d" string index.
    """
    if sid in NATIVE_FREQUENCY or sid in NATIVE_DAILY:
        n = s.copy()
        n.index = n.index.strftime("%Y-%m-%d")
        return n
    m = s.resample("ME").last()
    if sid in FIRST_OF_MONTH:
        m = s.resample("ME").first()  # verified quirk (see above)
    m.index = m.index.strftime("%Y-%m-01")  # month-start stamp (file convention)
    return m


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
    native = {}
    fetched = {}  # native FRED id -> daily Series (ICSA is fetched once
    # and reused for CLAIMSx, its monthly-last; see FREDGRAPH_ID_MAP)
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
            # FRED-MD "x" IDs have no native fredgraph series (404) —
            # pull the mapped native counterpart (FREDGRAPH_ID_MAP).
            native_id = FREDGRAPH_ID_MAP.get(sid, sid)
            if native_id not in fetched:
                fetched[native_id] = load_daily(
                    fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={native_id}"),
                    f"fred:{native_id}",
                )
            s = fetched[native_id]
        col = to_panel_column(s, sid)
        if sid in NATIVE_FREQUENCY or sid in NATIVE_DAILY:
            # Native-frequency series: keep FRED's observation dates (do
            # not resample to monthly — see NATIVE_FREQUENCY / NATIVE_DAILY).
            native[sid] = col
            freq = "weekly" if sid in NATIVE_FREQUENCY else "daily"
            print(
                f"[pull_fred_cache] {sid}: {len(col)} native ({freq}) obs, {col.index[0]}..{col.index[-1]}",
                flush=True,
            )
            continue
        monthly[sid] = col
        print(f"[pull_fred_cache] {sid}: {len(col)} months, {col.index[0]}..{col.index[-1]}", flush=True)

    frames = []
    if monthly:
        frames.append(pd.DataFrame(monthly))
    if native:
        frames.append(pd.DataFrame(native))
    panel = pd.concat(frames, axis=1).sort_index() if frames else pd.DataFrame()
    if existing is not None:
        existing.index = pd.to_datetime(existing.index).strftime("%Y-%m-%d")
        panel = existing.join(panel, how="outer").sort_index()
        panel = panel[[c for c in existing.columns] + todo]
    # No re-stamping: the panel keeps native observation dates (daily
    # DFF/DTB3, weekly ICSA, month-start monthly stamps) — see the DAILY
    # GRID note in the module docstring. The old to_trading_grid() final
    # step collapsed daily series to monthly and shifted month-start
    # stamps onto trading days (435c4959); it was removed 2026-11-20.
    panel.index = pd.to_datetime(panel.index)
    panel.index = panel.index.strftime("%Y-%m-%d")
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

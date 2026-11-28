#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SACEMS with INVERSE-VIX VARIABLE LOOKBACK — CXO Advisory, Steve LeCompte
(Sep 11, 2026 update; tracked baseline since Sep 14, 2026).
-----------------------------------------------------------------------------
LABELED RECONSTRUCTION (sandbox only — NOT verified against any published
results table; the CXO results table for the variable lookback is
paywalled). Same 9-asset universe and Top 1 / EW Top 2 / EW Top 3
portfolios as the fixed-4-month SACEMS in strategy_sacems.py, except the
momentum lookback is VARIABLE: each month-end, the month's VIX close
selects a lookback of 1-12 months through the inverse-VIX mapping below.

MODES:
  sacems_varlb_top1 — hold the single top-ranked asset (variable lookback)
  sacems_varlb_top2 — equal-weight the top 2 (variable lookback)
  sacems_varlb_top3 — equal-weight the top 3 (variable lookback)

SOURCE: CXO Advisory, "SACEMS with Inverse VIX-based Lookback Intervals
  Update" (Steve LeCompte, Sep 11, 2026),
  https://www.cxoadvisory.com/volatility-effects/sacems-with-inverse-vix-based-lookback-intervals/
  Free text (verified by direct read of the CXO page, 2026-10-27) states
  the FULL mapping — it is NOT paywalled; only the results table ("we find
  that: ...") is behind the subscription wall:
  - "Setting a range for VIX using monthly historical closes from January
    1990 through December 2006, before the sample period used for most
    tests of the Simple Asset Class ETF Momentum Strategy (SACEMS)."
  - "Applying buffer factors to the bottom (0.9) and top (1.1) of this
    actual inverse VIX range to recognize that it could break above or
    below the historical range in the future."
  - "Segmenting the buffer-extended inverse VIX range into 12 equal
    increments and mapping these increments by rounding into momentum
    lookback intervals of 1 month (lowest segment) to 12 months (highest
    segment)."
  - "Use these increments to translate each future end-of-month inverse
    VIX level into a SACEMS lookback interval for that month."
  - Tested on Top 1 / EW Top 2 / EW Top 3; statistics are CAGR, MaxDD
    (monthly measurements), annual returns and Sharpe (risk-free = average
    monthly yield on 3-month T-bills during the year). "Using monthly
    levels of VIX since inception in January 1990 and monthly
    dividend-adjusted prices of SACEMS assets since February 2006
    (initial availability of a commodities ETF), all through August 2026".
  Companion note: "Making SACEMS with Variable Lookback Interval the
  Tracked Baseline" (Sep 14, 2026) — CXO dropped the fixed lookback and
  adopted this variable lookback as the tracked baseline, plus "one other
  change to eliminate a legacy data workaround" (the nature of that second
  change is paywalled; NOT implemented here — see B5).
  Replication status: LABELED RECONSTRUCTION. The mapping above is
  CXO's stated rule; the segment endpoints below are COMPUTED from VIX
  data (not published by CXO); no published results exist in the free
  text to validate against. The fixed-4m baseline this replaces is
  strategy_sacems.py (ours Top 1/2/3: 8.78%/-36.8%, 10.84%/-25.8%,
  9.23%/-23.0% vs CXO published 10.9%/-35%, 12.6%/-21%, 13.1%/-15%,
  Feb 2007-Sep 2026).

COMPUTED SEGMENT ENDPOINTS (from data/vix_cache.csv — Yahoo ^VIX daily
closes resampled to month-end; 204 monthly closes Jan 1990-Dec 2006;
recomputed at runtime and asserted against these values in main()):
  Raw monthly VIX closes, Jan 1990-Dec 2006: min 10.63 (1994-01-31),
  max 44.28 (1998-08-31). Inverse-VIX range: [0.022584, 0.094073].
  Buffered (0.9 x bottom, 1.1 x top): lo = 0.020325, hi = 0.103481,
  width = (hi - lo) / 12 = 0.006930.
  Inverse-VIX segment edges (13 values, lo -> hi):
    0.02033, 0.02725, 0.03418, 0.04111, 0.04804, 0.05497, 0.06190,
    0.06883, 0.07576, 0.08269, 0.08962, 0.09655, 0.10348
  Equivalent VIX cutoffs (same edges, high -> low VIX):
    49.20, 36.69, 29.25, 24.32, 20.81, 18.19, 16.15, 14.53, 13.20,
    12.09, 11.16, 10.36, 9.66
  Lookback by month-end VIX (segment membership, B3):
    VIX > 49.20 -> 1m | 36.69-49.20 -> 2m | 29.25-36.69 -> 3m |
    24.32-29.25 -> 4m | 20.81-24.32 -> 5m | 18.19-20.81 -> 6m |
    16.15-18.19 -> 7m | 14.53-16.15 -> 8m | 13.20-14.53 -> 9m |
    12.09-13.20 -> 10m | 11.16-12.09 -> 11m | VIX <= 11.16 -> 12m
  (VIX outside [9.66, 49.20] clips to 12m / 1m respectively.)

DIRECTION CHECK (read carefully — the mapping is easy to invert):
  The segments are of the INVERSE-VIX range, and "lowest segment" means
  lowest INVERSE VIX, i.e. HIGHEST VIX. So: LOW VIX -> HIGH inverse VIX
  -> top segment -> LONG lookback (12m); HIGH VIX -> LOW inverse VIX ->
  bottom segment -> SHORT lookback (1m). This is the direction CXO's own
  argument requires ("Complacency translates to resistance in changing
  market outlook (long memory and lookback intervals), while panic
  translates to rapid changes of mind (short memory and short lookback
  intervals)") and it matches the root file's diagnostic ("the variable
  lookback runs LONG in low-VIX markets (rides winners) and SHORT in
  high-VIX markets"; calm-2024 12m Top 1 +26.7% vs CXO +20.2%).
  Any summary reading "1 month (lowest VIX) to 12 months (highest VIX)"
  has the direction backwards; this build follows the source text.

VALIDATION (internal only — NO published numbers exist to validate
  against; the CXO variable-lookback results table is paywalled).
  Run 2026-10-27: `python3 research/sandbox/sandbox_strategy_sacems_varlb.py`
  (prices data/taa_prices.csv through 2026-10-26; library Sharpe
  convention = CAGR/vol). Variable vs FIXED-4m on our own data, ALIGNED
  window Feb 2007-Sep 2026 (CXO's published window):
    Top 1: varlb 10.40% / 0.55 / -37.71% vs fixed 10.74% / 0.60 / -30.13%
           (dCAGR -0.34pp — varlb WORSE on all three metrics)
    Top 2: varlb 10.80% / 0.75 / -23.05% vs fixed 12.30% / 0.91 / -22.86%
           (dCAGR -1.50pp — varlb materially worse)
    Top 3: varlb 11.22% / 0.92 / -21.67% vs fixed 10.46% / 0.90 / -23.40%
           (dCAGR +0.76pp — varlb modestly better)
  Full windows (own starts): varlb 2007-01-01->2026-10-26: Top 1 10.60% /
  0.57 / -37.71%, Top 2 10.86% / 0.76 / -23.05%, Top 3 11.25% / 0.92 /
  -21.67%. Fixed 2006-07-03->2026-10-26: Top 1 11.01% / 0.61 / -30.13%,
  Top 2 12.64% / 0.93 / -22.86%, Top 3 10.80% / 0.93 / -23.40%.
  Lookback distribution (249 signal months, Jan 2006-Sep 2026): mean
  5.91m, median 6m. L=1: 11 (4.4%), L=2: 12 (4.8%), L=3: 29 (11.6%),
  L=4: 22 (8.8%), L=5: 33 (13.3%), L=6: 42 (16.9%), L=7: 30 (12.0%),
  L=8: 30 (12.0%), L=9: 19 (7.6%), L=10: 11 (4.4%), L=11: 7 (2.8%),
  L=12: 3 (1.2%). Clipped out-of-range (B4): 3 months VIX > 49.20
  (-> 1m), 1 month VIX < 9.66 (-> 12m).
  B3 sensitivity (rounding mapping, aligned window): Top 1 10.03% /
  0.54 / -29.77%, Top 2 11.42% / 0.78 / -34.86%, Top 3 11.47% / 0.94 /
  -26.87%. CAGRs within +/-0.62pp of segment mapping, but MaxDDs differ
  by up to ~12pp — the "by rounding" reading is MATERIAL for drawdown.
  Segment vs rounding mappings differ in 87 of 441 months (19.7%).
  Turnover (allocation changes/yr, aligned window): varlb 5.7 / 7.3 /
  7.7 vs fixed 6.1 / 7.6 / 8.6 — slightly LOWER turnover, so the
  shortfall is not a turnover story.
  VERDICT: MIXED (cannot be VERIFIED — no published table). No
  consistent edge over fixed-4m: Top 3 modestly better, Top 1 worse on
  all three metrics, Top 2 materially worse on CAGR/Sharpe. The
  vol-adaptive lookback does not reproduce an advantage on our data.
  NOTE — the premise weakened on re-run: the root file's own main()
  re-run 2026-10-27 prints fixed-4m aligned 10.74% / 12.30% / 10.46%
  (vs its docstring's stale 8.78% / 10.84% / 9.23%) — i.e. fixed-4m now
  trails CXO's published 10.9% / 12.6% / 13.1% by only 0.16pp / 0.30pp
  / 2.64pp, so the variable lookback is NOT needed to explain the
  Top 1/Top 2 gap, and varlb Top 1 (10.40%) sits FARTHER from CXO's
  10.9% than fixed (10.74%) does. The root docstring's validation
  section is stale on both the numbers and the paywalled-mapping claim;
  the docstring fix rides with promotion (Maulin's call).

ASSUMPTIONS (A1-A5 inherited from strategy_sacems.py; B1-B5 are OUR SPEC
  for the variable lookback):
  - A1: EEM->EMB switch spliced into one continuous EM-slot total-return
    index, chained at Dec 2007 month-end.
  - A2: Cash = synthetic 3-month T-bill total-return index built from
    FRED DTB3 (daily rate / 252 chained).
  - A3 (SUPERSEDED HERE): fixed 4-month lookback — replaced by the
    variable lookback; kept only as the comparison baseline in main().
  - A4: Strategy starts at the first month-end with complete momentum
    for all 9 assets at that month's lookback.
  - A5: No absolute-momentum filter in the baseline.
  - B1: VIX source is Yahoo Finance ^VIX daily closes
    (data/vix_cache.csv, registered builder data/pull_vix_cache.py),
    resampled to month-end closes. FRED VIXCLS is NOT in
    data/fred_cache.csv or data/fred_daily_cache.csv, so the yfinance
    path is the operative one; cross-checked identical to the ^VIX
    column of data/taa_prices.csv over Jan 1990-Dec 2006 (max abs diff
    0.0). Pre-2003 VIX values are the CBOE's old-VXO backcast under the
    modern methodology (same caveat as pull_vix_cache.py).
  - B2: A month-end VIX close counts only if the last daily VIX close
    of that calendar month falls within 4 days of month-end (a genuine
    month-end close). This excludes only Oct 2026 in 1990-2026 (cache
    ends 2026-10-09; last close 22 days before month-end) — the last
    signal month is therefore Sep 2026. Calibration window max gap is
    3 days, so endpoints are unaffected.
  - B3: "Mapping these increments by rounding" is read as SEGMENT
    MEMBERSHIP: lookback = segment index + 1, where segment index =
    floor((invVIX - lo) / width) clipped to [0, 11]. A rounding variant
    (lookback = clip(round(1 + 11*(invVIX-lo)/(hi-lo)), 1, 12)) is run
    as a sensitivity in main() — the two readings differ only at
    segment boundaries.
  - B4: Inverse VIX outside the buffered range clips to the nearest
    endpoint segment (1m above VIX 49.20, 12m below VIX 9.66) — the
    buffers make this rare; out-of-range months are counted in main().
  - B5: The Sep 14, 2026 "legacy data workaround" change is paywalled
    and unknown; this build changes ONLY the lookback and keeps the
    root file's universe/splice/cash construction unchanged.

ALGORITHM INTUITION:
  Same cross-sectional momentum bet as fixed SACEMS — rank nine assets
  by recent total return and hold the winners — but the definition of
  "recent" now breathes with market stress. The bet is that investor
  memory itself is regime-dependent: in calm markets investors are slow
  to change their minds, so leadership persists and a long lookback
  (up to 12m) rides winners instead of whipsawing out of them; in
  panics investors change their minds fast, so a short lookback (down
  to 1m) dumps yesterday's winners before they become today's losers.
  The inverse-VIX mapping is CXO's device for choosing that memory
  length without fitting a lookback to the backtest — the lookback is a
  function of a contemporaneous stress gauge, not an optimized constant.

WHEN IT WORKS:
  Trending calm markets where leadership persists — the long lookback
  (7-12m) holds winners through shallow pullbacks instead of rotating
  on noise (the root file's diagnostic: calm-2024 12m Top 1 +26.7% vs
  fixed-4m -0.8%). Also works in sharp stress regimes where the short
  lookback exits fast. In general it should beat fixed-4m exactly where
  fixed-4m whipsaws: long, low-vol trends and fast, high-vol reversals.

WHEN IT DOESN'T:
  Mid-VIX chop (VIX ~15-25, lookbacks 4-7m) where the mapping hovers
  near segment boundaries and the lookback itself flickers month to
  month — the adaptivity adds turnover without adding signal. Correlated
  crashes where everything falls together (ranking can't help; same
  weakness as fixed SACEMS). Slow regime transitions where VIX rises
  gradually: the lookback shortens step by step while the old winners
  are still being held on stale long-lookback rankings. And any period
  where VIX is a poor proxy for investor memory (e.g. VIX suppressed by
  vol-selling flows while leadership is actually rotating).

PAPER-UNIQUE ITEMS:
  - No paper — source is a CXO Advisory web update (Sep 11, 2026) plus
    the Sep 14, 2026 tracked-baseline note. Attribution must say so.
  - Calibration window Jan 1990-Dec 2006 is BEFORE the SACEMS sample
    (assets from Feb 2006) — deliberately out-of-sample by construction;
    the buffers (0.9/1.1) are CXO's, not ours.
  - Lookback range 1-12 months (12 segments); the fixed baseline's 4m
    sits at the VIX 24.32-29.25 band — i.e. fixed-4m is what the
    variable rule does only in moderately stressed months.
  - "By rounding" (B3) is the one ambiguous phrase; segment membership
    is the primary reading, rounding is the reported sensitivity.
  - The Sep 14 "legacy data workaround" change (B5) is unknown and not
    implemented — if it turns out to be a universe/splice change, this
    build's numbers will differ from CXO's tracked model for that reason
    as well as the lookback.

DRAWDOWN ANATOMY (all observed in this build's backtest, full window):
  - Episode: GFC crash leg, Top 1 (worst): peak 2008-07-02 -> trough
    2008-10-23, -37.71%, recovered 2010-10-06.
    Cause: commodity-peak rollover into the GFC crash leg.
    Mechanism: held DBC May-Jul 2008 on L=4-6m into the oil peak, then
    rotated to IWM in Aug (L=5m) into the crash leg; the lookback
    shortened to L=1 only from Sep (GLD) and Oct (CASH) — after the
    damage — because month-end VIX lagged the intra-month panic (VIX
    20.6 on Aug 29 -> 39.4 on Sep 30 -> 59.9 on Oct 31). Deeper than
    fixed-4m (-30.13%).
    Lesson: month-end VIX is a lagging stress gauge in a fast crash;
    the adaptivity shortens too late. A faster (e.g. intra-month) VIX
    trigger would be a different rule, not this one.
    [observed]
  - Episode: 2018 Q4 + COVID chained, Top 1: peak 2018-01-26 -> trough
    2020-03-18, -31.44%, recovered 2020-12-04.
    Cause: two separate declines inside one peak-to-trough window.
    Mechanism: held SPY Jan-Feb 2018 (L=8->5m) then DBC from Mar 2018
    through the 2018 Q4 selloff; Feb-Apr 2020 held TLT on L=1-2m — the
    correct haven, which limited the COVID leg — but the equity never
    fully reset between the two events, so the MaxDD compounds them.
    Lesson: peak-to-trough spans can chain regimes; read the episode
    as two events, not one crash.
    [observed]
  - Episode: 2022 grinding bear, Top 2 / Top 3 (worst for both):
    peak 2022-03-08 -> trough 2023-11-16 (Top 2, -23.05%, recovered
    2025-01-30) / 2023-10-05 (Top 3, -21.67%, recovered 2024-11-22).
    Cause: rate-shock bear — stocks and bonds fell together.
    Mechanism: VIX 20-33 through all of 2022 -> lookbacks 3-5m; the
    rule rotated among losers for ~20 months with no asset trending.
    Lesson: same correlated-crash weakness as fixed SACEMS; the
    variable lookback adds nothing when no asset trends.
    [observed]
  - Episode: 2026 open drawdown, Top 1: peak 2026-01-29 -> trough
    2026-08-04, -25.55%, NOT recovered by end of data (2026-10-26).
    Cause: mid-VIX chop — GLD/DBC/IWM whipsaw.
    Mechanism: held GLD Jan-Feb 2026 (L=6-5m), DBC Mar-May and Jul-Aug
    (L=3-7m), IWM Jun, SPY Sep; VIX 15-25 all year so the lookback
    flickered 3-7m month to month and the ranking chased the previous
    month's winner.
    Lesson: the mapping's middle bands are where the lookback itself
    becomes noise — this is the "mid-VIX chop" failure mode from WHEN
    IT DOESN'T, observed live at the data edge.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved; source is a web update, so a map
    row on promotion needs the web-source treatment).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_sacems_varlb.py`
    (calibration endpoints + lookback distribution + variable-vs-fixed
    per-mode CAGR/Sharpe/MaxDD on the aligned Feb 2007-Sep 2026 window
    and full windows + rounding sensitivity + worst drawdown episodes).
  - Spec: docs/specs/sacems_varlb.md.
  - Literature: docs/literature/web/sacems-variable-lookback/
    (source.md + page copy + full-page PDF).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes) +
    data/vix_cache.csv (daily ^VIX closes) + data/fred_cache.csv
    (FRED DTB3 for the cash leg).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from trading_calendar import month_end  # noqa: E402

# Data sources (tools/gen_data_sources.py convention): the runner downloads
# only yahoo + fmp names; fred series come from the FRED caches; the VIX
# cache is a csv (registered builder pull_vix_cache.py).
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EFA", "EMB", "GLD", "IWM", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv", "vix_cache.csv"],
}

DATA_DIR = os.path.join(_ROOT, "data")
FRED_CACHE = os.path.join(DATA_DIR, "fred_cache.csv")
VIX_CACHE = os.path.join(DATA_DIR, "vix_cache.csv")

# Universe (raw tickers in the shared price frame)
ETF_TICKERS = ["DBC", "EEM", "EMB", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ"]
# Slot names in the working frame (EMB spliced onto EEM; CASH synthetic)
ASSETS = ["DBC", "EM_SLOT", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ", "CASH"]

EM_SWITCH = "2008-01-01"  # EM slot uses EMB from this date (A1)
MAX_LOOKBACK_M = 12  # longest variable lookback, months
CAL_START = "1990-01-01"  # calibration window start (CXO)
CAL_END = "2006-12-31"  # calibration window end (CXO)
BUF_LO = 0.9  # buffer factor, bottom of inverse-VIX range (CXO)
BUF_HI = 1.1  # buffer factor, top of inverse-VIX range (CXO)
N_SEGMENTS = 12  # equal segments of the buffered range (CXO)

# Computed calibration endpoints (see docstring; recomputed at runtime and
# asserted in main() — these are computed values, not published ones).
CAL_LO = 0.020325203812354104
CAL_HI = 0.1034807138436098


# ============================================================
# MODE REGISTRY
# ============================================================
SACEMS_VARLB_MODE_REGISTRY = {
    "sacems_varlb_top1": {
        "label": "SACEMS var-lookback Top 1: hold the single top-ranked asset by inverse-VIX lookback return",
        "n_pick": 1,
        "citation": "CXO Advisory, SACEMS with Inverse VIX-based Lookback Intervals Update (Sep 11, 2026).",
    },
    "sacems_varlb_top2": {
        "label": "SACEMS var-lookback EW Top 2: equal-weight the top 2 by inverse-VIX lookback return",
        "n_pick": 2,
        "citation": "CXO Advisory, SACEMS with Inverse VIX-based Lookback Intervals Update (Sep 11, 2026).",
    },
    "sacems_varlb_top3": {
        "label": "SACEMS var-lookback EW Top 3: equal-weight the top 3 by inverse-VIX lookback return",
        "n_pick": 3,
        "citation": "CXO Advisory, SACEMS with Inverse VIX-based Lookback Intervals Update (Sep 11, 2026).",
    },
}

# Alias expected by the runner's discovery convention
MODE_REGISTRY = SACEMS_VARLB_MODE_REGISTRY


# ============================================================
# VIX — monthly closes, calibration, lookback mapping
# ============================================================
_VIX_CACHE = {}


def _load_vix_monthly() -> pd.Series:
    """Month-end VIX closes (genuine month-ends only, B2).

    Source: data/vix_cache.csv — Yahoo ^VIX daily closes (registered
    builder data/pull_vix_cache.py). A calendar month counts only if its
    last daily VIX close falls within 4 days of month-end; this drops
    only the incomplete Oct 2026 month in 1990-2026. Returns a Series
    indexed by month-end Timestamp.
    """
    if "vix_m" in _VIX_CACHE:
        return _VIX_CACHE["vix_m"]
    if not os.path.exists(VIX_CACHE) or os.path.getsize(VIX_CACHE) == 0:
        raise RuntimeError(
            "[sacems_varlb] data/vix_cache.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_vix_cache.py, "
            "then re-run this strategy."
        )
    v = pd.read_csv(VIX_CACHE, parse_dates=["Date"])
    v = v.set_index("Date")["^VIX"].astype(float).dropna().sort_index()
    last = v.groupby(v.index.to_period("M")).tail(1)
    month_end_ts = last.index.to_period("M").to_timestamp("M")
    gap = (month_end_ts - last.index).days
    keep = gap <= 4
    vix_m = pd.Series(last.values[keep], index=month_end_ts[keep])
    vix_m.index.name = "month_end"
    _VIX_CACHE["vix_m"] = vix_m
    return vix_m


def compute_calibration(vix_m: pd.Series):
    """Inverse-VIX calibration from CXO's Jan 1990-Dec 2006 window.

    Returns dict with raw min/max monthly VIX, buffered inverse-VIX
    endpoints (lo, hi), segment width, and the 13 segment edges.
    """
    cal = vix_m.loc[CAL_START:CAL_END]
    if len(cal) < 200:
        raise RuntimeError(
            f"[sacems_varlb] calibration window {CAL_START}..{CAL_END} "
            f"has only {len(cal)} monthly VIX closes (expected 204)."
        )
    inv = 1.0 / cal
    lo = BUF_LO * float(inv.min())
    hi = BUF_HI * float(inv.max())
    width = (hi - lo) / N_SEGMENTS
    edges = [lo + i * width for i in range(N_SEGMENTS + 1)]
    return {
        "n_months": len(cal),
        "vix_min": float(cal.min()),
        "vix_min_date": cal.idxmin(),
        "vix_max": float(cal.max()),
        "vix_max_date": cal.idxmax(),
        "inv_min": float(inv.min()),
        "inv_max": float(inv.max()),
        "lo": lo,
        "hi": hi,
        "width": width,
        "edges": edges,
    }


def lookback_for_inv(inv_vix: float, lo: float, width: float) -> int:
    """Segment-membership mapping (B3, primary reading).

    Lowest inverse-VIX segment -> 1 month; highest -> 12 months.
    Out-of-range values clip to the nearest endpoint segment.
    """
    idx = int(np.floor((inv_vix - lo) / width))
    idx = min(max(idx, 0), N_SEGMENTS - 1)
    return idx + 1


def lookback_for_inv_round(inv_vix: float, lo: float, hi: float) -> int:
    """Rounding-variant mapping (B3 sensitivity).

    lookback = clip(round(1 + 11*(invVIX-lo)/(hi-lo)), 1, 12).
    """
    x = 1.0 + 11.0 * (inv_vix - lo) / (hi - lo)
    return int(min(max(int(round(x)), 1), 12))


def monthly_lookbacks(vix_m: pd.Series, calib, rounding=False) -> pd.Series:
    """Lookback (months) for each month-end with a genuine VIX close."""
    lo, hi, width = calib["lo"], calib["hi"], calib["width"]
    fn = (
        (lambda v: lookback_for_inv_round(1.0 / v, lo, hi))
        if rounding
        else (lambda v: lookback_for_inv(1.0 / v, lo, width))
    )
    return vix_m.map(fn).rename("lookback")


# ============================================================
# DATA — working frame (copied verbatim from strategy_sacems.py:
# same universe/splice/cash construction; only the lookback differs)
# ============================================================
def _load_dtb3() -> pd.Series:
    """Daily 3-month T-bill rate (%, annualized) from the FRED cache."""
    df = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
    s = pd.to_numeric(df["DTB3"], errors="coerce").ffill()
    s.index = pd.to_datetime(s.index)
    return s


def build_working_frame(prices_daily: pd.DataFrame) -> pd.DataFrame:
    """Daily frame for the 9 SACEMS assets.

    ETFs come from the shared price frame (dividend-adjusted). EM_SLOT is the
    EEM->EMB spliced total-return index (A1). CASH is a synthetic 3m T-bill
    total-return index from FRED DTB3 (A2).
    """
    idx = prices_daily.index
    work = pd.DataFrame(index=idx)
    for t in ["DBC", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ"]:
        if t not in prices_daily.columns:
            raise ValueError(f"Missing required ticker in price frame: {t}")
        work[t] = prices_daily[t].astype(float).ffill()

    # --- EM slot: EEM through Dec 2007, EMB from Jan 2008, chained (A1) ---
    if "EEM" not in prices_daily.columns or "EMB" not in prices_daily.columns:
        raise ValueError("EEM and EMB required for the EM slot splice")
    eem_r = prices_daily["EEM"].astype(float).pct_change()
    emb_r = prices_daily["EMB"].astype(float).pct_change()
    r = eem_r.copy()
    r.loc[EM_SWITCH:] = emb_r.loc[EM_SWITCH:]
    r = r.dropna()
    em_slot = (1.0 + r).cumprod()
    work["EM_SLOT"] = em_slot.reindex(idx).ffill()

    # --- CASH: synthetic 3m T-bill total-return index (A2) ---
    dtb3 = _load_dtb3()
    cash_r = (dtb3 / 100.0 / 252.0).reindex(idx).ffill().fillna(0.0)
    # start the index at the first day with a real rate (no fake backfill)
    first = cash_r[cash_r != 0.0]
    cash_idx = pd.Series(np.nan, index=idx, dtype=float)
    if len(first):
        seg = cash_r.loc[first.index[0] :]
        cash_idx.loc[first.index[0] :] = (1.0 + seg).cumprod().values
    work["CASH"] = cash_idx

    return work[ASSETS]


# ============================================================
# STRATEGY
# ============================================================
class SACEMSVarLB(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SACEMSVarLB":
        key = mode.lower()
        if key not in SACEMS_VARLB_MODE_REGISTRY:
            raise ValueError(f"Unknown sacems_varlb mode: {mode}")
        return SACEMSVarLB(mode=key, **kwargs)

    def __init__(self, mode="sacems_varlb_top1", rounding=False, **kwargs):
        super().__init__(min_history_months=MAX_LOOKBACK_M + 1, **kwargs)
        self.mode = mode
        self.n_pick = SACEMS_VARLB_MODE_REGISTRY[mode]["n_pick"]
        self.rounding = rounding  # B3 sensitivity switch (default: segment)
        self.investable = list(ASSETS)

    def required_tickers(self):
        # Real price tickers (ASSETS contains synthetic EM_SLOT/CASH built
        # inside build_working_frame from EEM/EMB and FRED DTB3). The
        # runner only discovers these via required_tickers.
        return ["DBC", "EFA", "GLD", "IWM", "SPY", "TLT", "VNQ", "EEM", "EMB"]

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, work: pd.DataFrame) -> pd.DataFrame:
        pxm = month_end(work[work.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = work[work.notna().any(axis=1)].groupby(work[work.notna().any(axis=1)].index.to_period("M")).tail(1).index
        pxm = pxm.set_axis(pxm.index.to_period("M")).reindex(_td.to_period("M"))
        pxm.index = _td
        # Variable lookback per signal month, keyed by calendar month.
        vix_m = _load_vix_monthly()
        calib = compute_calibration(vix_m)
        lbs = monthly_lookbacks(vix_m, calib, rounding=self.rounding)
        lbs_by_period = lbs.copy()
        lbs_by_period.index = lbs_by_period.index.to_period("M")
        Bm = pd.DataFrame(0.0, index=pxm.index, columns=self.investable)
        valid_idx = []
        for i, dt in enumerate(pxm.index):
            lb = lbs_by_period.get(dt.to_period("M"), np.nan)
            if pd.isna(lb):
                continue  # no genuine month-end VIX for this month (B2)
            lb = int(lb)
            if i < lb:
                continue  # not enough month-end history for this lookback
            mom = pxm.iloc[i] / pxm.iloc[i - lb] - 1.0
            if not mom.notna().all():
                continue  # incomplete momentum for some asset
            picks = mom.nlargest(self.n_pick).index
            Bm.loc[dt, picks] = 1.0 / len(picks)
            valid_idx.append(dt)
        # drop rows with no signal (no pre-history weight emission)
        Bm = Bm.loc[valid_idx]
        return Bm

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        work = build_working_frame(prices_daily)
        Bm = self._compute_monthly_weights(work)
        if not len(Bm):
            raise ValueError("SACEMS varlb: no valid signal dates")
        return Bm.index[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        work = build_working_frame(prices_daily)
        Bm = self._compute_monthly_weights(work)
        start_date = Bm.index[0]
        self._start_date = start_date
        px = work.loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"SACEMS varlb weights do not sum to 1.0. First bad date: {B_d.index[bad][0]}")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


from taa_common.metrics import stats_95661df as _stats


def _equity_from_res(res):
    """Equity curve from an AlgoResult, same math as strategy_sacems.main.

    Weights from signal month-end T apply from T+1 (B shifted 1 day).
    Returns (equity Series, first active date).
    """
    B = res.B.fillna(0.0)
    X = res.X.reindex(B.index)
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.sum(axis=1) > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return eq, first


def _dd_episodes(eq, top_n=3):
    """Worst drawdown episodes: (peak, trough, depth, recovery date)."""
    dd = eq / eq.cummax() - 1.0
    out = []
    work_dd = dd.copy()
    for _ in range(top_n):
        if len(work_dd) == 0 or work_dd.min() >= 0:
            break
        trough = work_dd.idxmin()
        peak = eq.loc[:trough].idxmax()
        depth = float(work_dd.loc[trough])
        rec = eq.loc[trough:]
        rec = rec[rec >= eq.loc[peak]]
        rec_date = rec.index[0] if len(rec) else None
        out.append((peak, trough, depth, rec_date))
        # mask out this episode (peak..recovery) and repeat
        end = rec_date if rec_date is not None else eq.index[-1]
        mask = (work_dd.index >= peak) & (work_dd.index <= end)
        work_dd = work_dd.mask(mask)
    return out


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback
    from strategy_sacems import SACEMSMomentum

    print("=" * 76)
    print("SACEMS with INVERSE-VIX VARIABLE LOOKBACK — LABELED RECONSTRUCTION")
    print("CXO Advisory, Sep 11, 2026 update (tracked baseline since Sep 14).")
    print("No published results table exists in the free text (paywalled) —")
    print("validation below is variable-vs-fixed on our own data only.")
    print("=" * 76)

    # --- Calibration: recompute from data, assert vs docstring values ---
    vix_m = _load_vix_monthly()
    calib = compute_calibration(vix_m)
    print("\n--- CALIBRATION (monthly VIX closes Jan 1990-Dec 2006) ---")
    print(
        f"  months: {calib['n_months']} | VIX min {calib['vix_min']:.2f} "
        f"({calib['vix_min_date'].date()}) | VIX max {calib['vix_max']:.2f} "
        f"({calib['vix_max_date'].date()})"
    )
    print(f"  invVIX range: [{calib['inv_min']:.6f}, {calib['inv_max']:.6f}]")
    print(f"  buffered lo={calib['lo']:.6f} hi={calib['hi']:.6f} width={calib['width']:.6f}")
    print("  segment edges (invVIX): " + ", ".join(f"{e:.5f}" for e in calib["edges"]))
    print("  equiv VIX cutoffs: " + ", ".join(f"{1.0 / e:.2f}" for e in calib["edges"]))
    assert abs(calib["lo"] - CAL_LO) < 1e-9, "docstring CAL_LO stale!"
    assert abs(calib["hi"] - CAL_HI) < 1e-9, "docstring CAL_HI stale!"
    print("  [assert] recomputed endpoints match the docstring values.")

    lbs = monthly_lookbacks(vix_m, calib)
    lbs_r = monthly_lookbacks(vix_m, calib, rounding=True)
    sig = lbs.loc["2006-01-01":]
    print(f"\n--- LOOKBACK DISTRIBUTION (signal months, {sig.index[0].date()} -> {sig.index[-1].date()}) ---")
    dist = sig.value_counts().sort_index()
    for lb in range(1, 13):
        n = int(dist.get(lb, 0))
        print(f"  L={lb:2d}m: {n:3d} months ({100.0 * n / len(sig):5.1f}%)")
    print(f"  mean lookback: {sig.mean():.2f}m | median: {int(sig.median())}m")
    n_clip_lo = int((1.0 / vix_m.loc["2007-01-01":] < calib["lo"]).sum())
    n_clip_hi = int((1.0 / vix_m.loc["2007-01-01":] > calib["hi"]).sum())
    print(
        f"  out-of-range months (clipped, B4): {n_clip_lo} below lo "
        f"(VIX > 49.20 -> 1m), {n_clip_hi} above hi (VIX < 9.66 -> 12m)"
    )
    n_diff = int((lbs != lbs_r).sum())
    print(f"  segment-vs-rounding mapping differs in {n_diff} of {len(lbs)} months (B3 sensitivity)")

    print("\nLoading prices (SACEMS universe)...")
    prices = load_prices_with_fallback(ETF_TICKERS)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    eqs_var, eqs_fix = {}, {}
    for mode in SACEMS_VARLB_MODE_REGISTRY:
        algo = SACEMSVarLB.from_registry(mode)
        print(f"\n>>> Running varlb: {mode}")
        res = algo.run(prices)
        eq, first = _equity_from_res(res)
        assert eq.notna().all() and (eq > 0).all(), "degenerate equity!"
        eqs_var[mode] = eq
        s = _stats(eq)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")
    for mode in ("sacems_top1", "sacems_top2", "sacems_top3"):
        algo = SACEMSMomentum.from_registry(mode)
        print(f"\n>>> Running fixed-4m: {mode}")
        res = algo.run(prices)
        eq, first = _equity_from_res(res)
        eqs_fix[mode] = eq
        s = _stats(eq)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")

    # --- Headline comparison: aligned window Feb 2007 -> Sep 2026 ---
    print("\n>>> ALIGNED variable-vs-fixed (Feb 2007 -> Sep 2026) <<<")
    print(
        f"  {'mode':20s} {'varlb CAGR':>10s} {'fixed CAGR':>10s} "
        f"{'dCAGR':>7s} {'varlb Sh':>8s} {'fixed Sh':>8s} "
        f"{'varlb DD':>9s} {'fixed DD':>9s}"
    )
    a0, a1 = pd.Timestamp("2007-02-28"), pd.Timestamp("2026-09-30")
    for vm, fm in zip(SACEMS_VARLB_MODE_REGISTRY, ("sacems_top1", "sacems_top2", "sacems_top3")):
        sv = _stats(eqs_var[vm].loc[a0:a1] / eqs_var[vm].loc[a0:a1].iloc[0])
        sf = _stats(eqs_fix[fm].loc[a0:a1] / eqs_fix[fm].loc[a0:a1].iloc[0])
        print(
            f"  {vm:20s} {sv['CAGR']:>10.2%} {sf['CAGR']:>10.2%} "
            f"{sv['CAGR'] - sf['CAGR']:>+7.2%} {sv['Sharpe']:>8.2f} "
            f"{sf['Sharpe']:>8.2f} {sv['MaxDD']:>9.2%} {sf['MaxDD']:>9.2%}"
        )

    # --- Full windows ---
    print("\n>>> FULL WINDOWS (each mode's own start) <<<")
    for vm, fm in zip(SACEMS_VARLB_MODE_REGISTRY, ("sacems_top1", "sacems_top2", "sacems_top3")):
        sv, sf = _stats(eqs_var[vm]), _stats(eqs_fix[fm])
        print(
            f"  {vm}: {eqs_var[vm].index[0].date()}->"
            f"{eqs_var[vm].index[-1].date()} CAGR {sv['CAGR']:.2%} "
            f"Sharpe {sv['Sharpe']:.2f} MaxDD {sv['MaxDD']:.2%}"
        )
        print(
            f"  {fm}: {eqs_fix[fm].index[0].date()}->"
            f"{eqs_fix[fm].index[-1].date()} CAGR {sf['CAGR']:.2%} "
            f"Sharpe {sf['Sharpe']:.2f} MaxDD {sf['MaxDD']:.2%}"
        )

    # --- Rounding sensitivity (aligned window) ---
    print("\n>>> B3 SENSITIVITY: rounding mapping vs segment mapping (aligned window) <<<")
    for mode in SACEMS_VARLB_MODE_REGISTRY:
        algo = SACEMSVarLB.from_registry(mode, rounding=True)
        res = algo.run(prices)
        eq, _ = _equity_from_res(res)
        s = _stats(eq.loc[a0:a1] / eq.loc[a0:a1].iloc[0])
        sv = _stats(eqs_var[mode].loc[a0:a1] / eqs_var[mode].loc[a0:a1].iloc[0])
        print(
            f"  {mode}: rounding CAGR {s['CAGR']:.2%} Sharpe "
            f"{s['Sharpe']:.2f} MaxDD {s['MaxDD']:.2%} | segment "
            f"CAGR {sv['CAGR']:.2%} Sharpe {sv['Sharpe']:.2f} MaxDD "
            f"{sv['MaxDD']:.2%}"
        )

    # --- Worst drawdown episodes (variable lookback, full window) ---
    print("\n>>> WORST DRAWDOWN EPISODES (variable lookback, observed) <<<")
    for mode in SACEMS_VARLB_MODE_REGISTRY:
        print(f"  {mode}:")
        for peak, trough, depth, rec in _dd_episodes(eqs_var[mode]):
            r = rec.date() if rec is not None else "not recovered by end"
            print(f"    peak {peak.date()} -> trough {trough.date()}: {depth:.2%} | recovered {r}")

    # --- Turnover: allocation changes per year ---
    print("\n>>> TURNOVER (allocation changes/yr, aligned window) <<<")
    for vm, fm in zip(SACEMS_VARLB_MODE_REGISTRY, ("sacems_top1", "sacems_top2", "sacems_top3")):
        for label, cls, m in (("varlb", SACEMSVarLB, vm), ("fixed", SACEMSMomentum, fm)):
            algo = cls.from_registry(m)
            work = build_working_frame(prices)
            Bm = algo._compute_monthly_weights(work)
            Bm = Bm.loc[a0:a1]
            yrs = (Bm.index[-1] - Bm.index[0]).days / 365.25
            ch = int((Bm != Bm.shift(1)).any(axis=1).sum())
            print(
                f"  {vm if label == 'varlb' else fm} ({label}): "
                f"{ch} allocation changes over {yrs:.1f}y "
                f"= {ch / yrs:.1f}/yr"
            )
    print("\nDone.")


if __name__ == "__main__":
    main()

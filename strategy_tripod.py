#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NASDAQ LEVERAGE "TRIPOD" + "VOL TARGET" — imtaehyun/tripod-signal (GitHub, 2026).

Two fully-disclosed DAILY rules answering "how much Nasdaq leverage should I
carry today?" — Tripod (four discrete gears from a 250-day MA regime + 10-day
average VIX + 52-week drawdown) and Vol Target (four latched MAs voted, then
sized inversely to realised volatility). Both trade TQQQ (3x Nasdaq-100),
QLD/QQQ (1.5x blend) and a T-bill leg.

SOURCE:
  - Repo: imtaehyun/tripod-signal, "Daily signal dashboard for a disclosed
    Nasdaq trend-following leverage rule." Created 2026-09-13, updated
    2026-10-27. https://github.com/imtaehyun/tripod-signal
    (cloned and read in full 2026-10-27: README.md, scripts/params.py,
    scripts/signal.py, scripts/voltarget.py, docs/adr/0002, 0004, 0005).
  - Tripod rule: published in full by the Korean YouTube channel
    송팀장 on 2026-09-01. The repo is an INDEPENDENT REIMPLEMENTATION
    (no affiliation with, or endorsement from, the channel). Attribution
    is to YouTube, NOT to a paper — there is no paper behind either rule.
  - Vol Target trend signal: Mallik (@RealTQQQTrader), published on
    YouTube (B The Trader); the volatility sizing on top of it is the
    repo author's own. Mallik's own rule has no vol sizing.
  - Replication status: FAITHFUL RECONSTRUCTION of the repo's stated
    rules (params.py + signal.py + voltarget.py). The repo itself
    independently reproduces five of the source video's six published
    trade statistics without fitting (see validation below).
  - What was implemented: Tripod — NDX/QQQ close vs 250-day SMA with
    asymmetric hysteresis (up above MA x 1.01, down below MA x 0.95,
    carry between), 10-day average VIX, drawdown from the trailing-252
    session high close; gears G3 (100% TQQQ), G15_UP / G15_DOWN
    (50% QQQ + 50% QLD), CASH (100% T-bill leg). Vol Target — vote =
    share of 50/100/200/250-day SMAs latched on (on above MA x 1.01,
    off below MA x 0.99, carry between); rvol = mean of 20-day and
    60-day annualised stdev of daily returns; raw = vote x 0.35 /
    (3 x rvol), clamped [0, 1], snapped to a 5pp grid, adopted only
    once >= 10pp from the current holding; weight = fraction in TQQQ,
    rest in the T-bill leg. Both rules: read after the close, trade the
    next session (see deviation D3 on fill convention).
  - Deviations (this build):
    (D1) SIGNAL INDEX: the source judges on ^NDX (Nasdaq-100 index).
    data/taa_prices.csv carries NDX only 1985-10-01 to 2023-05-23
    (the panel stops updating it), while QQQ runs through 2026-10-26.
    The live build therefore judges on QQQ adjusted closes as the
    Nasdaq-100 proxy, labelled here. A separate NDX-based replay
    (1985-2023) is run for trade-frequency validation against the
    source's 35-year statistics. QQQ adjusted closes include
    dividends (a total-return series vs the source's price index);
    the effect on SMA regime calls is second-order and is NOT
    adjusted for.
    (D2) T-BILL LEG: the source holds SGOV (0-3m T-bills). SGOV is
    NOT in data/taa_prices.csv, so BIL (1-3m T-bills, 2007-05-30-)
    is used as the proxy. The source prices the SGOV-vs-cash choice
    at 1.99pp CAGR / 0.08 MAR and the SGOV expense drag at 0.14pp;
    BIL's 13.6bp expense ratio vs SGOV's 9bp makes the substitution
    worth ~0.05pp/yr — immaterial, and labelled here.
    (D3) EXECUTION FILL: the source says "trade the next session"
    and its params.py records execution "next_open"; its lab measures
    "lag=1". With daily closes only, the build's primary fill is
    next-session-open approximated by that session's close-to-close
    return (weight decided at close t earns the return of day t+1,
    i.e. weights shifted 1 session). A next-close fill (weights
    shifted 2 sessions) is reported as a sensitivity. The source's
    deployed system decides at 15:45 ET and trades the SAME close
    (ADR 0005: worth ~8pp of MaxDD per unit of average leverage) —
    that intraday variant is NOT implemented here; it needs intraday
    prices the library does not carry.
    (D4) TRADABLE WINDOW: TQQQ starts 2010-02-11, so the real-ETF
    backtest runs 2010-02-11 to 2026-10-26. The source's published
    Vol Target window is ~41y (1986-2026) on a SYNTHETIC TQQQ series
    from its separate lab (calibrated against real TQQQ to 326.2x vs
    the actual 326.7x over 2010-2026). The 41y window predates TQQQ
    and CANNOT be matched with real ETFs; this build reports the
    16.7y overlap window and the comparison is labelled as such.
    No synthetic TQQQ is fabricated here — the source itself refuses
    to do that in the dashboard for the same reason.
  - Published numbers (source lab, ~41y, synthetic TQQQ, lag=1,
    target_vol 0.35): Vol Target, SGOV leg — 18.1% CAGR / -40.4%
    MaxDD / 0.45 MAR; cash-at-0% leg 16.2% / -43.5% / 0.37;
    full T-bill-rate leg 18.2% / -40.3% / 0.45. NDX buy-and-hold
    14.2% (target_vol 0.20 floor: 10.7%, LOSES to NDX B&H).
    Tripod: the source author's own backtest is 24.7% CAGR at
    next-session execution (44.3% at same-close execution — the
    repo's CONTEXT.md states same-close execution "inflated" it
    from 24.7% to 44.3%; the 35y window is synthetic TQQQ). Only
    six trade statistics were published alongside it (see
    validation below). No Sharpe is published for either rule.
    CORRECTION 2026-10-27 (deep hunt): this file previously said
    Tripod had NO return figures published — wrong; CONTEXT.md,
    missed in the seed capture, states the 24.7%/44.3% pair. Our
    26.80% (2010-2026, lag=1) is consistent with 24.7% on the
    longer synthetic window, windows differing.
  - Validation (this build, 2026-10-27 — see main() output):
    Tripod replay on NDX 1991-2023 reproduces the source's trade
    statistics (span, trades/yr, median gap, zero-change years,
    longest quiet stretch) — see WHERE TO FIND RESULTS. Downshifts
    do NOT reconcile (source 55 vs this replay ~142), exactly as the
    source itself documents: a counting-convention difference, not a
    parameter error (of ~127 contiguous episodes outside 3x, ~55
    last >= 4 days — the source appears to merge brief round trips
    without saying so). Left documented, not fitted.
    CROSS-CHECK AGAINST THE SOURCE'S OWN CODE: running the repo's
    scripts/signal.py --stats on its committed data (2026-10-27)
    gives Tripod span 35.8y, 288 gear changes, 283 trade events,
    142 downshifts, 7.9 changes/yr, median gap 6d, longest quiet
    1,001d, zero years 2001/2002/2013/2014/2017 — our NDX replay
    (282 changes, 277 trades, 140 downshifts, 8.46/yr, median gap
    6d, longest quiet 1,001d, same zero years) matches it to within
    the shorter window (panel NDX ends 2023-05-23 vs the repo's
    2026-10-26). The replay logic is therefore verified against the
    source implementation, not just its prose.
    VOL TARGET PROSE-vs-CODE DISCREPANCY (found 2026-10-27): the
    repo's prose claims avg leverage 1.9x and "sits in cash 51.5%
    of the time", but its OWN committed replay measures avg weight
    48.9% / avg leverage 1.47x / fully-cash days 12.8% — and our
    independent replay measures 48.1% / 1.44x / 13.6% on NDX
    (50.6% / 1.52x / 17.4% fully-cash on QQQ). The 51.5% DOES
    reconcile as the average CASH-LEG SHARE (1 - avg weight =
    ~51%), not the share of fully-cash days. The 1.9x does NOT
    reconcile with the code at target_vol 0.35 (it would need avg
    weight ~63%, i.e. target_vol ~0.50) and is treated here as
    stale prose; the code-measured 1.44-1.47x is authoritative.
    CORROBORATION 2026-10-27 (deep hunt): the repo's CONTEXT.md,
    missed in the seed capture, states target vol is "currently
    50%" — consistent with the ~0.50 implied by the 1.9x prose,
    but NOT with params.py's committed 0.35. The 50% is an
    unverifiable live-deployment claim; the build's 0.35
    (params.py) and code-measured 1.44-1.47x stand.
    Vol Target on real ETFs 2010-2026 is reported against the
    published 18.1% / -40.4% / 0.45 with the window caveat above.

ALGORITHM INTUITION:
  Tripod: leverage is a dial, not a switch. A single 250-day trend
  regime decides direction; VIX (fear) and drawdown (fatigue) decide
  how much leverage the trend deserves. The asymmetric hysteresis
  (+1% to enter up, -5% to flip down) encodes "exit carefully, enter
  quickly": a shallow dip does not de-gear you, but once the trend
  breaks you get out of 3x fast. The 1.5x gear is the interesting
  invention — in a downtrend with calm VIX it stays 1.5x long rather
  than going to cash, i.e. the rule believes a calm downtrend is a
  buying opportunity, and only panics (VIX >= 18 in a downtrend)
  into cash. G15_UP and G15_DOWN hold the identical book, so moving
  between them costs no orders at all.
  Vol Target: read the trend as a PROPORTION (how many of the four
  MAs agree) and then divide by how violently the index is moving.
  A 3x ETF's rebalancing decay is -(L^2-L)/2 x sigma^2 = -3 x sigma^2
  at L=3, and the source measures the top vol quintile decaying
  16.7x faster than the bottom. Sizing inversely to sigma pins that
  decay term to a constant instead of letting it explode in crises.
  The latching is what makes the rule runnable at all: without it,
  one MA crossing moves the target ~25pp straight through the 10pp
  deadband, producing 45pp round trips on consecutive days (95
  same-week reversals unlatched vs 9 latched; 35.5 trades/yr vs
  21.9/yr, costing ~0.7pp CAGR and slightly IMPROVING MaxDD).

WHEN IT WORKS:
  Tripod: long, clean Nasdaq trends with contained volatility —
  the G3 gear (100% TQQQ) compounds 3x through multi-year uptrends
  (the 2013-2021 regime is the canonical case: five zero-change
  years in the source's own statistics include 2013/2014/2017).
  Vol Target: works when volatility is mean-reverting and trends
  persist — it de-levers into vol spikes (sizing down exactly when
  3x decay is worst) and re-levers as vol normalises. Both rules
  work when the Nasdaq-100 trend is the dominant market fact.

WHEN IT DOESN'T:
  Tripod: choppy, range-bound Nasdaq (whipsaw around the 250-day MA
  with VIX hovering near 18/28) — the hysteresis band absorbs some
  of this but the gear still flips; and V-shaped crashes where the
  -5% down band is slow to trigger (the 2020 COVID crash: the rule
  is in 3x into the fastest leg down). Vol Target: volatility
  REGIME SHIFTS — rvol is backward-looking, so a vol spike that
  persists (2008, 2022) leaves it over-levered into the spike's
  early days and under-levered through the recovery; and the 10pp
  deadband + 5pp grid mean it is always a step behind a fast move.
  Both: a Nasdaq-100 secular bear (2000-2002) — the rules limit the
  damage (cash/1.5x gears) but cannot manufacture return; and any
  period where QQQ's dividend-adjusted closes diverge from ^NDX
  price behaviour (the D1 proxy gap) — small, but real.

PAPER-UNIQUE ITEMS:
  - There is no paper. Source is YouTube (Tripod: 송팀장, 2026-09-01;
    Vol Target signal: Mallik/@RealTQQQTrader) plus the repo author's
    own vol sizing. Attribution must say so on promotion.
  - Tripod: MA length 250 (INFERRED — transcript mixes "250" and
    "251"), MA kind SMA (INFERRED), 52-week-high basis = closing high
    (INFERRED), reference index ^NDX (INFERRED — "나스닥 지수" is
    ambiguous between Composite and 100). All four marked INFERRED in
    the source's params.py and ADR 0002; carried here verbatim.
  - Tripod thresholds: up above MA x 1.01, down below MA x 0.95;
    VIX10 (10-day average, NOT daily VIX) hot 28, panic 18;
    drawdown trigger -9% from trailing-252-session high close.
  - Vol Target: MA lengths [50, 100, 200, 250], latch bands +/-1%;
    vol windows [20, 60] days, annualised, mean of the two; vol floor
    0.05; target_vol 0.35 (a RISK BUDGET, not an optimum — block
    bootstrap 90% CI on MAR differences is +/-0.07, wider than the
    gap between any two target_vol values worth considering);
    weight step 5pp, rebalance band 10pp; max weight 1.0.
  - Execution: read after the close, trade the next session;
    ~8 trades/yr (Tripod), ~22 trades/yr (Vol Target).
  - Cash leg: SGOV in the source (BIL here, D2); the idle leg earns
    T-bills, worth 1.99pp CAGR vs 0% cash at target_vol 0.35.

DRAWDOWN ANATOMY (source-published + this build — observed):
  - Source-published: Vol Target (41y, synthetic TQQQ, SGOV leg)
    MaxDD -40.4%, MAR 0.45. The worst episodes are the leveraged
    Nasdaq drawdowns the sizing only partly tames: the 2000-2002
    dot-com unwind and the 2022 rate-shock bear are the natural
    candidates (the rule is 3x into falling, high-vol Nasdaq), but
    the source publishes NO per-episode breakdown — the -40.4% is a
    single headline number, and no episode dates are stated. Do NOT
    invent episode dates for the source's number.
  - Source-published: Tripod's author backtest is 24.7% CAGR at
    next-session execution (44.3% same-close, inflated — see
    SOURCE; corrected 2026-10-27, this file previously said NO
    return figures existed). No Tripod drawdown figure is
    published — only the return pair and trade-frequency
    statistics. Any Tripod drawdown quoted from this build is
    OURS, not the source's.
  - This build — observed (real ETFs, 2010-02-11 to 2026-10-26,
    next-open fill lag=1; QQQ B&H over the same window 19.36% /
    0.961 Sharpe / -35.12% MaxDD for reference):
    TRIPOD: 26.80% CAGR / 0.753 Sharpe / -58.17% MaxDD / MAR 0.461
    ($52.42 per $1). Worst drawdown: peak 2015-07-20 (in G3, 100%
    TQQQ) to trough 2016-06-27 — the rule held 3x into the Aug 2015
    crash leg, de-geared to CASH by 2015-08-24, sat in cash through
    the Feb 2016 low, and re-entered at 1.5x by Jun 2016. Mechanism:
    the -5% down band is slow by construction (hysteresis), so a
    fast first leg down is always taken at 3x; the 2015-16 chop then
    whipsawed the gear. Lesson: Tripod's MaxDD is dominated by the
    first leg of a crash, not by the bear market that follows.
    VOL TARGET: 20.96% CAGR / 0.790 Sharpe / -36.69% MaxDD / MAR
    0.571 ($23.87 per $1). Worst drawdown: peak 2011-02-16 to
    trough 2011-12-21 — the 2011 choppy decline: vol stayed high
    enough to keep the TQQQ weight low, but the weight never went
    to zero (vote rarely 0/4 in a sideways market), so the rule
    bled slowly at ~1x average leverage through a grinding year.
    Mechanism: partial weights in a grinding, high-vol decline —
    the vol sizing caps the damage but cannot eliminate it.
    EXECUTION-TIMING SENSITIVITY (measured, same window): with a
    next-CLOSE fill (lag=2) instead of next-open (lag=1), Tripod
    jumps to 34.22% / 0.875 / -58.14% / MAR 0.589 and Vol Target
    to 21.08% / 0.786 / -46.81% / MAR 0.450. The driver is
    mean-reversion on the day after a gear change: after de-gear
    decisions TQQQ averages +1.79% the next day (n=95, median
    +1.78%); after re-gear decisions it averages -1.17% (n=91).
    The rules are systematically one day late relative to the
    bounce — the same phenomenon the source's ADR 0005 prices at
    ~8pp of MaxDD per unit of leverage for its 15:45 same-close
    decision. Any promotion must carry this: the edge is heavily
    execution-timing dependent, and the lag=1 numbers above are
    the conservative (next-open) reading.
  - Verdict vs published (Vol Target): on the 16.7y tradable
    overlap window our 20.96% / -36.69% / MAR 0.571 beats the
    published 41y 18.1% / -40.4% / 0.45 — but the windows are not
    comparable (ours excludes 1987, 2000-02, 2008; the published
    window includes them). Treat as "consistent with the published
    numbers on the overlap window", NOT as a replication of them.

WHERE TO FIND RESULTS:
  - Promoted 2026-10-31 from research/sandbox/sandbox_strategy_tripod.py
    to strategy_tripod.py at the repo root (sandbox copy retained as a
    record). Paper-map row and PROMOTED.md row are proposed to the
    coordinator with this promotion (this file's author does not edit
    shared files); the source is not a paper, so the map row needs the
    web-source treatment.
  - Full-library run context at promotion: Oct 31, 2026 post-split
    full run (data_as_of 2026-10-30, data/final_summary_report.csv;
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined).
    NOTE: tripod was still sandbox-only during that run, so its
    modes do NOT appear in that CSV; its first root-library figures
    will come from the next full run. The per-mode figures below
    are the sandbox validation figures, not that run's output.
  - Validation (kept verbatim from the Oct 27-28, 2026 sandbox
    validation; do not drop the coverage caveat): Vol Target
    20.96% CAGR / 0.790 Sharpe / -36.69% MaxDD / MAR 0.571 vs
    published 18.1% / -40.4% / 0.45; Tripod 26.80% / 0.753 /
    -58.17% / MAR 0.461 vs author backtest 24.7% CAGR (no Sharpe /
    MaxDD published for Tripod). COVERAGE CAVEAT: ours covers
    2010+ only and excludes 1987, 2000-02, and 2008, while the
    published Vol Target window is ~41y on synthetic TQQQ — the
    windows are not comparable, so treat the comparison as
    "consistent on the overlap window", NOT as a replication.
  - Strategy-specific: run `python3 strategy_tripod.py`
    (per-mode CAGR/Sharpe/MaxDD/MAR + Tripod trade-frequency stats
    on NDX 1991-2023 vs the source's six statistics + Vol Target
    trade stats + next-close-fill sensitivity). CI test:
    tests/test_tripod.py.
  - Spec: docs/specs/tripod.md.
  - Literature: docs/literature/web/tripod-signal/ (source.md +
    README.md copy; PDF best-effort — see source.md).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes;
    registered builder pull_taa_prices.py). NDX ends 2023-05-23 in
    the panel; QQQ/TQQQ/QLD/BIL/^VIX run through 2026-10-26.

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
  DAILY-CADENCE FLAG: these are DAILY rules, a deliberate deviation
  from the library's month-end convention. Do NOT "fix" this by
  converting to month-end signals — that would be a different
  strategy. If the library ever gains a daily-signal runner, this
  file's _compute_daily_weights is the entry point.
"""

import os
import sys
import warnings
from collections import Counter

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: this file lives at the repo root, so the root IS _HERE.
# (The sandbox copy used dirname(dirname(_HERE)) to climb out of
# research/sandbox/; that anchoring would point one level above the repo
# here and must NOT be restored.)
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Required data cache (registered builder: data/pull_taa_prices.py).
# No-op while data/taa_prices.csv exists and is non-empty.
ensure_cache("taa_prices.csv")

# Explicit data sources (declare-then-use; SELF_LOADING exempt, see below).
# All series are read from data/taa_prices.csv (Yahoo-sourced daily closes).
DATA_SOURCES = {
    "yahoo": ["NDX", "QQQ", "^VIX", "TQQQ", "QLD", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# --- Universe -----------------------------------------------------------------
SIGNAL_TICKER = "QQQ"  # Nasdaq-100 proxy for the live build (deviation D1)
TICKERS = ["TQQQ", "QLD", "QQQ", "BIL"]  # BIL = T-bill leg (SGOV proxy, D2)
START = "2010-02-11"  # TQQQ inception — first day all four legs trade

# --- Tripod parameters (scripts/params.py; INFERRED items flagged in docstring)
TRIPOD = {
    "ma_length": 250,
    "up_band": 0.01,  # close > MA x 1.01 -> up
    "down_band": 0.05,  # close < MA x 0.95 -> down
    "vix_ma_length": 10,  # 10-day average of VIX closes
    "vix_hot": 28.0,  # uptrend: >= this de-gears 3x -> 1.5x
    "vix_panic": 18.0,  # downtrend: >= this goes to 100% cash
    "dd_lookback": 252,  # trailing sessions for the 52-week high close
    "dd_trigger": -0.09,  # drawdown deeper than -9% de-gears 3x -> 1.5x
}

# --- Vol Target parameters (scripts/params.py VOLTARGET)
VOLTARGET = {
    "ma_lengths": [50, 100, 200, 250],
    "ma_band": 0.01,  # latch: on above MA x 1.01, off below MA x 0.99
    "vol_windows": [20, 60],  # annualised stdev of daily returns, then averaged
    "vol_floor": 0.05,
    "target_vol": 0.35,  # RISK BUDGET, not an optimum
    "etf_leverage": 3.0,  # TQQQ
    "max_weight": 1.0,
    "weight_step": 0.05,  # target snapped to a 5pp grid
    "rebalance_band": 0.10,  # adopt only once >= 10pp from current holding
}

GEAR_WEIGHTS = {
    "G3": {"TQQQ": 1.0},
    "G15_UP": {"QQQ": 0.5, "QLD": 0.5},
    "G15_DOWN": {"QQQ": 0.5, "QLD": 0.5},
    "CASH": {"BIL": 1.0},
}
GEAR_LEVERAGE = {"G3": 3.0, "G15_UP": 1.5, "G15_DOWN": 1.5, "CASH": 0.0}

MODE_REGISTRY = {
    "tripod": {"label": "Tripod — 250d MA regime + VIX10 + 52w DD, 4 gears (TQQQ / QQQ+QLD / BIL)"},
    "voltarget": {"label": "Vol Target — 4 latched MAs voted, vol-sized TQQQ weight, rest BIL (target_vol 0.35)"},
    "qqq_bh": {"label": "QQQ buy-and-hold benchmark (Nasdaq-100 proxy)"},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TripodAlgo": ["tripod", "voltarget", "qqq_bh"]}

_CACHE = {}


def _load():
    """Load the panel: signal series (QQQ, NDX) + VIX + the four legs."""
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[tripod] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    cols = ["Date", "NDX", "QQQ", "^VIX"] + TICKERS
    df = pd.read_csv(path, usecols=cols, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]  # drop all-NaN weekend rows
    _CACHE["px"] = df
    return df


def _tripod_replay(closes, vix):
    """Replay the Tripod rule on one signal series (source scripts/signal.py).

    closes: Series of closes (valid closes only). vix: Series of VIX closes.
    Returns (gears, events, rows): gears is a Series of gear keys indexed by
    the signal calendar (None before first live day); events is a list of
    gear-change dicts with the source's orders_for() trade flag; rows holds
    the per-day diagnostics.
    """
    cal = closes.index
    v = vix.reindex(cal).ffill()
    c = closes.values.astype(float)
    vv = v.values.astype(float)
    n = len(c)
    ma_n = TRIPOD["ma_length"]
    vix_n = TRIPOD["vix_ma_length"]
    dd_n = TRIPOD["dd_lookback"]

    ma = pd.Series(c).rolling(ma_n).mean().values
    v10 = pd.Series(vv).rolling(vix_n).mean().values
    peak = pd.Series(c).rolling(dd_n).max().values
    dd = np.where(np.isfinite(peak), c / peak - 1.0, np.nan)

    regime = None  # "up" / "down" / None
    gear = None
    gears = pd.Series(index=cal, dtype=object)
    events = []
    for i in range(n):
        if np.isfinite(ma[i]):
            if c[i] > ma[i] * (1 + TRIPOD["up_band"]):
                regime = "up"
            elif c[i] < ma[i] * (1 - TRIPOD["down_band"]):
                regime = "down"
            # in between: carry the previous regime forward
        new_gear = gear
        if regime is not None and np.isfinite(v10[i]) and np.isfinite(dd[i]):
            if regime == "up":
                if v10[i] < TRIPOD["vix_hot"] and dd[i] >= TRIPOD["dd_trigger"]:
                    new_gear = "G3"
                else:
                    new_gear = "G15_UP"
            else:
                new_gear = "G15_DOWN" if v10[i] < TRIPOD["vix_panic"] else "CASH"
            if new_gear != gear:
                before = GEAR_WEIGHTS[gear] if gear else {}
                after = GEAR_WEIGHTS[new_gear]
                sell = [t for t in before if t not in after]
                buy = [t for t in after if t not in before]
                events.append(
                    {
                        "date": cal[i],
                        "from": gear,
                        "to": new_gear,
                        "sell": sell,
                        "buy": buy,
                        "trade": bool(sell or buy),  # G15_UP<->G15_DOWN: no orders
                        "orders": len(sell) + len(buy),
                    }
                )
            gear = new_gear
        gears.iloc[i] = gear
    return gears, events


def _tripod_stats(gears, events, label):
    """Trade-frequency statistics in the source's own terms (signal.py)."""
    live = gears.dropna()
    if len(live) == 0:
        return {"label": label, "live_days": 0}
    first, last = live.index[0], live.index[-1]
    span = (last - first).days / 365.25
    real = [e for e in events if e["from"] is not None]
    trades = [e for e in real if e["trade"]]
    downshifts = [e for e in real if GEAR_LEVERAGE[e["to"]] < GEAR_LEVERAGE[e["from"]]]
    by_year = Counter(e["date"].year for e in trades)
    years = {d.year for d in live.index}
    zero_years = sorted(y for y in years if by_year[y] == 0)
    marks = [first] + [e["date"] for e in trades]
    gaps = [(b - a).days for a, b in zip(marks, marks[1:], strict=False)]
    gaps.append((last - marks[-1]).days)
    gaps = sorted(gaps)
    return {
        "label": label,
        "span_years": round(span, 1),
        "sessions": len(live),
        "gear_changes": len(real),
        "gear_changes_per_year": round(len(real) / span, 2) if span else np.nan,
        "trades": len(trades),
        "trades_per_year": round(len(trades) / span, 2) if span else np.nan,
        "orders": sum(e["orders"] for e in real),
        "downshifts": len(downshifts),
        "median_gap_days": gaps[len(gaps) // 2] if gaps else None,
        "longest_quiet_days": max(gaps) if gaps else None,
        "zero_trade_years": zero_years,
    }


def _voltarget_replay(closes):
    """Replay the Vol Target rule on one signal series (source voltarget.py).

    Returns (weights, events, stats): weights is a Series of the TQQQ
    fraction indexed by the signal calendar (None before first live day).
    """
    c = closes.values.astype(float)
    dates = closes.index
    n = len(c)
    lengths = VOLTARGET["ma_lengths"]
    windows = VOLTARGET["vol_windows"]
    step, band = VOLTARGET["weight_step"], VOLTARGET["rebalance_band"]
    band_pct = VOLTARGET["ma_band"]

    rets = np.concatenate([[0.0], c[1:] / c[:-1] - 1.0])
    first = max(max(lengths) - 1, max(windows))

    cs = pd.Series(c)
    mas = {L: cs.rolling(L).mean().values for L in lengths}
    vols = []
    for w in windows:
        vols.append(pd.Series(rets).rolling(w).std(ddof=1).values * np.sqrt(252))
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Mean of empty slice")
        rvol = np.nanmean(np.vstack(vols), axis=0)

    legs = {}
    held = None
    weights = pd.Series(index=dates, dtype=float)
    events = []
    for i in range(n):
        if i < first:
            continue
        for L in lengths:
            if L not in legs:
                legs[L] = c[i] > mas[L][i]
            elif c[i] > mas[L][i] * (1 + band_pct):
                legs[L] = True
            elif c[i] < mas[L][i] * (1 - band_pct):
                legs[L] = False
        vote = sum(1 for L in lengths if legs[L]) / len(lengths)
        denom = max(rvol[i], VOLTARGET["vol_floor"]) * VOLTARGET["etf_leverage"]
        raw = min(VOLTARGET["max_weight"], max(0.0, vote * VOLTARGET["target_vol"] / denom))
        target = round(raw / step) * step
        if held is None or abs(target - held) >= band - 1e-12:
            new = target
        else:
            new = held
        if held is not None and abs(new - held) > 1e-12:
            events.append({"date": dates[i], "from": held, "to": new})
        elif held is None:
            events.append({"date": dates[i], "from": None, "to": new})
        held = new
        weights.iloc[i] = held

    live = weights.dropna()
    first_d, last_d = live.index[0], live.index[-1]
    span = (last_d - first_d).days / 365.25
    real = [e for e in events if e["from"] is not None]
    marks = [first_d] + [e["date"] for e in real]
    gaps = [(b - a).days for a, b in zip(marks, marks[1:], strict=False)]
    gaps.append((last_d - marks[-1]).days)
    stats = {
        "span_years": round(span, 1),
        "sessions": len(live),
        "trade_events": len(real),
        "changes_per_year": round(len(real) / span, 2) if span else np.nan,
        "longest_quiet_days": max(gaps) if gaps else None,
        "avg_weight_pct": round(100 * live.mean(), 1),
        "avg_leverage": round(VOLTARGET["etf_leverage"] * live.mean(), 2),
        "fully_cash_pct": round(100 * (live <= 1e-9).mean(), 1),
    }
    return weights, events, stats


def _compute_daily_weights(mode):
    """Daily target weights (decided at each day's close) for one mode.

    Returns a DataFrame indexed by trading day, columns = TICKERS.
    The Tripod/Vol Target signals are computed on QQQ (deviation D1);
    NDX-based replays are validation-only (see validate_source_stats).
    """
    px = _load()
    qqq = px["QQQ"].dropna()
    if mode == "qqq_bh":
        w = pd.DataFrame(0.0, index=qqq.index, columns=TICKERS)
        w["QQQ"] = 1.0
        return w
    if mode == "tripod":
        gears, _ = _tripod_replay(qqq, px["^VIX"])
        w = pd.DataFrame(0.0, index=gears.index, columns=TICKERS)
        for g, wt in GEAR_WEIGHTS.items():
            mask = gears == g
            for t, v in wt.items():
                w.loc[mask, t] = v
        return w
    if mode == "voltarget":
        weights, _, _ = _voltarget_replay(qqq)
        w = pd.DataFrame(0.0, index=weights.index, columns=TICKERS)
        w["TQQQ"] = weights.fillna(0.0)
        w["BIL"] = 1.0 - w["TQQQ"]
        w.loc[weights.isna(), :] = 0.0  # no signal yet: no position
        return w
    raise ValueError(f"Unknown tripod mode: {mode}")


def compute_mode_returns(mode, lag=1):
    """Daily strategy returns for one mode.

    Signal at close t -> trade the next session. Primary fill (lag=1):
    the weight decided at close t earns the return of day t+1
    (next-session-open fill, approximated by close-to-close returns —
    deviation D3). lag=2 is the next-close-fill sensitivity.
    Returns are evaluated from TQQQ inception (START).
    """
    px = _load()
    w = _compute_daily_weights(mode)
    rets = pd.DataFrame({t: px[t].dropna().pct_change(fill_method=None) for t in TICKERS})
    rets = rets.reindex(w.index)
    port = (w.shift(lag) * rets.fillna(0.0)).sum(axis=1)
    port = port.loc[START:]
    w_eff = w.shift(lag).loc[START:]
    port = port[w_eff.sum(axis=1) > 0]  # only days with a position
    port.attrs["n_filled_return_days"] = int(rets.loc[START:].isna().sum().sum())
    return port.dropna()


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "mar": np.nan}
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    mar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "mar": mar,
        "dd_peak": peak,
        "dd_trough": trough,
        "final_equity": float(eq.iloc[-1]),
    }


def validate_source_stats():
    """Replay both rules on the ^NDX index series and compare with the
    source's published statistics (README 'Does the Tripod implementation
    actually match its source?' + Vol Target trade stats in params.py/ADR 0004).
    NDX in the panel ends 2023-05-23, so the window is ~1991-2023, not the
    source's ~35.7y to 2026 — trades/yr and gap statistics are the
    comparable quantities, not the span."""
    px = _load()
    ndx = px["NDX"].dropna()
    out = {}
    gears, events = _tripod_replay(ndx, px["^VIX"])
    out["tripod_ndx"] = _tripod_stats(gears, events, "Tripod on NDX 1991-2023")
    qqq = px["QQQ"].dropna()
    gears_q, events_q = _tripod_replay(qqq, px["^VIX"])
    out["tripod_qqq"] = _tripod_stats(gears_q, events_q, "Tripod on QQQ 2000-2026")
    _, _, vt_ndx = _voltarget_replay(ndx)
    out["voltarget_ndx"] = vt_ndx
    _, _, vt_qqq = _voltarget_replay(qqq)
    out["voltarget_qqq"] = vt_qqq
    return out


class TripodAlgo(Algo):
    """Algo-subclass wrapper (SELF_LOADING: run() loads its own daily
    panel from data/taa_prices.csv and ignores the runner's panel)."""

    SELF_LOADING = True

    def __init__(self, mode="tripod", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown tripod mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        # Copy the registry entry (AGENT_PROCEDURES §2.6): the entry is
        # not mutated here, but callers must never hold a live reference
        # to the shared registry dict.
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown tripod mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        _ = cfg  # entry holds only a label; copied so no caller can mutate it
        return TripodAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("TripodResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (sibling Nov 1 files skipped the
        # same way in the Nov 1 run). These modes have no weights panel
        # in the runner's sense, so B/X carry the mode's own return
        # series on a single synthetic sleeve: runner returns then equal
        # rets (its day-0 row drops via shift, as for every strategy).
        # SYNTH is a representation, not a holding: turnover/tax stats
        # derived from constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        return out


def main():
    print("=" * 76)
    print("NASDAQ LEVERAGE TRIPOD + VOL TARGET — imtaehyun/tripod-signal (2026)")
    print("DAILY rules (not month-end — see docstring). Real ETFs, 2010-02-11")
    print("to 2026-10-26. Signal index QQQ (NDX proxy, D1); T-bill leg BIL")
    print("(SGOV proxy, D2); primary fill next-open lag=1 (D3).")
    print("Published Vol Target (41y, synthetic TQQQ, SGOV): 18.1% / -40.4%")
    print("/ 0.45 MAR. Tripod author backtest: 24.7% CAGR next-session")
    print("(44.3% same-close, inflated per repo CONTEXT.md).")
    print("=" * 76)

    print("\n--- SOURCE-STAT VALIDATION: Tripod replay vs the video's 6 stats ---")
    print(
        "Source (35y): span 35.7y | 7.93 trades/yr (8.07 gear keys) | "
        "median gap 6d | 5 zero years (2001, 2002, 2013, 2014, 2017) | "
        "longest quiet 1,001d (~2y7m) | downshifts 55 (DOES NOT reconcile)"
    )
    val = validate_source_stats()
    for key in ("tripod_ndx", "tripod_qqq"):
        s = val[key]
        print(f"\n{s['label']}: span {s['span_years']}y, {s['sessions']} sessions")
        print(
            f"  gear changes {s['gear_changes']} ({s['gear_changes_per_year']}/yr) | "
            f"trades {s['trades']} ({s['trades_per_year']}/yr) | "
            f"orders {s['orders']} | downshifts {s['downshifts']}"
        )
        print(
            f"  median gap {s['median_gap_days']}d | longest quiet "
            f"{s['longest_quiet_days']}d | zero-trade years {s['zero_trade_years']}"
        )
    print(
        "\n--- Vol Target trade stats (source: ~21.9 trades/yr latched, "
        "longest quiet 387d, avg leverage 1.9x, fully cash 51.5%) ---"
    )
    for key in ("voltarget_ndx", "voltarget_qqq"):
        s = val[key]
        print(
            f"{key}: span {s['span_years']}y | {s['changes_per_year']} changes/yr | "
            f"longest quiet {s['longest_quiet_days']}d | avg weight "
            f"{s['avg_weight_pct']}% | avg lev {s['avg_leverage']}x | "
            f"fully cash {s['fully_cash_pct']}%"
        )

    print("\n--- BACKTEST: real ETFs, 2010-02-11 to 2026-10-26 ---")
    for mode in MODE_REGISTRY:
        res = TripodAlgo.from_registry(mode).run()
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"MAR {st['mar']:5.3f}  final ${st['final_equity']:6.2f} per $1"
        )
        print(f"  worst drawdown: peak {st['dd_peak'].date()} -> trough {st['dd_trough'].date()}")
        # next-close-fill sensitivity (lag=2)
        r2 = compute_mode_returns(mode, lag=2)
        st2 = _stats(r2)
        print(
            f"  [lag=2 next-close fill] CAGR {st2['cagr'] * 100:6.2f}%  "
            f"Sharpe {st2['sharpe']:5.3f}  MaxDD {st2['maxdd'] * 100:6.2f}%  "
            f"MAR {st2['mar']:5.3f}"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()

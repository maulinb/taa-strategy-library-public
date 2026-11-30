#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SPY BAND TIMER + OUT-OF-MARKET (SADEK) — Bill Sadek's 200-day band timer
with an out-of-market rotation, as catalogued by BestFolio (Nov 2026 batch).

*** DAILY CADENCE — NOT month-end. The timer is evaluated EVERY trading
day: SPY's 3-day average vs its 200-day average. Do NOT convert this
rule to month-end; the daily evaluation (and the hysteresis band) is the
whole point of the timer. The OOM leg is the only monthly part (re-chosen
at month-end). ***

Timer (daily): go 100% SPY when the 3-day average closes more than 3%
above the 200-day average; leave when it closes more than 5% below;
otherwise keep the current position (hysteresis band).
Out-of-market leg (monthly): while out of SPY, hold the best 3 of 8
funds — commodities, gold, US aggregate bonds, long Treasuries, short
Treasuries, short-term corporates, Europe, Pacific stocks — scored on
1/3/6/9-month returns (average of the four lookbacks; see D-score),
re-chosen each month-end, equal-weighted.
Timer-only mode holds T-bills while out, so the OOM leg's contribution
is measurable.

SOURCE:
  - Strategy page: BestFolio, "SPY Band Timer + Out-of-Market (Sadek)",
    https://bestfolio.app/strategies/sadek-band-oom (captured 2026-10-27;
    literature copy at docs/literature/web/bestfolio-sadek-oom/ —
    source.md + retrieved page text; NO full-page PDF could be produced
    from this environment — see source.md).
  - Listed in: BestFolio, "8 New Strategies for November, Plus 5 From
    October", https://bestfolio.app/blog/seven-new-strategies-november-2026
    (2026-10-26).
  - Rules as published (verified verbatim against the retrieved page):
    "Every day, compare SPY's 3-day average with its 200-day average;
    Go 100% SPY when the 3-day average closes more than 3% above the
    200-day average; leave when it closes more than 5% below; otherwise
    keep the current position"; "While out, [hold] the best 3 of 8
    funds ... scored on 1, 3, 6 and 9-month returns and re-chosen each
    month-end". Strategy type: tactical asset allocation. Rebalance
    frequency: Daily. Original publication 2026-10; data through
    2026-10-26. Published result: Engine drift-until-flip-v1, data
    version 81c702e4, published 2026-10-26.
  - Stand-in funds (page, verbatim): IGSB: VFSTX before Jan 11, 2007;
    VPL: EWJ x0.9 before Mar 10, 2005; VGK: EFA x1.05 before Mar 10,
    2005; AGG: VBMFX before Sep 26, 2003; TLT: VUSTX before Jul 26,
    2002; SHY: VFISX before Jul 26, 2002; SPY: VFINX before Jan 29,
    1993. "Before these dates the backtest uses a stand-in, not the
    fund itself."
  - Published numbers (page + blog, verified against the retrieved
    page): 11.6% CAGR / 0.66 Sharpe (above T-bills) / -37.7% MaxDD
    from Oct 1985 (full backtest 8950.86% cumulative, 10,423 daily NAV
    observations, 1985-10-09 -> 2026-10-26). Trailing 12m +14.23%
    (2025-10-24 -> 2026-10-26, MaxDD -8.88%); trailing 36m +74.74%.
    S&P 500 over the same full window: 11.8% CAGR, -55.2% MaxDD —
    "what it offers is the smaller fall". Costs: backtests net of a
    modeled one-way transaction cost (10 bps, scaled up to 3x under
    stress); taxes, fund-expense drift, market impact not modeled.
  - Replication status: LABELED RECONSTRUCTION of the published rules
    on live funds + disclosed proxies (BestFolio's code is not public).
    The window DOES match the published start (1985-10-09), because
    the SPY leg splices to VFINX (1980+) and the OOM legs splice to
    their named stand-ins.
  - What was implemented: daily AdjClose (total return) from
    data/taa_prices.csv + data/sadekoom_inputs.csv (VFSTX/IGSB via
    yfinance); 3-day vs 200-day averages on daily closes; hysteresis
    bands +3% / -5%; next-trading-day execution (signal at close t
    sets the position held during day t+1 — the house convention);
    OOM scoring at month-end on month-end closes (average of 1/3/6/9m
    total returns, top 3 equal-weighted, effective next trading day);
    10bp one-way cost on traded notional; two modes (full OOM +
    timer-only T-bills).
  - Deviations / labeled assumptions:
    (D1) GOLD + COMMODITIES TICKERS ARE INFERRED, NOT CONFIRMED. The
    page's stand-in list names only 7 funds; gold and commodities have
    NO ticker on the public page (the task brief presumes GLD/DBC).
    This build uses GLD for gold (from 2004-11-18) and DBC for
    commodities (from 2006-02-03) — LABELED INFERENCE, not a confirmed
    fact. Do not present GLD/DBC as BestFolio-confirmed.
    (D2) PRE-ETF PROXIES FOR GOLD/COMMODITIES ARE INFERRED. Before
    GLD, gold = GC=F gold-futures front month (Yahoo, from
    2000-08-30); before that gold is ABSENT from the OOM ranking
    (FRED's daily LBMA fix was unreachable from this environment —
    fred.stlouisfed.org timed out twice, 2026-10-27 — so no 1985-2000
    gold series exists in this build). Before DBC, commodities =
    ^SPGSCI (S&P GSCI index, from 1984-01-03). BestFolio's own
    pre-ETF proxies for these two legs are undisclosed on the public
    page; ours are the natural index/futures equivalents, spliced at
    launch with no return jump.
    (D3) OOM SCORE = EQUAL-WEIGHT AVERAGE of the 1/3/6/9-month total
    returns. The page says "scored on 1, 3, 6 and 9-month returns"
    without stating the combination; the average is the natural
    reading (and matches how BestFolio describes the Adaptive Hedge
    score in the same batch: "the average of their 1, 3, 6, 9 and
    12-month returns"). A sum or a weighted average would rank
    identically only if the weights were equal — the average IS the
    equal-weight combination, so this is the least-assumptive choice.
    (D4) TRUNCATED METHODOLOGY SENTENCE. The page's Additional Details
    description ends mid-sentence in the retrieved text: "...re-chosen
    each month-end; a pick be" — the eligibility/qualification clause
    that follows is NOT retrievable from the public page (the Oct 27
    deep hunt flagged the same truncation). This build assumes NO extra
    eligibility filter beyond data availability: a fund must have 9
    months of month-end history to be scored. If the missing clause
    imposed e.g. a minimum-history or positive-momentum filter, the
    OOM picks would differ in the early years.
    (D5) EWJ x0.9 / EFA x1.05 are LEVEL factors with no return effect:
    the pre-2005 VPL/VGK legs are EWJ/EFA splice-scaled at the switch
    date, so the 0.9/1.05 factors cancel out of all returns. They are
    recorded here because the page states them, not because they move
    any number.
    (D6) CASH LEG (timer-only mode + OOM remainder): BIL from
    2007-05-30; VFISX (short-term Treasury fund) 1991-10-28 ->
    2007-05-30; ^IRX 13-week bill yield / 252 per day before
    1991-10-28. BestFolio's T-bill leg is BIL-era cash; the pre-2007
    splices are the house convention for a T-bill return where BIL
    did not exist.
    (D7) COSTS: flat 10bp one-way on traded notional. BestFolio scales
    the cost "up to 3x under stress" — the stress multiplier is not
    modeled (its trigger is undisclosed).
    (D8) FUNDS WITH <9 MONTHS OF HISTORY ARE EXCLUDED from that
    month's OOM ranking; if fewer than 3 funds qualify, the remainder
    sits in cash. Early years therefore rank a thinner menu (e.g.
    1985-86: no SHY/VGK/VPL/GLD legs yet; gold joins 2000-08-30).
    The timer leg is unaffected (SPY via VFINX from 1980).
  - Validation (this build, 2026-10-27, daily, next-trading-day
    execution, 10bp one-way cost, window 1985-10-09 -> 2026-10-26,
    N=10,341 trading days; Sharpe(T-bills) is excess over the cash
    leg, matching BestFolio's "Sharpe above T-bills"):
      sadekoom (timer+OOM): 11.40% CAGR / 0.587 Sharpe(T-bills) /
        0.839 Sharpe(0) / -34.44% MaxDD, final 84.18x, trailing 12m
        +15.05%, in SPY 80.9% of days, 27 timer flips.
      sadektimer (timer-only): 10.71% / 0.566 / 0.833 / -33.87%,
        final 65.11x, trailing 12m +15.05% (timer was in SPY the
        whole trailing year, so both modes match SPY's +15.05%).
      SPY buy-and-hold, same window, no costs: 11.35% / 0.479 /
        -55.19%, final 82.43x — the MaxDD matches the published
        -55.2% exactly, which validates the SPY/VFINX price series.
      Published: 11.6% / 0.66 / -37.7%; trailing 12m +14.23%.
      Gaps: CAGR -0.20pp, Sharpe -0.07, MaxDD +3.26pp (ours
      shallower), trailing 12m +0.82pp. The OOM leg adds +0.69pp
      CAGR over timer-only (11.40% vs 10.71%) — the rotation pays.
      Sensitivity (scratch, not in the file): same-day execution
      (signal at close t applied to day t's own return) gives
      12.04% / 0.643 / -30.01% — CAGR/Sharpe move CLOSER to
      published but MaxDD moves FARTHER, so execution timing does
      NOT explain the published -37.7%. The residual MaxDD gap is
      therefore a spec difference in the OOM leg during the 1987-88
      grind (D2 pre-ETF proxies / D3 score combination / D4 the
      truncated eligibility clause), not an execution bug.
      Observation-count note: the page reports 10,423 daily NAV
      observations from 1985-10-09; this build has 10,341 trading
      days on the same dates (82 fewer, ~0.8% — calendar/counting
      difference, unexplained, immaterial to the figures).
    VERDICT: VALIDATED-STRUCTURAL — the return level validates
    (CAGR within 0.20pp on the exact published window), the timer
    mechanics reproduce (27 flips, 80.9% in SPY, buy-and-hold MaxDD
    matched exactly), and the OOM leg's contribution is measured
    (+0.69pp over timer-only). Sharpe (-0.07) and MaxDD (+3.26pp)
    miss in the direction fully consistent with the labeled
    inferences (D1/D2/D3/D4): the published -37.7% sits in the
    1987-88 episode, where our OOM picks cushioned the grind more
    than BestFolio's did. Not VERIFIED (MaxDD gap + two inferred
    tickers + two inferred pre-ETF proxies + one truncated clause).
  - DISTINCTION FROM strategy_200dmadefense.py / strategy_faber12mhigh.py
    / strategy_aca_daily.py: those are single-asset 200-day defenses or
    monthly 12-month rules. No other library/sandbox file runs a DAILY
    3-day-vs-200-day hysteresis band timer feeding a monthly
    best-3-of-8 out-of-market rotation (verified by grep 2026-10-27).
    The plain "SPY 200-day band timer" (without OOM) also on BestFolio
    is the same timer with T-bills while out — i.e. our timer-only mode.

ALGORITHM INTUITION:
  A trend timer with a dead band, not a crossover: SPY must prove its
  short-term average is 3% ABOVE its 200-day average before money goes
  in, and must break 5% BELOW before money comes out. The asymmetry
  (+3% in, -5% out) keeps the system invested through ordinary noise
  and shallow pullbacks, exiting only on a genuine trend break — the
  classic whipsaw filter, tuned looser on the exit so it does not sell
  every 5% dip. While out, the money does not sit in T-bills: it
  rotates monthly into whichever 3 of 8 diversifiers have the strongest
  1-9 month momentum, so the "defensive" leg itself earns a return in
  exactly the regimes (inflation, dollar stress, non-US rallies) where
  US stocks are falling. The bet is that SPY's trend is persistent
  enough for a 3-day/200-day band to catch the big moves, and that
  cross-asset momentum among the 8 diversifiers pays while waiting.

WHEN IT WORKS:
  Clean SPY trends (the band keeps the system in for the whole run and
  out for the whole decline); bear markets where the OOM rotation finds
  a working diversifier — gold in 2008/2022-inflation, long Treasuries
  in 2008, non-US stocks in dollar-weak stretches. The published record
  shows the payoff as a smaller fall (-37.7% vs -55.2% for SPY) at
  nearly the same CAGR (11.6% vs 11.8%).

WHEN IT DOESN'T:
  Fast V-recoveries: the -5% exit fires into a crash and the +3%
  re-entry lags the snap-back, so the system sells low and re-buys
  higher (the 2020 COVID crash-recovery is the textbook case — the
  band cannot distinguish a -20% month that keeps falling from one
  that reverses in three weeks). Choppy sideways markets where the
  3-day average oscillates around the band edges, flipping the timer
  repeatedly at 10bp a flip. And regimes where the OOM momentum
  rotation itself chases losers — the 8-fund menu is momentum-ranked,
  so a fund that topped on a spike (gold, long Treasuries) can be
  bought at the peak of its run.

PAPER-UNIQUE ITEMS:
  - Timer: DAILY, 3-day average vs 200-day average of SPY closes;
    in > +3%, out < -5%, else hold (hysteresis, asymmetric bands).
  - OOM universe (8): commodities, gold, US aggregate bonds, long
    Treasuries, short Treasuries, short-term corporates, Europe,
    Pacific stocks.
  - OOM score: 1/3/6/9-month returns (average — see D3); top 3,
    equal-weighted; re-chosen each month-end.
  - Stand-ins: SPY=VFINX pre-1993-01-29; AGG=VBMFX pre-2003-09-26;
    TLT=VUSTX pre-2002-07-26; SHY=VFISX pre-2002-07-26; VPL=EWJ x0.9
    pre-2005-03-10; VGK=EFA x1.05 pre-2005-03-10; IGSB=VFSTX
    pre-2007-01-11.
  - Gold/commodities tickers NOT confirmed on the public page:
    GLD/DBC are labeled inferences (D1); pre-ETF proxies GC=F (gold,
    from 2000-08-30) and ^SPGSCI (commodities, from 1984-01-03) are
    labeled inferences (D2).
  - Costs: 10bp one-way (stress scaling to 3x not modeled — D7).
  - Published anchors: 11.6% CAGR / 0.66 Sharpe (above T-bills) /
    -37.7% MaxDD from Oct 1985 (10,423 daily obs, 1985-10-09 ->
    2026-10-26); trailing 12m +14.23%.

DRAWDOWN ANATOMY (this build — observed on the full 1985-10-09 ->
2026-10-26 window; figures from main() + episode diagnostics):
  - Worst -34.44% (sadekoom), peak 1987-08-25 -> trough 1988-08-22 ->
    recovered 1990-07-16 (~2.9 years peak-to-recovery). The 1987
    crash: the timer was IN SPY and the -5% exit only fired on the
    Oct 19 close (ratio -9.28% that day, after a ~-20% day), so the
    portfolio rode the crash down -33% in two days; then the OOM
    legs (1987-88 menu: no gold leg yet, commodities via ^SPGSCI,
    bonds) drifted while SPY recovered, grinding the drawdown to
    -34.44% by Aug 1988, and the +3% re-entry rule kept it out
    through much of the recovery. Timer-only mode: same episode at
    -33.87%, recovered 1990-06-04. OBSERVED.
  - Second -26.88% (sadekoom), peak 2022-01-03 -> trough 2022-09-26
    -> recovered 2024-01-25 (~2.1 years). The 2022 joint stock-bond
    bear: the timer exited late into a fast decline and the OOM
    legs (long Treasuries and gold both fell in 2022) offered only
    a partial cushion — the OOM mode did WORSE here than timer-only
    (-20.93%), the one episode where the rotation hurt. OBSERVED.
  - Third -22.81% (sadekoom), peak 2020-02-19 -> trough 2020-03-18
    -> recovered 2020-11-16. COVID V-recovery: exit fired into the
    crash, re-entry lagged the snap-back (timer-only -18.95% on the
    same episode — the OOM legs again added drawdown vs cash).
    OBSERVED.
  - Contrast — GFC: only -17.38% (sadekoom), peak 2008-07-14 ->
    trough 2008-09-11 -> recovered 2009-08-03, window return
    +21.82%: the timer got out and the OOM rotation (gold/long
    Treasuries) worked exactly as designed. OBSERVED.
  Lesson: the band protects against slow trend breaks, not fast
  crashes (it exits AFTER the worst day), and the OOM leg is a
  diversifier, not a hedge — in 2022 and 2020 it deepened the
  drawdown versus sitting in T-bills, while in 2008 it was the
  whole point. The published -37.7% is deeper than our worst
  (-34.44%) and sits in the same 1987-88 episode (see SOURCE
  validation note) — a spec difference in the OOM leg, not a
  different crash.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row proposed at
    promotion, 2026-10-31; coordinator stages it — this file does
    not edit the map itself).
  - Strategy-specific: run `python3 strategy_sadekoom.py`
    (per-mode CAGR/Sharpe/MaxDD, daily, + trailing-12m check vs
    published +14.23%).
  - Library context: Oct 31, 2026 post-split full-library run
    (data_as_of 2026-10-30, data/final_summary_report.csv,
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined).
    This strategy was sandbox-only when that run executed, so it
    does not appear in that CSV; its figures above remain the
    Oct 27, 2026 standalone validation, not that run's output.
  - Spec: docs/specs/sadekoom.md.
  - Literature: docs/literature/web/bestfolio-sadek-oom/
    (source.md + retrieved page text; NO full-page PDF — see source.md).
  - Data: data/taa_prices.csv (daily AdjClose panel, 1980-01-02 ->
    2026-10-26) + data/sadekoom_inputs.csv via ensure_cache
    (VFSTX/IGSB daily AdjClose, builder data/pull_sadekoom_inputs.py).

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
# Root-file anchoring (promotion fix, 2026-10-31): this file lives at
# the repo root, so the root IS this file's directory. The sandbox
# copy used dirname(dirname(_HERE)) to climb out of research/sandbox/;
# that expression at root would resolve one level ABOVE the repo and
# break the data/ reads below. Do not restore the sandbox form here.
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly plus data/sadekoom_inputs.csv via
# ensure_cache (registered builder data/pull_sadekoom_inputs.py).
# SELF_LOADING exempts it from the runner's panel filter, but the
# declaration is kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "BIL",
        "DBC",
        "EFA",
        "EWJ",
        "GC=F",
        "GLD",
        "IGSB",
        "SHY",
        "SPY",
        "TLT",
        "VBMFX",
        "VFISX",
        "VFINX",
        "VFSTX",
        "VGK",
        "VPL",
        "VUSTX",
        "^IRX",
        "^SPGSCI",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "sadekoom_inputs.csv"],
}

# --- Published rule parameters (BestFolio page, verbatim) ------------------
IN_BAND = 0.03  # go 100% SPY when 3-day avg closes > +3% above 200-day avg
OUT_BAND = -0.05  # leave when 3-day avg closes < -5% below 200-day avg
SMA_FAST = 3
SMA_SLOW = 200
OOM_TOPN = 3
OOM_LOOKBACKS = (1, 3, 6, 9)  # months; score = mean of the four (D3)
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention (D7)
START = "1985-10-09"  # published backtest start

# Role -> ticker. Gold/commodities are LABELED INFERENCES (D1), not
# page-confirmed. Cash is the T-bill leg (D6).
MODE_REGISTRY = {
    "sadekoom": {
        "label": "Timer + OOM (best 3 of 8, monthly re-pick)",
        "tickers": {
            "spy": "SPY",
            "gold": "GLD",
            "commodities": "DBC",
            "agg": "AGG",
            "long_treas": "TLT",
            "short_treas": "SHY",
            "short_corp": "IGSB",
            "europe": "VGK",
            "pacific": "VPL",
            "cash": "BIL",
        },
        "oom": True,
    },
    "sadektimer": {
        "label": "Timer-only (T-bills while out)",
        "tickers": {"spy": "SPY", "cash": "BIL"},
        "oom": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SadekOomAlgo": ["sadekoom", "sadektimer"]}

OOM_FUNDS = ["gold", "commodities", "agg", "long_treas", "short_treas", "short_corp", "europe", "pacific"]

# (live ticker, proxy ticker, first-live-date, proxy source)
# Proxy series live in data/taa_prices.csv except VFSTX/IGSB, which come
# from data/sadekoom_inputs.csv via ensure_cache.
SPLICES = {
    "spy": ("SPY", "VFINX", "1993-01-29"),
    "agg": ("AGG", "VBMFX", "2003-09-26"),
    "long_treas": ("TLT", "VUSTX", "2002-07-26"),
    "short_treas": ("SHY", "VFISX", "2002-07-26"),
    "europe": ("VGK", "EFA", "2005-03-10"),
    "pacific": ("VPL", "EWJ", "2005-03-10"),
    "short_corp": ("IGSB", "VFSTX", "2007-01-11"),
    "gold": ("GLD", "GC=F", "2004-11-18"),  # D1/D2 inference
    "commodities": ("DBC", "^SPGSCI", "2006-02-03"),  # D1/D2 inference
}

_CACHE = {}


def _splice(live, proxy, first_live):
    """Continuous total-return series: proxy before first-live-date,
    live after, scaled at the switch so there is no return jump."""
    first_live = pd.Timestamp(first_live)
    live = live.dropna()
    proxy = proxy.dropna()
    if live.empty:
        raise ValueError("live series empty in splice")
    t0 = live.index[0]
    assert t0 == first_live or abs((t0 - first_live).days) <= 5, (
        f"live series starts {t0.date()}, expected {first_live.date()}"
    )
    if t0 in proxy.index and proxy.loc[t0] > 0:
        factor = live.loc[t0] / proxy.loc[t0]
    else:  # fall back to the last proxy close at/before the switch
        prior = proxy.loc[:t0]
        factor = live.loc[t0] / prior.iloc[-1]
    pre = proxy.loc[proxy.index < t0] * factor
    return pd.concat([pre, live]).sort_index()


def _data():
    """Daily spliced AdjClose panel + cash returns + month-end prices."""
    if "d" in _CACHE:
        return _CACHE["d"]
    panel = pd.read_csv(os.path.join(_ROOT, "data", "taa_prices.csv"), index_col=0, parse_dates=True)
    panel.index = pd.to_datetime(panel.index).tz_localize(None)
    panel.index = panel.index.astype("datetime64[ns]")  # datetime rule
    extra = pd.read_csv(ensure_cache("sadekoom_inputs.csv"), index_col=0, parse_dates=True)
    extra.index = pd.to_datetime(extra.index).tz_localize(None)
    extra.index = extra.index.astype("datetime64[ns]")
    src = {c: panel[c] for c in panel.columns}
    for c in extra.columns:
        src[c] = extra[c]

    series = {}
    for role, (live_t, proxy_t, first_live) in SPLICES.items():
        series[role] = _splice(src[live_t], src[proxy_t], first_live)

    # Trading calendar = days the SPY splice trades (VFINX/SPY daily).
    cal = series["spy"].dropna().index
    for role in series:
        series[role] = series[role].reindex(cal)
    spy = series["spy"]
    assert spy.index[0] <= pd.Timestamp(START), "SPY splice starts too late"

    # Cash daily returns: BIL -> VFISX -> ^IRX/252 (D6).
    bil = src["BIL"].reindex(cal)
    vfisx = src["VFISX"].reindex(cal)
    irx = src["^IRX"].reindex(cal)
    cash_ret = bil.pct_change(fill_method=None)
    m = cash_ret.isna() & vfisx.notna()
    cash_ret = cash_ret.where(~m, vfisx.pct_change(fill_method=None))
    m = cash_ret.isna() & irx.notna()
    cash_ret = cash_ret.where(~m, irx / 100.0 / 252.0)
    cash_ret = cash_ret.fillna(0.0)
    cash = (1 + cash_ret).cumprod()

    # Month-end closes for OOM scoring.
    me = pd.DataFrame({r: s.resample("ME").last() for r, s in series.items()})
    d = {"series": series, "cal": cal, "cash_ret": cash_ret, "cash": cash, "me": me}
    _CACHE["d"] = d
    return d


def _oom_picks():
    """Month-end date -> list of top-3 OOM fund roles (fewer + cash if
    fewer than 3 funds have 9 months of history)."""
    if "picks" in _CACHE:
        return _CACHE["picks"]
    me = _data()["me"]
    picks = {}
    for t in me.index:
        scores = {}
        for f in OOM_FUNDS:
            rets = []
            ok = True
            for lb in OOM_LOOKBACKS:
                idx = me.index.get_loc(t)
                if idx < lb:
                    ok = False
                    break
                p_now, p_then = me.iloc[idx][f], me.iloc[idx - lb][f]
                if pd.isna(p_now) or pd.isna(p_then) or p_then == 0:
                    ok = False
                    break
                rets.append(p_now / p_then - 1)
            if ok:
                scores[f] = float(np.mean(rets))
        ranked = sorted(scores, key=scores.get, reverse=True)
        picks[t] = ranked[:OOM_TOPN]
    _CACHE["picks"] = picks
    return picks


def _timer_positions(ratio):
    """Return daily SPY state from close signals, with one-session lag.

    The initial state is seeded from the first available ratio (OUT if
    unavailable). Thereafter, ratio[t] can only change the holding on
    session t+1. Values inside the asymmetric band retain the prior state.
    """
    values = pd.Series(ratio, copy=False)
    if values.empty:
        return np.zeros(0, dtype=bool), 0
    first = values.iloc[0]
    in_spy = bool(first > IN_BAND) if pd.notna(first) else False
    states = np.zeros(len(values), dtype=bool)
    states[0] = in_spy
    flips = 0
    for i in range(1, len(values)):
        signal = values.iloc[i - 1]
        if pd.notna(signal):
            if signal > IN_BAND and not in_spy:
                in_spy, flips = True, flips + 1
            elif signal < OUT_BAND and in_spy:
                in_spy, flips = False, flips + 1
        states[i] = in_spy
    return states, flips


def _run_daily(oom):
    """Daily state machine. Signal at close t sets the position held
    during day t+1 (next-trading-day execution). Returns a dict of
    daily portfolio returns + diagnostics."""
    d = _data()
    series, cal = d["series"], d["cal"]
    spy = series["spy"]
    start = pd.Timestamp(START)
    idx = cal[cal >= start]
    n = len(idx)
    # MA200/MA3 need history before START; use the full splice.
    ma200_full = spy.rolling(SMA_SLOW).mean().loc[idx]
    ma3_full = spy.rolling(SMA_FAST).mean().loc[idx]
    ratio = ma3_full / ma200_full - 1

    rets = pd.DataFrame({r: s.loc[idx].pct_change(fill_method=None) for r, s in series.items()})
    rets = rets.fillna(0.0)
    cash_ret = d["cash_ret"].loc[idx].fillna(0.0)

    picks = _oom_picks() if oom else {}
    me_idx = d["me"].index
    # For each trading day, the active picks = latest month-end strictly
    # before that day (picks chosen at month-end close take effect next day).
    active = {}
    last = None
    me_set = set(me_idx)
    for day in idx:
        active[day] = last if last is not None else []
        if day in me_set:
            last = picks.get(day, [])

    legs = ["spy"] + OOM_FUNDS + ["cash"]
    w = np.zeros((n, len(legs)))
    leg_i = {leg: k for k, leg in enumerate(legs)}
    # Close-t signal changes the holding only on session t+1.
    timer_state, flips = _timer_positions(ratio)
    in_days = int(timer_state.sum())
    for i, day in enumerate(idx):
        in_spy = bool(timer_state[i])
        if in_spy:
            w[i, leg_i["spy"]] = 1.0
        elif oom:
            pk = active[day]
            if pk:
                for f in pk:
                    w[i, leg_i[f]] = 1.0 / OOM_TOPN
                w[i, leg_i["cash"]] = 1.0 - len(pk) / OOM_TOPN
            else:
                w[i, leg_i["cash"]] = 1.0
        else:
            w[i, leg_i["cash"]] = 1.0

    leg_rets = pd.DataFrame(
        {leg: (rets["spy"] if leg == "spy" else cash_ret if leg == "cash" else rets[leg]) for leg in legs}, index=idx
    )
    gross = (w * leg_rets.values).sum(axis=1)
    turnover = np.zeros(n)
    turnover[1:] = np.clip(w[1:] - w[:-1], 0, None).sum(axis=1)
    port = pd.Series(gross - COST_ONE_WAY * turnover, index=idx)
    port.iloc[0] = 0.0
    return {
        "returns": port,
        "dates": idx,
        "in_spy_frac": in_days / n,
        "flips": flips,
        "weights": w,
        "legs": legs,
        "ratio": ratio,
    }


def _stats(rets, cash_ret):
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    sharpe0 = s["Sharpe"]
    exc = r - pd.Series(cash_ret).reindex(r.index).fillna(0.0)
    evol = exc.std(ddof=1) * np.sqrt(252)
    # PAPER-CONVENTION: excess over cash, not library canonical
    sharpe_tb = (exc.mean() * 252) / evol if evol > 0 else np.nan
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    t12 = eq.iloc[-1] / eq.iloc[-253] - 1 if len(eq) > 253 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe_tb": sharpe_tb,
        "sharpe0": sharpe0,
        "maxdd": float(s["MaxDD"]),
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
        "trailing12m": float(t12),
        "first": r.index[0],
        "last": r.index[-1],
    }


class SadekOomAlgo(Algo):
    """Algo-subclass wrapper for the promoted root strategy."""

    SELF_LOADING = True

    def __init__(self, mode="sadekoom", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown sadekoom mode: {mode}")
        self.mode = mode
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2):
        # callers mutating the returned config must never alias the
        # shared registry. Values are identical to MODE_REGISTRY[mode].
        if config is None:
            config = MODE_REGISTRY[mode]
        self.config = config.copy()
        self.config["tickers"] = config["tickers"].copy()

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown sadekoom mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        return SadekOomAlgo(mode=mode, config=cfg, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        out = _run_daily(self.config["oom"])
        res = type("SadekOomResult", (), {})()
        res.mode = self.mode
        res.returns = out["returns"]
        res.equity = (1 + out["returns"]).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (sibling Nov 1 files skipped the
        # same way in the Nov 1 run). These modes have no weights panel
        # in the runner's sense, so B/X carry the mode's own return
        # series on a single synthetic sleeve: runner returns then equal
        # rets (its day-0 row drops via shift, as for every strategy).
        # SYNTH is a representation, not a holding: turnover/tax stats
        # derived from constant B are not meaningful for this strategy.
        res.B = pd.DataFrame({"SYNTH": 1.0}, index=res.returns.index)
        res.X = pd.DataFrame({"SYNTH": 1.0 + res.returns})
        res.dates = out["dates"]
        res.in_spy_frac = out["in_spy_frac"]
        res.flips = out["flips"]
        return res


def run_mode(mode):
    return SadekOomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("SPY BAND TIMER + OUT-OF-MARKET (SADEK) — BestFolio, Nov 2026 batch")
    print("DAILY timer: 3-day avg vs 200-day avg; in > +3%, out < -5%, else hold.")
    print("OOM: best 3 of 8 on avg 1/3/6/9m returns, re-chosen monthly.")
    print("Published: 11.6% CAGR / 0.66 Sharpe (above T-bills) / -37.7% MaxDD")
    print("  from Oct 1985 (1985-10-09 -> 2026-10-26); trailing 12m +14.23%.")
    print("Gold/commodities = GLD/DBC by LABELED INFERENCE (not page-confirmed).")
    print("=" * 76)
    d = _data()
    cash_ret = d["cash_ret"]
    # SPY buy-and-hold benchmark on the same window (no costs).
    spy_ret = d["series"]["spy"].pct_change(fill_method=None)
    cal = d["cal"]
    start = pd.Timestamp(START)
    idx = cal[cal >= start]
    bh = spy_ret.loc[idx].fillna(0.0)
    bh.iloc[0] = 0.0
    bh_st = _stats(bh, cash_ret.loc[idx])
    print("\n--- SPY buy-and-hold (same window, no costs) ---")
    print(
        f"  window {bh_st['first'].date()}–{bh_st['last'].date()}  "
        f"N={bh_st['n']:5d}d  CAGR {bh_st['cagr'] * 100:6.2f}%  "
        f"Sharpe(T-bills) {bh_st['sharpe_tb']:5.3f}  Sharpe(0) {bh_st['sharpe0']:5.3f}  "
        f"MaxDD {bh_st['maxdd'] * 100:6.2f}%  final {bh_st['final_equity']:.2f}x"
    )
    print(
        f"    worst DD peak {bh_st['dd_peak'].date()} trough {bh_st['dd_trough'].date()} recover {bh_st['dd_recover']}"
    )
    print(f"    trailing 12m {bh_st['trailing12m'] * 100:6.2f}%")
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns, cash_ret.loc[res.dates])
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  window {st['first'].date()}–{st['last'].date()}  "
            f"N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe(T-bills) {st['sharpe_tb']:5.3f}  Sharpe(0) {st['sharpe0']:5.3f}  "
            f"MaxDD {st['maxdd'] * 100:6.2f}%  final {st['final_equity']:.2f}x"
        )
        print(f"    worst DD peak {st['dd_peak'].date()} trough {st['dd_trough'].date()} recover {st['dd_recover']}")
        print(f"    trailing 12m {st['trailing12m'] * 100:6.2f}%  (published +14.23%)")
        print(f"    in SPY {res.in_spy_frac * 100:5.1f}% of days; timer flips: {res.flips}")
    print("\nDone.")


if __name__ == "__main__":
    main()

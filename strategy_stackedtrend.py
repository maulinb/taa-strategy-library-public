#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STACKED TREND ALLOCATOR — r/LETFs (Aug 2026), as catalogued by
BestFolio ("Established Funds" default). Three 200-day-SMA gates
(SPY/GLD/IEF) decide the allocation; pairs of "on" gates are held
through leveraged composite funds (GDE/NTSX).

At each month-end, each of SPY, GLD, IEF is ON if its close is above
1.03x its 200-day SMA, OFF if below 0.97x its 200-day SMA, and
unchanged otherwise (hysteresis band). Holdings for the next month:
  - 1 on  -> that fund alone (SPY / GLD / IEF).
  - 2 on  -> stocks+gold = GDE; stocks+Treasuries = NTSX;
             gold+Treasuries = 50/50 GLD+IEF.
  - 3 on  -> 50% NTSX + 50% GDE.
  - 0 on  -> T-bills (BIL).
10bp one-way cost (BestFolio convention).

SOURCE:
  - Strategy page: BestFolio, "Stacked Trend Allocator",
    https://bestfolio.app/strategies/stacked-trend-allocator
    (captured 2026-10-27; literature copy at
    docs/literature/web/bestfolio-stacked-trend/ — source.md +
    retrieved page text; the page's Signals tab is JS-rendered and
    was NOT retrievable in this session; no full-page PDF could be
    produced from this environment).
  - Origin: r/LETFs, Aug 2026 (per the BestFolio page); listed in
    BestFolio, "8 New Strategies for November, Plus 5 From October",
    https://bestfolio.app/blog/seven-new-strategies-november-2026
    (2026-10-26).
  - Rules as published (verified verbatim against the retrieved
    page): gates "each of SPY/GLD/IEF on if close > 1.03x 200-day
    SMA, off if < 0.97x 200-day SMA, else unchanged"; holdings as
    listed above; "Established Funds" default uses GDE and NTSX.
  - Composites (verified against WisdomTree's fund pages, captured
    2026-10-27): GDE (WisdomTree Efficient Gold Plus Equity Strategy
    Fund, inception 2022-03-17) = 90% US large-cap equities + 90%
    gold futures (1.8x notional). NTSX (WisdomTree U.S. Efficient
    Core Fund, inception 2018-08-02) = 90% equities + 60% Treasury
    futures (1.5x notional). Composite proxies used before launch:
    GDE ~= 0.9 x SPY + 0.9 x GLD; NTSX ~= 0.9 x SPY + 0.6 x IEF
    (total-return, monthly).
  - Published numbers (strategy page, verified against the retrieved
    page): 13.7% CAGR / 0.63 Sharpe / -45.1% MaxDD from 1973 (full
    backtest 13.53%, -45.08%, 1973-01-02 -> 2026-10-26). The -45.1%
    MaxDD is a MARCH 1980 gold event — the gold crash after the
    Jan 1980 peak — and is UNREPRODUCIBLE on any window starting
    after GLD's 2004 launch. The 1973-2004 portion of the published
    backtest uses simulated gold/Treasury histories.
  - Replication status: LABELED RECONSTRUCTION of the published
    rules on live funds (not a replication of BestFolio's code —
    the code is not public). Window starts ~2005-06 (GLD Nov 2004
    + 200-day SMA). Validation below is therefore MECHANICAL (do the
    gates and composites behave as specified?) plus a qualitative
    check of recent-period numbers — the published 1973 anchors
    cannot be matched from live data.
  - What was implemented: monthly month-end closes (AdjClose, total
    return); 200-day SMA on daily closes; hysteresis gates
    (1.03 / 0.97); holdings per the table above; two modes —
    composites-throughout vs live GDE/NTSX where available (composites
    before launch); 10bp one-way cost on traded notional.
  - Deviations / labeled assumptions: (D1) Composite proxies ignore
    the funds' borrowing costs and fees (the composites are
    frictionless 0.9x/0.9x and 0.9x/0.6x overlays; live GDE/NTSX
    returns, used in the second mode after launch, DO include fees
    and financing). (D2) Rebalance is at month-end closes; the
    published gate read is described as monthly — the exact
    intra-month gate timing is not specified on the page, so
    month-end is the house convention. (D3) BIL before 2007-05-30
    earns 0 (labeled; the window starts 2005-06, so the 0-on state
    before BIL exists earns nothing — a small drag on the earliest
    years, disclosed here). (D4) Composite monthly returns are
    computed from monthly leg returns (0.9*rSPY + 0.9*rGLD etc.),
    ignoring intra-month compounding of the overlay.
  - Promotion (Oct 27, 2026; D5): the root-library file adds the
    standard runner path — run_daily_direct() returning AlgoResult
    with monthly decision-date B and fill-aware X (see _build_bx).
    The runner's (B.shift(1) * (X - 1)) reproduces _run_monthly's
    monthly returns EXACTLY (asserted in main() and in
    tests/test_stackedtrend.py): the 10bp one-way cost is folded into
    X on the first holding month (largest-weight leg's relative
    reduced by cost / weight), so the weighted sum loses exactly
    COST_ONE_WAY * turnover. No signal, weight, or return logic
    changed at promotion — the documented numbers below are
    unchanged from the sandbox build.
  - Runner-stats convention (§7.1, library-wide):
    utils_plotting.compute_stats annualizes CAGR by calendar years
    ((last - first).days / 365.25) and Sharpe = CAGR / vol, while the
    standalone _stats below uses n/12 years and the plain
    mean/std Sharpe — so runner CAGR/Sharpe can differ from the
    standalone figures by the annualization convention even when the
    equity curves are identical. MaxDD is convention-free and must
    match exactly.
  - Validation (this build, live funds only, 2005-09–2026-10, monthly,
    rf=0): Composites-throughout: 254 months, CAGR 14.29% / Sharpe
    1.041 / MaxDD -24.44%, final 16.89x. Live GDE/NTSX where
    available: 13.35% / 0.980 / -28.60%, final 14.18x. Published
    (1973–2026): 13.7% CAGR / 0.63 Sharpe / -45.1% MaxDD. The
    LIVE mode's CAGR matches the published anchor within 0.35pp
    (13.35% vs 13.7%) on a window that starts 32 years later —
    the gates-and-stack mechanics reproduce the published return
    level on live data. Sharpe (0.980 vs 0.63) and MaxDD (-28.60%
    vs -45.1%) differ in the EXPECTED direction: the 2005+ window
    excludes the Mar 1980 gold crash that supplies the published
    -45.1%, and excludes the volatile 1970s-80s that drag the
    published Sharpe down. The composite-vs-live gap (14.29% vs
    13.35%) is the funds' fees/financing that the frictionless
    composites ignore — the live mode is the honest number. Gates
    on 3 assets 39.5% of months, 2 on 36.0%, 1 on 22.1%, 0 on 2.4%.
    VERDICT: VALIDATED-STRUCTURAL — the return level validates on
    live data and the Sharpe/MaxDD gaps are fully explained by the
    window (the 1980 event is outside it). The strategy is genuinely
    strong on the modern window (Sharpe ~1.0), with the caveat that
    the published -45.1% warns what the leverage does in a gold
    parabola reversal.
  - DISTINCTION FROM strategy_200dmadefense.py / strategy_targetvol.py:
    those are single-asset 200-day defenses / vol-targeting rules.
    No other library/sandbox file runs three hysteresis-gated
    200-day SMAs feeding leveraged composite funds (verified by
    grep 2026-10-27).
  - _ext_gcf MODES (Nov 25, 2026, low-drawdown extension program):
    stackedtrend_ext_gcf / stackedtrend_live_ext_gcf. Same gates,
    holdings and composites; the gold leg is a CHAIN-LINKED series —
    GC=F (COMEX gold futures) daily closes before GLD's first valid
    date (seam 2004-11-18), GLD closes after it; post-seam the "GLD"
    column carries the parquet's GLD closes exactly. The overlap is
    NOT digit-exact — see the IEF hysteresis-gate KNOWN DISCREPANCY
    below and WHERE TO FIND RESULTS (measured overlap cost: -0.51pp
    CAGR, MaxDD identical, 13 differing days, all Oct 2005-Oct 2006). GDE/NTSX composites are
    UNCHANGED; the live mode still switches to live GDE/NTSX only
    where available. The mode holds a futures contract, not bullion,
    before the seam — roll/contract difference disclosed; the _gcf
    tier label marks it. GC=F first valid 2000-08-30 (verified
    in-panel); new earliest start 2003-05-31 (IEF-bound + 200-day
    SMA; the audit said 2003-06-30 — one month late, CORRECTION: the
    200-trading-day SMA completes in May 2003). The 200-day SMA at
    the first overlap gate evaluations is computed entirely on
    post-seam GLD closes, so the seam cannot move an overlap gate.
    KNOWN DISCREPANCY (measured, see WHERE TO FIND RESULTS): the
    overlap is exact post-2008 (max daily-return diff 2.2e-16) but
    -0.51pp CAGR on the full original window — a 12-month IEF
    hysteresis-gate memory episode (the Oct 2005-Oct 2006 month-ends,
    13 differing days): the _ext mode's gate carries pre-2005 IEF
    history the original (starting flat) did not have.
    Gold-independent; disclosed, not tuned.

ALGORITHM INTUITION:
  Trend-following with a dead band: each asset must prove its trend
  by 3% before it is bought and must break by 3% before it is sold,
  so whipsaws around the 200-day line do not churn the portfolio.
  When two assets trend together, the strategy does not split the
  money — it STACKS it, holding the leveraged composite that gives
  90% of both at once (1.8x notional when all three trend). The bet
  is that multi-asset trends are real and persistent, and that
  leverage applied only while trends are confirmed earns the
  leverage premium without the leverage drawdown.

WHEN IT WORKS:
  Broad multi-asset bull markets (all three gates on, 1.8x notional
  compounding); clean single-asset trends where the 3% band keeps
  the system in through noise. The composite structure shines when
  stocks AND gold trend together.

WHEN IT DOESN'T:
  The March 1980 event the published MaxDD records: gold's parabolic
  peak and crash while the gates were still on — leverage amplifies
  the reversal before the 0.97x off-trigger can fire. Choppy
  sideways markets where gates flip on/off monthly (the 3% band
  mitigates but does not eliminate this); and rising-rate regimes
  where IEF's gate stays off for years, capping the stack at 2
  assets.

PAPER-UNIQUE ITEMS:
  - Gates: SPY/GLD/IEF, on > 1.03x 200-day SMA, off < 0.97x,
    else unchanged (hysteresis).
  - Holdings: 1 on -> fund; 2 on -> GDE / NTSX / 50-50 GLD+IEF;
    3 on -> 50% NTSX + 50% GDE; 0 on -> BIL.
  - Composites: GDE = 0.9x SPY + 0.9x GLD; NTSX = 0.9x SPY + 0.6x IEF.
  - Monthly, month-end; 10bp one-way cost.
  - Published anchors: 13.7% CAGR / 0.63 Sharpe / -45.1% MaxDD
    from 1973 — the MaxDD is a Mar 1980 gold event, unreproducible
    on a 2005+ window (see SOURCE).

DRAWDOWN ANATOMY (this build — observed on the live-funds window
2005-09–2026-10; see main() output for figures):
  - Worst -28.60% (live mode), peak 2021-12 -> trough 2023-02 ->
    recovered 2024-05 (~2.4 years peak-to-recovery). The 2022 bear
    market: stocks AND bonds fell together while the gates were
    still on (the 0.97x off-triggers fired late into a fast
    decline), so the portfolio held 1.5-1.8x notional into a
    joint stock-bond drawdown — leverage amplifying a loss the
    gates were supposed to prevent. The composite mode's worst is
    the same episode at -24.44% (peak 2021-12 -> trough 2023-02 ->
    recovered 2024-03). OBSERVED.
  - The published -45.1% (Mar 1980 gold crash) is NOT in this
    window and cannot be reproduced from live funds — it is the
    same mechanism (leveraged gold position into a parabolic
    reversal) at larger scale. INFERRED from the published record,
    not observed here.
  Lesson: the gates protect against slow trend breaks, not fast
  joint reversals. The strategy's worst case is a fast decline
  that starts while all three gates are on — exactly when
  notional is highest.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (stackedtrend,
    stackedtrend_live — row added with the Oct 27, 2026 promotion).
  - Strategy-specific: run `python3 strategy_stackedtrend.py`
    (per-mode CAGR/Sharpe/MaxDD + gate-state fractions + BIL fraction;
    also verifies the runner accounting reproduces the monthly returns
    exactly — see SOURCE D5).
  - Runner validation: FILE_FILTER=stackedtrend python3
    run_all_strategies.py --speed-run --no-plots (2026-10-27, exit 0,
    2/2 modes OK, 0 omitted): runner stackedtrend 14.35% / 1.037 /
    -24.44%, stackedtrend_live 13.40% / 0.968 / -28.60%. MaxDD
    identical to standalone on both modes; CAGR +0.05-0.06pp and
    Sharpe -0.004/-0.012 are the disclosed §7.1 calendar-year /
    CAGR-vol convention (equity curves identical — see SOURCE D5).
    NOTE: the shared data/checkpoint.filtered/ + .filtered summary
    are clobbered by parallel promotion builders' runs, so the
    .filtered CSV may no longer carry these rows — the run's
    completed.log (2026-10-27T16:41:24Z, both modes OK) is the
    execution record.
  - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
    runner-equivalent panel, canonical compute_stats — runner-trial
    verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran,
    0 omitted): stackedtrend_ext_gcf 2003-05-31 -> 2026-10-31, 14.24%
    CAGR / 1.087 Sharpe / -24.44% MaxDD (daily and monthly —
    monthly curve); stackedtrend_live_ext_gcf 2003-05-31 ->
    2026-10-31, 13.39% / 1.022 / -28.60%. Overlap vs originals
    (2005-09-30 -> 2026-10-31): stackedtrend dCAGR -0.51pp, dMaxDD
    0.00pp, max|dret| 5.6e-02, 13 diff days; live dCAGR -0.51pp,
    dMaxDD 0.00pp, same 13 days — FAIL vs the 0.3pp tier bar, with
    verified cause: all 13 differing days are the Oct 2005-Oct 2006
    month-ends, the IEF hysteresis-gate memory episode (the _ext
    gate carries pre-2005 IEF history the original lacks; on
    2005-10-31 the original holds 100% GDE, the _ext 50% GDE / 50%
    NTSX). Post-2008 the overlap is digit-exact (max diff 2.2e-16).
    Gold-independent; disclosed, not tuned. CORRECTION to the
    audit's predicted start 2003-06-30: measured 2003-05-31.
  - Spec: docs/specs/stackedtrend.md.
  - Literature: docs/literature/web/bestfolio-stacked-trend/
    (source.md + retrieved page text; NO full-page PDF — page is
    JS-rendered, see SOURCE).
  - Data: data/scoutd_oct2026_daily.parquet via ensure_cache
    (AdjClose, daily, 1993-01-29–2026-10-27), resampled to
    month-end closes; 200-day SMA on daily closes.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import stats_monthly_dd as _stats

# Explicit data sources (declare-then-use): the strategy self-loads its
# own daily AdjClose panel (data/scoutd_oct2026_daily.parquet, builder
# data/pull_scoutd_oct2026.py) via ensure_cache. SELF_LOADING: the
# runner's panel is ignored by run_daily_direct(). The _ext_gcf modes
# additionally read GC=F daily closes from data/taa_prices.csv
# (declared under "csv" below) for the pre-seam gold leg.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["scoutd_oct2026_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

GATE_FUNDS = ["SPY", "GLD", "IEF"]
CASH = "BIL"
ON_MULT = 1.03
OFF_MULT = 0.97
SMA_LEN = 200
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention

MODE_REGISTRY = {
    "stackedtrend": {
        "label": "Gates + composite GDE/NTSX throughout (frictionless overlays)",
        "tickers": GATE_FUNDS + ["GDE", "NTSX", CASH],
        "live": False,
    },
    "stackedtrend_live": {
        "label": "Gates + live GDE/NTSX where available, composites before launch",
        "tickers": GATE_FUNDS + ["GDE", "NTSX", CASH],
        "live": True,
    },
    # _ext_gcf (lowdd extension, Nov 25 2026): same gates, holdings and
    # composites; the gold leg is the chain-linked GC=F -> GLD series
    # (seam 2004-11-18) built in _data() — pre-seam the "GLD" column
    # carries GC=F closes scaled to the seam, post-seam it carries the
    # parquet's GLD closes exactly. GDE/NTSX composites are UNCHANGED
    # (0.9x SPY + 0.9x gold / 0.9x SPY + 0.6x IEF on the spliced gold
    # leg); the live mode still switches to live GDE/NTSX only where
    # available (GDE from 2022-03-17, NTSX from 2018-08-02). The mode
    # holds a futures contract, not bullion, before the seam.
    "stackedtrend_ext_gcf": {
        "label": "Gates + composite GDE/NTSX throughout — GC=F->GLD chain-link [_ext_gcf]",
        "tickers": ["SPY", "GOLD", "IEF", "GDE", "NTSX", CASH],
        "live": False,
        "gold": "GOLD",
    },
    "stackedtrend_live_ext_gcf": {
        "label": "Gates + live GDE/NTSX where available — GC=F->GLD chain-link [_ext_gcf]",
        "tickers": ["SPY", "GOLD", "IEF", "GDE", "NTSX", CASH],
        "live": True,
        "gold": "GOLD",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"StackedTrendAlgo": ["stackedtrend", "stackedtrend_live", "stackedtrend_ext_gcf", "stackedtrend_live_ext_gcf"]}

_CACHE = {}


def _splice_gold_daily(gld: pd.Series, gcf: pd.Series) -> pd.Series:
    """Chain-linked gold daily closes (lowdd-_ext_gcf, Nov 25 2026).

    GC=F (COMEX gold futures) closes before GLD's first valid date
    (seam 2004-11-18), GLD closes after — the returns-space chain-link
    of the smartstack _splice_returns precedent, expressed in levels:
    pre-seam levels are GC=F closes scaled so GC=F at the seam equals
    GLD's seam close; post-seam levels ARE GLD closes exactly. Daily
    returns are therefore GC=F returns before the seam and GLD returns
    after it, with no jump at the seam.
    """
    seam = gld.dropna().index[0]
    # Panel convention: forward-fill a leg across its own non-trading
    # days (GC=F has no quote on 8 equity trading days pre-seam, e.g.
    # the day after Thanksgiving; the runner's panel is ffill'd the
    # same way). Never backfills before inception.
    gcf = gcf.ffill()
    gcf_at_seam = gcf.loc[:seam].dropna()
    if len(gcf_at_seam) == 0:
        raise ValueError("[stackedtrend] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    spliced = (gcf * scale).reindex(gld.index.union(gcf.index))
    spliced.loc[seam:] = gld.loc[seam:]
    return spliced


def _data(raw=None, gold="GLD"):
    """Daily AdjClose + month-end closes + 200-day SMAs.

    ``raw`` is an optional frame with ``AdjClose_<ticker>`` columns. The
    parquet cache is read only when ``raw`` is omitted. ``gold`` selects
    the gold leg: "GLD" (originals) or "GOLD" (the _ext_gcf chain-link —
    the "GLD" column of the returned frame then carries the spliced
    series; every downstream computation reads "GLD" unchanged, so the
    post-seam gates, composites and legs are bit-identical to the
    original). The cache is keyed by the gold leg so the two variants
    can never share a frame in one process.
    """
    key = "d_" + gold
    if raw is None and key in _CACHE:
        return _CACHE[key]
    own = raw is None
    if own:
        raw = pd.read_parquet(ensure_cache("scoutd_oct2026_daily.parquet"))
    adj = pd.DataFrame({t: raw["AdjClose_" + t] for t in GATE_FUNDS + ["GDE", "NTSX", CASH]})
    if gold == "GOLD":
        if own:
            _px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
            gcf = _px["GC=F"]
        else:
            if "AdjClose_GC=F" not in raw.columns:
                raise ValueError("[stackedtrend] _ext_gcf needs AdjClose_GC=F in the supplied frame")
            gcf = raw["AdjClose_GC=F"]
        spliced = _splice_gold_daily(adj["GLD"], gcf).reindex(adj.index)
        # NaN before GC=F's first valid date is expected (the series
        # legitimately starts 2000-08-30, like the original GLD column
        # is NaN before Nov 2004). NaN on/after that date is not.
        _first = spliced.dropna().index[0]
        if spliced.loc[_first:].isna().any():
            raise ValueError(
                "[stackedtrend] chain-linked gold leg has NaN on a trading day at/after "
                "its first valid date — refusing to fill (would poison the 200-day SMA)"
            )
        adj["GLD"] = spliced
    m = adj.resample("ME").last()
    sma = {t: adj[t].rolling(SMA_LEN).mean().resample("ME").last() for t in GATE_FUNDS}
    d = {"adj": adj, "m": m, "sma": sma}
    if own:
        _CACHE[key] = d
    return d


def _target_weights(gates):
    """Holdings table: gates dict fund->bool. Returns weights over
    legs [SPY, GLD, IEF, GDE, NTSX, BIL]."""
    on = [f for f in GATE_FUNDS if gates[f]]
    w = np.zeros(6)
    idx = {"SPY": 0, "GLD": 1, "IEF": 2, "GDE": 3, "NTSX": 4, "BIL": 5}
    if len(on) == 0:
        w[idx["BIL"]] = 1.0
    elif len(on) == 1:
        w[idx[on[0]]] = 1.0
    elif len(on) == 2:
        s = set(on)
        if s == {"SPY", "GLD"}:
            w[idx["GDE"]] = 1.0
        elif s == {"SPY", "IEF"}:
            w[idx["NTSX"]] = 1.0
        else:  # GLD + IEF
            w[idx["GLD"]] = 0.5
            w[idx["IEF"]] = 0.5
    else:
        w[idx["NTSX"]] = 0.5
        w[idx["GDE"]] = 0.5
    return w


def _run_monthly(live, gold="GLD"):
    """Monthly strategy returns (indexed by the month HELD)."""
    d = _data(gold=gold)
    m, sma = d["m"], d["sma"]
    # first month where all three gates have a 200-day SMA
    first = max(sma[t].first_valid_index() for t in GATE_FUNDS)
    months = m.loc[first:]
    n = len(months)
    # leg monthly returns: SPY, GLD, IEF, GDE, NTSX, BIL
    mret = m.pct_change().fillna(0)
    gde_comp = 0.9 * mret["SPY"] + 0.9 * mret["GLD"]
    ntsx_comp = 0.9 * mret["SPY"] + 0.6 * mret["IEF"]
    if live:
        gde_live = mret["GDE"].where(mret["GDE"].notna() & (m["GDE"].notna()))
        ntsx_live = mret["NTSX"].where(mret["NTSX"].notna() & (m["NTSX"].notna()))
        gde = gde_live.combine_first(gde_comp)
        ntsx = ntsx_live.combine_first(ntsx_comp)
    else:
        gde, ntsx = gde_comp, ntsx_comp
    legs = pd.DataFrame(
        {
            "SPY": mret["SPY"],
            "GLD": mret["GLD"],
            "IEF": mret["IEF"],
            "GDE": gde,
            "NTSX": ntsx,
            "BIL": mret["BIL"].fillna(0),
        },
        index=m.index,
    )
    gates = {t: False for t in GATE_FUNDS}
    w = np.zeros((n, 6))
    for k in range(n - 1):
        t = months.index[k]
        for f in GATE_FUNDS:
            px, s = m.loc[t, f], sma[f].loc[t]
            if px > ON_MULT * s:
                gates[f] = True
            elif px < OFF_MULT * s:
                gates[f] = False
        w[k + 1] = _target_weights(gates)
    port = pd.Series(np.zeros(n), index=months.index)
    on_frac = np.zeros(n)
    for k in range(1, n):
        gross = float((w[k] * legs.loc[months.index[k]].values).sum())
        turnover = float(np.clip(w[k] - w[k - 1], 0, None).sum())
        port.iloc[k] = gross - COST_ONE_WAY * turnover
        on_frac[k] = 3 - w[k, 5]  # gates on ~= 3 - cash weight (approx)
    port.iloc[0] = 0.0
    # gate-state fractions (recompute exactly from the gate path)
    gates = {t: False for t in GATE_FUNDS}
    n_on = []
    for k in range(n - 1):
        t = months.index[k]
        for f in GATE_FUNDS:
            px, s = m.loc[t, f], sma[f].loc[t]
            if px > ON_MULT * s:
                gates[f] = True
            elif px < OFF_MULT * s:
                gates[f] = False
        n_on.append(sum(gates.values()))
    n_on = np.array(n_on, dtype=float)
    state_frac = {j: float((n_on == j).mean()) for j in range(4)}
    return port, months, state_frac


LEGS = ["SPY", "GLD", "IEF", "GDE", "NTSX", "BIL"]


def _build_bx(live, raw=None, gold="GLD"):
    """Monthly decision-date B and fill-aware X for the runner path (D5).

    B[k] = weights decided at month-end k (held during month k+1);
    X[k] = 1 + leg returns for month k. The runner's
    (B.shift(1) * (X - 1)).sum(axis=1) then reproduces _run_monthly's
    monthly portfolio returns exactly. The 10bp one-way cost is folded
    into X on each holding month: the largest-weight leg's relative is
    reduced by COST_ONE_WAY * turnover / weight, so the weighted sum
    loses exactly COST_ONE_WAY * turnover (fill-aware returns).
    B's last row is the tail signal — the weights decided at the final
    month-end, held in the unobserved next month (never earns, but
    keeps the decision-date alignment complete, as in strategy_gat).
    """
    d = _data(raw, gold=gold)
    m, sma = d["m"], d["sma"]
    first = max(sma[t].first_valid_index() for t in GATE_FUNDS)
    months = m.loc[first:]
    n = len(months)
    mret = m.pct_change().fillna(0)
    gde_comp = 0.9 * mret["SPY"] + 0.9 * mret["GLD"]
    ntsx_comp = 0.9 * mret["SPY"] + 0.6 * mret["IEF"]
    if live:
        gde_live = mret["GDE"].where(mret["GDE"].notna() & (m["GDE"].notna()))
        ntsx_live = mret["NTSX"].where(mret["NTSX"].notna() & (m["NTSX"].notna()))
        gde = gde_live.combine_first(gde_comp)
        ntsx = ntsx_live.combine_first(ntsx_comp)
    else:
        gde, ntsx = gde_comp, ntsx_comp
    legs = pd.DataFrame(
        {
            "SPY": mret["SPY"],
            "GLD": mret["GLD"],
            "IEF": mret["IEF"],
            "GDE": gde,
            "NTSX": ntsx,
            "BIL": mret["BIL"].fillna(0),
        },
        index=m.index,
    )
    # Gate path + holdings held each month. w_hold[0] stays zero: nothing
    # is held in the first month, matching _run_monthly's port[0] = 0.
    gates = {t: False for t in GATE_FUNDS}
    w_hold = np.zeros((n, 6))
    for k in range(n - 1):
        t = months.index[k]
        for f in GATE_FUNDS:
            px, s = m.loc[t, f], sma[f].loc[t]
            if px > ON_MULT * s:
                gates[f] = True
            elif px < OFF_MULT * s:
                gates[f] = False
        w_hold[k + 1] = _target_weights(gates)
    # Tail signal row: gates evaluated at the final month-end.
    t = months.index[n - 1]
    for f in GATE_FUNDS:
        px, s = m.loc[t, f], sma[f].loc[t]
        if px > ON_MULT * s:
            gates[f] = True
        elif px < OFF_MULT * s:
            gates[f] = False
    w_tail = _target_weights(gates)
    B = pd.DataFrame(np.vstack([w_hold[1:], w_tail]), index=months.index, columns=LEGS, dtype=float)
    X = (1.0 + legs.loc[months.index]).astype(float)
    for k in range(1, n):
        turnover = float(np.clip(w_hold[k] - w_hold[k - 1], 0, None).sum())
        if turnover > 0:
            j = int(np.argmax(w_hold[k]))
            X.iloc[k, j] -= COST_ONE_WAY * turnover / w_hold[k, j]
    return B, X, months


class StackedTrendAlgo(Algo):
    """Stacked Trend Allocator — monthly hysteresis gates -> GDE/NTSX.

    SELF_LOADING: the runner's panel is ignored; the strategy loads its
    own daily AdjClose panel (data/scoutd_oct2026_daily.parquet) via
    ensure_cache. run_daily_direct returns the standard AlgoResult
    (monthly decision-date B, fill-aware X), so the runner's
    (B.shift(1) * (X - 1)) accounting reproduces the standalone
    monthly returns exactly (D5; verified in main() and in
    tests/test_stackedtrend.py).
    """

    SELF_LOADING = True

    def __init__(self, mode="stackedtrend", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown stackedtrend mode: {mode}")
        self.mode = mode
        # Own a copy of the registry entry (AGENT_PROCEDURES §2.6) so
        # instance state can never leak back into MODE_REGISTRY.
        cfg = dict(config) if config is not None else MODE_REGISTRY[mode].copy()
        cfg["tickers"] = list(cfg["tickers"])
        self.config = cfg
        self.live = bool(cfg["live"])
        # Gold leg: "GLD" (originals) or "GOLD" (the _ext_gcf chain-link).
        self.gold = str(cfg.get("gold", "GLD"))
        self.tickers = list(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown stackedtrend mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()  # COPY the dict (§2.6)
        cfg["tickers"] = list(cfg["tickers"])  # COPY nested list too
        kwargs.pop("mode", None)
        return StackedTrendAlgo(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        """Standard runner path: monthly B/X -> AlgoResult.

        A supplied frame is used when it carries AdjClose_<ticker> columns
        for the gates and the stacked funds. Otherwise the panel comes from
        data/scoutd_oct2026_daily.parquet via ensure_cache.
        """
        adj_cols = [f"AdjClose_{t}" for t in GATE_FUNDS + ["GDE", "NTSX", CASH]]
        if prices_daily is not None and all(c in prices_daily.columns for c in adj_cols):
            B, X, _months = _build_bx(self.live, prices_daily, gold=self.gold)
        else:
            B, X, _months = _build_bx(self.live, gold=self.gold)
        return AlgoResult(X, B, initial_wealth=initial_wealth)


__all__ = ["StackedTrendAlgo", "MODE_REGISTRY"]


def main():
    print("=" * 76)
    print("STACKED TREND ALLOCATOR — r/LETFs (Aug 2026), via BestFolio")
    print("Three hysteresis gates (SPY/GLD/IEF) -> GDE/NTSX composites.")
    print("Published: 13.7% CAGR / 0.63 Sharpe / -45.1% MaxDD from 1973")
    print("(MaxDD = Mar 1980 gold event, unreproducible on a 2005+ window).")
    print("This build: LIVE funds only, window starts ~2005-06.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        port, months, state_frac = _run_monthly(
            MODE_REGISTRY[mode]["live"], gold=MODE_REGISTRY[mode].get("gold", "GLD")
        )
        st = _stats(port)
        eq = (1 + port).cumprod()
        assert eq.notna().all() and (eq > 0).all(), "degenerate equity!"
        sf = state_frac
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  window {months.index[0].date()}–{months.index[-1].date()}  "
            f"N={st['n']:3d}m  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"final {st['final_equity']:.2f}x"
        )
        print(
            f"    worst DD peak {st['dd_peak'].strftime('%Y-%m')} trough "
            f"{st['dd_trough'].strftime('%Y-%m')} recover {st['dd_recover']}"
        )
        print(
            f"    gates-on fractions: 0 on {sf[0] * 100:4.1f}% | 1 on {sf[1] * 100:4.1f}% | "
            f"2 on {sf[2] * 100:4.1f}% | 3 on {sf[3] * 100:4.1f}%"
        )
        # Runner-path equivalence (D5): AlgoResult accounting must
        # reproduce the legacy monthly returns exactly. NOTE: the
        # all-NaN first row of B.shift(1) sums to 0.0 under pandas'
        # skipna sum (not NaN), so dropna() keeps it — exactly as the
        # runner's _portfolio_returns does — and acct[0] == port[0]
        # == 0.0, the flat first month.
        res = StackedTrendAlgo.from_registry(mode).run_daily_direct()
        acct = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        assert acct.index.equals(port.index), "runner-accounting index mismatch"
        maxdiff = float(np.abs(acct - port).max())
        assert maxdiff < 1e-12, f"runner accounting diverges: max diff {maxdiff:.3e}"
        eqdiff = float(np.abs(res.equity - eq).max())
        assert eqdiff < 1e-12, f"runner equity diverges: {eqdiff:.3e}"
        print(f"    runner accounting: EXACT (max monthly-return diff {maxdiff:.2e}, max equity diff {eqdiff:.2e})")
    print("\nDone.")


if __name__ == "__main__":
    main()

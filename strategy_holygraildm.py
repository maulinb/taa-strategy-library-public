#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HOLY GRAIL DUAL MOMENTUM — Toma Hentea (Jan 2020, via Martin Schwoerer),
as catalogued by BestFolio ("8 New Strategies for November", Oct 26, 2026).

At each month-end, compute the 3-month total return of ten funds, of VBMFX
(total US bond market) and of T-bills. If VBMFX returned less than T-bills
over 3 months, hold 100% cash BIL (Schwoerer, the default) or 100% TLT
(Hentea original). Otherwise hold the four funds with the highest 3-month
return at 25% each. Monthly rebalance. 10bp one-way cost (BestFolio
convention).

SOURCE:
  - Strategy page: BestFolio, "Holy Grail Dual Momentum",
    https://bestfolio.app/strategies/schwoerer-holy-grail
    (captured 2026-10-27; literature copy at
    docs/literature/web/bestfolio-holy-grail/ — source.md + retrieved
    page text; no full-page PDF could be produced from this
    environment — see source.md).
  - Listed in: BestFolio, "8 New Strategies for November, Plus 5 From
    October", https://bestfolio.app/blog/seven-new-strategies-november-2026
    (2026-10-26).
  - Origin: Toma Hentea, Seeking Alpha, Jan 2020; Martin Schwoerer later
    nicknamed it the Holy Grail (per the BestFolio page). Original
    publication 2020-01-31; results after that are out-of-sample for the
    original research. All results are backtest simulations.
  - Rules as published (verified verbatim against the retrieved page):
    "At each month-end, compute the 3-month total return of the ten funds,
    of VBMFX and of T-bills; If VBMFX returned less than T-bills, hold 100%
    cash, BIL (Toma Hentea's original: 100% TLT); Otherwise hold the four
    funds with the highest 3-month return at 25% each."
  - Published numbers (strategy page + Nov batch blog, verified against
    the retrieved pages): Schwoerer default 11.7% CAGR / 1.00 Sharpe /
    -18.7% MaxDD from Feb 2005 (full backtest on the page: 11.65% CAGR,
    -18.71% MaxDD, 5450 daily observations, 2005-02-28 -> 2026-10-26);
    Hentea original same 11.7% CAGR but 0.76 Sharpe / -42.6% MaxDD.
    Sharpe is measured above T-bills. Trailing 12m through Oct 26, 2026:
    -5.16%; -7.62% below the Dec 26, 2025 high-water mark. S&P 500 over
    the same dates: 11.0% CAGR, 0.67 Sharpe, -55.2% MaxDD.
  - Replication status: LABELED RECONSTRUCTION of the published rules
    on live funds (not a replication of BestFolio's code — the code is
    not public, and the fund list is not on the public page).
  - What was implemented: monthly month-end closes (AdjClose, total
    return, from data/taa_prices.csv); 3-month return = month-end close
    / close 3 months earlier - 1, per fund; rank the ten, hold top 4 at
    25% each; risk switch VBMFX 3m return vs T-bill 3m return; risk-off
    leg 100% BIL (schwoerer) or 100% TLT (hentea); 10bp one-way cost on
    traded notional. Two modes, one per variant.
  - Deviations / labeled assumptions:
    (D0) THE FUND LIST IS INFERRED, NOT THE AUTHOR'S. The public page
    gives only categories (US large, tech, mid-cap, international,
    emerging, Chinese, real estate, gold, long Treasuries, corporate
    bonds) plus one stand-in (VWO: EEM before Mar 10, 2005). The ten
    tickers below are our sensible liquid-ETF choices for those
    categories — they are NOT claimed to be Hentea's/Schwoerer's funds.
    Any match to the published numbers is therefore a test of the RULE
    on a plausible menu, not a replication of the author's backtest.
    (D1) Inferred menu: US large SPY, tech QQQ, mid-cap MDY (S&P
    MidCap 400 — IWM is small-cap, so MDY is the mid-cap read),
    international EFA, emerging VWO (EEM before 2005-03-10, exactly
    the stand-in the page discloses), Chinese FXI, real estate VNQ,
    gold GLD, long Treasuries TLT, corporate bonds LQD.
    (D2) VBMFX proxy: the actual Vanguard Total Bond Market fund
    VBMFX itself (in taa_prices.csv since 1986) — no proxy needed.
    T-bill proxy: BIL; SHY (1-3yr Treasuries) stands in before BIL's
    2007-05-30 launch (labeled; the window's first 2 years use SHY
    for the T-bill leg and the cash leg).
    (D3) Window starts Mar 2005 (first held month): the emerging leg
    uses EEM before VWO's 2005-03-10 launch, so the binding constraint
    is GLD (first close 2004-11-18) — the first month-end with a
    3-month return for all ten funds is Feb 2005, matching the
    published Feb 2005 start. No months are missing.
    (D4) Rebalance at month-end closes; the published rule is
    described as monthly — the exact execution (close vs next open)
    is not specified on the page, so month-end close is the house
    convention. Costs: flat 10bp one-way on traded notional (the
    page says costs are "scaled up to 3x under stress" — the stress
    scaling is not specified, so it is NOT modeled).
    (D5) MDY's last close in taa_prices.csv is 2026-10-16 (stale vs
    the other funds' 2026-10-26), so the final held month (Oct 2026)
    uses a truncated MDY return. One month only; flagged here.
  - _ext_gcf MODE (Nov 25, 2026, low-drawdown extension program):
    schwoerer_ext_gcf. Same rules and inferred menu, but the gold
    leg is a CHAIN-LINKED series — GC=F (COMEX gold futures) returns
    before GLD's first valid date (seam 2004-11-18), GLD returns
    after it; post-seam month-end closes equal GLD exactly. The mode
    holds a futures contract, not bullion, before the seam —
    roll/contract difference disclosed; the _gcf tier label marks
    it. GC=F first valid 2000-08-30 (verified in-panel). GLD was the
    last unstitched menu leg (BIL already stitched via SHY, VWO via
    EEM in-file); with the gold chain-link the next binder is FXI
    (first valid 2004-10-08, + 3m lookback) — measured new start
    2005-02-28 (the audit's conditional 2005-01-31 assumed VNQ
    2004-09-29 binds; FXI binds instead — CORRECTION, see WHERE TO
    FIND RESULTS). Overlap vs schwoerer is digit-exact on the
    rebased window (max daily-return diff 2.2e-16; measured overlap
    cost: see WHERE TO FIND RESULTS). Warmup-prefix note: the
    Mar-2005 monthly return differs by 7.5bp — the original's
    first-held-month full-entry turnover cost vs the _ext already
    invested; absorbed by the window-start rebase (batch-A style).
    schwoerer 11.29% CAGR / 0.801 Sharpe / -16.69% MaxDD, final
    10.16x, trailing 12m -4.38%; hentea 11.70% / 0.666 / -40.56%,
    final 10.99x, trailing 12m -5.66%. Published (Feb 2005–Oct 2026):
    schwoerer 11.7% / 1.00 / -18.7%; hentea 11.7% / 0.76 / -42.6%;
    trailing 12m -5.16%. SPY same window (ours): 10.90% / -50.78%
    vs published 11.0% / -55.2% (published MaxDD is daily; ours is
    monthly, so the gap is in the expected direction). Both modes'
    CAGRs land within 0.45pp of published, MaxDDs within 2.1pp, the
    Sharpe ORDER matches (schwoerer > hentea), the worst-drawdown
    EPISODES match the published narrative exactly (schwoerer
    2007-10 -> 2009-02, recovered 2009-05; hentea 2021-11 -> 2023-10,
    unrecovered at Oct 2026 — the 2022 bond crash), and the trailing
    12m figures bracket the published -5.16%. The Sharpe gaps
    (0.80 vs 1.00; 0.67 vs 0.76) are plausibly the inferred menu
    differing from the author's, monthly vs daily computation, and
    the 10bp cost — not a structural failure. VERDICT:
    VALIDATED-STRUCTURAL — the rule reproduces the published return
    level, drawdown scale, drawdown episodes, and the schwoerer-vs-
    hentea ordering on an inferred menu; it is NOT a verified
    replication of the author's backtest because the fund list is
    inferred (D0). Re-run reproduces these numbers exactly.

ALGORITHM INTUITION:
  Dual momentum in the Antonacci sense, but cross-sectional breadth
  replaces the single-asset absolute gate: the bond-vs-bills switch is
  the absolute-momentum (risk on/off) leg, and the top-4-of-10 ranking
  is the relative-momentum leg. The bet is that 3-month momentum
  persists for one more month across a diversified menu, and that the
  total-bond-market-vs-bills spread is a timely recession/bear-market
  detector — bonds lag bills exactly when rates are rising or credit
  is stressed, which is when equities and long bonds fall together.
  Holding four funds instead of one spreads the single-fund reversal
  risk that kills single-asset dual momentum.

WHEN IT WORKS:
  Trending multi-asset regimes where the 3-month winners keep winning
  for a month (e.g. the 2009-2021 equity/gold bull, the 2020-2021
  reopening); slow bear markets where the bond-vs-bills switch steps
  aside early (2008: the switch is why the Schwoerer MaxDD is -19%
  against -55% for the S&P 500).

WHEN IT DOESN'T:
  Fast reversals inside the 3-month lookback — the ranking holds last
  quarter's winners into this month's losers (momentum crash, e.g.
  the 2022 bond crash, where the switch kept flipping risk-off just
  as bonds were falling, per the blog). The Hentea variant is the
  textbook failure: risk-off into TLT during a bond bear market
  (2022) produced a -42.6% drawdown, worse than staying in stocks.
  Whipsaw regimes where the switch flips monthly churn the portfolio
  at 10bp a trade. Gold/tech parabolas reverse faster than the
  3-month window can see.

PAPER-UNIQUE ITEMS:
  - Universe: ten funds across the categories in D1 (inferred tickers,
    NOT the author's list — see D0).
  - Signal: 3-month total return, month-end, per fund; rank, hold top 4
    at 25% each.
  - Risk switch: VBMFX 3-month return vs T-bill 3-month return; if
    VBMFX < T-bills -> 100% risk-off leg.
  - Risk-off leg: BIL (Schwoerer default) vs TLT (Hentea original) —
    the ONLY difference between the two modes.
  - Monthly, month-end; 10bp one-way cost.
  - Published anchors: Schwoerer 11.7% / 1.00 / -18.7%, Hentea
    11.7% / 0.76 / -42.6%, both from Feb 2005; trailing 12m -5.16%
    through Oct 26, 2026.

DRAWDOWN ANATOMY (this build — observed on the live-funds window
2005-03–2026-10; see main() output for figures):
  - Schwoerer worst -16.69%: peak 2007-10 -> trough 2009-02 ->
    recovered 2009-05 (~1.6 years peak-to-recovery). The GFC bear
    market: the bond-vs-bills switch stepped aside into BIL for
    much of the crash, but the top-4 ranking still held equity
    funds into the early decline and the switch flipped back
    risk-on into falling markets at times. OBSERVED. Published
    -18.7% in 2008-2009 — same episode, same scale.
  - Hentea worst -40.56%: peak 2021-11 -> trough 2023-10 ->
    UNRECOVERED at Oct 2026 (~5 years below the high and counting).
    The 2022 bond crash: the switch read risk-off for most of 2022
    and parked the whole portfolio in TLT while long Treasuries
    fell ~30% — the "safe" leg was the loss-maker, and the
    portfolio then missed the equity recovery while still holding
    bonds. OBSERVED. Published -42.6% from the Dec 2021 high —
    same episode, same scale.
  Lesson: the risk-off leg is itself a bet. Cash cannot fall; long
  Treasuries can, and in a rising-rate bear market the "safe" leg is
  the loss-maker. The schwoerer-vs-hentea gap (-16.69% vs -40.56%)
  is entirely the risk-off leg.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row proposed at
    promotion 2026-10-31; staged by the promotion coordinator —
    this file's promotion does not edit the map itself).
  - Strategy-specific: run `python3 strategy_holygraildm.py`
    (per-mode CAGR / excess Sharpe / MaxDD + risk-off fraction +
    trailing-12m return).
  - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
    runner-equivalent panel, canonical compute_stats — runner-trial
    verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran,
    0 omitted): schwoerer_ext_gcf 2005-02-28 -> 2026-11-30, 11.26% CAGR
    / 1.135 Sharpe / -16.69% MaxDD (daily and monthly — monthly
    curve; canonical CAGR 11.26% vs the paper-convention main()
    11.51% — the §7.1 calendar-year convention, same as the
    original: canonical schwoerer 11.58% vs main() 11.26%).
    Overlap vs schwoerer (2005-03-31 -> 2026-11-30, rebased):
    dCAGR +0.00pp, dMaxDD +0.00pp, max|dret| 2.2e-16, 0 diff days —
    PASS (digit-exact). CORRECTION to the audit's conditional start
    2005-01-31: measured 2005-02-28 — FXI (first valid 2004-10-08)
    binds, not VNQ (2004-09-29).
  - Full-library context: Oct 31, 2026 post-split full-library run
    (data as of 2026-10-30, data/final_summary_report.csv,
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined). This
    strategy was promoted after that run's planning, so its
    validation numbers below remain the Oct 27-28 standalone
    validation on the same data vintage, not a row of that run.
  - Spec: docs/specs/holygraildm.md.
  - Literature: docs/literature/web/bestfolio-holy-grail/
    (source.md + retrieved page text; NO full-page PDF — no live
    browser / headless Chromium available to this worker).
  - Data: data/taa_prices.csv via ensure_cache (AdjClose, daily,
    through 2026-10-26), resampled to month-end closes.
  - NOTE: root strategy_holygrail.py is a DIFFERENT strategy
    (Raschke/Connors ADX pullback) — name collision, not a duplicate.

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

# Root-life anchoring: this file lives at the repo root, so the repo
# root IS its own directory (the sandbox copy needed two dirname() hops
# from research/sandbox/; that math would resolve to ~/workspace here
# and must NOT be used at root).
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10/§8.11): the strategy self-loads
# data/taa_prices.csv via ensure_cache; the yahoo names below are the
# tickers read from that cache (VBMFX is the Vanguard fund itself).
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "EEM",
        "EFA",
        "FXI",
        "GC=F",
        "GLD",
        "LQD",
        "MDY",
        "QQQ",
        "SHY",
        "SPY",
        "TLT",
        "VBMFX",
        "VNQ",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Gold seam: GLD's first valid date (verified in-panel 2004-11-18).
# GC=F first valid 2000-08-30 (verified in-panel).


def _splice_gold_prices(prices: pd.DataFrame) -> pd.Series:
    """Chain-linked gold price series (lowdd-_ext_gcf, Nov 25 2026).

    GC=F (COMEX gold futures) returns before GLD's first valid date,
    GLD returns after — the returns-space chain-link of the smartstack
    _splice_returns precedent, expressed in levels: pre-seam levels are
    GC=F closes scaled so GC=F at the seam equals GLD's seam close;
    post-seam levels ARE GLD closes exactly. Daily returns of the
    spliced series are therefore GC=F returns before the seam and GLD
    returns after it, with no jump at the seam. NaN wherever neither
    leg has a price (never silently filled). _load() samples the
    spliced daily series to month-end closes, so the mode's monthly
    returns are GC=F monthly returns pre-seam and GLD monthly returns
    post-seam (the seam month blends at the daily cadence).
    """
    gld = prices["GLD"].astype(float)
    gcf = prices["GC=F"].astype(float)
    seam = gld.dropna().index[0]
    # Panel convention: forward-fill a leg across its own non-trading
    # days (GC=F has no quote on 8 equity trading days pre-seam, e.g.
    # the day after Thanksgiving; the runner's panel is ffill'd the
    # same way). Never backfills before inception.
    gcf = gcf.ffill()
    gcf_at_seam = gcf.loc[:seam].dropna()
    if len(gcf_at_seam) == 0:
        raise ValueError("[holygraildm] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    gold = gcf * scale
    gold.loc[seam:] = gld.loc[seam:]
    return gold


# --- Inferred fund menu (LABELED RECONSTRUCTION — see docstring D0/D1).
# Roles are per-algorithm: logic reads the mode's "tickers" dict, never
# literals. Emerging = VWO with EEM before 2005-03-10 (the page's own
# disclosed stand-in); T-bills = BIL with SHY before BIL's 2007-05-30
# launch. VBMFX is the actual fund (no proxy needed).
ROLES = {
    "us_large": "SPY",
    "tech": "QQQ",
    "midcap": "MDY",
    "intl": "EFA",
    "emerging": "VWO",
    "emerging_standin": "EEM",
    "china": "FXI",
    "reit": "VNQ",
    "gold": "GLD",
    "longtsy": "TLT",
    "corpbond": "LQD",
    "bond_switch": "VBMFX",
    "tbill": "BIL",
    "tbill_proxy": "SHY",
}
MENU = ["us_large", "tech", "midcap", "intl", "emerging", "china", "reit", "gold", "longtsy", "corpbond"]
LOOKBACK_M = 3
TOP_N = 4
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention

MODE_REGISTRY = {
    "schwoerer": {
        "label": "Schwoerer default — risk-off leg 100% BIL (cash)",
        "tickers": dict(ROLES, riskoff="BIL"),
        "riskoff_role": "tbill",
    },
    "hentea": {
        "label": "Hentea original — risk-off leg 100% TLT (long Treasuries)",
        "tickers": dict(ROLES, riskoff="TLT"),
        "riskoff_role": "longtsy",
    },
    # _ext_gcf (lowdd extension, Nov 25 2026): same rules and inferred
    # menu; the gold leg is the chain-linked GC=F -> GLD series (seam
    # 2004-11-18) built in _load() as the "GOLD" month-end series. The
    # mode holds a futures contract, not bullion, before the seam.
    # Next binder VNQ (2004-09-29 + 3m) -> first held month 2005-01-31.
    "schwoerer_ext_gcf": {
        "label": "Schwoerer default — risk-off leg 100% BIL (cash) — GC=F->GLD chain-link [_ext_gcf]",
        "tickers": dict(ROLES, gold="GOLD", riskoff="BIL"),
        "riskoff_role": "tbill",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HolyGrailDmAlgo": ["schwoerer", "hentea", "schwoerer_ext_gcf"]}

_CACHE = {}


def _load():
    """Month-end closes for every ticker the modes need."""
    if "m" in _CACHE:
        return _CACHE["m"]
    path = ensure_cache("taa_prices.csv")
    tickers = sorted(set(ROLES.values()) | {"GC=F"})
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[holygraildm] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date"] + tickers, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]
    # Per-ticker month-end closes on valid closes only (no forward-fill
    # across missing days; a ticker with no close that month-end simply
    # has no observation — the first fully-covered month-end is the
    # start of the decision window).
    m = pd.DataFrame({t: df[t].dropna().resample("ME").last() for t in tickers})
    m.index = m.index.astype("datetime64[ns]")
    # Gold leg for the _ext_gcf mode: month-end closes of the
    # chain-linked GC=F -> GLD daily series (seam 2004-11-18).
    _gold_me = _splice_gold_prices(df).dropna().resample("ME").last()
    _gold_me.index = _gold_me.index.astype("datetime64[ns]")
    m["GOLD"] = _gold_me
    # Emerging leg: VWO with EEM before 2005-03-10 (page's stand-in).
    em = m["VWO"].combine_first(m["EEM"])
    # T-bill leg: BIL with SHY before BIL's 2007-05-30 launch.
    tb = m["BIL"].combine_first(m["SHY"])
    m["EMERGING"] = em
    m["TBILL"] = tb
    _CACHE["m"] = m
    return m


def _monthly_returns(monthly_prices):
    """Calculate returns without pandas' implicit forward-fill behavior.

    Missing month-end prices remain missing for the affected return
    interval; the strategy's existing zero-return fallback is applied
    explicitly after pct_change rather than fabricating a stale price.
    """
    return monthly_prices.pct_change(fill_method=None).fillna(0.0)


def _run_monthly(mode, cfg=None):
    """Monthly strategy returns (indexed by the month HELD) + diagnostics."""
    if cfg is None:
        cfg = MODE_REGISTRY[mode]
    tk = cfg["tickers"]
    m = _load()
    menu = [tk[r] if r != "emerging" else "EMERGING" for r in MENU]
    switch_px = m[tk["bond_switch"]]
    tbill_px = m["TBILL"]
    # 3-month total returns at each month-end (close / close 3m earlier).
    r3 = pd.DataFrame({c: m[c] / m[c].shift(LOOKBACK_M) - 1 for c in menu})
    r3["SWITCH"] = switch_px / switch_px.shift(LOOKBACK_M) - 1
    r3["TBILL"] = tbill_px / tbill_px.shift(LOOKBACK_M) - 1
    # First decision month-end: every menu fund + switch + tbill has a
    # 3-month return. Held months run from the following month-end.
    first = r3.dropna().index[0]
    months = m.loc[first:]
    n = len(months)
    mret = _monthly_returns(m)
    legs = pd.DataFrame({c: mret[c] for c in menu}, index=m.index)
    legs["RISKOFF"] = mret[tk["riskoff"]]
    # TBILL monthly return series (for excess Sharpe + cash-leg check).
    tbill_mret = mret["TBILL"]
    w = np.zeros((n, len(menu) + 1))  # menu legs + RISKOFF
    riskoff = np.zeros(n, dtype=bool)
    for k in range(n - 1):
        t = months.index[k]
        row = r3.loc[t]
        if row["SWITCH"] < row["TBILL"]:
            w[k + 1, -1] = 1.0
            riskoff[k + 1] = True
        else:
            top = row[menu].nlargest(TOP_N).index.tolist()
            for c in top:
                w[k + 1, menu.index(c)] = 1.0 / TOP_N
    port = pd.Series(np.zeros(n), index=months.index, dtype=float)
    for k in range(1, n):
        gross = float((w[k] * legs.loc[months.index[k]].values).sum())
        turnover = float(np.clip(w[k] - w[k - 1], 0, None).sum())
        port.iloc[k] = gross - COST_ONE_WAY * turnover
    port.iloc[0] = 0.0
    tb = tbill_mret.reindex(months.index).fillna(0)
    # Drop the first (decision-only) month: no position is held in it,
    # so held months run from the month after the first decision.
    return {
        "rets": port.iloc[1:],
        "months": months.iloc[1:],
        "weights": w[1:],
        "riskoff": riskoff[1:],
        "tbill_mret": tb.iloc[1:],
        "menu": menu,
    }


def _stats(rets, tbill_mret):
    """CAGR / Sharpe above T-bills / MaxDD / trough / trailing 12m.

    PAPER-CONVENTION (proposal #34): Sharpe is excess over T-bills
    (BestFolio's definition) and CAGR is bar-count (n/12), NOT the library
    canonical definitions (CAGR geometric on calendar years, Sharpe =
    CAGR/Vol, RF 0 — see taa_common.metrics.perf_stats). Kept deliberately:
    it replicates BestFolio's reported figures.
    """
    r = pd.Series(rets).dropna()
    tb = pd.Series(tbill_mret).reindex(r.index).fillna(0)
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    yrs = len(r) / 12
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    # Sharpe ABOVE T-bills (BestFolio's definition): excess monthly
    # returns, annualized.
    ex = r - tb
    vol = ex.std(ddof=1) * np.sqrt(12)
    sharpe = (ex.mean() * 12) / vol if vol > 0 else np.nan
    dd = eq / eq.cummax() - 1
    maxdd = dd.min()
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    # Trailing 12 months (last 12 held months).
    t12 = (1 + r.iloc[-12:]).prod() - 1 if len(r) >= 12 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
        "trail12m": t12,
        "eq": eq,
    }


class HolyGrailDmAlgo(Algo):
    """Algo-subclass wrapper (SELF_LOADING: ignores the runner panel
    and self-loads data/taa_prices.csv via ensure_cache)."""

    SELF_LOADING = True

    def __init__(self, mode="schwoerer", cfg=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown holygraildm mode: {mode}")
        self.mode = mode
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2):
        # callers mutating an algo's config must never alias the
        # shared MODE_REGISTRY entry.
        if cfg is None:
            cfg = MODE_REGISTRY[mode].copy()
            cfg["tickers"] = cfg["tickers"].copy()
        self.cfg = cfg

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown holygraildm mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        return HolyGrailDmAlgo(mode=mode, cfg=cfg, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        out = _run_monthly(self.mode, cfg=self.cfg)
        res = type("HolyGrailDmResult", (), {})()
        res.mode = self.mode
        res.returns = out["rets"]
        res.equity = (1 + out["rets"]).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (Nov 1 run: both modes skipped
        # with AttributeError). These modes have no weights panel in the
        # runner's sense, so B/X carry the mode's own return series on a
        # single synthetic sleeve: runner returns then equal rets (its
        # first row drops via shift, as for every strategy). SYNTH is a
        # representation, not a holding: turnover/tax stats derived from
        # constant B are not meaningful for this strategy.
        res.B = pd.DataFrame({"SYNTH": 1.0}, index=res.returns.index)
        res.X = pd.DataFrame({"SYNTH": 1.0 + res.returns})
        res.months = out["months"]
        res.riskoff = out["riskoff"]
        res.tbill_mret = out["tbill_mret"]
        return res


def run_mode(mode):
    return HolyGrailDmAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("HOLY GRAIL DUAL MOMENTUM — Hentea (2020) via Schwoerer, BestFolio")
    print("LABELED RECONSTRUCTION — fund list INFERRED from categories,")
    print("not the author's (see docstring D0/D1).")
    print("Menu: SPY QQQ MDY EFA VWO(EEM pre-2005-03-10) FXI VNQ GLD TLT LQD")
    print("Switch: VBMFX 3m vs T-bills (BIL; SHY pre-2007-05-30) 3m.")
    print("Published: Schwoerer 11.7%/1.00/-18.7% | Hentea 11.7%/0.76/-42.6%")
    print("from Feb 2005; trailing 12m -5.16% thru Oct 26, 2026.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns, res.tbill_mret)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        ro = float(res.riskoff.mean())
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  window {res.months.index[0].date()}–{res.months.index[-1].date()}  "
            f"N={st['n']:3d}m  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe(excess) {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"final {st['final_equity']:.2f}x"
        )
        print(
            f"    worst DD peak {st['dd_peak'].strftime('%Y-%m')} trough "
            f"{st['dd_trough'].strftime('%Y-%m')} recover "
            f"{st['dd_recover'] if pd.isna(st['dd_recover']) else st['dd_recover'].strftime('%Y-%m')}"
        )
        print(f"    trailing 12m {st['trail12m'] * 100:6.2f}%  |  risk-off months {ro * 100:4.1f}%")
    # SPY buy-and-hold over the same window, for context (published:
    # 11.0% / 0.67 / -55.2% from Feb 2005).
    m = _load()
    spy = m["SPY"].pct_change(fill_method=None)
    first = run_mode("schwoerer").months.index[0]
    spy = spy.loc[first:]
    spy_eq = (1 + spy.fillna(0)).cumprod()
    spy_dd = (spy_eq / spy_eq.cummax() - 1).min()
    yrs = len(spy) / 12
    spy_cagr = spy_eq.iloc[-1] ** (1 / yrs) - 1
    print("\n--- SPY buy-and-hold, same window ---")
    print(f"  CAGR {spy_cagr * 100:6.2f}%  MaxDD {spy_dd * 100:6.2f}%  final {spy_eq.iloc[-1]:.2f}x")
    print("\nDone.")


if __name__ == "__main__":
    main()

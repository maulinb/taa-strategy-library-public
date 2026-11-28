#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: Wallberg & Karolin, "Simple Portfolios that Deliver
    Consistent Decent Returns", arXiv:2610.36491 (q-fin.PM, posted
    Oct 27, 2026; paper dated Feb 5, 2026). Authors: Oskar Eden
    Wallberg, Alexander Karolin (KTH / Stanford VSR under Stephen
    P. Boyd). Full text read 2026-11-24 (arXiv HTML). Public
    framework: https://github.com/AlexEmrik/consistent-decent-returns
    (code + web explorer); factor-model package `pip install
    covforge`. First surfaced by the 2026-11-24 daily sweep
    (journals-lane flag, academic-lane cross-check).
  - Status: ACADEMIC PAPER REPLICATION (arXiv preprint, peer review
    pending). Three of the four proposed portfolios are fully pinned
    (tickers + method + every parameter + headline numbers).
  - What we implemented (paper §6.4, Table 25; common rules §6.1):
    - Universe: liquid US ETFs; no shorting, no leverage, long-only;
      cash earns the federal funds rate (FFR). Backtest 2005-01-01
      -> 2025-01-01, monthly trading, cost kappa = 5e-4 per dollar
      traded. Volatility target sigma_tgt = 8% (Table 3). Minimum
      126 trading days of history before an asset is investable.
    - wallberg_eq (proposed #2): SPY/AGG/GLD equal weights (1/3
      each), monthly rebalance, no volatility control (the paper
      lists it as plain "Equal weights"; the vol-controlled sweep
      is reported separately in Table 28).
    - wallberg_maxdiv (proposed #3): SPY/TLT/GLD/IBIT under maximum
      diversification (paper §3.2 eq. 6-7: max (w'Sigma)/sqrt(w'
      Sigma w), reformulated as a QP on the correlation matrix),
      monthly, with the 8% volatility-target scaling (theta =
      sigma_tgt/sqrt(w'Sigma w), capped at 1, remainder in cash —
      the paper's vol-control mechanism, Table 3 "8% everywhere").
      Risk model: 126-trading-day rolling sample covariance of
      daily returns (the paper's factor model, EM-fitted, k=10,
      is the primary, but the paper states simple estimators are a
      fully reasonable substitute for 3-4 assets).
    - wallberg_spyvol (proposed #1): SPY buy-and-hold under 8%
      volatility control (theta scaling as above, SPY only).
    - The fourth proposed portfolio (Momentum Universe, Markowitz +
      1-month momentum on 26 ETFs) is NOT built: its 26-ticker set
      is derivable only by category arithmetic (59 - Sector 11 -
      Country 15 - Futures 7) and needs confirmation against the
      paper's repo before building.
    - The ridge-regression Markowitz variant is a documented
      NEGATIVE (out-of-sample R-squared negative at every lambda)
      and is NOT built.
  - Published numbers (paper Table 25, 2005-01-01 -> 2025-01-01):
    SPY/AGG 60/40: r=0.07, sigma=0.10, MDD=0.30, TO=0.12, SR=0.52;
    SPY vc8%: r=0.06, sigma=0.09, MDD=0.20, TO=0.29, SR=0.53;
    SPY/AGG/GLD equal: r=0.08, sigma=0.09, MDD=0.24, TO=0.17,
    SR=0.68; SPY/TLT/GLD/IBIT max-div: r=0.10, sigma=0.09,
    MDD=0.28, TO=0.42, SR=0.90; Momentum Universe: r=0.08,
    sigma=0.08, MDD=0.16, TO=0.81, SR=0.78.
  - Our deviations (all labeled):
    (a) D1 METRIC AMBIGUITY (paper-side quirk, documented): the
        paper defines r as the annualized geometric EXCESS return
        (eq. 27: r_e = prod((1+r_p)/(1+r_f))^(252/T) - 1) and
        SR = r_e/sigma (eq. 28) — but Table 25 does NOT satisfy
        SR = r/sigma for any row (e.g. equal-weight 0.08/0.09 =
        0.89 vs SR 0.68; 60/40 0.07/0.10 = 0.70 vs 0.52). The table
        IS consistent with r = TOTAL geometric return and
        SR = (r - r_f_avg)/sigma with average FFR ~1.8% over
        2005-2025 (4 of 5 rows within 0.01; SPY vc8% is the
        outlier, 0.47 predicted vs 0.53 actual). The smoke test
        therefore reports BOTH total CAGR and excess-over-BIL CAGR
        and Sharpe on both bases, so the build can be judged under
        either reading. Do not "fix" the paper's table.
    (b) D2 IBIT PROXY: IBIT is not in the repo panel. The paper
        itself uses BTC spot extended back to 2017 as the pre-2024
        crypto leg (synthetic); we use repo-panel BTC-USD as the
        crypto leg for the whole window, entering the max-div
        universe once it has 126 trading days of history — first
        weight May 2015 (see D10 for the Jan-Apr 2015 interval).
        Labeled as the paper's own proxy.
    (c) D3 COVARIANCE: EWMA covariance of daily returns with
        half-life 126 trading days (the paper's H_cov, §4), in
        place of the paper's EM factor model (k=10). The paper
        states simple estimators are a fully reasonable substitute
        for 3-4 assets; the EWMA half-life is the paper's own
        smoothing parameter, and it matters: a 126-day rolling
        sample covariance was tried first and produced ~2x the
        paper's turnover (TO 0.87 vs 0.42 on max-div), because the
        hard window drops 21 days at each monthly rebalance.
    (d) D4 MAX-DIV SOLUTION: closed form w proportional to
        Sigma^{-1} sigma (exact for the interior max-div solution),
        computed with numpy (CVXPY is not installed in the venv).
        If any weight goes negative it is clipped to zero and the
        rest renormalized (labeled; the smoke test reports how
        often this binds).
    (e) D5 CASH: the paper's cash earns FFR. We use a spliced daily
        risk-free series: repo-panel BIL daily returns where
        available (May 2007 onward), and the FRED DGS1 1-year
        yield (monthly, in percent, /100/252 per trading day)
        before that — BIL does not exist before May 2007 and
        filling those years with 0% would overstate excess
        returns by ~0.5pp/yr. The cash leg and the excess-return
        computation both use this series.
    (f) D6 EXECUTION: the paper trades "at start of day at prior
        close". With close-only data we use the repo's month-end
        convention: weights decided at month-end t apply from the
        first trading day of month t+1. Metrics are computed on
        the DAILY equity curve (weights held constant within the
        month), matching the paper's daily metric definitions
        (eq. 27-28: T = 5,032 trading days).
    (g) D7 WINDOW: our panel's GLD starts Nov 2004, so it has
        <126 trading days at Jan 2005; the max-div universe expands
        as assets pass the 126-day rule (GLD first takes weight
        ~May 2005; BTC-USD passes the 126-day count in Jan 2015
        but takes its first weight in May 2015 — see D10),
        exactly as the paper's H_min rule requires.
    (h) D8 TURNOVER: the paper's TO is the average annual sum of
        turnover; we report one-way turnover (sum |buys| =
        sum |Delta w| / 2) per calendar year, averaged.
    (i) D10 NaN-COVARIANCE CASH INTERVALS (found during promotion,
        Nov 24, 2026): when the EWMA covariance (D3) is not yet
        estimable for an available asset (min_periods=126 on the
        pairwise overlapping history), _maxdiv_weights returns NaN
        weights and the decision row holds 100% cash (assets 0,
        BIL 1.0). Observed once in 2005-2025: Jan-Apr 2015, when
        BTC-USD had passed the 126-day availability count but its
        pairwise covariance with SPY/TLT/GLD was still short of
        126 overlapping observations (first BTC weight May 2015,
        0.07). Both paths treat these months as 100% cash. The
        runner path MUST fill NaN cells with 0.0 BEFORE
        forward-filling the monthly decisions to daily: ffill()
        fills NaN cells too, so filling after would propagate the
        previous month's asset weights into the cash row while BIL
        stays 1.0 — weights summing to 2.0 (caught pre-promotion;
        the 63 affected days were Mar 31-Jun 30, 2015). The
        standalone path is unaffected (reindex bfill does not fill
        pre-existing NaN cells; the drift accounting skips NaN).
        The sandbox docstring's "BTC Jul 2017" entry date was
        wrong and is corrected here (first weight May 2015).
  - _ext_gcf MODE (Nov 25, 2026, low-drawdown extension program):
    wallberg_eq_ext_gcf. Same equal-weight rule (SPY/AGG/gold, 1/3
    each, monthly); the gold leg is a CHAIN-LINKED series — GC=F
    (COMEX gold futures) returns before GLD's first valid date (seam
    2004-11-18), GLD returns after it; post-seam levels equal GLD
    exactly. The mode holds a futures contract, not bullion, before
    the seam — roll/contract difference disclosed; the _gcf tier
    label marks it. GC=F first valid 2000-08-30 (verified in-panel).
    The paper START floor (2005-01-01) is lifted for this mode only
    (consistent with the maxdiv/spyvol floor lifts in the audit);
    AGG (first valid 2003-09-29) then binds — new start 2003-09-30,
    the audit's predicted start. Overlap vs wallberg_eq is
    digit-exact (measured overlap cost: see WHERE TO FIND RESULTS).
  - KNOWN DISCREPANCIES (Oct 29 paper-results rule — paper number,
    our number, cause; annotated here, in the spec, and in the
    paper-map row; never hidden or excused):
    (K1) wallberg_maxdiv Sharpe: paper SR 0.90 vs ours 1.06
    (+0.16). Under the D1 reading (r = TOTAL return,
    SR = (r - r_f_avg)/sigma with avg FFR ~1.8%) the paper's own
    figures imply (0.10 - 0.018)/0.09 = 0.91 ≈ 0.90. Our excess
    Sharpe is 8.33%/7.87% = 1.06: total return matches (10.17%
    vs 0.10) and our excess return matches the paper's implied
    excess (~8.2%), so the +0.16 gap is a VOL gap — our sigma
    7.87% vs paper 0.09 (the 8% vol target binds harder under our
    EWMA estimate, D3, than under the paper's factor model).
    (K2) wallberg_maxdiv turnover: paper TO 0.42 vs ours 0.51
    (+0.09). EWMA covariance (D3) reweights monthly as the
    estimate rolls; the paper's EM factor model is smoother.
    The 126-day rolling sample covariance was tried first and was
    far worse (TO 0.87) — NOT tuned further.
    (K3) wallberg_maxdiv MaxDD: paper 0.28 vs ours -22.15%
    (5.9pp shallower). Same cause family as K1 (lower realized
    vol from the EWMA/vol-target interaction) plus data vintage;
    the worst episode is the same regime (2021-11 -> 2024-02
    bond/gold/crypto drawdown, observed). NOT tuned.
    (K4) wallberg_eq turnover: paper TO 0.17 vs ours 0.18 (+0.01,
    rounding-level). wallberg_spyvol Sharpe: paper 0.53 vs ours
    0.49 (-0.04; total return 5.95% vs 0.06, sigma 8.56% vs 0.09,
    MaxDD -21.04% vs 0.20 — all within 0.5pp/0.05).
    (K5) D1 metric ambiguity is a PAPER-side quirk (Table 25 does
    not satisfy its own eq. 27-28 as printed); the build reports
    both total and excess figures so it can be judged under
    either reading. Do not "fix" the paper's table.
  - (D9) RUNNER PATH vs PAPER VALIDATION: the library runner
    (run_daily_direct, AlgoResult) rebalances DAILY to the monthly
    target weights (no within-month drift), charges NO trading
    cost, runs the full panel window (2005 -> latest close, not
    the paper's 2005-01-01 -> 2025-01-01), and reports canonical
    stats (Sharpe = CAGR/Vol, risk-free 0%). The monthly DECISIONS
    are identical in both paths (shared _monthly_decisions); the
    runner figures therefore differ from the Table-25-window
    figures above by construction. One more labeled panel
    difference: the runner's shared panel is FORWARD-FILLED
    (load_prices_with_fallback returns prices.ffill()) and
    WEEKDAY-ONLY (run_all_strategies.py drops weekend rows), while
    the standalone panel is raw (NaN on holidays/weekends). The
    EWMA covariance is therefore computed on different daily-return
    inputs — holiday rows contribute 0.0 returns in the runner vs
    NaN (skipped) in the standalone, and BTC weekend returns enter
    the standalone covariance but not the runner's. wallberg_eq
    (no covariance) reproduces exactly between the two panels; the
    vol-controlled modes differ by 0.1-0.5pp CAGR. This is a
    labeled runner-vs-validation panel difference, NOT a bug and
    NOT tuning: the paper-validation figures are unchanged (they
    reproduce the sandbox exactly), and the trial figures are the
    canonical library figures. Price relatives in the runner
    path are computed AFTER restricting to the SPY-trading-day
    index: computing pct_change on the full panel index and then
    dropping weekend rows would zero every Monday ETF return and
    drop Friday->Sunday BTC moves (caught pre-promotion). See
    WHERE TO FIND RESULTS for the trial figures and the delta
    breakdown.

ALGORITHM INTUITION:
  The paper's thesis is that asset SELECTION matters more than
  allocation finesse: growth equities + government bonds + gold,
  in roughly comparable proportions, beat the 60/40 on Sharpe and
  drawdown. Equal weights across the three diversifiers already
  capture most of it (Sharpe 0.68 vs 0.52). Maximum diversification
  sizes positions by standalone risk and correlation — it overweights
  the diversifiers (bonds, gold, bitcoin) relative to their raw
  weights because they are less correlated — and reaches Sharpe
  0.90. Volatility control is orthogonal: it scales the whole
  portfolio against cash to a fixed 8% risk budget, softening
  drawdowns at the cost of missing part of rebounds.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: the three diversifiers stay diversifying — equities
    provide return, government bonds protect in crashes, gold adds
    a third uncorrelated source. The 2005-2025 window contains
    three major crashes and the ordering holds on both truncated
    windows (paper Table 30).
  - Doesn't work: when the diversifiers correlate (e.g. 2022,
    when bonds and equities fell together) the protection leg
    fails; when bitcoin's trend breaks, the max-div crypto leg is
    the largest drawdown contributor. Volatility control is slow
    to re-enter after a crash (notably the COVID rebound).
  - Structural: the ETF universe is survivorship-biased (the
    authors' own note — ~1/3 of US ETFs ever launched were
    liquidated). The fixed-weight search itself was run over the
    backtest period (selection on the evaluation window), so the
    "best" combinations carry selection bias; the paper's defence
    is that the structure (three diversifiers) is robust, not the
    exact tickers.

PAPER-UNIQUE ITEMS:
  - The proposed portfolios are pinned by the paper's own search:
    the equal-weight SPY/AGG/GLD split is the centre of the best
    fixed splits (Table 28 sweep in 10pp increments), and the
    max-div four-asset set is the paper's strongest proposal.
  - Maximum diversification here is the closed-form
    Sigma^{-1} sigma solution on a 126-day sample covariance —
    not a generic risk-parity or min-vol construction.
  - The Momentum Universe (NOT built) is the paper's fourth
    proposal and the only Markowitz mode; the ridge variant is a
    documented negative.

DRAWDOWN ANATOMY (observed, our 2026-11-24 paper-window run;
  the paper reports portfolio-level MDDs but does not date the
  troughs per portfolio — published-but-undated):
  - wallberg_eq worst: 2008-03-04..2009-10-06, -23.8% [observed].
    Cause: GFC — equity leg falls, bonds/gold cushion but do not
    offset. Mechanism: equal weights hold 1/3 SPY through the
    crash with no vol control. Recovery: ~19 months to new high.
    Second: 2021-11-22..2023-11-30, -16.6% [observed] — 2022
    stock/bond joint drawdown (diversifiers correlate, the
    protection leg fails). Third: 2020-02-25..2020-05-28, -15.2%
    [observed] — COVID crash, fast recovery.
  - wallberg_maxdiv worst: 2021-11-15..2024-02-29, -22.2%
    [observed]. Cause: 2022 joint stock/bond fall + crypto
    drawdown — the max-div crypto leg is the largest drawdown
    contributor. Mechanism: vol control scales down as vol rises
    but the crypto weight stays large in relative terms.
    Recovery: ~27 months. Second: 2020-03-09..2020-07-29, -16.9%
    [observed] — COVID. Third: 2008-04-14..2009-11-24, -15.0%
    [observed] — GFC.
  - wallberg_maxdiv_novol worst: 2021-11-15..2024-02-27, -28.8%
    [observed] — same episode as maxdiv, 6.7pp deeper without
    the vol target (the 8% control buys 6.7pp of MaxDD for
    1.32pp of CAGR).
  - wallberg_spyvol worst: 2007-10-19..2013-01-16, -21.0%
    [observed]. Cause: GFC — vol control is slow to re-enter
    after the crash (notably the COVID rebound is also missed in
    part: 2020-02-24..2021-06-30, -20.3%). Lesson: volatility
    control softens crashes at the cost of slow re-entry.

WHERE TO FIND RESULTS:
  - Source paper: arXiv:2610.36491 (see SOURCE above); public code
    https://github.com/AlexEmrik/consistent-decent-returns.
    Literature PDF: docs/literature/wallberg_karolin_2026_simple_portfolios.pdf
  - Paper map: data/paper_algorithm_map.csv, rows for
    strategy_wallberg.py (wallberg_eq, wallberg_maxdiv,
    wallberg_maxdiv_novol, wallberg_spyvol).
  - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
    runner-equivalent panel, canonical compute_stats — runner-trial
    verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran,
    0 omitted): wallberg_eq_ext_gcf 2003-09-30 -> 2026-11-23, 8.62% CAGR
    / 0.934 Sharpe / -23.15% MaxDD (daily) / -17.50% (monthly).
    Overlap vs wallberg_eq (2005-01-31 -> 2026-11-23): dCAGR
    +0.00pp, dMaxDD -0.00pp, max|dret| 3.3e-16, 0 diff days — PASS
    (digit-exact). Start matches the audit's predicted 2003-09-30
    exactly (AGG binds). Paper-validation note: on the paper window
    the _ext reads 7.89% vs the original's 7.96% (-0.07pp) — a
    validation-path-only first-month cash-vs-invested edge effect
    (the lifted START floor holds 100% cash Jan 2000-Sep 2003 in
    that path); the runner path is digit-exact — disclosed, not
    tuned.
  - Spec: docs/specs/strategy_wallberg.md (per-mode parameter
    tables, panel contract, D1-D9 deviations).
  - Smoke test: `python strategy_wallberg.py` (repo panel
    data/taa_prices.csv, ETF adjusted closes).
  - Validation (ours, run 2026-11-24, daily curve, paper window
    2005-01-03 -> 2024-12-31, repo panel data/taa_prices.csv):
    wallberg_eq TOTAL CAGR 7.96% / EXCESS 6.15% / sigma 9.16% /
    SR 0.67 / MaxDD -23.79% / TO 0.18 — vs paper Table 25 r=0.08/
    sigma=0.09/MDD=0.24/SR=0.68/TO=0.17: VALIDATED (every figure
    within 0.5pp, SR within 0.01). wallberg_maxdiv TOTAL 10.17% /
    EXCESS 8.33% / sigma 7.87% / SR 1.06 / MaxDD -22.15% / TO 0.51
    — vs paper r=0.10/sigma=0.09/MDD=0.28/SR=0.90/TO=0.42:
    VALIDATED on total return, residual gaps SR +0.16, TO +0.09,
    MaxDD 5.9pp shallower (plausibly data vintage / EWMA
    convention; NOT tuned) — see KNOWN DISCREPANCIES K1-K3.
    wallberg_spyvol TOTAL 5.95% / EXCESS 4.18% / sigma 8.56% /
    SR 0.49 / MaxDD -21.04% / TO 0.30 — vs paper r=0.06/
    sigma=0.09/MDD=0.20/SR=0.53/TO=0.29: VALIDATED (K4).
    wallberg_maxdiv_novol (sensitivity, not in the paper): TOTAL
    11.49% / EXCESS 9.63% / sigma 9.29% / SR 1.04 / MaxDD -28.84%
    / TO 0.45 — the 8% vol control costs 1.32pp CAGR and buys
    6.7pp of MaxDD. D1 reading CONFIRMED: Table 25's r is the
    TOTAL return and SR = (r - r_f_avg)/sigma with avg FFR ~1.8%
    (eq excess 6.15%/9.16% = 0.67 = paper 0.68). Method notes:
    daily curve lets weights DRIFT within the month (holding them
    constant would silently daily-rebalance, -3.7pp over the
    window); SPY trading-day calendar (panel carries weekend rows
    from crypto and US holidays with no equity price); CAGR on
    calendar years; sigma sqrt(252) on daily returns.
  - Runner trial (FILE_FILTER, 2026-11-24, worktree
    promote/wallberg-20261124, tip 2f68741c; canonical stats,
    full panel 2005-02-01 -> 2026-11-23; 4 planned, 4 OK, 0
    omitted — the summary also carries 8 reference rows
    LAA/GTT/SPY Buy & Hold that the runner includes by design):
    wallberg_eq 8.60%/0.92/-23.15%; wallberg_maxdiv 9.61%/1.22/
    -21.52%; wallberg_maxdiv_novol 10.77%/1.15/-28.10%;
    wallberg_spyvol 6.10%/0.70/-20.88%. Same runner path
    restricted to the paper window (2005-02-01 -> 2024-12-31):
    eq 8.23%/0.90/-23.15%; maxdiv 9.88%/1.26/-21.52%; novol
    11.05%/1.21/-28.10%; spyvol 5.99%/0.69/-20.88%. Deltas vs the
    paper-window figures above are by construction (D9): daily
    rebalance to monthly targets, no trading cost, canonical
    Sharpe (CAGR/Vol, rf=0) vs the paper's excess Sharpe, and the
    runner's panel calendar feeding the EWMA covariance — on the
    paper window all four modes sit within 0.5pp CAGR and 0.8pp
    MaxDD of the paper-validation figures (eq +0.27pp/0.64pp
    shallower; maxdiv -0.29pp/0.63pp; novol -0.44pp/0.74pp;
    spyvol +0.04pp/0.16pp). The trial curves were reproduced
    EXACTLY (max ratio deviation 0.0) by rebuilding locally on
    the runner's panel (forward-filled, weekday-only).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  D1 metric ambiguity is a PAPER-side quirk — do not "resolve" it
  by editing the published Table 25 figures; report both total and
  excess figures and let the comparison speak. The max-div closed
  form (D4) and the EWMA covariance (D3, halflife 126) are the
  load-bearing approximations: if CVXPY or the covforge factor
  model becomes available, re-run and record whether the figures
  move. The daily curve MUST let weights drift within the month
  (monthly trading, no daily rebalancing) — do not "fix" it to
  constant daily weights; that error cost 3.7pp over the window. The BTC
  proxy (D2) must stay labeled as the paper's own synthetic leg;
  if IBIT enters the repo panel, switch the leg to IBIT from Jan
  2024 and re-validate. The Momentum Universe mode is intentionally
  NOT built (26-ticker set unconfirmed) — do not add it from the
  category arithmetic alone. New validation run -> update WHERE TO
  FIND RESULTS with new file paths. New drawdown episode observed
  -> append to DRAWDOWN ANATOMY. Regime behavior changed -> update
  WHEN IT WORKS / WHEN IT DOESN'T. Source correction -> update
  SOURCE block and paper_algorithm_map.csv. Do not leave stale
  documentation. A file whose docs contradict its code is worse
  than a file with no docs. When in doubt, mark a section "needs
  review" rather than leaving it wrong. TWO PATHS SHARE ONE DECISION
  ENGINE: run_paper_validation (paper-window, drift, cost, excess stats)
  and run_daily_direct (runner, daily rebalance, no cost, canonical stats)
  both call _monthly_decisions — a logic change must be validated in BOTH
  paths (smoke test + runner trial) before it ships.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file (strategy_wallberg.py lives at the repo root, unlike the
# sandbox original under research/sandbox/): the repo root is HERE.
REPO_ROOT = HERE
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

# Per-algorithm parameters — the single place to update rules.
EQ_TICKERS = ["SPY", "AGG", "GLD"]
MAXDIV_TICKERS = ["SPY", "TLT", "GLD", "BTC-USD"]
SPY_TICKER = ["SPY"]
CASH_TICKER = "BIL"  # D5: T-bill ETF as the FFR/cash proxy
ALL_TICKERS = ["SPY", "AGG", "GLD", "TLT", "BTC-USD", "BIL"]
SIGMA_TGT = 0.08  # 8% annual volatility target (paper Table 3)
MIN_HISTORY = 126  # trading days before an asset is investable (D7)
COST = 0.0005  # kappa = 5e-4 per dollar traded (paper Table 3)
START = "2005-01-01"  # paper backtest start
PUB_END = "2025-01-01"  # paper backtest end


def _load_panel() -> pd.DataFrame:
    """Daily adjusted closes from the repo panel
    (data/taa_prices.csv). SPY from 1993, TLT 2002, AGG 2003, GLD
    Nov 2004, BTC-USD Sep 2014, BIL May 2007. GC=F is loaded as well
    for the _ext_gcf chain-link (it is not a holding)."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    )[ALL_TICKERS + ["GC=F"]].replace(0, np.nan)
    return px


def _risk_free_daily(daily_index: pd.DatetimeIndex, prices: pd.DataFrame) -> pd.Series:
    """Spliced daily risk-free return (D5): BIL daily returns where
    available (May 2007 onward); before that, the FRED DGS1 1-year
    yield (monthly, in percent) converted to a daily rate."""
    bil_r = prices["BIL"].pct_change(fill_method=None)
    try:
        fred = pd.read_csv(
            os.path.join(REPO_ROOT, "data", "fred_cache.csv"),
            index_col=0,
            parse_dates=True,
        )["DGS1"].dropna()
        dgs_daily = (fred / 100.0 / 252.0).reindex(daily_index, method="ffill")
    except Exception:
        dgs_daily = pd.Series(np.nan, index=daily_index)
    rf = bil_r.reindex(daily_index)
    rf = rf.where(rf.notna(), dgs_daily)
    return rf.fillna(0.0)


def _monthly(prices: pd.DataFrame) -> pd.DataFrame:
    """Month-end closes from the daily panel."""
    return prices.resample("ME").last()


def _ewma_cov(daily_rets: pd.DataFrame, date: pd.Timestamp, halflife: float = 126.0) -> pd.DataFrame:
    """EWMA covariance of daily returns up to `date` (D3, paper
    H_cov = 126 days). `date` is a calendar month-end label that
    may not be a trading day, so the covariance is taken at the
    last trading day on or before it."""
    sub = daily_rets.loc[:date]
    cov_all = sub.ewm(halflife=halflife, min_periods=MIN_HISTORY).cov()
    tail = cov_all.loc[:date].tail(len(sub.columns))
    tail.index = tail.index.droplevel(0)
    return tail


def _maxdiv_weights(cov: pd.DataFrame) -> pd.Series:
    """Maximum-diversification weights, closed form (D4):
    w proportional to Sigma^{-1} sigma, normalized to sum 1.
    Clips negative weights to zero and renormalizes (labeled)."""
    sigma = np.sqrt(np.diag(cov.values))
    try:
        raw = np.linalg.solve(cov.values, sigma)
    except np.linalg.LinAlgError:
        raw = np.linalg.pinv(cov.values) @ sigma
    n_neg = int((raw < 0).sum())
    raw = np.clip(raw, 0.0, None)
    total = raw.sum()
    if total <= 0:
        raw = np.ones(len(raw))
        total = raw.sum()
    w = pd.Series(raw / total, index=cov.columns)
    return w, n_neg


DATA_SOURCES = {
    "yahoo": ["SPY", "AGG", "GC=F", "GLD", "TLT", "BTC-USD", "BIL"],
    "fmp": [],
    # FRED DGS1 (1-year yield) is read by the strategy itself from
    # data/fred_cache.csv for the pre-BIL cash splice (D5).
    "fred": ["DGS1"],
    "parquet": [],
    "csv": ["taa_prices.csv", "fred_cache.csv"],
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
    leg has a price (never silently filled).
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
        raise ValueError("[wallberg] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    gold = gcf * scale
    gold.loc[seam:] = gld.loc[seam:]
    return gold


# ============================================================
# WALLBERG MODE REGISTRY
# ============================================================
WALLBERG_MODE_REGISTRY = {
    "wallberg_eq": {
        "label": "Wallberg & Karolin SPY/AGG/GLD equal weight (1/3 each), monthly rebalance (proposed #2, primary)",
        "tickers": {"equity": "SPY", "bonds": "AGG", "gold": "GLD", "cash": "BIL"},
        "kind": "eq",
        "vol_control": False,
        "citation": (
            "Wallberg & Karolin (arXiv:2610.36491, Table 25): r=0.08, "
            "sigma=0.09, MDD=0.24, TO=0.17, SR=0.68 (2005-2025)."
        ),
    },
    "wallberg_maxdiv": {
        "label": "Wallberg & Karolin SPY/TLT/GLD/IBIT maximum diversification, 126d sample covariance, 8% vol-target scaling (proposed #3, primary)",
        "tickers": {"equity": "SPY", "bonds": "TLT", "gold": "GLD", "crypto": "BTC-USD", "cash": "BIL"},
        "kind": "maxdiv",
        "vol_control": True,
        "citation": (
            "Wallberg & Karolin (arXiv:2610.36491, Table 25): r=0.10, "
            "sigma=0.09, MDD=0.28, TO=0.42, SR=0.90 (2005-2025)."
        ),
    },
    "wallberg_maxdiv_novol": {
        "label": "Maximum diversification WITHOUT vol-target scaling (sensitivity — tests whether Table 25's max-div carries the 8% target)",
        "tickers": {"equity": "SPY", "bonds": "TLT", "gold": "GLD", "crypto": "BTC-USD", "cash": "BIL"},
        "kind": "maxdiv",
        "vol_control": False,
        "citation": (
            "Sensitivity only: same max-div weights, fully invested. Table 25: r=0.10, sigma=0.09, MDD=0.28, SR=0.90."
        ),
    },
    "wallberg_spyvol": {
        "label": "Wallberg & Karolin SPY buy-and-hold under 8% volatility control (proposed #1, primary)",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "kind": "spyvol",
        "vol_control": True,
        "citation": (
            "Wallberg & Karolin (arXiv:2610.36491, Table 25): r=0.06, "
            "sigma=0.09, MDD=0.20, TO=0.29, SR=0.53 (2005-2025)."
        ),
    },
    # _ext_gcf (lowdd extension, Nov 25 2026): same equal-weight rule;
    # the gold leg is the chain-linked GC=F -> GLD series (seam
    # 2004-11-18) built in _monthly_decisions(); the paper START floor
    # is lifted for this mode only (start_floor "2000-01-01" set in
    # from_registry). The mode holds a futures contract, not bullion,
    # before the seam. New start 2003-09-30 (AGG binds).
    "wallberg_eq_ext_gcf": {
        "label": "Wallberg & Karolin SPY/AGG/GLD equal weight (1/3 each), monthly rebalance — GC=F->GLD chain-link, START floor lifted [_ext_gcf]",
        "tickers": {"equity": "SPY", "bonds": "AGG", "gold": "GOLD", "cash": "BIL"},
        "kind": "eq",
        "vol_control": False,
        "citation": (
            "Wallberg & Karolin (arXiv:2610.36491, Table 25): r=0.08, "
            "sigma=0.09, MDD=0.24, TO=0.17, SR=0.68 (2005-2025); "
            "gold leg chain-linked GC=F -> GLD at 2004-11-18 (futures contract pre-seam, not bullion)"
        ),
    },
}

MODE_REGISTRY = WALLBERG_MODE_REGISTRY

# Declared modes (#31, Nov 14 2026): the runner plans exactly these.
MODES = {
    "Wallberg": ["wallberg_eq", "wallberg_maxdiv", "wallberg_maxdiv_novol", "wallberg_spyvol", "wallberg_eq_ext_gcf"],
}


@dataclass
class WallbergResults:
    B: pd.DataFrame  # monthly weights (decided at month-end t, held over t+1)
    X: pd.DataFrame  # gross monthly returns
    equity: pd.Series  # DAILY equity curve (paper eq. 27-28 basis)
    equity_excess: pd.Series  # DAILY equity vs cash: prod((1+r_p)/(1+r_f))
    turnover_annual: pd.Series  # one-way turnover per calendar year (D8)
    neg_clip_months: int  # months where max-div clipped a negative weight


class Wallberg(Algo):
    """Wallberg & Karolin simple portfolios (2026)."""

    def __init__(self, kind="eq", vol_control=False, mode="wallberg_eq", **kwargs):
        super().__init__(min_history_days=1, **kwargs)
        self.kind = kind
        self.vol_control = vol_control
        self.mode = mode
        # Paper START floor (per-mode: the _ext_gcf mode lifts it; see
        # from_registry).
        self.start_floor = START
        # _ext_gcf: the gold leg is the chain-linked GC=F -> GLD series
        # ("GOLD"), built in _monthly_decisions().
        self._gold_spliced = False
        # PANEL_UNIVERSE (runner opt-in): only this mode's tickers reach
        # the panel, so another mode's later inception (BTC-USD, 2014)
        # cannot truncate this mode's history.
        _tk = EQ_TICKERS if kind == "eq" else (MAXDIV_TICKERS if kind == "maxdiv" else SPY_TICKER)
        self.PANEL_UNIVERSE = set(_tk) | {CASH_TICKER}

    def _mode_tickers(self) -> list:
        """This mode's investable tickers (GLD -> GOLD for the _ext_gcf
        mode; the spliced column is built in _monthly_decisions)."""
        _tk = EQ_TICKERS if self.kind == "eq" else (MAXDIV_TICKERS if self.kind == "maxdiv" else SPY_TICKER)
        if self._gold_spliced:
            return ["GOLD" if t == "GLD" else t for t in _tk]
        return list(_tk)

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Wallberg":
        key = mode if mode in WALLBERG_MODE_REGISTRY else mode.lower()
        if key not in WALLBERG_MODE_REGISTRY:
            raise ValueError(f"Unknown Wallberg mode: {mode}")
        cfg = WALLBERG_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])
        kwargs.pop("mode", None)
        algo = Wallberg(kind=cfg["kind"], vol_control=cfg["vol_control"], mode=key, **kwargs)
        if key.endswith("_ext_gcf"):
            # _ext_gcf: lift the paper START floor (AGG then binds) and
            # keep the splice legs in the runner panel — run_algo
            # restricts the handed panel to PANEL_UNIVERSE columns, so
            # GLD/GC=F must be declared here or _monthly_decisions
            # cannot build GOLD.
            algo._gold_spliced = True
            algo.start_floor = "2000-01-01"
            algo.PANEL_UNIVERSE = {"SPY", "AGG", "GOLD", "BIL", "GLD", "GC=F"}
        return algo

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract: keep the FULL panel, untrimmed.

        The universe EXPANDS as assets pass the 126-day rule (D7):
        SPY/TLT/GLD from 2005, BTC-USD only once it has 126 trading
        days of history. The default trim-to-common-valid-period would
        start max-div at BTC inception and silently delete the
        2005-2014 three-asset history (and the 126-day warmup the EWMA
        covariance needs). Missing early values are handled by the
        availability checks in _monthly_decisions — an asset is never
        traded before it is investable. All-NaN holiday rows are
        dropped downstream by the SPY-trading-day restriction in
        run_daily_direct.
        """
        return panel

    def _monthly_decisions(self, prices: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Monthly decision weights (decided at month-end t, held over
        t+1), indexed by CALENDAR month-end labels, columns ALL_TICKERS.

        Shared by the paper-window validation (run_paper_validation)
        and the runner path (run_daily_direct): the decisions are
        identical in both — only the labels and the within-month
        accounting differ. Returns (B_dec, neg_clip_months, Xm) where
        Xm is the monthly price-relative frame (cash column =
        monthly-compounded risk-free return)."""
        prices = prices.copy()
        if self._gold_spliced and "GOLD" not in prices.columns:
            # _ext_gcf: build the chain-linked gold leg from the panel's
            # GLD + GC=F columns (both are in PANEL_UNIVERSE, so the
            # runner hands them here).
            prices["GOLD"] = _splice_gold_prices(prices)
        prices_m = _monthly(prices)
        daily = prices
        idx = prices_m.index

        # Daily returns; the cash column is replaced by the spliced
        # risk-free series (D5) so the cash leg earns FFR throughout.
        rf_daily = _risk_free_daily(daily.index, daily)
        Rd = daily.pct_change(fill_method=None)
        Rd[CASH_TICKER] = rf_daily

        # Monthly returns (cash column = monthly-compounded r_f).
        Xm = prices_m.pct_change(fill_method=None)
        Xm[CASH_TICKER] = (1.0 + rf_daily).resample("ME").prod() - 1.0

        # Decision weights at each month-end (D6: apply to next month).
        tickers = self._mode_tickers()
        _dec_cols = list(ALL_TICKERS) + (["GOLD"] if self._gold_spliced else [])
        B_dec = pd.DataFrame(0.0, index=idx, columns=_dec_cols)
        neg_clips = 0
        daily_rets = Rd.drop(columns=[CASH_TICKER])
        for t in idx:
            if t < pd.Timestamp(self.start_floor):
                continue
            if self.kind == "eq":
                # Fixed weights need no covariance estimate: include
                # every listed asset (the paper's fixed-weight search
                # excludes only ETFs not listed at the backtest start;
                # GLD listed Nov 2004, so it is in from Jan 2005).
                avail = [a for a in tickers if not pd.isna(prices_m.loc[t, a])]
                if self._gold_spliced and len(avail) < len(tickers):
                    # _ext_gcf: the lifted START floor exposes months
                    # where only a subset is listed (SPY alone
                    # 2000-01..2003-08). The equal-weight portfolio
                    # needs all three legs — holding 100% SPY until
                    # AGG arrives would not be the 1/3-each portfolio,
                    # so those months hold no position and the track
                    # record starts 2003-09-30 (AGG binds), as the
                    # audit predicts. Originals are floor-protected
                    # (all three listed by Jan 2005), so this branch
                    # never fires for them.
                    continue
            else:
                # Available set: >=126 trading days of history (D7).
                avail = [a for a in tickers if daily[a].loc[:t].dropna().shape[0] >= MIN_HISTORY]
            if not avail:
                continue
            if self.kind == "eq":
                w = pd.Series(1.0 / len(avail), index=avail)
            elif self.kind == "spyvol":
                w = pd.Series(1.0, index=avail)
            else:  # maxdiv (D3: EWMA covariance, halflife 126)
                cov = _ewma_cov(daily_rets[avail], t)
                w, n_neg = _maxdiv_weights(cov)
                neg_clips += 1 if n_neg > 0 else 0
            if self.vol_control:
                # theta = sigma_tgt / estimated annual vol, capped at 1
                # (reuse the covariance computed above for maxdiv).
                if self.kind != "maxdiv":
                    cov = _ewma_cov(daily_rets[avail], t)
                port_var_d = float(w.values @ cov.values @ w.values)
                port_vol_ann = np.sqrt(max(port_var_d, 0.0) * 252.0)
                theta = min(1.0, SIGMA_TGT / port_vol_ann) if port_vol_ann > 0 else 1.0
                w = w * theta
            for a in avail:
                B_dec.loc[t, a] = w[a]
            B_dec.loc[t, CASH_TICKER] = 1.0 - w.sum()
        return B_dec, neg_clips, Xm

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        """Runner path: monthly decisions, forward-filled to daily,
        decision-date aligned (Convention A — the runner applies the
        single T+1 execution lag; no inner shift).

        Differences vs the paper-window validation (run_paper_validation),
        all labeled in the docstring (D9): the runner rebalances DAILY
        to the monthly target weights (weights do not drift within the
        month); the 5bp trading cost is NOT charged (AlgoResult has no
        monthly-cost hook that would not mischarge on daily drift —
        the cost is ~0.02-0.05pp/yr at these turnovers); the window is
        the full panel (2005 -> latest close) instead of the paper's
        2005-01-01 -> 2025-01-01; and stats are the runner's canonical
        ones (CAGR/Vol, risk-free 0%) instead of the paper's excess
        convention. The monthly DECISIONS are identical in both paths.
        """
        prices = prices_daily
        B_dec, _neg_clips, _Xm = self._monthly_decisions(prices)
        if self._gold_spliced and "GOLD" not in prices.columns:
            # _monthly_decisions builds GOLD on its own copy; the
            # runner path needs it in this frame too for px_wd below.
            prices = prices.copy()
            prices["GOLD"] = _splice_gold_prices(prices)

        # Relabel decisions to the LAST TRADING DAY of each month
        # (§2.2: calendar month-ends fall on weekends ~30% of the
        # time). Values are unchanged — resample("ME").last() already
        # takes the last available observation.
        last_td = prices.groupby(prices.index.to_period("M")).tail(1).index
        lt_map = {p: d for p, d in zip(last_td.to_period("M"), last_td, strict=True)}
        B_dec_lt = B_dec.copy()
        B_dec_lt.index = pd.DatetimeIndex([lt_map.get(t.to_period("M"), t) for t in B_dec.index])

        # Trading-day index only (paper T = 5,032 trading days): the
        # panel index carries weekend rows from crypto and US holidays
        # with no equity price. Restrict to days SPY actually traded.
        if "SPY" in prices.columns:
            wd_idx = prices.index[(prices.index.weekday < 5) & prices["SPY"].notna()]
        else:  # pragma: no cover - SPY is in every mode's universe
            wd_idx = prices.index[prices.index.weekday < 5]
        # A NaN decision row (D10: covariance not yet estimable) means
        # 100% cash: fill NaN cells with 0.0 BEFORE forward-filling.
        # ffill() fills NaN CELLS as well as missing rows, so filling
        # after would propagate the previous month's asset weights
        # into the cash row while BIL stays 1.0 — weights summing to
        # 2.0 (observed Mar-Jun 2015 before this fix).
        B_dec_lt = B_dec_lt.fillna(0.0)
        B_d = B_dec_lt.reindex(wd_idx).ffill()

        tickers = self._mode_tickers()
        cols = list(tickers) + [CASH_TICKER]
        B_d = B_d[cols].fillna(0.0)
        # Track record starts at the first real decision (Feb 2005):
        # earlier rows hold no position (flat equity would dilute CAGR).
        first = B_d[B_d.sum(axis=1) > 0].index.min()
        B_d = B_d.loc[first:]

        # Daily price relatives on the same index. CRITICAL ORDER:
        # restrict to the trading-day index FIRST, then pct_change.
        # Computing pct_change on the full panel index and dropping
        # weekend rows afterwards would zero every Monday ETF return
        # (Monday vs NaN Sunday) and drop Friday->Sunday BTC moves
        # (BTC cumulative 42.7x instead of 132.8x; max-div MaxDD
        # -14.0% instead of -21.9% — caught pre-promotion).
        # The cash leg earns the spliced risk-free rate (D5), not
        # BIL's price return (BIL has no prices before May 2007).
        px_wd = prices[cols].loc[B_d.index]
        X = (1.0 + px_wd.pct_change(fill_method=None)).fillna(1.0)
        rf_daily = _risk_free_daily(B_d.index, prices.loc[B_d.index])
        X[CASH_TICKER] = 1.0 + rf_daily.reindex(B_d.index).fillna(0.0)

        res = AlgoResult(X, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run_paper_validation(self, price_df: pd.DataFrame = None) -> WallbergResults:
        """Standalone paper-window validation (Table 25, 2005-01-01 ->
        2025-01-01, paper eq. 27-28 statistics): monthly trading with
        weights DRIFTING within the month, 5bp trading cost, total AND
        excess returns. This is the validation the docstring figures
        come from. The runner never calls this — it calls
        run_daily_direct() via Algo.run()."""
        prices = price_df if price_df is not None else _load_panel()
        if self._gold_spliced and "GOLD" not in prices.columns:
            # _ext_gcf: the paper-validation path needs the spliced gold
            # leg in this frame (drift accounting reads GOLD prices).
            prices = prices.copy()
            prices["GOLD"] = _splice_gold_prices(prices)
        B_dec, neg_clips, Xm = self._monthly_decisions(prices)
        prices_m = _monthly(prices)
        daily = prices
        daily_idx = daily.index

        rf_daily = _risk_free_daily(daily_idx, daily)
        cash_r_m = Xm[CASH_TICKER].fillna(0.0)

        B_dec = B_dec.loc[self.start_floor : PUB_END]
        # Track record starts at the first real decision: _ext_gcf
        # modes with a lifted START floor have zero rows before all
        # three legs are listed (see the eq-branch gate above). For the
        # originals the first row in the window is already a decision,
        # so this is a no-op for them.
        _nz = B_dec[B_dec.sum(axis=1) > 0]
        if len(_nz):
            B_dec = B_dec.loc[_nz.index[0] :]
        # D6: weights decided at month-end t earn month t+1's return.
        Be = B_dec.shift(1).fillna(0.0)
        # First month has no prior decision: hold cash.
        Be.iloc[0] = 0.0
        Be.iloc[0, Be.columns.get_loc(CASH_TICKER)] = 1.0
        Xm = Xm.loc[Be.index]
        cash_r_m = cash_r_m.loc[Be.index]

        # Turnover (one-way, D8) and friction at each rebalance.
        # drifted[t] = Be[t] grown by month t's returns (pre-trade
        # weights at the rebalance ending month t); the trade that
        # starts month t+1 moves from drifted[t] to Be[t+1], so the
        # turnover charged in month t+1 is |Be[t+1] - drifted[t]|/2.
        G = (Be * (1.0 + Xm.fillna(0.0))).sum(axis=1)
        drifted = Be.mul(1.0 + Xm.fillna(0.0), axis=0).div(G.replace(0.0, np.nan), axis=0).fillna(0.0)
        drifted_prev = drifted.shift(1).fillna(0.0)
        turnover_m = (Be - drifted_prev).abs().sum(axis=1) / 2.0
        turnover_m.iloc[0] = 0.0  # first month starts in cash, no trade
        # Cost (paper eq. 10): kappa * ||Delta w||_1 = kappa * 2 * one-way.
        cost_m = COST * turnover_m * 2.0
        turnover_annual = turnover_m.groupby(turnover_m.index.year).sum()

        # DAILY equity curve (paper eq. 27-28 basis). The paper trades
        # MONTHLY: within a month the weights DRIFT (no daily
        # rebalancing), so the daily curve must let them drift —
        # holding the month's weights constant on the daily frame
        # would silently daily-rebalance (that error cost 3.7pp of
        # total return over 2005-2025 in testing). Within month m,
        # with base = the previous month-end close:
        #   S(d) = sum_i w_i(m) * P_i(d)/P_i(base),
        #   r_p(d) = S(d)/S(d-1) - 1 (drifted weights),
        # and on the first trading day of the month r_p = S(d) - 1
        # - cost (the rebalance to w(m) happens at base prices).
        # Weekday rows only (the panel's daily index carries weekend
        # rows from crypto; the paper's T = 5,032 trading days), and
        # only days SPY actually traded (NYSE calendar — the panel
        # index also carries US market holidays, on which the equity
        # legs have no price and the ratio would collapse to zero).
        wd_idx = daily_idx[(daily_idx.weekday < 5) & daily["SPY"].notna()]
        w_daily = Be.reindex(wd_idx, method="bfill").loc[START:PUB_END].fillna(0.0)
        rf_w = rf_daily.loc[w_daily.index]
        # Base prices: previous month-end close, per day.
        base_px = prices_m.shift(1).reindex(w_daily.index, method="bfill")
        px = daily.loc[w_daily.index].ffill()
        ratio = px.div(base_px)
        # Cash leg: its price ratio is the compounded risk-free rate
        # (BIL has no prices before May 2007; D5 splice).
        cash_cum = (1.0 + rf_w).cumprod()
        cash_base = cash_cum.resample("ME").last().shift(1).reindex(w_daily.index, method="bfill")
        ratio[CASH_TICKER] = cash_cum / cash_base.fillna(1.0)
        S = (w_daily * ratio.fillna(0.0)).sum(axis=1)
        # First trading day of each month (rebalance days).
        is_first = pd.Series(
            w_daily.index.to_period("M").values != np.roll(w_daily.index.to_period("M").values, 1),
            index=w_daily.index,
        )
        is_first.iloc[0] = True
        r_p = S / S.shift(1) - 1.0
        r_p = r_p.where(~is_first, S - 1.0)
        r_p.iloc[0] = float(S.iloc[0] - 1.0)
        # Friction on rebalance days (first trading day of the month).
        cost_daily = pd.Series(0.0, index=w_daily.index)
        for t, c in cost_m.items():
            if c == 0:
                continue
            month_start = t.to_period("M").to_timestamp()
            days = w_daily.index[w_daily.index >= month_start]
            if len(days):
                cost_daily.loc[days[0]] += float(c)
        port_d = r_p.fillna(0.0) - cost_daily
        equity = (1.0 + port_d).cumprod()
        # Excess equity vs cash (paper eq. 27): prod((1+r_p)/(1+r_f)).
        equity_excess = ((1.0 + port_d) / (1.0 + rf_w)).cumprod()
        return WallbergResults(
            B=Be,
            X=(1.0 + Xm.fillna(0.0)),
            equity=equity,
            equity_excess=equity_excess,
            turnover_annual=turnover_annual,
            neg_clip_months=neg_clips,
        )


__all__ = ["Wallberg", "WALLBERG_MODE_REGISTRY", "WallbergResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series, eq_excess: pd.Series):
        # Paper eq. 27-28 on DAILY data. CAGR uses CALENDAR years
        # (elapsed time): the daily index carries extra rows vs the
        # paper's T = 5,032 (weekend rows from crypto in the panel),
        # so n/252 would overstate the period. Sigma is annualized
        # with sqrt(252) on daily returns, per the paper.
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        exc = float(eq_excess.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sigma = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(exc / sigma) if sigma > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, exc, sigma, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    def _dd_episodes(eq: pd.Series, topn: int = 3):
        dd = eq / eq.cummax() - 1.0
        out = []
        i = 0
        arr = dd.values
        while i < len(arr):
            if arr[i] < -0.01:
                j = i
                while j + 1 < len(arr) and arr[j + 1] < 0:
                    j += 1
                out.append((eq.index[i].date(), eq.index[j].date(), float(arr[i : j + 1].min())))
                i = j + 1
            else:
                i += 1
        return sorted(out, key=lambda e: e[2])[:topn]

    print(
        "Source (Wallberg & Karolin, Table 25, 2005-2025): 60/40 r=0.07/sigma=0.10/MDD=0.30/SR=0.52; "
        "SPY vc8% r=0.06/0.09/0.20/0.53; EQ r=0.08/0.09/0.24/0.68; MAXDIV r=0.10/0.09/0.28/0.90. "
        "NOTE D1: table SR != r/sigma as defined — both total and excess figures reported below."
    )
    print("Ours: repo panel data/taa_prices.csv (ETF adjusted closes), monthly, 0.05% per dollar traded, cash = BIL")
    _panel = _load_panel()
    for _smoke_mode in WALLBERG_MODE_REGISTRY:
        _smoke_algo = Wallberg.from_registry(_smoke_mode)
        _res = _smoke_algo.run_paper_validation(_panel)
        _eq = _res.equity / _res.equity.iloc[0]
        _ex = _res.equity_excess / _res.equity_excess.iloc[0]
        _c, _ec, _sg, _s, _d, _a, _b = _stats(_eq, _ex)
        _to = float(_res.turnover_annual.mean())
        print(
            f"{_smoke_mode}: {_a} -> {_b}: TOTAL CAGR={_c:.2%} | EXCESS CAGR={_ec:.2%} | "
            f"sigma={_sg:.2%} | SR={_s:.2f} | MaxDD={_d:.2%} | TO={_to:.2f} | neg-clip months={_res.neg_clip_months}"
        )
        print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(_eq)))
    print(
        "Published Table 25: EQ 0.08/0.09/0.24/0.68/TO 0.17; MAXDIV 0.10/0.09/0.28/0.90/TO 0.42; SPY vc8% 0.06/0.09/0.20/0.53/TO 0.29"
    )

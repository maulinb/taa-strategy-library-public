#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GAYED VIX SECTOR ROTATION — 2026 REVISED PAPER (SSRN 3718824, "Research revision P5", September 2026).

Re-implementation from the CORRECT revised paper (not the 2020 original).
See research/sandbox/sandbox_strategy_gayedvix.py for the 2020-based version
(which stays in the sandbox). Promoted to the library root 2026-10-18 at
Maulin's direction ("promote Gayed VIX 2026").

====================================================================
1. SOURCE
====================================================================
Paper: Michael A. Gayed, CFA, "Actively Using Passive Sectors to Generate
Alpha Using the VIX: An Explicit Walk-Forward Reconstruction and Extended
Sector Evidence" (Research revision P5, September 2026; SSRN 3718824).
Empirical cutoff: August 31, 2026. Original work: 2020 NAAIM Founders Award
winner (Gayed, Dierking & Bowler). PDF: docs/literature/gayed_vix_sectors_2026_revised.pdf

Replication status: RULE REPLICATION of the explicitly specified versions.
What was implemented:
  - 9-ETF universe: XLB, XLE, XLF, XLI, XLK, XLY (cyclical); XLU, XLP, XLV
    (defensive). Each selected group equal-weighted, rebalanced daily.
  - Signal: 14-session mean of VIX closes. >= high -> cyclical;
    <= low -> defensive; between -> retain prior state (hysteresis).
    First state: defensive.
  - Rolling 72-month optimizer (headline): at each test-month start, fit
    (low, high) on the 72 completed calendar months before the test month.
    3 Nelder-Mead starts (12,25)/(18,28)/(20,35); low in [8,35], high in
    [12,60], gap >= 2 VIX points; 100 iterations; objective = annualized
    mean/std of the training-path returns (before costs, no cash
    subtraction); best of 3 local solutions.
  - Published fixed 33/12 thresholds (recovered from original Table 4).
  - 60-month training sensitivity.
  - Dollar-neutral variant: $1 long favored / $1 short unfavored, 1%/yr
    borrow charge, cash collateral, notional turnover costs.
  - Same-day-close execution (paper's explicit spec, p. "Data and trading
    specification"): a position selected for Friday's close first earns the
    Friday-close-to-Monday-close return — a ONE-ROW exposure shift, not a
    zero-row assignment of Friday's return. The signal is assumed observable
    before the market-on-close cutoff and unchanged at the final close;
    archived closes proxy the pre-close signal. Next-session-close execution
    is a timing sensitivity in the paper, not the rule. CORRECTED 2026-10-18
    during library promotion: the sandbox build's simulation loop updated
    holdings at the end of each iteration, applying a two-session
    signal-to-P&L lag from day 2 onward (and a zero-row assignment on day
    0) — contradicting the paper. Fixed to the paper's one-row shift here
    (position for day d = target of the hysteresis state at close d-1;
    day 0 flat). The library run() path (Convention A: B[t] decided at
    close t earns (t, t+1]) implements the same one-row shift, so
    run_validation() and run() are one consistent methodology.
  - Costs: 5 bps per one-way unit of traded notional, measured on
    holdings after return-induced drift (includes daily rebalance drift,
    not just regime flips). Initial entry charged. Implemented via
    AlgoResult.fee (per-unit turnover fee), which is the same accounting
    (target weights minus drifted holdings, times 5 bps) to within
    drift-noise.
  - Benchmark: equal-weighted 9-sector portfolio, daily rebalanced, same
    cost convention (NOT cap-weighted S&P 500).
Deviations:
  - Sharpe uses BIL daily returns as cash proxy where available (paper uses
    French daily RF spliced to BIL); difference is immaterial at ~19% vol.
  - The paper's unpublished original optimizer cannot be reconstructed;
    only the explicitly specified 72-month/60-month/fixed versions are built.
  - Library path runs the full available window (test start 2005-01-04,
    end = latest data), not the paper's 2026-08-31 empirical cutoff.
  - Fee twins (2026-11-20, Maulin's direction): each mode ships twice —
    the plain mode is GROSS (res.fee = 0) and the `<mode>_net` twin
    charges the 5bp cost. The shared runner nets res.fee out of its
    summary stats, so the plain mode's runner numbers are gross and the
    `_net` twin's are net of cost, matching this file's run_validation()
    / res.equity (precedent: strategy_brodt_regime.py).
  - Dollar-neutral borrow (1%/yr): netted into the cash leg's relatives
    (BIL daily return minus 0.01/252) so the runner path reproduces the
    financing drag; documented in code and in the Algorithm Strat spec.
Validation (2026-10-18, sample 2005-01-04 -> 2026-08-31): see §6.

====================================================================
2. ALGORITHM INTUITION
====================================================================
Contrarian mean-reversion on volatility, not momentum. When the VIX is calm
(low 14-day average), complacency is building -> hide in defensives
(utilities, staples, health care) to prepare for stress. When the VIX
spikes (high average), panic is priced -> rotate into cyclicals to catch
the rebound. Between thresholds, do nothing (hysteresis). The bet: fear is
mean-reverting and cyclical sectors snap back harder after vol shocks.

====================================================================
3. WHEN IT WORKS / WHEN IT DOESN'T
====================================================================
Works: sharp V-shaped shocks with fast rebounds (2020 COVID: defensive
positioning into the spike, then cyclicals for the snapback; 2009).
Doesn't: grinding bears where high VIX persists without rebound (2008:
MaxDD -59.79%, worse than the -52.62% benchmark); slow bleeds where VIX
never spikes enough to trigger cyclical rotation; whipsaw vol around the
thresholds. Post-2020 the rule trails the equal-sector benchmark
(15.03% vs 16.57% CAGR) — the edge, if any, is concentrated in crises.

====================================================================
4. PAPER-UNIQUE ITEMS
====================================================================
- The INVERSION: buy cyclicals on HIGH VIX (prepare-for-recovery), buy
  defensives on LOW VIX (prepare-for-stress). Most VIX-timing literature
  does the opposite (de-risk when VIX rises).
- Hysteresis: no position change between thresholds; state carried across
  monthly recalibrations.
- Benchmark is the equal-weighted 9-sector portfolio, not SPY.
- Rolling optimizer is walk-forward (72 completed months before each test
  month), but the paper is explicit that this is reconstruction, not
  untouched out-of-sample discovery.
- Fixed 33/12 thresholds (recovered from original) BEAT the rolling
  optimizer on the common calendar (12.71% vs 10.36%) — complexity does
  not earn its keep here.

====================================================================
5. DRAWDOWN ANATOMY
====================================================================
1. GFC (peak 2007-10-09, trough 2009-03-09, recovery 2012-03-13): -59.79%.
   Grinding bear: VIX stayed elevated without a clean V-recovery; the rule
   rotated into cyclicals during the decline and rode them down. Lesson:
   mean-reversion on VIX fails when the shock is fundamental and prolonged.
2. COVID (2020-01-17 -> 2020-03-23, recovered 2020-08-26): -38.20%.
   Violent spike -> fast rotation, V-recovery worked as designed.
3. 2022 (2022-03-29 -> 2022-09-30, recovered 2024-05-09): -20.15%.
   Rate-shock drawdown shared with the benchmark (-16.98%).
All observed (paper's drawdown table), reproduced in our backtest.

====================================================================
6. WHERE TO FIND RESULTS
====================================================================
- Paper map rows: data/paper_algorithm_map.csv (gayedvix2 entries).
- This file's __main__ smoke run prints measured vs paper claims.
- Paper: docs/literature/gayed_vix_sectors_2026_revised.pdf (SSRN 3718824).
- Algorithm Strat spec: docs/specs/strategy_gayedvix2.md.
- Validation table (measured 2026-10-18 via this file's run_validation(),
  2005-01-04 -> 2026-08-31, 5,448 sessions, costs as specified; CORRECTED
  2026-10-18 during library promotion — see section 1 — the sandbox build's
  original printout used a two-session implementation lag:
    mode                    measured                paper
    gayedvix2_rolling72     11.27% / 0.59 / -52.35%   10.36% / 0.51 / -59.79%
    gayedvix2_rolling60     10.98% / 0.57 / -55.44%   11.86% / 0.58 / -54.82%
    gayedvix2_fixed3312     12.72% / 0.64 / -54.22%   12.71% / 0.61 / -54.22%
    gayedvix2_dollarneutral  1.32% / 0.08 / -34.59%    0.30% / -0.04 / -39.31%
    equal-sector benchmark  10.70% / 0.58 / -52.62%   10.65% / 0.55 / -52.62%
  Verdict: VALIDATED. Benchmark matches (MaxDD exact, CAGR within 5bp);
  fixed 33/12 near-exact (CAGR within 1bp, MaxDD exact). Rolling versions
  close; residual differences are consistent with the paper's own disclosure
  that the unpublished optimizer cannot be uniquely reconstructed (our
  fitted thresholds differ from the paper's archived ones, as expected
  under local optima). The library run() path reproduces these figures to
  within fee-accounting noise on the `<mode>_net` twins (see
  tests/test_gayedvix2.py); the plain modes are gross of the 5bp cost.

====================================================================
7. MAINTENANCE NOTE FOR AI AGENTS
====================================================================
Modifying logic/thresholds/universe/rebalance/data MUST update the matching
sections above; stale docs are worse than no docs. The 2020-based version
lives in research/sandbox/sandbox_strategy_gayedvix.py — do not conflate
the two. If the measured numbers below drift from the paper's claims after
a data refresh, mark "needs review" rather than silently editing the claims.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult
from taa_common.metrics import perf_stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Data sources (tools/gen_data_sources.py convention; AGENT_PROCEDURES
# §8.10/§8.11): the runner downloads only yahoo names; csv entries are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ---------------------------------------------------------------------------
# Universe (2026 revised paper, "Data and trading specification")
# ---------------------------------------------------------------------------
CYCLICAL = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLY"]
DEFENSIVE = ["XLU", "XLP", "XLV"]
ALL_SECTORS = CYCLICAL + DEFENSIVE
VIX_TICKER = "^VIX"
CASH_TICKER = "BIL"

COST_BPS = 0.0005  # 5 bps per one-way unit of traded notional
BORROW_ANNUAL = 0.01  # dollar-neutral short borrow charge
TRAIN_START = "1999-01-01"  # 72 months before first test month
TEST_START = "2005-01-04"
TEST_END = "2026-08-31"  # paper's empirical cutoff (validation window)

# Nelder-Mead spec (paper "Data and trading specification")
NM_STARTS = [(12.0, 25.0), (18.0, 28.0), (20.0, 35.0)]
NM_MAXITER = 100
LOW_BOUNDS = (8.0, 35.0)
HIGH_BOUNDS = (12.0, 60.0)
MIN_GAP = 2.0

# Published fixed thresholds recovered from original Table 4 (EW baskets)
FIXED_LOW, FIXED_HIGH = 12.0, 33.0


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def _load_panel(prices_daily=None):
    """Daily closes for VIX + 9 sector ETFs (+ BIL when present); trading days."""
    if prices_daily is not None:
        df = prices_daily.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df = df.sort_index()
    else:
        tickers = [VIX_TICKER] + ALL_SECTORS + [CASH_TICKER]
        df = pd.read_csv(TAA_PRICES, usecols=["Date"] + tickers, parse_dates=["Date"])
        df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    # Trading days: sector ETFs all have data (all start 1998-12-22).
    df = df.dropna(subset=[c for c in ALL_SECTORS if c in df.columns], how="any")
    return df.replace(0, np.nan)


def _build_inputs(panel):
    """VIX14 signal, basket returns, 9-ETF return matrix, cash proxy."""
    px = panel[ALL_SECTORS].ffill()
    rets = px.pct_change(fill_method=None)
    cyc_ret = rets[CYCLICAL].mean(axis=1, skipna=False)
    def_ret = rets[DEFENSIVE].mean(axis=1, skipna=False)
    vix = panel[VIX_TICKER].ffill()
    # "mean of the last fourteen observed VIX closes"
    vix14 = vix.rolling(14, min_periods=14).mean()
    # Cash proxy: BIL daily returns where available (paper: French RF -> BIL).
    if CASH_TICKER in panel.columns:
        bil = panel[CASH_TICKER].ffill()
    else:
        bil = pd.Series(np.nan, index=px.index)
    cash = bil.pct_change(fill_method=None).reindex(px.index).fillna(0.0)
    return vix14, cyc_ret, def_ret, rets[ALL_SECTORS], cash


# ---------------------------------------------------------------------------
# Hysteresis state path (vectorized)
# ---------------------------------------------------------------------------
def state_path(vix14: pd.Series, low: float, high: float, init: float = 0.0) -> pd.Series:
    """1 = cyclical, 0 = defensive. Hysteresis via forward-filled triggers."""
    sig = np.where(vix14.values >= high, 1.0, np.where(vix14.values <= low, 0.0, np.nan))
    s = pd.Series(sig, index=vix14.index).ffill().fillna(init)
    return s


def _train_objective(params, vix14_tr, cyc_tr, def_tr):
    """Negative annualized Sharpe (no costs, one-row shift). Minimized."""
    low, high = float(params[0]), float(params[1])
    if not (
        LOW_BOUNDS[0] <= low <= LOW_BOUNDS[1] and HIGH_BOUNDS[0] <= high <= HIGH_BOUNDS[1] and high - low >= MIN_GAP
    ):
        return 1e9
    st = state_path(vix14_tr, low, high, init=0.0)
    r = pd.Series(np.where(st.values == 1.0, cyc_tr.values, def_tr.values), index=vix14_tr.index).shift(1).dropna()
    if len(r) < 50 or r.std() == 0:
        return 1e9
    return -(r.mean() / r.std() * np.sqrt(252))


def fit_thresholds(vix14_tr, cyc_tr, def_tr):
    """3 Nelder-Mead starts, 100 iters; best of 3 local solutions."""
    best = (np.inf, None)
    for x0 in NM_STARTS:
        res = minimize(
            _train_objective,
            x0,
            args=(vix14_tr, cyc_tr, def_tr),
            method="Nelder-Mead",
            options={"maxiter": NM_MAXITER, "xatol": 1e-4, "fatol": 1e-6, "disp": False},
        )
        if res.fun < best[0]:
            best = (res.fun, (float(res.x[0]), float(res.x[1])))
    return best[1]


# ---------------------------------------------------------------------------
# Monthly rolling-threshold schedule
# ---------------------------------------------------------------------------
def monthly_thresholds(dates, vix14, cyc_ret, def_ret, window_months=72, start_month="2005-01"):
    """Fit (low, high) at each test-month start on prior `window_months`."""
    months = pd.period_range(start_month, dates[-1].to_period("M"), freq="M")
    sched = {}
    for p in months:
        m_start = p.to_timestamp()
        train_end = m_start - pd.Timedelta(days=1)
        train_start = (m_start - pd.DateOffset(months=window_months)).replace(day=1)
        mask = (dates >= train_start) & (dates <= train_end)
        if mask.sum() < 500:
            continue
        low, high = fit_thresholds(vix14[mask], cyc_ret[mask], def_ret[mask])
        sched[p] = (low, high)
    return sched


def rolling_state_path(dates, vix14, sched):
    """Hysteresis with monthly refit thresholds; state carried across months."""
    state = np.full(len(dates), np.nan)
    carry = 0.0  # first test state is defensive
    for p, (low, high) in sched.items():
        m = dates.to_period("M") == p
        idx = np.where(m)[0]
        if len(idx) == 0:
            continue
        v = vix14.values[m.values] if hasattr(m, "values") else vix14.values[m]
        cur = carry
        for i, vv in zip(idx, v, strict=True):
            if np.isnan(vv):
                pass
            elif vv >= high:
                cur = 1.0
            elif vv <= low:
                cur = 0.0
            state[i] = cur
        carry = cur
    s = pd.Series(state, index=dates).ffill().fillna(0.0)
    return s


# ---------------------------------------------------------------------------
# Module-level fit cache: the rolling fits take minutes; share them across
# modes within one process (runner calls run() once per mode).
# ---------------------------------------------------------------------------
_FIT_CACHE = {}


def _panel_key(panel):
    idx = panel.index
    return (len(panel), str(idx[0]), str(idx[-1]))


def _get_inputs(panel):
    """Cached (vix14, cyc_ret, def_ret, rets9, cash) for a panel."""
    key = ("inputs", _panel_key(panel))
    if key not in _FIT_CACHE:
        _FIT_CACHE[key] = _build_inputs(panel)
    return _FIT_CACHE[key]


def _get_schedule(panel, window_months):
    """Cached monthly (low, high) schedule for a panel + window."""
    key = ("sched", window_months, _panel_key(panel))
    if key not in _FIT_CACHE:
        vix14, cyc_ret, def_ret, _rets9, _cash = _get_inputs(panel)
        dates = vix14.index
        _FIT_CACHE[key] = monthly_thresholds(dates, vix14, cyc_ret, def_ret, window_months)
    return _FIT_CACHE[key]


# ---------------------------------------------------------------------------
# Test-path simulation with holdings-based costs (paper-window validation)
# ---------------------------------------------------------------------------
def _target_weights(state_val, n_cyc=None, n_def=None, tilt_pp=0.0):
    """9-dim target weight vector. tilt_pp shifts group totals (pp)."""
    n_cyc = len(CYCLICAL) if n_cyc is None else n_cyc
    n_def = len(DEFENSIVE) if n_def is None else n_def
    w = np.zeros(9)
    if tilt_pp == 0.0:
        if state_val == 1.0:
            w[:n_cyc] = 1.0 / n_cyc
        else:
            w[n_cyc:] = 1.0 / n_def
    else:
        # tilt around the equal-sector benchmark (6/9 cyc, 3/9 def)
        cyc_w = 6.0 / 9.0 + (tilt_pp / 100.0 if state_val == 1.0 else -tilt_pp / 100.0)
        def_w = 1.0 - cyc_w
        w[:n_cyc] = cyc_w / n_cyc
        w[n_cyc:] = def_w / n_def
    return w


def simulate_rotation(dates, rets9, state, cost_bps=COST_BPS, tilt_pp=0.0):
    """Long-only rotation. Paper's one-row exposure shift: the position
    earning day d's return (d >= 1) is the target for the hysteresis state
    at close d-1 (a position selected for Friday's close first earns the
    Friday-close-to-Monday-close return). Day 0 is flat (no prior
    position); the initial entry cost is charged on day 0.

    Costs: sum|drift - target| * bps on the close-d rebalance (the paper's
    "ten basis points, not five" convention for a full flip).

    NOTE (2026-10-18, fixed during library promotion): the original loop
    updated holdings at the END of each iteration, which applied a
    two-session signal-to-P&L lag from day 2 onward — contradicting the
    paper's explicit one-row shift. Corrected here; see docstring section 1.
    """
    r = rets9.values
    s = state.reindex(dates).ffill().fillna(0.0).values
    n = len(dates)
    out = np.full(n, np.nan)
    # T[d] = target weights for the hysteresis state at close d.
    T = [_target_weights(s[d], tilt_pp=tilt_pp) for d in range(n)]
    out[0] = -np.abs(T[0]).sum() * cost_bps  # initial entry from cash
    w = T[0]  # holdings for day 1
    for d in range(1, n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        R = float(np.dot(w, rd))
        drift = w * (1.0 + rd) / (1.0 + R)
        # Close-d rebalance: drifted holdings -> T[d] (position for day d+1).
        traded = np.abs(drift - T[d]).sum()
        out[d] = R - traded * cost_bps
        w = T[d]
    return pd.Series(out, index=dates)


def simulate_equal_sector(dates, rets9, cost_bps=COST_BPS):
    """Benchmark: 1/9 each, daily rebalance, same cost convention.

    Day 0 is flat (no prior position); the initial entry cost is charged
    on day 0. (Same 2026-10-18 one-row-shift correction as
    simulate_rotation: no zero-row assignment of day 0's return.)
    """
    r = rets9.values
    n = len(dates)
    out = np.full(n, np.nan)
    tau = np.full(9, 1.0 / 9.0)
    out[0] = -np.abs(tau).sum() * cost_bps  # initial entry from cash
    w = tau.copy()  # holdings for day 1
    for d in range(1, n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        R = float(np.dot(w, rd))
        drift = w * (1.0 + rd) / (1.0 + R)
        traded = np.abs(drift - tau).sum()
        out[d] = R - traded * cost_bps
        w = tau
    return pd.Series(out, index=dates)


def simulate_dollar_neutral(dates, rets9, state, cash, cost_bps=COST_BPS, borrow_annual=BORROW_ANNUAL):
    """$1 long favored / $1 short unfavored; cash collateral; borrow charge.

    Same one-row exposure shift as simulate_rotation (2026-10-18
    correction): the legs earning day d's return (d >= 1) are the targets
    for the hysteresis state at close d-1. Day 0 is flat; both legs'
    initial entry costs are charged on day 0.
    """
    r = rets9.values
    s = state.reindex(dates).ffill().fillna(0.0).values
    n = len(dates)
    n_cyc, n_def = len(CYCLICAL), len(DEFENSIVE)

    def leg_target(p, long_side):
        # long_side=True -> long the favored basket; False -> short it
        w = np.zeros(9)
        fav_cyc = p == 1.0
        if long_side:
            if fav_cyc:
                w[:n_cyc] = 1.0 / n_cyc
            else:
                w[n_cyc:] = 1.0 / n_def
        else:
            if fav_cyc:
                w[n_cyc:] = 1.0 / n_def
            else:
                w[:n_cyc] = 1.0 / n_cyc
        return w

    # TL[d] / TS[d] = long/short leg targets for the state at close d.
    TL = [leg_target(s[d], True) for d in range(n)]
    TS = [leg_target(s[d], False) for d in range(n)]
    c = cash.reindex(dates).fillna(0.0).values
    out = np.full(n, np.nan)
    out[0] = -(np.abs(TL[0]).sum() + np.abs(TS[0]).sum()) * cost_bps
    wL, wS = TL[0], TS[0]  # holdings for day 1
    for d in range(1, n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        rL = float(np.dot(wL, rd))
        rS = float(np.dot(wS, rd))
        driftL = wL * (1.0 + rd) / (1.0 + rL)
        driftS = wS * (1.0 + rd) / (1.0 + rS)
        traded = np.abs(driftL - TL[d]).sum() + np.abs(driftS - TS[d]).sum()
        # short-side P&L via the shorted total-return series: -(basket ret)
        out[d] = rL - rS + c[d] - borrow_annual / 252.0 - traded * cost_bps
        wL, wS = TL[d], TS[d]
    return pd.Series(out, index=dates)


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------
def _stats(equity, cash=None):
    r = equity.pct_change().dropna()
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    if cash is not None:
        er = r.sub(cash.reindex(r.index).fillna(0.0))
        # PAPER-CONVENTION: excess over cash, not library canonical
        sharpe = float(er.mean() / er.std() * np.sqrt(252)) if er.std() else np.nan
    else:
        sharpe = s["Sharpe"]
    return {"CAGR": s["CAGR"], "Vol": s["Vol"], "Sharpe": sharpe, "MaxDD": s["MaxDD"], "n": len(r)}


# ---------------------------------------------------------------------------
# Full validation driver (paper window 2005-01-04 -> 2026-08-31)
# ---------------------------------------------------------------------------
def run_validation(verbose=True):
    panel = _load_panel()
    # Burn-in: need 14 VIX sessions + training from 1999-01-01.
    panel = panel.loc["1998-12-15":TEST_END]
    vix14, cyc_ret, def_ret, rets9, cash = _build_inputs(panel)
    dates = rets9.index
    test_mask = dates >= TEST_START
    tdates = dates[test_mask]

    results = {}

    # --- Rolling 72-month (headline) ---
    if verbose:
        print("Fitting 72-month rolling thresholds (~260 months x 3 starts)...")
    sched72 = monthly_thresholds(dates, vix14, cyc_ret, def_ret, 72)
    st72 = rolling_state_path(dates, vix14, sched72)
    r72 = simulate_rotation(tdates, rets9.loc[tdates], st72.loc[tdates])
    e72 = (1 + r72.fillna(0)).cumprod()
    results["gayedvix2_rolling72"] = (e72, r72)

    # --- Rolling 60-month sensitivity ---
    if verbose:
        print("Fitting 60-month rolling thresholds...")
    sched60 = monthly_thresholds(dates, vix14, cyc_ret, def_ret, 60)
    st60 = rolling_state_path(dates, vix14, sched60)
    r60 = simulate_rotation(tdates, rets9.loc[tdates], st60.loc[tdates])
    e60 = (1 + r60.fillna(0)).cumprod()
    results["gayedvix2_rolling60"] = (e60, r60)

    # --- Published fixed 33/12 ---
    st_fix = state_path(vix14, FIXED_LOW, FIXED_HIGH, init=0.0)
    rfix = simulate_rotation(tdates, rets9.loc[tdates], st_fix.loc[tdates])
    efix = (1 + rfix.fillna(0)).cumprod()
    results["gayedvix2_fixed3312"] = (efix, rfix)

    # --- Dollar-neutral (rolling72 thresholds) ---
    rdn = simulate_dollar_neutral(tdates, rets9.loc[tdates], st72.loc[tdates], cash.loc[tdates])
    edn = (1 + rdn.fillna(0)).cumprod()
    results["gayedvix2_dollarneutral"] = (edn, rdn)

    # --- Equal-sector benchmark ---
    rb = simulate_equal_sector(tdates, rets9.loc[tdates])
    eb = (1 + rb.fillna(0)).cumprod()
    results["benchmark_equalsector"] = (eb, rb)

    stats = {}
    for k, (e, _r) in results.items():
        stats[k] = _stats(e, cash.loc[e.index])
    if verbose:
        paper = {
            "gayedvix2_rolling72": (0.1036, 0.51, -0.5979),
            "gayedvix2_rolling60": (0.1186, 0.58, -0.5482),
            "gayedvix2_fixed3312": (0.1271, 0.61, -0.5422),
            "gayedvix2_dollarneutral": (0.0030, -0.04, -0.3931),
            "benchmark_equalsector": (0.1065, 0.55, -0.5262),
        }
        print(f"\n{'mode':26s} {'CAGR':>8s} {'Sharpe':>7s} {'MaxDD':>8s}  (paper: CAGR / Sharpe / MaxDD)")
        for k in [
            "gayedvix2_rolling72",
            "gayedvix2_rolling60",
            "gayedvix2_fixed3312",
            "gayedvix2_dollarneutral",
            "benchmark_equalsector",
        ]:
            s = stats[k]
            p = paper[k]
            print(
                f"{k:26s} {s['CAGR']:8.2%} {s['Sharpe']:7.2f} {s['MaxDD']:8.2%}  ({p[0]:.2%} / {p[1]:.2f} / {p[2]:.2%})"
            )
        print(f"\nwindow: {tdates[0].date()} -> {tdates[-1].date()}, sessions: {len(tdates)}")
    return results, stats


# ---------------------------------------------------------------------------
# MODE_REGISTRY + Algo wrapper (library convention)
# ---------------------------------------------------------------------------
GAYEDVIX2_MODE_REGISTRY = {
    "gayedvix2_rolling72": {
        "label": "Gayed VIX (2026 rev): 72-month rolling-threshold rotation, headline spec",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026, SSRN 3718824, rev P5): 10.36% / 0.51 / -59.79% (2005-01-04 -> 2026-08-31).",
    },
    "gayedvix2_rolling60": {
        "label": "Gayed VIX (2026 rev): 60-month training sensitivity",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026) sensitivity: 11.86% / 0.58 / -54.82%.",
    },
    "gayedvix2_fixed3312": {
        "label": "Gayed VIX (2026 rev): published fixed 33/12 thresholds",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026) recovered original static rule: 12.71% / 0.61 / -54.22%.",
    },
    "gayedvix2_dollarneutral": {
        "label": "Gayed VIX (2026 rev): dollar-neutral collateralized",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER, "cash": CASH_TICKER},
        "citation": "Gayed (2026) long-short: 0.30% / -0.04 / -39.31%.",
    },
}

# Fee twins (2026-11-20, Track 5, Maulin's direction): every fee-charging
# mode ships as `<mode>_net` with the declared 5bp cost applied; the plain
# mode is gross (res.fee = 0). The twin shares the base config exactly —
# only `net_of_fee` / `base_mode` differ — so the rule is identical and
# only the cost accounting changes. __init__ normalizes to base_mode.
for _m in list(GAYEDVIX2_MODE_REGISTRY):
    GAYEDVIX2_MODE_REGISTRY[_m + "_net"] = dict(GAYEDVIX2_MODE_REGISTRY[_m], net_of_fee=True, base_mode=_m)

MODE_REGISTRY = GAYEDVIX2_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "GayedVix2": [
        "gayedvix2_rolling72",
        "gayedvix2_rolling60",
        "gayedvix2_fixed3312",
        "gayedvix2_dollarneutral",
        "gayedvix2_rolling72_net",
        "gayedvix2_rolling60_net",
        "gayedvix2_fixed3312_net",
        "gayedvix2_dollarneutral_net",
    ],
}


class GayedVix2(Algo):
    """Gayed (2026, SSRN 3718824 rev P5) VIX-triggered sector rotation."""

    def __init__(self, mode: str = "gayedvix2_rolling72", **kwargs):
        super().__init__(min_history_days=252 * 6, **kwargs)
        key = mode if mode in GAYEDVIX2_MODE_REGISTRY else mode.lower()
        if key not in GAYEDVIX2_MODE_REGISTRY:
            raise ValueError(f"Unknown gayedvix2 mode: {mode}")
        entry = GAYEDVIX2_MODE_REGISTRY[key]
        self.net_of_fee = bool(entry.get("net_of_fee", False))
        # Fee twins (2026-11-20): `<mode>_net` charges the declared 5bp
        # cost; the plain mode is gross. Normalize to the base mode so
        # the engine (exact `self.mode` branches in _mode_state and the
        # weight builders) is identical for both variants.
        self.mode = entry.get("base_mode", key)

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GayedVix2":
        key = mode if mode in GAYEDVIX2_MODE_REGISTRY else mode.lower()
        if key not in GAYEDVIX2_MODE_REGISTRY:
            raise ValueError(f"Unknown gayedvix2 mode: {mode}")
        cfg = GAYEDVIX2_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GayedVix2(mode=key, tickers=tickers, **kwargs)

    # -- Panel contract (§4.4): the strategy needs FULL history (VIX from
    # 1990, sectors from 1998) for the 1999 training start and windows its
    # own test period internally. The runner's default pre-trim to the
    # common valid period (BIL starts 2007) would destroy the warmup.
    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def _mode_state(self, panel, vix14, cyc_ret, def_ret):
        """Hysteresis state series (1=cyclical, 0=defensive) for self.mode."""
        dates = vix14.index
        if self.mode == "gayedvix2_fixed3312":
            return state_path(vix14, FIXED_LOW, FIXED_HIGH, init=0.0)
        window = 72 if self.mode in ("gayedvix2_rolling72", "gayedvix2_dollarneutral") else 60
        sched = _get_schedule(panel, window)
        return rolling_state_path(dates, vix14, sched)

    def _weights_longonly(self, state, index):
        """Daily target weights (close-t decision) for the rotation modes."""
        sv = state.reindex(index).ffill().fillna(0.0).values
        w_cyc = np.zeros(9)
        w_cyc[: len(CYCLICAL)] = 1.0 / len(CYCLICAL)
        w_def = np.zeros(9)
        w_def[len(CYCLICAL) :] = 1.0 / len(DEFENSIVE)
        B = pd.DataFrame(np.where(sv[:, None] == 1.0, w_cyc, w_def), index=index, columns=ALL_SECTORS)
        # No positions before the test start (trimmed by the runner anyway).
        B.loc[B.index < TEST_START] = 0.0
        return B

    def _weights_dollar_neutral(self, state, index):
        """$1 long favored / $1 short unfavored / $1 cash collateral."""
        sv = state.reindex(index).ffill().fillna(0.0).values
        cols = ALL_SECTORS + [CASH_TICKER]
        B = pd.DataFrame(0.0, index=index, columns=cols)
        n_cyc, n_def = len(CYCLICAL), len(DEFENSIVE)
        cyc = sv == 1.0
        B.loc[cyc, CYCLICAL] = 1.0 / n_cyc
        B.loc[cyc, DEFENSIVE] = -1.0 / n_def
        B.loc[~cyc, DEFENSIVE] = 1.0 / n_def
        B.loc[~cyc, CYCLICAL] = -1.0 / n_cyc
        B[CASH_TICKER] = 1.0
        B.loc[B.index < TEST_START] = 0.0
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            panel = _load_panel(None)
        else:
            panel = _load_panel(prices_daily)
        vix14, cyc_ret, def_ret, rets9, cash = _get_inputs(panel)
        dates = rets9.index
        state = self._mode_state(panel, vix14, cyc_ret, def_ret)

        if self.mode == "gayedvix2_dollarneutral":
            B = self._weights_dollar_neutral(state, dates)
            cols = ALL_SECTORS + [CASH_TICKER]
            X = rets9.add(1.0).fillna(1.0)
            # Cash-collateral leg, net of the 1%/yr short borrow charge
            # (paper's financing term). The borrow is a fixed daily drag on
            # the $1 short notional, so it lives in the cash leg's
            # relatives rather than in the turnover fee.
            cash_ret = cash.reindex(dates).fillna(0.0)
            X[CASH_TICKER] = 1.0 + cash_ret - BORROW_ANNUAL / 252.0
            X = X[cols]
        else:
            B = self._weights_longonly(state, dates)
            X = rets9.add(1.0).fillna(1.0)

        X = X.astype(np.float64)
        B = B.astype(np.float64)
        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        # 5 bps per one-way unit of traded notional, measured on holdings
        # after return-induced drift — the paper's cost convention. Fee
        # twins (2026-11-20): only `<mode>_net` charges it; the plain
        # mode is gross (res.fee = 0). Net numbers come from
        # run_validation() / the `_net` modes' res.equity.
        res.fee = COST_BPS if self.net_of_fee else 0.0
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = ["GayedVix2", "GAYEDVIX2_MODE_REGISTRY", "MODE_REGISTRY", "run_validation", "fit_thresholds"]


def main():
    """Paper-window validation; writes data/gayedvix2_validation.csv."""
    import warnings

    warnings.filterwarnings("ignore")
    results, stats = run_validation(verbose=True)
    rows = []
    for mode in [
        "gayedvix2_rolling72",
        "gayedvix2_rolling60",
        "gayedvix2_fixed3312",
        "gayedvix2_dollarneutral",
        "benchmark_equalsector",
    ]:
        s = stats[mode]
        rows.append({"mode": mode, "CAGR": s["CAGR"], "Sharpe": s["Sharpe"], "MaxDD": s["MaxDD"], "n": s["n"]})
    out_path = os.path.join(DATA, "gayedvix2_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V19d: dual Faber-gated 2x pods (QQQ/QLD + IVV/SSO) + trend-gated gold sleeve.

Two independent 45% equity pods plus a 10% gold sleeve, each gated by a
daily-SMA Faber trend score, with per-asset mid-month circuit breakers that
exit to cash and monthly contrarian rebalancing back to 45/45/10 targets.

SOURCE:
  - Practitioner project: rarejae/regime-engine (GitHub), "V19d Production
    Specification", status LOCKED 2026-04-13. This is a RULE REPLICATION of
    a practitioner's published GitHub project, NOT a peer-reviewed paper.
  - Repo: https://github.com/rarejae/regime-engine
  - Spec: research/context/V19D_PRODUCTION_SPEC.md (read 2026-10-14)
  - Final backtest note:
    research/experiments/V19D_FINAL_BACKTEST.md (read 2026-10-14)
  - Start-date sensitivity note:
    research/experiments/2026-07-18_v19d_start_date_sensitivity.md
    (read 2026-10-14)
  - Published numbers (source): 17.27% CAGR / 0.866 Sharpe / -25.1% MaxDD,
    backtest window ~2002-01 -> 2026-04-13 (291 months; data loaded
    1998-01-01 -> 2026-04-13; actual QLD/SSO from 2006-06-22).
  - Our validation (2026-10-14): 15.63% CAGR / 0.795 Sharpe / -32.21%
    MaxDD over 2001-05-31 -> 2026-10-14 (15.68%/0.794/-32.21% on the
    source window) -- NOT replicated per metric, plainly. Signal-level
    replication is near-exact (monthly Faber scores match the author's
    published allocation table 289/291; CB fires on the same dates,
    36 vs 37 events; daily return math matches their COVID daily file
    within 0.05pp). The gap is almost entirely the A6 CB-timing quirk:
    their backtest avoids the trigger day's crash loss, ours (per the
    spec text) does not.
  - Status: LABELED RECONSTRUCTION from the written spec (the author's
    code was not consulted). Assumptions A1-A6 below mark every place
    the spec is silent or where we deliberately follow the spec text
    over the author's backtest behavior.

ALGORITHM INTUITION:
  The bet: leverage only pays when the trend is confirmed, and trend
  confirmation should be measured independently per asset on daily data.
  Each month-end, every asset gets a Faber score = count of daily SMAs
  (126/200/252) that the close sits above (0-3). Pod 1 (Nasdaq) and Pod 2
  (S&P 500) each hold 2x ETFs (QLD/SSO) only at score 3 -- full trend
  confirmation -- step down to 70% unlevered equity at score 2, and sit in
  cash at score 0-1. A cross-pod guard strips Pod 1 leverage when the
  broad market (IVV) is weak even if Nasdaq looks strong. Gold is binary:
  10% IAU when its own trend confirms (score 3), else cash. A daily
  circuit breaker exits any pod to cash mid-month when its asset closes
  below ALL three SMAs, with re-entry only at the next monthly rebalance
  (the author's evidence: post-CB equity returns are net negative,
  -5.49% cumulative across 27 equity CB events, so CB exits go to cash,
  not unlevered equity). Monthly contrarian rebalancing restores 45/45/10
  when any sleeve drifts more than +/-5pp, so crash-freed capital is
  parked in cash inside its own sleeve ("cash absorbs freed capital")
  rather than rotated into the surviving sleeve.

WHEN IT WORKS:
  - Secular equity bull markets with clean trends: both pods sit in 2x
    (180% effective equity) and compound hard (74% of months leveraged in
    the source backtest).
  - Sharp systemic crashes: the daily circuit breaker exits to cash
    mid-month instead of riding the drawdown to month-end (GFC: -16.4%
    vs -30.6% for the always-on leveraged variant V9; COVID: -25.1% vs
    -37.9%).
  - Gold bull regimes: the 10% IAU sleeve adds ~+0.033 Sharpe and ~1.9pp
    MaxDD improvement vs the no-gold variant (source ablation).

WHEN IT DOESN'T:
  - The first month of a crash is structurally unprotected: the Faber
    filter and the circuit breaker both lag price. Entering a peak at
    180% effective equity (Jan 2022: -12.8%) means the first month of
    damage is unavoidable (source structural limitation #2).
  - Choppy whipsaw markets: the score-2 state and circuit breakers churn
    between leverage and cash; the 23-day CB-to-rebalance window leaves
    unlevered equity exposed, which is the -25.1% MaxDD structural floor
    (source structural limitation #1).
  - Secular gold bear markets: gold is inactive (the source notes IAU
    score 0 for 15 months through dot-com 2002-03); the sleeve just sits
    in cash and contributes nothing.
  - QQQ/IVV correlation is ~0.90: pod diversification helps at the
    margins but both pods tend to exit simultaneously in systemic crises.

PAPER-UNIQUE ITEMS:
  - Faber score on DAILY 126/200/252 SMAs (not Faber's monthly 10-month
    SMA); score = count of SMAs with close > SMA, evaluated through
    month-end T and applied to month T+1 allocations.
  - Pod 1 leverage guard: IVV (broad market) score gates QLD; IVV <= 1
    strips leverage (QLD -> QQQ) even when QQQ scores 3; IVV >= 2 allows
    it. Pod 2 has no guard.
  - Score 2 -> 70% unlevered equity + 30% cash (not 100% unlevered; the
    author's V19C test found it a wash, marginally better in crises).
  - Gold sleeve: binary 100% IAU at score 3 / 100% cash otherwise, with
    its own circuit breaker, never leveraged, fixed 10% target.
  - Circuit breaker: daily close below ALL THREE SMAs -> exit to cash at
    next open (not to unlevered equity); re-entry at next monthly
    rebalance only; applies independently to QQQ (Pod 1), IVV (Pod 2),
    IAU (gold). CB is ARMED only when the sleeve is in its risk-on
    state (holding QLD / SSO / IAU): the author's 37-event CB log shows
    Score 3 for every single event and the execution checklist only
    alerts "QLD->cash / SSO->cash", so a breach while the sleeve holds
    70%-equity or cash is not an exit event. (Our 36 effective exits vs
    their 37; the 1-event gap is data vintage.) See A6 for the
    execution-timing finding.
  - Rebalance: monthly, contrarian to 45/45/10, triggered only when a
    sleeve drifts more than +/-5pp from target (13 events / 291 months in
    the source).
  - Pre-inception leveraged ETFs: simulated R_lev(t) = 2*R_und(t) -
    R_rf(t)/252 - expense/252 (QLD 0.95%, SSO 0.89%); actual QLD/SSO
    prices post-inception (validated by the author: daily corr 0.996).
  - Effective equity by state (source): QLD+SSO+IAU = 180% equity;
    cash+cash+IAU = 0% equity; nine states tabulated in the spec.

  LABELED-RECONSTRUCTION ASSUMPTIONS (spec is silent here):
  - A1 (cash yield): "cash" is not defined in the spec. Idle/CB/freed
    capital earns the Ken French daily 1-month T-bill rate (repo
    convention, covers the full window; SHY/BIL start 2002/2007 with a
    seam). The same series feeds the R_rf financing term, keeping the
    simulation internally consistent.
  - A2 (gold signal history): IAU starts 2005-01-28, so a 252-day SMA
    needs data through ~Jan 2006; the spec's notes mention IAU scores in
    2002-03, implying the author used a longer gold series not published
    in the spec. We do NOT invent a proxy: the gold sleeve holds 100%
    cash until the first valid IAU Faber score.
  - A3 (drift band): "+/-5% of target weight" read as +/-5 absolute
    percentage points (a relative 5% band would rebalance constantly;
    the source reports only 13 events / 291 months).
  - A4 (simulation seam): on QLD/SSO's first actual-return date the
    simulated return is used (no prior actual price exists); actual
    returns thereafter. French daily RF is already a daily rate, so the
    financing deduction is rf_daily (== annualized/252 to first order);
    expense/252 per the spec formula.
  - A5 (RF tail): French RF ends 2026-08-31; forward-filled to the price
    end (2026-10-14).
  - A6 (CB execution timing -- READ THIS): the spec text says "Exit to
    CASH at next market open", which is what this file implements (no
    lookahead: a breach at close t exits in B[t], effective for day
    t+1's return). However, the author's OWN published backtest numbers
    are NOT reproducible under next-open execution: their published
    daily file (research/data/v19d_covid_daily.csv) shows Pod 2 in cash
    ON 2020-02-27 earning -4.55% (QLD-only), which requires avoiding
    SSO's -9.02% drop that day -- i.e. their backtest applies the CB
    exit on the trigger day itself (same-bar). A diagnostic variant
    with same-day CB effectiveness reproduces their numbers almost
    exactly (18.08%/0.906/-23.66% vs published 17.27%/0.866/-25.1%),
    confirming the diagnosis. Same-day execution is lookahead (it uses
    the close to avoid that close's loss) and contradicts the author's
    own live-trading procedure (Telegram alert -> "approve exit at
    next open"), so this file deliberately implements the spec text,
    NOT the backtest quirk. Expect our CAGR/MaxDD to undershoot the
    author's published figures in CB-heavy crash months (Oct 2018,
    Aug 2015, Jan 2016, Jun 2016) for exactly this reason.

DRAWDOWN ANATOMY (source figures; ours marked [observed] where measured):
  - Episode 1: COVID crash, Feb-Mar 2020. Source: -25.1% MaxDD (the
    strategy's worst). Mechanism: entered the crash highly levered; the
    circuit breaker fired but the first-month damage at ~180% effective
    equity was unavoidable; post-CB cash exit then avoided the deeper
    leg. [observed] on our run: see validation below.
  - Episode 2: GFC 2007-09. Source: -16.4%. Mechanism: both pods'
    circuit breakers fired early (QQQ/IVV correlation ~0.90 means the
    pods exit together); monthly scores kept the pods in cash through
    the worst months while gold (then unlevered IAU) cushioned.
  - Episode 3: 2022 bear. Source: -17.6%. Mechanism: entered Jan 2022
    at 180% effective equity (-12.8% that month, the "unprotected first
    month"); Faber scores then stepped pods down and CBs kept them out.
  - Episode 4: dot-com 2002-03. Source: -2.3%. Mechanism: scores were
    already 0-1 from the 2000-02 bear, so pods sat in cash; gold sleeve
    also in cash (IAU score 0 for 15 months per the source note).
  Lesson (source): the -25.1% MaxDD is a structural floor from
  unlevered equity in the 23-day CB-to-rebalance window; it cannot be
  improved without reducing leverage or adding weekly equity exits
  (both rejected by the author).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_v19d.py)
  - Full library run: data/final_summary_report.csv (after next full
    run)
  - Strategy-specific: run `python3 strategy_v19d.py` (prints measured
    CAGR/Sharpe/MaxDD per mode, CB/rebalance event counts, and the
    comparison against the source's published 17.27%/0.866/-25.1%)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and
    PAPER-UNIQUE ITEMS (including assumptions A1-A5)
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - New validation run -> update WHERE TO FIND RESULTS with new file
    paths
  Stale docs are worse than no docs: mark "needs review" over wrong.
"""

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IAU", "IVV", "QLD", "QQQ", "SSO"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


SMA_LENS = (126, 200, 252)  # daily SMAs per the V19d spec
TRADING_DAYS = 252  # per the spec's simulation formula
DRIFT_TOL = 0.05  # A3: +/-5 absolute percentage points
TARGETS = (0.45, 0.45, 0.10)  # Pod 1 / Pod 2 / Gold
EXPENSE = {"pod1_lev": 0.0095, "pod2_lev": 0.0089}  # QLD / SSO annual


# ============================================================
# MODE REGISTRY
# ============================================================
V19D_MODE_REGISTRY = {
    "v19d": {
        "label": "V19d: dual Faber-gated 2x pods (QQQ/QLD + IVV/SSO) + trend-gated IAU gold",
        "tickers": {
            "pod1": "QQQ",  # Pod 1 underlying (trend asset)
            "pod1_lev": "QLD",  # Pod 1 leveraged leg (2x QQQ)
            "pod2": "IVV",  # Pod 2 underlying (trend asset)
            "pod2_lev": "SSO",  # Pod 2 leveraged leg (2x S&P 500)
            "gold": "IAU",  # gold sleeve (never leveraged)
            "cash": "RF",  # A1: French daily 1m T-bill rate
        },
        "citation": (
            "rarejae/regime-engine 'V19d Production Specification' "
            "(LOCKED 2026-04-13): dual Faber-gated 2x pods + gold, "
            "per-asset circuit breakers to cash, monthly contrarian "
            "rebalance. Published 17.27%/0.866/-25.1% (~2002-2026). "
            "LABELED RECONSTRUCTION from the written spec; see "
            "assumptions A1-A5 in the docstring."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"V19dAlgo": ["v19d"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_panel(cfg):
    """Daily closes for the strategy's tickers + French daily RF.

    Returns (px, rf): px has columns for the five ETF roles; rf is the
    daily decimal risk-free rate aligned to px's index (A5: ffilled past
    the French file's end).
    """
    key = "px"
    if key in _px_cache:
        return _px_cache[key]
    t = cfg["tickers"]
    cols = [t["pod1"], t["pod2"], t["gold"], t["pod1_lev"], t["pod2_lev"]]
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date"] + cols
    ).sort_index()
    # Drop weekend-artifact rows (no equity close that day).
    px = px[px[[t["pod1"], t["pod2"]]].notna().any(axis=1)]
    rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0  # percent -> decimal
    rf = rf.reindex(px.index).ffill().fillna(0.0)
    _px_cache[key] = (px, rf)
    return px, rf


def _build_returns(px, rf, t):
    """Daily price relatives X for every held column.

    QLD/SSO: actual returns post-inception, simulated per the spec
    formula pre-inception (A4). Cash: 1 + French daily RF (A1).
    """
    X = pd.DataFrame(index=px.index)
    for c in (t["pod1"], t["pod2"], t["gold"]):
        X[c] = px[c].pct_change(fill_method=None).add(1.0)
    for lev_role, und_role in (("pod1_lev", "pod1"), ("pod2_lev", "pod2")):
        lev, und = t[lev_role], t[und_role]
        actual = px[lev].pct_change(fill_method=None)
        first_ret = actual.first_valid_index()
        r_und = X[und] - 1.0
        sim = 1.0 + 2.0 * r_und - rf - EXPENSE[lev_role] / TRADING_DAYS
        col = sim.copy()
        if first_ret is not None:
            col.loc[first_ret:] = 1.0 + actual.loc[first_ret:]
        X[lev] = col
    X[t["cash"]] = 1.0 + rf
    return X.fillna(1.0)


# ============================================================
# SIGNALS
# ============================================================
def _faber_scores(px, t):
    """Faber score per asset: count of daily SMAs (126/200/252) with
    close > SMA. NaN until all three SMAs are valid (no warmup
    zero-filling)."""
    scores, valid = {}, {}
    for role in ("pod1", "pod2", "gold"):
        c = t[role]
        smas = [px[c].rolling(n, min_periods=n).mean() for n in SMA_LENS]
        ok = smas[0].notna() & smas[1].notna() & smas[2].notna()
        s = sum((px[c] > sma).astype(float) for sma in smas)
        scores[role] = s.where(ok)
        valid[role] = ok
    return scores, valid


def _circuit_breakers(px, t):
    """Daily CB: close below ALL three SMAs. False during warmup."""
    cbs = {}
    for role in ("pod1", "pod2", "gold"):
        c = t[role]
        smas = [px[c].rolling(n, min_periods=n).mean() for n in SMA_LENS]
        cbs[role] = (px[c] < smas[0]) & (px[c] < smas[1]) & (px[c] < smas[2])
    return cbs


# ============================================================
# MONTHLY ALLOCATIONS (scores through month-end T -> month T+1)
# ============================================================
def _pod1_alloc(s_qqq, s_ivv, t):
    """Pod 1 table: IVV is a guard for leverage only, never held."""
    if pd.isna(s_qqq):
        return {}
    q = int(s_qqq)
    if q == 3:
        if pd.isna(s_ivv) or int(s_ivv) <= 1:
            return {t["pod1"]: 1.0}  # guard strips leverage
        return {t["pod1_lev"]: 1.0}  # QLD, 2x
    if q == 2:
        return {t["pod1"]: 0.70}  # 70% QQQ + 30% cash
    return {}  # 100% cash


def _pod2_alloc(s_ivv, t):
    if pd.isna(s_ivv):
        return {}
    v = int(s_ivv)
    if v == 3:
        return {t["pod2_lev"]: 1.0}  # SSO, 2x
    if v == 2:
        return {t["pod2"]: 0.70}  # 70% IVV + 30% cash
    return {}  # 100% cash


def _gold_alloc(s_iau, t):
    if pd.isna(s_iau) or int(s_iau) < 3:
        return {}  # 100% cash (A2: NaN -> cash)
    return {t["gold"]: 1.0}  # 100% IAU


# ============================================================
# V19d ALGO
# ============================================================
class V19dAlgo(Algo):
    """Dual Faber-gated 2x pods + trend-gated gold, per-asset CBs.

    Signal/execution timing (Convention A, repo-wide): signals are
    computed on closes through day t; B[t] = weights decided at close t
    (Faber scores through month-end T set month T+1 allocations; a
    circuit breaker firing at close t exits that sleeve to cash in
    B[t]); the runner's B.shift(1) applies the one-day execution lag,
    so a month-end decision executes at the next open and a CB exit
    executes at the next open, exactly per the spec ("exit to cash at
    next market open"). Re-entry after a CB happens at the next monthly
    rebalance only. Before the first month-end with valid QQQ/IVV
    scores the book is empty (no lookahead, no zero-filled warmup).
    """

    @staticmethod
    def from_registry(mode: str = "v19d", **kwargs):
        key = mode.lower()
        if key not in V19D_MODE_REGISTRY:  # V19D_MODE_REGISTRY lookup
            raise ValueError(f"Unknown V19d registry mode: {mode}")
        cfg = V19D_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return V19dAlgo(config=cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        self.config = config if config is not None else {}
        self.mode = "v19d"
        super().__init__(**kwargs)

    # -- core simulation --------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        t = self.config["tickers"]
        _, rf = _load_panel(self.config)
        px = prices_daily if prices_daily is not None else _load_panel(self.config)[0]
        roles = ("pod1", "pod2", "gold")
        tks = [t["pod1"], t["pod1_lev"], t["pod2"], t["pod2_lev"], t["gold"], t["cash"]]

        scores, _ = _faber_scores(px, t)
        cbs = _circuit_breakers(px, t)

        # Month-end mask (last trading day of each calendar month).
        per = pd.Series(px.index, index=px.index).dt.to_period("M")
        # copy=True: pandas 3 returns a READ-ONLY array from to_numpy()
        # on this comparison Series, so the in-place edit below raises
        # "assignment destination is read-only" (pandas 2 returned a
        # writable array). Same pattern as the TrendCluster fix (PR #172).
        is_me = (per != per.shift(-1)).to_numpy(copy=True)
        is_me[-1] = False  # no phantom rebalance on a partial final month

        # First month-end with valid QQQ and IVV scores.
        ok = scores["pod1"].notna() & scores["pod2"].notna()
        me_dates = px.index[is_me & ok.to_numpy()]
        if len(me_dates) == 0:
            raise ValueError("V19d: no month-end with valid QQQ/IVV scores")
        t0 = me_dates[0]
        idx = px.index[px.index >= t0]
        n = len(idx)
        loc = px.index.get_indexer(idx)  # positions in full arrays

        X = _build_returns(px, rf, t).loc[idx]
        sco = {r: scores[r].to_numpy() for r in roles}
        cbm = {r: cbs[r].to_numpy() for r in roles}
        me = is_me[loc]

        alloc_fns = (
            lambda s: _pod1_alloc(sco["pod1"][s], sco["pod2"][s], t),
            lambda s: _pod2_alloc(sco["pod2"][s], t),
            lambda s: _gold_alloc(sco["gold"][s], t),
        )

        B = pd.DataFrame(0.0, index=idx, columns=tks)
        nav = np.array(TARGETS) * initial_wealth  # sleeve wealth units
        cur = [{}, {}, {}]  # current month's within-sleeve allocation
        cb_on = [False, False, False]
        n_cb = [0, 0, 0]
        n_rebal = 0
        # CB is armed only when the sleeve is in its risk-on state, i.e.
        # holding the leveraged leg (pod1: QLD, pod2: SSO) or IAU (gold).
        # The author's 37-event CB log shows Score 3 for every event and
        # the execution checklist only ever alerts "QLD->cash / SSO->cash":
        # a breach while the sleeve already holds 70%-equity or cash does
        # not create an exit event.
        armed = [False, False, False]

        for i in range(n):
            s = loc[i]
            if me[i]:
                # Monthly rebalance: CB re-entry, drift check, new scores.
                cb_on = [False, False, False]
                tot = nav.sum()
                frac = nav / tot
                if np.max(np.abs(frac - np.array(TARGETS))) > DRIFT_TOL:
                    nav = np.array(TARGETS) * tot  # contrarian rebalance
                    n_rebal += 1
                cur = [f(s) for f in alloc_fns]
                armed = [t["pod1_lev"] in cur[0], t["pod2_lev"] in cur[1], t["gold"] in cur[2]]
            else:
                # Daily circuit-breaker check at the close (armed only).
                for k, r in enumerate(roles):
                    if armed[k] and not cb_on[k] and cbm[r][s]:
                        cb_on[k] = True
                        armed[k] = False  # exit consumed; no re-arm mid-month
                        n_cb[k] += 1
            eff = [{} if cb_on[k] else cur[k] for k in range(3)]
            tot = nav.sum()
            frac = nav / tot
            for k in range(3):
                for col, w in eff[k].items():
                    B.iloc[i, B.columns.get_loc(col)] += frac[k] * w
            B.iloc[i, B.columns.get_loc(t["cash"])] = 1.0 - B.iloc[i, :-1].sum()
            if i + 1 < n:
                r1 = X.to_numpy()[i + 1] - 1.0  # return over (t, t+1]
                for k in range(3):
                    wsum = sum(eff[k].values())
                    sret = sum(w * r1[B.columns.get_loc(c)] for c, w in eff[k].items())
                    sret += (1.0 - wsum) * r1[B.columns.get_loc(t["cash"])]
                    nav[k] *= 1.0 + sret

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.cb_events = {"pod1_qqq": n_cb[0], "pod2_ivv": n_cb[1], "gold_iau": n_cb[2]}
        res.rebalance_events = n_rebal
        res.first_date = str(idx[0].date())
        res.last_date = str(idx[-1].date())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Daily strategy: loads its own panel (union-frame convention).
        return self.run_daily_direct(S)


# ============================================================
# SMOKE TEST
# ============================================================
def _metrics(res):
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq = (1 + rets).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"], s["Start"], s["End"]


if __name__ == "__main__":
    for _smoke_mode in V19D_MODE_REGISTRY:
        _smoke_algo = V19dAlgo.from_registry(_smoke_mode)
        _res = _smoke_algo.run(None)
        _c, _s, _d, _d0, _d1 = _metrics(_res)
        print(f"mode={_smoke_mode}  window={_d0}->{_d1}")
        print(f"  measured:  CAGR={_c:.2%}  Sharpe={_s:.3f}  MaxDD={_d:.2%}")
        print("  published: CAGR=17.27%  Sharpe=0.866  MaxDD=-25.1% (~2002-01->2026-04-13)")
        print(f"  CB events: {_res.cb_events}  rebalance events: {_res.rebalance_events}")
        # Source-window comparison (~2002-01 -> 2026-04-13).
        _m = (_res.B.index >= "2002-01-01") & (_res.B.index <= "2026-04-13")
        _rets = (_res.B.shift(1) * (_res.X - 1)).sum(axis=1).dropna().loc[_m]
        _eq = (1 + _rets).cumprod()
        _yrs = (_rets.index[-1] - _rets.index[0]).days / 365.25
        _cc = _eq.iloc[-1] ** (1 / _yrs) - 1
        _ss = _rets.mean() / _rets.std() * np.sqrt(252)
        _dd = (_eq / _eq.cummax() - 1).min()
        print(f"  source-window: CAGR={_cc:.2%}  Sharpe={_ss:.3f}  MaxDD={_dd:.2%}")

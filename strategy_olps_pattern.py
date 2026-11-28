#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Györfi pattern-matching OLPS: B^H / B^K / B^NN / semi-log / Markowitz-type / GV-type.

SOURCE:
  - L. Györfi, G. Lugosi, F. Udina, "Nonparametric kernel-based
    sequential investment strategies," Mathematical Finance 16(2),
    2006, pp. 337-357. Kernel-based log-optimal strategy (B^K):
    weight past periods by kernel K(||x_{t-w}^t - x_{i-w}^i||/h) and
    play the log-optimal portfolio on the weighted sample.
    Status (bk modes): RECONSTRUCTION FROM SURVEY FORMULAS (Li & Hoi,
    arXiv:1212.2129, Sec. 3.4). Gaussian kernel, bandwidth h per survey
    guidance; experts over (w, h) wealth-aggregated.
  - L. Györfi, G. Lugosi, F. Udina (2006), histogram variant (B^H):
    discretize market windows into histogram cells; play log-optimal
    on past periods falling in the current cell.
    Status (bh modes): RECONSTRUCTION FROM SURVEY FORMULAS.
  - L. Györfi, G. Lugosi, F. Udina, "Nonparametric nearest neighbor
    based empirical portfolio selection strategies," 2008. B^NN:
    nearest-neighbor windows by Euclidean distance on relatives.
    Status (bnn modes): RECONSTRUCTION FROM SURVEY FORMULAS.
  - L. Györfi et al., "Semi-log-optimal" (2007): replace log(b.x) with
    its second-order Taylor expansion (quadratic objective) for a
    closed-form-ish solve on the selected sample.
    Status (bsemi modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
  - G. Ottucsák, I. Vajda, "Nonparametric kernel-based Markowitz-type"
    (2007): mean-variance (Sharpe-like) objective on the selected
    sample instead of log-optimal.
    Status (bmark modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
  - L. Györfi, I. Vajda, "Nonparametric kernel-based GV-type" (2008):
    Gollinger-Vajda objective on the selected sample.
    Status (bgv modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
  - What was implemented: see MODE_PARAMS below (12 modes: 2 per
    algorithm, varying window w).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware
        — each day's X_d encodes the EXACT honest next-open daily return
        (overnight on the old portfolio + intraday on the new, minus
        gamma on turnover), so the runner's close-to-close recomputation
        (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
        Verified Nov 14 (Nov 11 data vintage): bh_w5 10.51%, bk_w5
        23.50%, bk_w10 23.50% CAGR; MaxDD −40.81% / −75.94% / −75.94%
        (max|dret| <= 3.3e-16, 0 bad days). Those 23.50% rows were the
        degenerate-kernel record (kernel underflow + solver stickiness);
        they are NOT the current figures. Combined trial Nov 15 2026
        (branch fecdfc73: #36 bandwidth + #100 fill-aware X + D11
        vertex guard; Nov 10 panels, 2015-01-02 → 2026-10-09): bh
        10.51% / 0.57 / −40.81% (both); bk_w5 40.08% / 0.85 / −67.49%,
        bk_w10 35.37% / 0.76 / −61.65%; bnn_w5 1.46% / 0.03 / −85.52%,
        bnn_w10 −6.83% / −0.13 / −82.15%; bsemi_w5 39.48% / 0.84 /
        −66.47%, bsemi_w10 35.57% / 0.77 / −62.62%; bmark_w5 39.70% /
        0.85 / −64.00%, bmark_w10 36.01% / 0.78 / −62.20%; bgv_w5
        34.04% / 0.68 / −71.21%, bgv_w10 31.83% / 0.65 / −70.36%.
        First run with a working kernel + un-stuck solver + honest X
        at once; the extreme CAGRs and −62%…−86% MaxDDs carry the
        skeptical read in WHERE TO FIND RESULTS — no independent
        baseline exists yet.
      * KERNEL WARNING — RESOLVED by #36 (Nov 14 2026, merged Nov 15):
        as of the Nov 11/14 runs the pattern-matching kernel was
        mathematically broken — wts.sum()==0 on 386/386 days, so bk
        was really "last 10 days, single-stock vertex (NFLX)" and bh
        a frozen equal-weight portfolio (0 matches ever); only 3
        distinct result vectors existed across the 12 modes and the
        mode CAGRs then (23.50% / 23.53%) were NOT meaningful. The
        dimension-scaled bandwidth h = sqrt(w*n) (#36) fixed the
        underflow, so the kernel now genuinely weights by similarity
        and the Nov 15 combined trial shows 11 distinct result
        vectors across the 12 modes (only bh_w5 == bh_w10). The
        23.50% figures must NOT be cited as strategy returns; the
        current figures are in the EXECUTION NOTE above.
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' NYSE(O)/NYSE(N)/TSE benchmark datasets.
      * Log-optimal sub-solves use softmax parameterization +
        L-BFGS-B warm-started (shared helper, same as
        strategy_olps_ftl.py); empty similarity set -> hold previous
        portfolio (as the papers do). D11 fix (Nov 2026, audit finding
        D11): after the warm solve, the result is compared against the
        best of {warm start, uniform, every single-asset vertex}; if a
        candidate beats it, the solver re-solves from the softened best
        candidate and from uniform (tight gtol) and returns the best
        portfolio by objective — so the returned portfolio is never
        worse than the best single stock on the sample. Previously a
        warm start at a vertex could stick there (zero-weight assets
        have a ~zero softmax gradient), returning a suboptimal vertex.
        Number-changing by design; on days the warm solve is already
        best the result is bit-identical.
      * B^H: histogram cells via per-asset quantile bins (n_bins=3) on
        the w-day window -- the papers' exact discretization is not
        reproduced; documented.
      * B^K: Gaussian kernel K(u)=exp(-u^2/2), bandwidth h = sqrt(w*n)
        (dimension-scaled; Nov 14 2026, issue #36). The old fixed h=0.1
        UNDERFLOWED on w*n ~ 2000-4000-dim standardized distances
        (median d2 ~ 3303 -> exp(-165150) == 0 on 386/386 sampled days),
        so the kernel weighted nothing and bk degenerated to log-optimal
        on the last 10 history rows, landing on a 100% single-stock
        vertex (NFLX). The dimension-scaled h puts the median kernel
        exponent at O(1), so the kernel genuinely weights by similarity.
        A NaN guard (wts.sum() <= 0 -> hold previous portfolio) rides
        with the bandwidth fix; alone it would freeze all 8 kernel
        modes at uniform (equal-weight).
      * B^NN: ell = max(10, sqrt(T)) nearest neighbors by Euclidean
        distance on flattened w-day relative windows.
      * B^NN: ell = max(10, sqrt(T)) nearest neighbors by Euclidean
        distance on flattened w-day relative windows.
      * Runtime (Nov 14 2026, issue #20 Decision 4 option (b)): the bh
        quantile bins and the std scaler are cached and refreshed every
        10 decision days instead of daily (same approach RELP uses for
        its eigenpairs). Backtest numbers bit-identical to the
        daily-refresh version per the Nov 14 2026 runner trial (all 12
        modes, full window 2015-01-02 -> 2026-10-09); bh_w5 401s ->
        105s, bh_w10 870s -> 171s on the 2015-2019 window.
      * Semi-log: quadratic surrogate of log; Markowitz-type:
        max mean - 0.5*lambda*var on selected sample (lambda=1);
        GV-type: power utility gamma=0.5 on selected sample.
      * Warmup 60 trading days (uniform hold) so similarity searches
        have history; papers do not specify a warmup.
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS. Survey headlines (cited, not verified):
    B^K/B^NN are among the strongest pattern-matching performers on
    the classic datasets.

ALGORITHM INTUITION:
  All six are "find days like today, optimize on what happened next."
  Each day they look back through history for w-day windows resembling
  the current one -- by histogram cell (B^H), kernel distance (B^K),
  nearest neighbors (B^NN) -- then take the log-optimal (or
  semi-log / Markowitz / GV) portfolio over the days FOLLOWING those
  similar windows. B^K soft-weights every past day by similarity;
  B^H and B^NN hard-select a subset. The semi-log variant swaps the
  log objective for a quadratic Taylor approximation (faster, more
  stable); Markowitz-type maximizes a mean-variance ratio; GV-type a
  power utility. Same pattern-matching engine, different objectives.

WHEN IT WORKS:
  Markets with repeating short-horizon structure -- the classic
  1962-2010 datasets where similar windows genuinely preceded similar
  next days. B^K's soft weighting degrades gracefully when similarity
  is weak.

WHEN IT DOESN'T:
  Regime-shifting or pattern-less markets -- spurious matches produce
  confident, wrong portfolios; empty/weak similarity sets leave the
  strategy frozen in yesterday's mix. The daily similarity search over
  ~400 stocks x thousands of days is the most expensive computation in
  the OLPS library (bh bins + std scaler now refreshed every 10 days,
  issue #20). See DRAWDOWN ANATOMY.

PAPER-UNIQUE ITEMS:
  - B^H: histogram-cell match on w-day windows, log-optimal on matches.
  - B^K: Gaussian kernel weights, bandwidth h = sqrt(w*n)
    (dimension-scaled, #36); log-optimal.
  - B^NN: ell nearest-neighbor windows, log-optimal on their next days.
  - Semi-log: 2nd-order Taylor of log(b.x) as the objective.
  - Markowitz-type: max mean - 0.5*var on the kernel-weighted sample.
  - GV-type: power utility (gamma=0.5) on the kernel-weighted sample.
  - w in {5, 10} per mode pair.

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  Pattern-matching drawdowns come in two flavors: (1) false-pattern
  episodes where high-similarity matches precede opposite moves --
  the optimizer concentrates on the "similar" sample and the error
  compounds; (2) frozen episodes where no good matches exist and the
  portfolio sits in a stale mix through a regime break. Specific
  dates/depths are in the results CSV.
  PRIOR LIMITATION (observed, Nov 11 2026 run, pre-#36 fix): the 8
  kernel modes' -75.94% MaxDD was measured under the degenerate
  kernel -- the log-optimal solve concentrating on a 100% single-stock
  vertex (see SOURCE). Those drawdown figures are the degenerate-kernel
  record, not the fixed kernel's behavior; post-fix numbers differ.
  Post-fix (Nov 15 2026 combined trial, #36 + #100 + D11): MaxDDs
  −61.65% (bk_w10) to −85.52% (bnn_w5) across the 12 modes; the
  kernel-family modes still draw down −62%…−72% despite the fix —
  the failure modes above (false patterns, frozen episodes) still
  apply, and the extreme CAGRs (31–40% on 8 modes) have no
  independent baseline yet: first run with all three fixes at once.
  Treat as provisional until the full-library rerun.

  KNOWN LIMITATION (measured Nov 14 2026, issue #20 evidence): the
  kernel is degenerate at this dimensionality. With h=0.1 on
  standardized distances of dimension w*n (~2000-4000), the median
  squared distance is ~3303, so exp(-d2/(2*h^2)) underflows to exactly
  0 and wts.sum()==0 on every bk-family day (386/386 decision days
  measured). The kernel weights nothing: argsort of an all-zero array
  returns the last 10 history rows, and the log-optimal solve lands on
  a 100% single-stock vertex (NFLX on all sampled days). Only 3
  distinct result vectors exist across the 12 modes (bh_w5 == bh_w10;
  the five w5 kernel-family modes identical to ~1e-7; same for w10).
  B^H never matches (0 matches on every day measured) and holds
  uniform forever. The bandwidth fix (h scaled to dimension,
  h = sqrt(w*n)) and the NaN guard are applied in #36 (Nov 14 2026).
  See WHERE TO FIND RESULTS for the evidence file.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_pattern.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_pattern_20261012.csv.
  - bmark_w5 pandas-3 reference (Nov 18 2026): 38.86% / 0.829 / -64.74%
    vs pandas-2 39.70% / 0.846 / -64.00%. Root cause (track F): real
    scipy-stack L-BFGS-B version sensitivity on a near-tie markowitz
    objective -- NOT a code bug, NOT data vintage, NOT a selection-input
    effect (selection bit-identical on all 2,946 select days; first flip
    2016-03-31, NFLX vertex vs 0.98/0.02 mix, objective gap 2.09e-07 --
    the pandas-3 answer is the marginally better optimum). No code
    change; expect ~38.86% in the post-merge re-run, not 39.70%.
  - bmark_w10 pandas-3 reference (Nov 19 2026): 36.04% / 0.784 / -62.09%
    vs pandas-2 36.01% / 0.783 / -62.20%. Root cause (control walk):
    NOT a solver-termination difference -- the solvers agree on identical
    inputs (2x2 cross-solve reproduces the other stack's answer to
    ~1e-10 on both flip days). The +0.03pp delta is warm-start chaining
    of accumulated 1-ULP stack noise, amplified at a near-tie markowitz
    solve (first material flip 2022-03-15, AMD/NVDA/GME mix, objective
    gap 1.2e-09; max weight diff 0.017 on 2022-03-21, objective gap
    2.2e-07; no vertex flip, no argmax change; selection identical --
    k identical on all 2,960 days, X_sel bit-identical on both captured
    flip days, wts_sum agrees to 4.5e-13). No code change; expect
    ~36.04% in the post-merge re-run, not 36.01%.
  - Issue #20 Decision 4 evidence (kernel-underflow finding + refresh
    benchmark): ~/workspace/goals/dev-team-inspection-feedback-fixes/
    hidden_files/olps_pattern_options_2026-11-14.md.
  - Issue #36 kernel fix (Nov 14 2026): dimension-scaled bandwidth
    h = sqrt(w*n) + NaN guard; pre-fix Nov 11 run numbers are the
    degenerate-kernel record (only 3 distinct result vectors across
    12 modes).
  - Combined re-validation trial (Nov 15 2026, branch fecdfc73):
    #36 bandwidth + #100 fill-aware X + D11 vertex guard, 12/12
    modes, Nov 10 panels; per-mode figures in SOURCE above and in
    docs/specs/strategy_olps_pattern.md §9. Skeptical read: first
    run with all three fixes at once — no independent baseline;
    CAGRs 31–40% with MaxDDs −62%…−86% are provisional until the
    full-library rerun.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult
from utils import simplex_proj

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["_ohlcv.parquet"],
    "csv": [],
}


GAMMA = 0.0002  # default transaction cost rate (2bps)
WARMUP = 60  # uniform-hold days before trading (similarity needs history)
REFRESH_EVERY = 10  # Decision 4 option (b), issue #20 (Nov 14 2026):
# refresh the bh quantile bins + the std scaler every 10 decision days
# instead of daily (same approach RELP uses for its eigenpairs, every
# 5 days). Numbers bit-identical per the Nov 14 2026 runner trial.


# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "bh_w5": dict(algo="bh", w=5, label="Histogram log-optimal B^H (w=5)"),
    "bh_w10": dict(algo="bh", w=10, label="Histogram log-optimal B^H (w=10)"),
    "bk_w5": dict(algo="bk", w=5, label="Kernel log-optimal B^K (w=5)"),
    "bk_w10": dict(algo="bk", w=10, label="Kernel log-optimal B^K (w=10)"),
    "bnn_w5": dict(algo="bnn", w=5, label="Nearest-neighbor B^NN (w=5)"),
    "bnn_w10": dict(algo="bnn", w=10, label="Nearest-neighbor B^NN (w=10)"),
    "bsemi_w5": dict(algo="bsemi", w=5, label="Kernel semi-log-optimal (w=5)"),
    "bsemi_w10": dict(algo="bsemi", w=10, label="Kernel semi-log-optimal (w=10)"),
    "bmark_w5": dict(algo="bmark", w=5, label="Kernel Markowitz-type (w=5)"),
    "bmark_w10": dict(algo="bmark", w=10, label="Kernel Markowitz-type (w=10)"),
    "bgv_w5": dict(algo="bgv", w=5, label="Kernel GV-type (w=5)"),
    "bgv_w10": dict(algo="bgv", w=10, label="Kernel GV-type (w=10)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSPattern",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "OLPSPattern": [
        "bh_w5",
        "bh_w10",
        "bk_w5",
        "bk_w10",
        "bnn_w5",
        "bnn_w10",
        "bsemi_w5",
        "bsemi_w10",
        "bmark_w5",
        "bmark_w10",
        "bgv_w5",
        "bgv_w10",
    ],
}


# ============================================================
# Objective solvers on a selected (weighted) sample
# ============================================================
def _sample_objective(X_sel, wts, objective, b):
    """Objective value (to MAXIMIZE) of portfolio b on the selected sample.

    Mirrors the objective inside _minimize_softmax; used by the D11
    vertex guard to compare candidate portfolios on a common scale.
    """
    wts = np.asarray(wts, dtype=float)
    wts = wts / wts.sum() if wts.sum() > 0 else np.full(len(wts), 1.0 / len(wts))
    Bx = np.maximum(b @ X_sel, 1e-12)
    if objective == "log":
        return float(np.dot(wts, np.log(Bx)))
    if objective == "semilog":
        u = Bx - 1.0
        return float(np.dot(wts, u - 0.5 * u * u))
    if objective == "markowitz":
        mean = float(np.dot(wts, Bx))
        diff = Bx - mean
        return float(mean - 0.5 * np.dot(wts, diff * diff))
    if objective == "gv":
        return float(np.dot(wts, 2.0 * (np.sqrt(Bx) - 1.0)))
    raise ValueError(objective)


def _best_candidate(X_sel, wts, objective, b0):
    """Best of {warm start, uniform, every single-asset vertex} by objective.

    Vertices are feasible portfolios, so the true optimum on the sample is
    never worse than the best vertex. A solver result below the best vertex
    is therefore solver failure, not a property of the sample (D11).
    """
    n = X_sel.shape[0]
    wts = np.asarray(wts, dtype=float)
    wts = wts / wts.sum() if wts.sum() > 0 else np.full(len(wts), 1.0 / len(wts))
    Xc = np.maximum(X_sel, 1e-12)
    if objective == "log":
        vert_obj = np.log(Xc) @ wts
    elif objective == "semilog":
        u = Xc - 1.0
        vert_obj = (u - 0.5 * u * u) @ wts
    elif objective == "markowitz":
        means = Xc @ wts
        diff = Xc - means[:, None]
        vert_obj = means - 0.5 * np.einsum("ij,ij,j->i", diff, diff, wts)
    elif objective == "gv":
        vert_obj = (2.0 * (np.sqrt(Xc) - 1.0)) @ wts
    else:
        raise ValueError(objective)
    best_i = int(np.argmax(vert_obj))
    best_b = np.zeros(n)
    best_b[best_i] = 1.0
    best_obj = float(vert_obj[best_i])
    for cand in (np.asarray(b0, dtype=float), np.full(n, 1.0 / n)):
        obj = _sample_objective(X_sel, wts, objective, cand)
        if obj > best_obj:
            best_b, best_obj = cand, obj
    return best_b, best_obj


def _minimize_softmax(X_sel, wts, objective, b_start, maxiter=150, gtol=None):
    """One L-BFGS-B run in softmax coordinates from b_start.

    Returns the simplex-projected portfolio, or None if the optimizer
    fails / returns a non-finite portfolio. Callers decide the fallback.
    """
    z0 = np.log(np.maximum(b_start, 1e-12))
    z0 -= z0.max()

    def _obj(z, jac=True):
        zc = z - z.max()
        e = np.exp(zc)
        b = e / e.sum()
        Bx = b @ X_sel  # (k,)
        Bx = np.maximum(Bx, 1e-12)
        if objective == "log":
            vals = np.log(Bx)
            d_vals = 1.0 / Bx
        elif objective == "semilog":
            # 2nd-order Taylor of log around 1: (u-1) - (u-1)^2/2
            u = Bx - 1.0
            vals = u - 0.5 * u * u
            d_vals = 1.0 - u
        elif objective == "markowitz":
            # mean - 0.5*var of portfolio relatives on the sample
            vals = None
            d_vals = None
        elif objective == "gv":
            # power utility (1 - Bx^(1-gamma))/(gamma-1)... use CRRA gamma=0.5
            # U = (Bx^(1-g) - 1)/(1-g), g=0.5 -> 2*(sqrt(Bx)-1)
            vals = 2.0 * (np.sqrt(Bx) - 1.0)
            d_vals = 1.0 / np.sqrt(Bx)
        else:
            raise ValueError(objective)

        if objective == "markowitz":
            mean = np.dot(wts, Bx)
            diff = Bx - mean
            obj = mean - 0.5 * np.dot(wts, diff * diff)
            # d obj / d Bx_j = w_j*(1 - (Bx_j - mean))
            d_obj_dBx = wts * (1.0 - diff)
        else:
            obj = np.dot(wts, vals)
            d_obj_dBx = wts * d_vals
        # chain rule: dBx_j/db_i = X_sel[i,j]; then softmax jacobian
        dL_db = (X_sel * d_obj_dBx).sum(axis=1)  # (n,)
        grad = b * (dL_db - np.dot(dL_db, b))
        return -obj, -grad

    try:
        options = {"maxiter": maxiter, "ftol": 1e-9}
        if gtol is not None:
            options["gtol"] = gtol
        res = minimize(_obj, z0, jac=True, method="L-BFGS-B", options=options)
        zc = res.x - res.x.max()
        e = np.exp(zc)
        b = e / e.sum()
        if np.all(np.isfinite(b)) and (b >= 0).all():
            return simplex_proj(b)
    except Exception:
        pass
    return None


def _solve_sample(X_sel, wts, objective="log", b0=None, maxiter=150):
    """Optimize the portfolio on a selected sample of relatives.

    X_sel: (n, k) price relatives of the selected next-days.
    wts: (k,) non-negative weights (kernel weights or uniform).
    objective: log | semilog | markowitz | gv.

    D11 vertex guard: the warm-started softmax solve can stick at
    yesterday's vertex — a zero-weight asset has z = log(1e-12) and a
    softmax gradient proportional to its ~0 weight, so L-BFGS-B sees a
    ~zero projected gradient and stops at the (suboptimal) warm vertex.
    After the warm solve we therefore compare against the best of
    {warm start, uniform, every single-asset vertex}; if any candidate
    beats the solve, we re-solve from the softened best candidate and
    from uniform (tight gtol) and return the best portfolio by
    objective. The returned portfolio is never worse than the best
    single stock on the sample. On days where the warm solve is already
    best, the result is bit-identical to the pre-fix solve.
    """
    n = X_sel.shape[0]
    if b0 is None:
        b0 = np.full(n, 1.0 / n)
    wts = np.asarray(wts, dtype=float)
    wts = wts / wts.sum() if wts.sum() > 0 else np.full(len(wts), 1.0 / len(wts))

    b_warm = _minimize_softmax(X_sel, wts, objective, b0, maxiter=maxiter)
    if b_warm is None:
        print("  [olps_pattern] optimizer failed; falling back to 1/n")
        return np.full(n, 1.0 / n)
    obj_warm = _sample_objective(X_sel, wts, objective, b_warm)
    best_b, best_obj = _best_candidate(X_sel, wts, objective, b0)
    if best_obj <= obj_warm + 1e-12:
        return b_warm
    # Warm start stuck at a suboptimal vertex: re-solve from the softened
    # best candidate (mixing in uniform keeps zero-weight assets at a live
    # gradient) and from uniform, with a tight projected-gradient
    # tolerance, and keep the best portfolio by objective.
    uni = np.full(n, 1.0 / n)
    cands = [b_warm, best_b]
    for start in (0.9 * best_b + 0.1 * uni, uni):
        b2 = _minimize_softmax(X_sel, wts, objective, start, maxiter=300, gtol=1e-12)
        if b2 is not None:
            cands.append(b2)
    return simplex_proj(max(cands, key=lambda b: _sample_objective(X_sel, wts, objective, b)))


# ============================================================
# Pattern-matching state
# ============================================================
class _PatternState:
    """Shared pattern-matching engine; objective selects the variant."""

    def __init__(self, n, w=5, algo="bk", h=None, n_bins=3):
        self.n = n
        self.w = w
        self.algo = algo
        # #36 (Nov 14 2026): dimension-scaled bandwidth. h=None (default)
        # means h = sqrt(w*n), the dimension of the flattened window
        # vectors. The old fixed h=0.1 underflowed on w*n ~ 2000-4000-dim
        # standardized distances (median d2 ~ 3303 -> exp(-165150) == 0
        # on 386/386 sampled days), so the kernel weighted nothing and
        # bk degenerated to log-optimal on the last 10 history rows.
        # h = sqrt(w*n) puts the median kernel exponent at O(1), so the
        # kernel genuinely weights by similarity. An explicit h is still
        # accepted (experiments only).
        self.h = float(h) if h is not None else float(np.sqrt(w * n))
        self.n_bins = n_bins
        self.windows = []  # past flattened w-day relative windows
        # Perf: windows are also kept in a preallocated (capacity, w*n)
        # array so _select() takes a view instead of rebuilding a
        # (T_hist, w*n) array from the list every day (O(T^2) copying).
        self._W = None
        self._T = 0
        self.nexts = []  # next-day relatives following each window
        self.b = np.full(n, 1.0 / n)
        self._buf = []  # recent relatives to build the current window
        # Perf (#20, Decision 4 option (b)): cached bh quantile bins +
        # std scaler, refreshed every REFRESH_EVERY decision days.
        self._n_select = 0  # decision days (selection actually attempted)
        self._qs = None  # (2, w*n) bh tercile cut points
        self._std = None  # (w*n,) per-coordinate std + 1e-8

    def _current_window(self):
        return np.array(self._buf[-self.w :]).reshape(-1)

    def _select(self):
        """Return (X_sel (n,k), wts (k,)) of selected next-day relatives."""
        if len(self.windows) < 10:
            return None, None
        W = self._W[: self._T]  # (T_hist, w*n), view
        cur = self._current_window()
        self._n_select += 1  # decision days (selection actually attempted)
        if self.algo == "bh":
            # Histogram cells: per-coordinate quantile bins of history.
            # Perf (#20, Decision 4 option (b)): the bins are refreshed
            # every REFRESH_EVERY decision days instead of daily (same
            # approach RELP uses for its eigenpairs). Stale bins change
            # nothing here -- bh matches ~never (see docstring).
            if self._qs is None or (self._n_select - 1) % REFRESH_EVERY == 0:
                self._qs = np.quantile(W, [1 / 3, 2 / 3], axis=0)
            qs = self._qs

            def _cell(v):
                return (v > qs[0]).astype(int) + (v > qs[1]).astype(int)

            cur_c = _cell(cur)
            # vectorized row-wise equality (same result as the old
            # per-row np.array_equal loop)
            mask = (_cell(W) == cur_c).all(axis=1)
            idx = np.nonzero(mask)[0]
            if len(idx) < 5:
                return None, None
            return np.column_stack([self.nexts[i] for i in idx]), np.ones(len(idx))
        # standardized Euclidean distances
        # Perf (#20, Decision 4 option (b)): the std scaler is refreshed
        # every REFRESH_EVERY decision days instead of daily (see above).
        if self._std is None or (self._n_select - 1) % REFRESH_EVERY == 0:
            self._std = W.std(axis=0) + 1e-8
        std = self._std
        Wn = W / std
        curn = cur / std
        d2 = ((Wn - curn) ** 2).sum(axis=1)
        if self.algo in ("bk", "bsemi", "bmark", "bgv"):
            wts = np.exp(-d2 / (2 * self.h**2))
            if not np.all(np.isfinite(wts)) or wts.sum() <= 0:
                # NaN guard (#36): no usable similarity mass -> hold the
                # previous portfolio (same as an empty selection). Rides
                # with the dimension-scaled bandwidth only; on the old
                # h=0.1 the kernel underflowed to all-zero every day, so
                # this guard alone would freeze all 8 kernel modes at
                # uniform. The finite check matters: a NaN weight makes
                # wts.sum() NaN, which `<= 0` alone would not catch.
                return None, None
            # keep the top-mass contributors for speed
            order = np.argsort(-wts)
            cum = np.cumsum(wts[order]) / wts.sum()
            k = max(10, int(np.searchsorted(cum, 0.95)) + 1)
            idx = order[:k]
            return (np.column_stack([self.nexts[i] for i in idx]), wts[idx])
        if self.algo == "bnn":
            ell = max(10, int(np.sqrt(len(W))))
            idx = np.argsort(d2)[:ell]
            return (np.column_stack([self.nexts[i] for i in idx]), np.ones(len(idx)))
        raise ValueError(self.algo)

    def step(self, x):
        # x = today's close-to-close relatives; update buffers first so the
        # window ending today becomes searchable for TOMORROW's decision.
        # (The portfolio for tomorrow is chosen from history strictly
        # before today -- no lookahead.)
        self._buf.append(x.copy())
        if len(self._buf) > self.w + 1:
            self._buf.pop(0)
        if len(self._buf) == self.w + 1:
            # window = relatives of days [t-w, t-1], next = x (day t)
            win = np.array(self._buf[:-1]).reshape(-1)
            self.windows.append(win)
            if self._W is None or self._T == self._W.shape[0]:
                cap = max(256, 2 * self._T)
                newW = np.empty((cap, win.size), dtype=win.dtype)
                if self._T:
                    newW[: self._T] = self._W[: self._T]
                self._W = newW
            self._W[self._T] = win
            self._T += 1
            self.nexts.append(x.copy())

        X_sel, wts = self._select()
        if X_sel is not None:
            obj = {"bk": "log", "bh": "log", "bnn": "log", "bsemi": "semilog", "bmark": "markowitz", "bgv": "gv"}[
                self.algo
            ]
            self.b = _solve_sample(X_sel, wts, objective=obj, b0=self.b)
        return self.b


# ============================================================
# Algo
# ============================================================
class OLPSPattern(Algo):
    """Györfi pattern-matching OLPS family with next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel. Source scan finds only junk strings
        # (e.g. "RELP", "LA") that are all-NaN in the shared panel, so the
        # PIT SPY injection never fires -> "insufficient data (0 tickers)".
        return ["SPY"]

    PRICE_TYPE = "absolute"

    def __init__(self, mode="bk_w5", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.w = p["w"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="bk_w5", **kwargs):
        cfg = MODE_REGISTRY.get(mode, {})
        kw = dict(kwargs)
        kw.setdefault("index", cfg.get("tickers", {}).get("universe", "sp500"))
        return cls(mode=mode, **kw)

    # -- data ------------------------------------------------------------
    def _load_ohlcv(self):
        from data.ensure_cache import ensure_cache

        name = f"{self.index}_ohlcv.parquet"
        path = ensure_cache(name)
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
        df = pd.read_parquet(path)
        return df["Open"], df["Close"]

    def _universe(self, closes, opens):
        """PIT index members at the first date, intersected with tickers
        having complete open AND close history."""
        start = closes.index[0].date().isoformat()
        members = members_on(self.index, start)
        if not members:
            members = members_on(self.index, "1996-01-01")
        avail = [t for t in members if t in closes.columns and t in opens.columns]
        sub_c = closes.loc[:, avail]
        sub_o = opens.loc[:, avail]
        return [t for t in avail if sub_c[t].notna().all() and sub_o[t].notna().all()]

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule), same structure as
        strategy_olps_extended.py."""
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T
        X = P[:, 1:] / P[:, :-1]  # X[:,d] = close_{d+1}/close_d

        state = _PatternState(n, w=self.w, algo=self.algo_kind)
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        # Warmup: observe, hold uniform.
        for d in range(1, min(WARMUP + 1, n_days)):
            state.step(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(WARMUP, n_days - 1):
            b_next = state.b.copy()

            # Overnight t -> t+1 on the old portfolio.
            o_rel = O[:, t + 1] / P[:, t]
            on_rets[t + 1] = np.dot(b_hat, o_rel)
            # Trade at the open from the drifted portfolio.
            b_open = self._drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            # Intraday t+1 on the new weights.
            c_rel = P[:, t + 1] / O[:, t + 1]
            id_rets[t + 1] = np.dot(b_next, c_rel)
            b_hat = self._drift(c_rel, b_next)

            # Observe day t+1's close-to-close move for tomorrow's decision.
            state.step(X[:, t])

            B_d.iloc[t, :] = b_next

        B_d = B_d.ffill().fillna(1.0 / n)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth
        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after the signal close t (overnight gap belongs to the OLD
        # portfolio, the new weights earn intraday only, minus gamma on
        # turnover). The runner always computes (B.shift(1)*(X-1)) with
        # X as close-to-close, which (a) credits the new weights with
        # the overnight gap they never earned, and (b) misses the
        # overnight/intraday compounding split. Instead, encode the
        # EXACT honest daily return R[d] uniformly into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        # B_d is always simplex here (uniform warmup, simplex b_next),
        # so w_sum == 1 and no trade-to-cash delay is needed — the
        # zero-weight case below is a guard only.
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in px.index:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = rets_net.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 so the runner records 0, but the honest return is
                # non-zero. Cannot be encoded with zero weights; the
                # runner will miss it. (Guard only — B_d is simplex.)
                n_cash_mismatch += 1

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        if opens is None:
            opens, closes = self._load_ohlcv()
            res = self._run_open(closes, opens)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSPattern.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit test: state runs on synthetic data without NaNs.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 120
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    for _algo in ("bh", "bk", "bnn", "bsemi", "bmark", "bgv"):
        _s = _PatternState(_n, w=5, algo=_algo)
        for _t in range(_T):
            _b = _s.step(_X[_t])
        assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8, _algo
        print(f"{_algo}: OK, weights sum={_b.sum():.6f}")
    # D11 regression: warm start at a suboptimal vertex must not stick.
    # Asset 1 is the best single stock on the sample; asset 0 is second.
    _rng2 = np.random.default_rng(0)
    _Xs = np.ones((5, 40))
    _Xs[0, :] = 1.0023
    _Xs[1, :] = 1.0025
    _Xs[2, :] = 1.0005
    _Xs[3, :] = 0.9998
    _Xs[4, :] = 1.0001
    _Xs += _rng2.normal(0, 1e-5, _Xs.shape)
    _Xs = np.clip(_Xs, 0.99, 1.01)
    _wts = np.ones(40)
    _b_warm = np.zeros(5)
    _b_warm[0] = 1.0  # yesterday's portfolio: 100% asset 0
    for _obj in ("log", "semilog", "markowitz", "gv"):
        _b = _solve_sample(_Xs, _wts, objective=_obj, b0=_b_warm)
        _got = _sample_objective(_Xs, _wts, _obj, _b)
        _best_v = max(_sample_objective(_Xs, _wts, _obj, np.eye(5)[i]) for i in range(5))
        assert _got >= _best_v - 1e-12, f"D11 {_obj}: {_got} < best vertex {_best_v}"
        print(f"D11 {_obj}: OK, obj={_got:.6f} >= best vertex {_best_v:.6f}")
    print("pattern unit tests passed")

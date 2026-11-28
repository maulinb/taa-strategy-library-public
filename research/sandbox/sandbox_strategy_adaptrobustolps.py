#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Man Yiu Tsang (Lehigh), Tony Sit (CUHK), Hoi Ying Wong (CUHK),
    "Adaptive Robust Online Portfolio Selection," European Journal of
    Operational Research 321(1), 214-230, 2025.
    DOI: 10.1016/j.ejor.2024.09.002.
  - Full text obtained (NOT paywalled in preprint form): arXiv:2206.01064
    [q-fin.PM], v1, 2 Jun 2022, 48 pp. PDF saved per the paper-saving rule:
    docs/literature/arxiv-2206_01064_strategy_adaptrobustolps.pdf
    (downloaded 2026-10-20 from https://arxiv.org/pdf/2206.01064).
    RePEc abstract page: http://ideas.repec.org/a/eee/ejores/v321y2025i1p214-230.html
    (author names verified there: Tsang, Man Yiu / Sit, Tony / Wong, Hoi
    Ying -- the brief's "Edward Tsang" guess was wrong).
  - Replication status: LABELED RECONSTRUCTION from the full arXiv text
    (equations + Appendix C pseudocode; no author code exists). This
    sandbox is a paper-faithful re-implementation on the paper's OWN
    SP500-21 test bed, built because the library already contains this
    paper as strategy_olps_relp.py (root) -- but that implementation
    deviates on universe (PIT S&P 500, ~397 names), gamma (0.0002 vs the
    paper's headline 0.002), kappa grid (7 vs 31), covariance window
    (252d vs m+1) and rank (30-PC approximation), and its library numbers
    are deeply negative (-8.09% / -18.67% CAGR per the paper map). This
    build closes those gaps so the paper's SP500-21 claims can be checked
    on the paper's own settings. It is a VALIDATION DUPLICATE of
    strategy_olps_relp.py, not a new library strategy; do not promote
    without Maulin's explicit direction.
  - What was implemented, equation by equation:
      * Predictor (paper Eq. 2, W=5): OLMAR moving-average-reversion
        price-relative prediction x~_t = mean(last 5 closes) / last close.
      * Robust base model (paper Eq. 8, Thm. 5): maximize over b >= 0
            b'x~ - lam*||b^_{t-1} - b||_1 - kap*||U b||_2
            s.t. sum(b) + gam*||b^_{t-1} - b||_1 <= 1,
        where U is the (upper) Cholesky factor of the sample covariance
        Sigma of the most recent m+1 price relatives (paper Sec. 3.3;
        here m=50 so the window is 51 relatives -- paper-exact), gam is
        the proportional transaction-cost rate, lam = 10*gam (paper
        Sec. 5.2.1). Solved as an SOCP via cvxpy/CLARABEL (paper: MATLAB
        coneprog). Theorem-5 hold rule: if max(x~) <= kap*sigma + lam
        (sigma = sqrt(sum of diag(Sigma))), hold b^_{t-1} (Remark 2).
      * Expert panel: 31 kappa values log-spaced in [0.1, 10] (paper
        Sec. 5.2.1, exact count and range), each expert running Eq. (8)
        daily with fixed kappa, wealth updated close-to-close with the
        balance-equation cost factor w ~= 1/(1 + gam*||b^ - b||_1)
        (paper Eq. 1, first-order form; see D4).
      * adaptrobust_top5: Algorithm 3 / top-K scheme on kappa, K=5 --
        the tracking portfolio solves Eq. (8) each day with
        kappa_{t-1} = GEOMETRIC mean of the top-5 experts' kappa by
        cumulative wealth (Remark 5: geometric because the grid is
        log-scaled).
      * adaptrobust_sb: Algorithm 2 (selection-of-the-best) applied to
        kappa (paper Sec. 4.1: the SB scheme "could also be applied on
        kappa"; Sec. 5.2.1 scheme (b)) -- hold the selected expert's
        portfolio; switch only when another expert's trailing-W=5 mean
        wealth exceeds the incumbent's by max(delta=0, 1.96*sigma-hat).
      * adaptrobust_kappa0: CONTROL -- the same Eq. (8) machine with
        kappa fixed at 0 (robustness radius zero: no ellipsoidal penalty,
        only the L1 turnover brake). This is the non-robust variant the
        brief required, isolating what the robust term + adaptation add.
  - Deviations (all labeled):
    (D1) JOURNAL vs PREPRINT: we implement the arXiv v1 (2022) text; the
         EJOR (2025) version may differ in copy-editing/details we cannot
         see behind the paywall. All section/equation numbers above are
         the arXiv's.
    (D2) ADAP-1/ADAP-2 NAMING AMBIGUITY (inferred, biggest fidelity
         gap): Sec. 5.2.1 denotes the kappa-only schemes "RELP Adap
         (Top 5)" and "RELP Adap (SB)" with lam = 10 gam fixed, but the
         later fully-adaptive paragraph defines RELP-Adap-1 = SB on BOTH
         kappa and lambda, RELP-Adap-2 = SB on lambda + top-5 on kappa,
         and Tables 6-9 are headed Adap-1/Adap-2. Which definition
         generated the tables is not stated unambiguously. We implement
         the Sec. 5.2.1 kappa-only schemes (the same reading the library's
         strategy_olps_relp.py took), so our numbers are comparable to
         the library's; if the tables are the fully-adaptive versions,
         part of any gap to Table 9 is this definition, not the solver.
    (D3) Execution: next-OPEN for the tracking portfolio (Maulin's family
         rule: signal at close t, trade at open t+1; overnight return on
         drifted weights, then intraday open->close on new weights).
         The paper executes close-to-close. Expert ranking stays
         close-to-close, exactly as in strategy_olps_relp.py.
    (D4) Expert wealth uses w ~= 1/(1 + gam*||.||_1) instead of solving
         the Eq. (1) balance equation exactly. The final next-open
         backtest charges gam * turnover with turnover = ||.||_1 / 2
         (the library's convention in strategy_olps_relp.py), i.e. an
         effective cost of gam/2 per unit L1 -- if anything this
         FLATTERS our CWs vs the paper's accounting, which makes the
         shortfall to Table 9 more, not less, significant.
    (D5) Universe mapping: the paper's SP500-21 list (Appendix D, Table
         D.1) uses FB and GOOG-L; the repo panel carries them as META and
         GOOGL (same securities, renamed). All 50 paper tickers are
         present with complete Open+Close history 2016-01-04 ->
         2021-08-30 (1,425 trading days; the paper reports 1,424 --
         a one-day calendar/counting difference in their collected data).
    (D6) Covariance jitter: if the 51-relative sample covariance is not
         numerically PD, we fall back to its eigendecomposition square
         root (equivalent U up to rotation; ||U b||_2 identical). The
         paper assumes PD from the m+1 construction (Remark 3).
    (D7) Warmup: uniform hold for the first 52 days (51 relatives + the
         predictor's first close), following Algorithm 3 steps 3/5
         (hold b^_{t-1} for t = 2..m+1); the paper's initial portfolio is
         uniform (Framework 1).
    (D8) Sharpe: we report the annualized Sharpe (daily mean/std *
         sqrt(252), risk-free 0). The paper reports DAILY Sharpe with a
         4% annual risk-free rate (Appendix E.1); our daily Sharpe
         (annualized / sqrt(252)) is printed in WHERE TO FIND RESULTS
         next to the paper's for direct comparison.
  - Validation: the paper's SP500-21 claims at gam = 0.2% (Table 9) are
    RELP-Adap-1 cumulative wealth 8.6093 / daily Sharpe 0.0605 and
    RELP-Adap-2 cumulative wealth 6.9099 / daily Sharpe 0.0563, vs
    UBAH (market) 3.7260 / 0.0668. Our UBAH on the repo panel over the
    same window is CW 3.7336 (paper 3.7260, +0.2%) -- the test bed is
    aligned. Our adaptive modes (WHERE TO FIND RESULTS): CW 3.04 /
    3.70, daily rf4 Sharpe 0.0408 / 0.0483. VERDICT: the mechanism
    replicates directionally (both adaptive modes beat the kappa=0
    control CW 2.39; turnover 12-14%/day inside the paper's 5-16%
    range; Sharpe same order of magnitude) but the headline cumulative
    wealth does NOT replicate -- we match UBAH, we do not double it,
    and our MaxDD (-51%) is far worse than the market's (-30%). The
    Adap-1/Adap-2 definition ambiguity (D2) is the largest identified
    candidate cause, followed by next-open execution (D3).

ALGORITHM INTUITION:
  "Robust OLMAR with a turnover brake and an autopilot for the risk
  dial." Each day the predictor says which stocks look cheap versus
  their own 5-day moving average (mean reversion). Betting everything on
  that point prediction collapses to a single stock and trusts a noisy
  forecast completely, so the forecast is wrapped in an ellipsoidal
  uncertainty set shaped by the recent sample covariance: maximize the
  WORST-CASE return inside the ellipsoid. That worst case is exactly
  prediction minus kappa * portfolio volatility, so kappa is a
  risk-aversion dial and the optimum diversifies. An L1 penalty on the
  weight change (lambda = 10 gamma) brakes turnover so the daily
  rebalance does not pay the 0.2% cost away. Because no single kappa is
  right in both a grinding bear and a melt-up, 31 fixed-kappa experts
  run in parallel and their realized wealth steers the dial: top-5
  geometric averaging (smooth, always blending the currently-winning
  risk attitudes) or selection-of-the-best (sticky, switching only on
  statistically clear evidence). Uptrend: low-kappa experts win and the
  dial loosens; downtrend: high-kappa experts win and it tightens.

WHEN IT WORKS:
  Mean-reverting single-stock behavior around short moving averages,
  with regime changes in the right amount of robustness -- the paper's
  showcase is MSCI through the 2008 crisis (protection) and SP500-21
  through the 2020 rebound (capture) [observed by source]. High-turnover
  settings where strategies ignoring transaction costs (OLMAR, RMR in
  the paper's tests, average turnover > 60%) collapse once costs are
  charged, while RELP's turnover stays 5-16% [observed by source].

WHEN IT DOESN'T:
  Sustained momentum regimes: the 5-day mean-reversion predictor is
  systematically wrong, buys dips that keep dipping, and the turnover
  brake only slows the loss -- the library's PIT S&P 500 run of this
  same paper (strategy_olps_relp.py) lost -8% to -19% CAGR over
  2015-2026 [observed by us, library run]. Trendless chop with no
  expert separation (the paper's DJIA set): the SB scheme switches
  rapidly, pays costs, and both adaptive modes finish BELOW buy-and-hold
  (paper Table 6: cumulative wealth 0.6268 / 0.7372 vs UBAH 0.7628)
  [observed by source]. Very high kappa in a long bull market forgoes
  the uptrend (paper's NYSE-N sensitivity, Appendix E.2).

PAPER-UNIQUE ITEMS:
  - Ellipsoidal uncertainty set with the SAMPLE COVARIANCE as its shape
    (Eq. 7) -- second-order information; the robust term is exactly
    kappa * sqrt(b' Sigma b) (Prop. 3), not a box/interval bound.
  - Transaction-cost-adjusted return INSIDE the objective (the wb term
    of Eq. 3/6), with the balance-equation constraint carried into the
    SOCP (Eq. 8) -- not merely an ex-post cost deduction.
  - Adaptive parameter selection itself (Sec. 4, Algorithms 2-3):
    selection-of-the-best with a 1.96 sigma confidence band plus an
    indifference zone delta, and top-K GEOMETRIC averaging for a
    log-scaled parameter -- no a priori calibration from benchmark data.
  - Parameter scales: kappa in [0.1, 10] (31 log values), lambda = 10
    gamma, lambda search range gamma..100 gamma (Remark 4), covariance
    from the most recent m+1 relatives so Sigma is PD by construction.

DRAWDOWN ANATOMY:
  (From OUR run on SP500-21, daily equity_net curves, 2026-10-20.)
  - COVID waterfall [observed by us]: all three modes peak 2020-02-05
    and trough 2020-03-18 at MaxDD -51.34% (top5), -51.37% (sb),
    -49.49% (kappa0 control) -- vs -29.79% for UBAH over the full
    sample. In the crash window itself (2020-02-19 -> 2020-03-23) the
    modes lost -41.21% / -41.82% / -37.60%. Mechanism: the predictor
    keeps buying what just fell, positions are concentrated enough
    that diversification does NOT make the hit index-like, and the
    adaptive dial tightens only after expert wealth separates -- the
    first leg down is taken at the calm-regime kappa. The paper's
    "protects against market downtrend" claim does NOT hold in our
    run. The 2020 rebound was captured (+85.55% top5 / +115.71% sb /
    +81.22% control, 2020-03-23 -> 2020-12-31), but from a much
    deeper hole than the market's.
  - 2018 Q4 selloff [observed by us]: surprisingly mild -- only
    -4.49% (top5) / -3.63% (sb) / -6.51% (control) over
    2018-10-01 -> 2018-12-24 while the market fell ~-20%: here the
    high-kappa experts and the turnover brake did protect, the one
    episode matching the paper's narrative.
  - Lesson [inferred]: protection is episode-dependent, not
    structural: the same concentration that muted 2018Q4 amplified
    COVID. A -51% MaxDD on a 50-stock large-cap universe means the
    SOCP's diversified-looking optimum is in practice a concentrated
    mean-reversion bet. (The paper publishes no MaxDD for SP500-21,
    only Calmar ratios for the benchmark sets, so no source-side
    MaxDD comparison is possible.)

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_adaptrobustolps.py
    (this file). Library sibling: strategy_olps_relp.py + spec
    docs/specs/strategy_olps_relp.md + paper-map row 954.
  - Paper PDF: docs/literature/arxiv-2206_01064_strategy_adaptrobustolps.pdf
    (arXiv:2206.01064, 48 pp). Download attempts/results are recorded in
    this docstring's SOURCE (the literature DOWNLOAD_LOG.md is owned by
    another agent and was not edited).
  - Paper's published SP500-21 claims (gam = 0.2%, 2016-01-04 ->
    2021-08-30, Table 9): RELP-Adap-1 CW 8.6093 / daily Sharpe 0.0605;
    RELP-Adap-2 CW 6.9099 / daily Sharpe 0.0563; UBAH CW 3.7260 /
    0.0668. (Daily Sharpe 0.0605 ~= 0.96 annualized at sqrt(252).)
  - Our run (SP500-21, repo panel, gam = 0.002, lam = 10 gam, 31-kappa
    grid, next-open tracking execution, 2016-01-04 -> 2021-08-30,
    1,424 return days, full run 2026-10-20, ~13.4 min wall on 2 cores):
      adaptrobust_top5:   CW 3.0423 / CAGR 21.76% / Sharpe 0.77 /
                          MaxDD -51.34% / turnover 14.39%/day /
                          daily Sharpe (paper def, rf 4%) 0.0408
      adaptrobust_sb:     CW 3.6960 / CAGR 26.03% / Sharpe 0.89 /
                          MaxDD -51.37% / turnover 12.28%/day /
                          daily Sharpe (paper def, rf 4%) 0.0483
      adaptrobust_kappa0: CW 2.3898 / CAGR 16.67% / Sharpe 0.59 /
                          MaxDD -49.49% / turnover 15.35%/day /
                          daily Sharpe (paper def, rf 4%) 0.0308
      (Sharpe column is annualized, rf 0. Sanity benchmarks on the same
      panel/period, computed 2026-10-20: UBAH CW 3.7336 / CAGR 26.25% /
      Sharpe 1.26 / MaxDD -29.79%; UCRP gross CW 3.2058 / 22.89% /
      1.21 / -30.10%. So on risk-adjusted terms every RELP mode here
      LOSES to buy-and-hold; SB roughly ties UBAH on wealth only.)
  - Reproducibility note: the kappa0 control re-run standalone
    reproduced CW 2.389807549060432 exactly. One earlier control run,
    executed while other agents were concurrently building in this
    repo, diverged (CW 0.8151) -- OLPS paths are chaotically sensitive
    to small solver/data differences; treat all CWs as one-path
    realizations, not stable point estimates. "needs review" if a
    future re-run on a quiet machine diverges again.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above (especially SOURCE deviations D1-D8,
  PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS); stale docs are worse
  than no docs; mark "needs review" over wrong. The kappa grid (31
  values), gamma = 0.002, lambda = 10 gamma, the m+1 = 51 covariance
  window and the W = 5 predictor are paper-load-bearing -- changing any
  of them invalidates the Table 9 comparison and requires re-validation
  against it before commit. This file duplicates strategy_olps_relp.py
  by design (validation on the paper's own test bed); keep the two
  implementations' divergence list (SOURCE) current if either changes.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

# ---------------------------------------------------------------------------
# Paper parameters (Sec. 3-5; single place to update)
# ---------------------------------------------------------------------------
GAMMA = 0.002  # paper headline transaction-cost rate (0.2%)
LAM = 10.0 * GAMMA  # paper Sec. 5.2.1: lambda = 10 * gamma
W_PRED = 5  # predictor window (paper Eq. 2)
KAPPA_GRID = np.exp(np.linspace(np.log(0.1), np.log(10.0), 31))  # paper: 31
TOP_K = 5  # top-K scheme (paper Alg. 3)
SB_W = 5  # SB window (paper Alg. 2)
SB_DELTA = 0.0  # SB indifference zone (paper Sec. 5.2.1)
SB_Z = 1.96  # SB confidence multiplier

# Paper Appendix D, Table D.1 (SP500-21), mapped to repo-panel tickers:
# FB -> META, GOOG-L -> GOOGL (same securities, renamed; see D5).
SP500_21 = [
    "AAPL",
    "ABBV",
    "ABT",
    "ACN",
    "ADBE",
    "AMZN",
    "AVGO",
    "BAC",
    "BRK-B",
    "CMCSA",
    "COST",
    "CRM",
    "CSCO",
    "CVX",
    "DHR",
    "DIS",
    "META",
    "GOOG",
    "GOOGL",
    "HD",
    "INTC",
    "JNJ",
    "JPM",
    "KO",
    "LIN",
    "LLY",
    "MA",
    "MCD",
    "MDT",
    "MRK",
    "MSFT",
    "NEE",
    "NFLX",
    "NKE",
    "NVDA",
    "ORCL",
    "PEP",
    "PFE",
    "PG",
    "PYPL",
    "T",
    "TMO",
    "TSLA",
    "TXN",
    "UNH",
    "V",
    "VZ",
    "WFC",
    "WMT",
    "XOM",
]
M_ASSETS = len(SP500_21)  # m = 50
COV_WIN = M_ASSETS + 1  # paper Sec. 3.3: most recent m+1 relatives
START = "2016-01-04"  # paper Table 2: SP500-21 sample
END = "2021-08-30"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def _load_ohlcv():
    path = os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet")
    df = pd.read_parquet(path)
    opens = df["Open"][SP500_21].loc[START:END]
    closes = df["Close"][SP500_21].loc[START:END]
    if closes.isna().any().any() or opens.isna().any().any():
        raise RuntimeError("SP500-21 panel has NaNs in the paper window; refusing to silently degrade (no zero-fill).")
    return opens, closes


# ---------------------------------------------------------------------------
# SOCP solver (paper Eq. 8)
# ---------------------------------------------------------------------------
def _solve_relp(x_pred, b_hat, U, lam, kappa, gamma):
    """max_b b'x~ - lam*||b^- - b||_1 - kap*||U b||_2
    s.t. b >= 0, sum(b) + gam*||b^- - b||_1 <= 1.  (paper Eq. 8)
    Returns a simplex vector; falls back to b_hat on solver failure."""
    try:
        import cvxpy as cp

        m = len(b_hat)
        b = cp.Variable(m)
        u = cp.Variable(m)
        obj = cp.Maximize(b @ x_pred - lam * cp.sum(u) - kappa * cp.norm(U @ b, 2))
        cons = [b >= 0, u >= b - b_hat, u >= b_hat - b, cp.sum(b) + gamma * cp.sum(u) <= 1]
        cp.Problem(obj, cons).solve(solver=cp.CLARABEL, verbose=False)
        if b.value is None:
            return b_hat.copy()
        bv = np.maximum(np.asarray(b.value).flatten(), 0.0)
        s = bv.sum()
        if s > 1e-12 and np.all(np.isfinite(bv)):
            return bv / s
    except Exception as e:
        print(f"  [adaptrobust] CVXPY solve failed ({e}); holding")
    return b_hat.copy()


def _chol_factor(Sigma):
    """Upper U with Sigma = U' U (paper Prop. 3). Eigendecomposition
    fallback (D6) if Sigma is not numerically PD."""
    try:
        return np.linalg.cholesky(Sigma).T
    except np.linalg.LinAlgError:
        w, V = np.linalg.eigh((Sigma + Sigma.T) / 2.0)
        w = np.maximum(w, 0.0)
        return np.diag(np.sqrt(w)) @ V.T


# ---------------------------------------------------------------------------
# Daily features (shared by every expert; no lookahead: day t uses
# closes only through t-1)
# ---------------------------------------------------------------------------
def _precompute_features(P):
    """P: (m, T) closes. feats[t] = (x_pred, U, sigma) for t >= COV_WIN+1,
    else None. sigma = sqrt(sum diag(Sigma)) for the Thm. 5 hold rule."""
    m, T = P.shape
    feats = [None] * T
    for t in range(COV_WIN + 1, T):
        win = P[:, t - W_PRED : t]
        x_pred = win.mean(axis=1) / np.maximum(P[:, t - 1], 1e-12)
        Xw = P[:, t - COV_WIN : t] / np.maximum(P[:, t - COV_WIN - 1 : t - 1], 1e-12)
        Xc = Xw - Xw.mean(axis=1, keepdims=True)
        Sigma = (Xc @ Xc.T) / (Xw.shape[1] - 1)
        Sigma = (Sigma + Sigma.T) / 2.0
        feats[t] = (x_pred, _chol_factor(Sigma), float(np.sqrt(np.maximum(np.diag(Sigma), 0.0).sum())))
    return feats


# ---------------------------------------------------------------------------
# Expert simulation (one fixed kappa), parallelized over kappa.
# Globals are published via the Pool initializer (Python 3.14 forkserver
# does not inherit parent globals -- same fix as strategy_olps_relp.py).
# ---------------------------------------------------------------------------
_G_FEATS = None
_G_XC = None


def _init_expert_worker(feats, Xc):
    global _G_FEATS, _G_XC
    _G_FEATS, _G_XC = feats, Xc


def _simulate_expert_kappa(kappa):
    """Close-to-close expert run (ranking only, as in the library).
    Returns (kappa, portfolios, wealth); portfolios[t] is decided at
    close t-1 for day t, wealth[t] is end-of-day-t cumulative wealth."""
    feats, Xc = _G_FEATS, _G_XC
    n = Xc.shape[1]
    T = Xc.shape[0] + 1
    Xt = Xc.T  # (m, T-1) price relatives
    b_hat = np.full(n, 1.0 / n)
    ports = [None] * T
    wealth = np.ones(T)
    for t in range(1, T):
        f = feats[t] if t < len(feats) else None
        if f is None:
            b = b_hat  # warmup hold (paper Remark 3)
        else:
            x_pred, U, sigma = f
            if float(x_pred.max()) > kappa * sigma + LAM:
                b = _solve_relp(x_pred, b_hat, U, LAM, kappa, GAMMA)
            else:
                b = b_hat  # Thm. 5 hold rule (Remark 2)
        ports[t] = b.copy()
        x = Xt[:, t - 1]
        w = 1.0 / (1.0 + GAMMA * np.abs(b_hat - b).sum())  # D4
        wealth[t] = wealth[t - 1] * w * float(b @ x)
        d = float(b @ x)
        b_hat = b * x / d if d > 0 else b
    return kappa, ports, wealth


_EXPERTS_CACHE = {}


def _run_experts(P, n_jobs=2):
    import hashlib

    key = (P.shape, hashlib.sha1(np.ascontiguousarray(P).tobytes()).hexdigest())
    if key in _EXPERTS_CACHE:
        return _EXPERTS_CACHE[key]
    feats = _precompute_features(P)
    X = P[:, 1:] / P[:, :-1]
    from multiprocessing import Pool

    with Pool(
        min(n_jobs, len(KAPPA_GRID)), initializer=_init_expert_worker, initargs=(feats, np.ascontiguousarray(X.T))
    ) as pool:
        results = pool.map(_simulate_expert_kappa, [float(k) for k in KAPPA_GRID])
    results.sort(key=lambda r: r[0])
    out = (feats, results)
    _EXPERTS_CACHE.clear()
    _EXPERTS_CACHE[key] = out
    return out


# ---------------------------------------------------------------------------
# Modes / registry
# ---------------------------------------------------------------------------
MODE_PARAMS = {
    "adaptrobust_top5": dict(scheme="topk", label="RELP Adap (Top 5): Eq. 8, kappa = geom. mean of top-5 experts"),
    "adaptrobust_sb": dict(scheme="sb", label="RELP Adap (SB): Eq. 8, hold SB-selected expert's portfolio"),
    "adaptrobust_kappa0": dict(scheme="fixed0", label="Control: Eq. 8 with kappa=0 (non-robust, L1 brake only)"),
}
MODE_REGISTRY = {
    key: {
        "algo": "AdaptRobustOLPS",
        "tickers": {"universe": "sp500_21"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


@dataclass
class AdaptRobustResults:
    mode: str
    equity_net: pd.Series
    weights: pd.DataFrame
    turnover: pd.Series
    stats: dict


class AdaptRobustOLPS(Algo):
    """Adaptive Robust OLPS (Tsang, Sit & Wong 2025) on SP500-21."""

    def __init__(self, mode="adaptrobust_top5", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        self.mode = mode
        self.scheme = MODE_PARAMS[mode]["scheme"]

    @classmethod
    def from_registry(cls, mode="adaptrobust_top5", **kwargs):
        return cls(mode=mode, **kwargs)

    # -- adaptive rules ---------------------------------------------------
    @staticmethod
    def _kappa_topk(expert_wealth, t):
        """Geometric mean of top-TOP_K experts' kappa by wealth through
        t-1 (Alg. 3 + Remark 5); the decision is made at close t-1."""
        w = np.array([ew[t - 1] for ew in expert_wealth])
        top = np.argsort(w)[-TOP_K:]
        return float(np.exp(np.log(KAPPA_GRID[top]).mean()))

    @staticmethod
    def _pick_sb(expert_wealth, cur, t):
        """SB switch rule (Alg. 2 on kappa): switch if another expert's
        trailing-SB_W mean wealth beats the incumbent's by
        max(SB_DELTA, SB_Z * sigma-hat). Uses wealth through t-1."""
        lo = max(0, t - SB_W)
        cur_series = expert_wealth[cur][lo:t]
        mu = float(cur_series.mean())
        sd = float(cur_series.std(ddof=1)) if len(cur_series) > 1 else 0.0
        thresh = mu + max(SB_DELTA, SB_Z * sd)
        best, best_mu = cur, mu
        for k, ew in enumerate(expert_wealth):
            if k == cur:
                continue
            muk = float(ew[lo:t].mean())
            if muk > thresh and muk > best_mu:
                best, best_mu = k, muk
        return best

    # -- tracking portfolio (decisions, close-to-close) -------------------
    def _tracking(self, P, feats, exp_ports, exp_wealth):
        n, T = P.shape
        X = P[:, 1:] / P[:, :-1]
        t0 = COV_WIN + 1
        uni = np.full(n, 1.0 / n)
        track_b = [None] * T
        if self.scheme == "fixed0":
            b_hat = uni.copy()
            for t in range(1, T):
                f = feats[t] if t < len(feats) else None
                if f is None:
                    b = b_hat
                else:
                    x_pred, U, sigma = f
                    if float(x_pred.max()) > LAM:  # kappa = 0
                        b = _solve_relp(x_pred, b_hat, U, LAM, 0.0, GAMMA)
                    else:
                        b = b_hat
                track_b[t] = b.copy()
                d = float(b @ X[:, t - 1])
                b_hat = b * X[:, t - 1] / d if d > 0 else b
        elif self.scheme == "topk":
            b_hat = uni.copy()
            kappa_tr = float(np.exp(np.log(KAPPA_GRID).mean()))
            for t in range(1, T):
                f = feats[t] if t < len(feats) else None
                if f is None:
                    b = b_hat
                else:
                    x_pred, U, sigma = f
                    if float(x_pred.max()) > kappa_tr * sigma + LAM:
                        b = _solve_relp(x_pred, b_hat, U, LAM, kappa_tr, GAMMA)
                    else:
                        b = b_hat
                track_b[t] = b.copy()
                if t >= t0:
                    kappa_tr = self._kappa_topk(exp_wealth, t)
                d = float(b @ X[:, t - 1])
                b_hat = b * X[:, t - 1] / d if d > 0 else b
        else:  # sb: hold the SB-selected expert's portfolio
            cur = int(np.argmax([ew[t0 - 1] for ew in exp_wealth]))
            for t in range(1, T):
                if t >= t0:
                    cur = self._pick_sb(exp_wealth, cur, t)
                b = exp_ports[cur][t]
                track_b[t] = b.copy() if b is not None else uni.copy()
        return track_b, t0

    # -- next-open backtest (family convention, as strategy_olps_relp) ---
    def run(self, price_df=None, n_jobs=2):
        opens, closes = _load_ohlcv()
        tickers = list(closes.columns)
        px = closes.copy()
        op = opens.copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T

        if self.scheme == "fixed0":
            feats = _precompute_features(P)
            exp_ports = exp_wealth = None
        else:
            feats, exp_results = _run_experts(P, n_jobs=n_jobs)
            exp_ports = [r[1] for r in exp_results]
            exp_wealth = [r[2] for r in exp_results]
        track_b, t0 = self._tracking(P, feats, exp_ports, exp_wealth)

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: t0 + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        def drift(x_rel, b):
            d = float(b @ x_rel)
            return b * x_rel / d if d != 0 else b

        for d_ in range(1, min(t0 + 1, n_days)):
            on_rets[d_] = float(uni @ (O[:, d_] / P[:, d_ - 1]))
            id_rets[d_] = float(uni @ (P[:, d_] / O[:, d_]))
        for t in range(t0, n_days - 1):
            b_next = track_b[t + 1] if track_b[t + 1] is not None else b_hat
            o_rel = O[:, t + 1] / P[:, t]
            on_rets[t + 1] = float(b_hat @ o_rel)
            b_open = drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            c_rel = P[:, t + 1] / O[:, t + 1]
            id_rets[t + 1] = float(b_next @ c_rel)
            b_hat = drift(c_rel, b_next)
            B_d.iloc[t, :] = b_next
        B_d = B_d.ffill().fillna(1.0 / n)

        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - GAMMA * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod()

        rn = rets_net.iloc[1:]
        years = len(rn) / 252.0
        cw = float(equity_net.iloc[-1])
        cagr = float(cw ** (1.0 / years) - 1.0) if cw > 0 else float("nan")
        sharpe = float(rn.mean() / rn.std() * np.sqrt(252)) if rn.std() > 0 else float("nan")
        maxdd = float((equity_net / equity_net.cummax() - 1.0).min())
        stats = {
            "mode": self.mode,
            "start": str(px.index[0].date()),
            "end": str(px.index[-1].date()),
            "n_days": int(len(rn)),
            "cum_wealth": cw,
            "cagr": cagr,
            "sharpe_ann": sharpe,
            "sharpe_daily": sharpe / np.sqrt(252),
            # Paper's definition (App. E.1): daily, 4% annual risk-free.
            "sharpe_daily_rf4": float((rn.mean() - 0.04 / 252.0) / rn.std()) if rn.std() > 0 else float("nan"),
            "maxdd": maxdd,
            "mean_turnover": float(to_s.iloc[t0:].mean()),
        }
        return AdaptRobustResults(mode=self.mode, equity_net=equity_net, weights=B_d, turnover=to_s, stats=stats)


def run_all_modes(verbose=True):
    out = {}
    for mode in MODE_REGISTRY:
        res = AdaptRobustOLPS.from_registry(mode).run()
        out[mode] = res
        if verbose:
            s = res.stats
            print(
                f"{mode:24s} {s['start']}->{s['end']} n={s['n_days']} "
                f"CW={s['cum_wealth']:.4f} CAGR={s['cagr'] * 100:6.2f}% "
                f"Sharpe={s['sharpe_ann']:5.2f} "
                f"(daily {s['sharpe_daily']:.4f}) "
                f"MaxDD={s['maxdd'] * 100:6.2f}% "
                f"Turn={s['mean_turnover'] * 100:5.2f}%/d"
            )
    return out


if __name__ == "__main__":
    for _m in MODE_REGISTRY:
        _a = AdaptRobustOLPS.from_registry(_m)
        print(f"constructed OK: {_m} -> {type(_a).__name__}")
    # Solver smoke: Eq. (8) returns a valid simplex vector.
    _rng = np.random.default_rng(0)
    _mm = 20
    _xp = 1 + _rng.normal(0, 0.02, _mm)
    _bh = np.full(_mm, 1.0 / _mm)
    _A = _rng.normal(0, 0.01, (_mm, _mm))
    _S = _A @ _A.T + 1e-6 * np.eye(_mm)
    _b = _solve_relp(_xp, _bh, _chol_factor(_S), LAM, 1.0, GAMMA)
    assert np.all(_b >= -1e-9) and abs(_b.sum() - 1) < 1e-6, "bad simplex"
    print(f"solver smoke OK: sum={_b.sum():.6f} nnz={(_b > 1e-6).sum()}")

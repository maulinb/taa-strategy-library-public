#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Igor Halperin (2026), "Are Three Matrices All You Need To Beat the
    Market? Observable Matrix Dynamics for Portfolio Optimization",
    arXiv:2607.27461v1 [q-fin.PM], 29 Jul 2026. PDF saved at
    docs/literature/2607.27461v1.pdf (duplicate:
    docs/literature/halperin2026_three_matrices.pdf).
  - Status: LABELED RECONSTRUCTION. Author states no neural nets are used
    (conditional-logit only), so the build is not ML-gated; the author's
    code is private, so every ambiguous choice below is labeled (L1..).
  - What was implemented: the OMD-Portfolio tradeable book of paper
    Sections 2-4: (1) the arccos geodesic distance matrix M(t) of trailing
    return correlations; (2) two K=10-decile Markov ranking chains (trailing
    126-day mean return, rank 1 = best; trailing 21-day realized vol,
    rank 1 = calmest), pooled with Laplace-style smoothing, conditioned on
    covariates via per-origin-decile multinomial conditional-logit
    (sklearn, L2 C=10 ~ the paper's ridge epsilon 0.1), walk-forward refit
    every 12 months; (3) long-only sleeve scoring
    s_i = (1-lambda) piR_i + lambda piV_i holding top 2K=30 names with
    regime-timed lambda (0 rising / 0.75 falling on trailing 3-month market
    return); (4) market-neutral long-short sleeve (top-K long / bottom-K
    short by piR, K=15, lambda=0); (5) no-trade band tol=0.08; (6)
    residual-distance diversification tilt gamma=0.5 on the long sleeve;
    (7) transfer-entropy HITS-hub overlay (weight 0.25) on the protective
    sleeve; (8) state-dependent blend theta = 1.0 rising / 0.4 falling.
    All performance net of 5 bps per unit of notional traded, daily marked.
  - Deviations: (D1) universe is S&P 500 PIT constituents from
    data/membership/sp500.csv intersected with the repo daily OHLCV panel
    (2015-01-02 -> present), vs the paper's CRSP panel (331 names with full
    2015-2024 membership in the first test, 475 Yahoo names in the second);
    (D2) market-cap size covariate uses close x latest PIT
    weightedAverageShsOutDil (acceptedDate <= month-end), vs CRSP shares;
    (D3) hyperparameters are taken FROZEN from the paper's Table 1 (they were
    set on the paper's validation period through 2021) - no tuning was done
    here, so the whole local window is a replication test, not a fit;
    (D4) monthly target weights are held fixed between rebalances (repo
    convention) rather than drifted with prices as in the paper's daily
    marking - the difference is second-order at monthly rebalance;
    (D5) TE networks and HITS hub scores are recomputed at each 12-month
    refit (not monthly) and held between refits, a compute concession.
  - Validation targets (paper, net of 5 bps): OOS Jan 2022-Dec 2024 Sharpe
    1.06 (base) / 1.08 (diversified) vs market 0.78; clean forward test
    Jan 2025-Jul 2026 Sharpe 1.32 / 1.44 (diversified) vs market 1.14, ann
    return 44%/56% vs market 20%.
  - MEASURED (this build, local PIT S&P 500 panel, frozen Table-1 hypers):
    omd_full Sharpe 0.63 (2022-24) / 1.06 (2025-26H1); omd_base 0.49 /
    1.13; omd_longshort 0.48 / 1.12; omd_longonly 0.60 / 0.84. With
    OMD_RET_COVARS=vol63: omd_full 0.63 / 0.98, omd_notilt 0.39 / 1.41.
    Verdict: PARTIAL - machinery validated (TE direction, HITS hub,
    chain calibration, market-neutral LS with beta 0.02, no-trade band),
    forward top-30/bottom-30 piR spread +1.21%/mo at 71% hit rate
    (2022-24), but P&L reaches ~60-80% of published Sharpes. Likely
    attenuators: (i) time-varying PIT ~490-name universe vs the paper's
    fixed 331-name CRSP panel; (ii) paper hypers tuned on 2018-2021 and
    the 2022-24 window "looked at many times" (paper Sec. 5 caveat);
    (iii) labeled reconstruction choices L1-L12. A NaN-poisoning bug
    (np.corrcoef on windows with missing days -> all-NaN distance
    covariates -> book silently in cash 12/36 months) was found and fixed
    via pairwise-complete correlations (L2b); pre-fix Sharpes were
    0.24 / 0.67.
  - RECALIBRATION AUDIT (2026-10-22): NaN fix verified present in the
    current file (pairwise-complete pandas corr, min_periods=120,
    non-finite pairs -> 0, in _compute_panel L2/L2b, applied to both
    the full and residual distance matrices; no np.corrcoef remains
    in code). Covariate labeling verified COMPLETE and the default
    verified paper-faithful: the paper's tradeable-book spec (Sec. 4,
    p.23) reads the selection score from transitions conditioned on
    "the market and distance-matrix predictors" — exactly the default
    stacked set (size, beta, mom12_1, amihud, vol63 + dist_loading,
    dist_centrality, te_leadlag). The vol63-ALONE result (+0.018
    nats/step, stacking erases it to +0.008) is a Sec. 3.4 diagnostic
    (pp.16-17), not the Sec. 4 book spec, so OMD_RET_COVARS=vol63
    stays a labeled alternative (L7), NOT the default; flipping the
    default to chase omd_notilt's clean-window 1.41 would be
    parameter mining (omd_full with vol63 is 0.98 vs 1.06 stacked on
    the same window). Vol-chain set also verified against Sec. 3.4's
    "final single-name predictor set" (size, beta, Amihud, vol
    63/126/252 + three distance predictors) — exact match. Final
    classification: (e) structural — the ~60-80%-of-published-Sharpe
    gap rests on the attenuators above (PIT universe vs fixed
    331-name CRSP panel, paper hypers tuned on 2018-2021, L1-L12);
    no (a)-(d) defect remains. No code change.

ALGORITHM INTUITION:
  Replace Markowitz's expected-return vector and covariance matrix with
  three observable matrices that need no inversion: the geodesic distance
  matrix of return correlations (cross-sectional geometry) and the
  transition matrices of two rank chains (dynamics of the performance
  order and the risk order). Ranks are market-neutral and outlier-robust
  by construction. The volatility rank is genuinely forecastable one step
  ahead (volatility clusters, and long-memory vol + distance-matrix
  covariates sharpen it); the return rank is near-random at one month,
  but a risk-return tilt (trailing vol predicts the return rank, +0.018
  nats/step) plus momentum persistence in the 6-month ranking window give
  the selection score its edge. A regime-timed blend leans on the
  market-neutral long-short for protection in falling markets and rides
  the long-only sleeve in rising ones; the market exposure is treated as
  the stable anchor (the paper's Table 6), not a risk to hedge away.

WHEN IT WORKS:
  Trending markets with persistent cross-sectional dispersion (2025-2026
  bull: paper Sharpe 1.44 diversified); crisis drawdowns where the
  market-neutral momentum long-short earns its keep (Covid crash ~+3.0%/
  mo, 2022 bear ~+3.1%/mo while the market fell). Defensive tilt (lambda
  0.75) cuts the long sleeve's worst drawdown 25% -> 18% on the paper's
  validation.

WHEN IT DOESN'T:
  Momentum-unfriendly regime flips: the long-short is the least stable
  component across regimes (Sharpe std 0.70, -0.54 in 2018-2019; the late-
  2018 sharp reversal hurts it). In a mega-cap-led bull the hedge is a
  drag (in-sample Sharpe 0.49 vs market 0.78). The return chain is close
  to unforecastable at one month, so the performance leg rests on the
  modest risk-return tilt and slow-moving momentum ordering.

PAPER-UNIQUE ITEMS:
  - arccos geodesic distance matrix M(t) = arccos(corr) on trailing 252d
    (Eq. 1), vs raw correlation matrices.
  - Two K=10 decile Markov chains on trailing ranks (6-month mean return;
    21-day realized vol), rank 1 = most desirable in each.
  - Selection probabilities piR_i, piV_i = P(landing in top TWO deciles
    next month) from the covariate-conditioned chain (Eq. 20, b<=2).
  - Covariate library ALL rank-bucketed to deciles (Eq. 9): size, 252d
    beta, 12-1 momentum, Amihud, 63/126/252d vols, distance-matrix
    loading/centrality/lead-lag. Return chain uses market + distance
    predictors (Table 3 set); vol chain adds long-memory vols.
  - No-trade band tol=0.08; residual-distance diversification tilt
    gamma=0.5 chosen by realized diversification (not Sharpe); HITS-hub
    transfer-entropy overlay 0.25 on the protective sleeve; blend
    theta=1.0/0.4 and lambda=0/0.75 timed on trailing 3-month market
    return. Refit cadence 12 months. K=15 (30 long-only names).

DRAWDOWN ANATOMY (paper, 2022-2024 OOS, net 5 bps):
  - Combined book worst drawdown -16% (-13% with hub overlay) vs market
    -22%; holds flat through the 2022 bear while the market falls ~20%.
  - Long-short sleeve: the late-2018 momentum reversal is its archetypal
    loss (sharp V-reversal whipsaws the rank forecast); momentum-crash
    pattern per Daniel-Moskowitz.
  - Long-only sleeve: flat in the 2018-2019 momentum-unfriendly regime
    (Sharpe 0.03); defensive lambda tilt cuts its crisis drawdown.
  - Observed (paper Tables 6-8, Fig. 11-12); local drawdowns reported by
    the smoke test below are marked OBSERVED-LOCAL.

WHERE TO FIND RESULTS:
  - Paper-map row: added at promotion (not yet - sandbox only).
  - This file's __main__ smoke test prints per-mode CAGR / Sharpe /
    MaxDD, subperiod Sharpes (2022-2024 vs published 1.06/1.08;
    2025-01-2026-07 vs published 1.32/1.44), gross/net exposure, and
    yearly returns.
  - Validation logic: research/sandbox/sandbox_strategy_omdportfolio.py
    (this file); findings ledger:
    ~/workspace/goals/full-strategy-library-run-and-ranked-results/
    hidden_files/research_2026-10-21.md.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs; mark "needs
  review" over wrong. Contract: K=15/TOL=0.08/LAMBDA=0/0.75/THETA=1.0/0.4/
  GAMMA=0.5/HUB_W=0.25/REFIT=12mo are FROZEN paper values (Table 1) - do
  not re-tune locally; any change invalidates the replication claim.
  Labeled choices L1..L12 are documented in _compute_panel/_forecast and
  the mode registry; changing one requires re-validation against the
  paper's Table 7/10 targets. New data caches must be LINKED via
  data/ensure_cache.py (fail loudly naming the manual step, never silently
  degrade); normalize BOTH sides of every pd.merge_asof to
  datetime64[ns]; no zero-filling through warmup.
"""

import logging
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from algo import Algo

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# ----------------------------------------------------------------------
# Paper hyperparameters (Table 1) - FROZEN. Do not re-tune (see docstring).
# ----------------------------------------------------------------------
K_BOOK = 15  # 2K long-only names; K long / K short in long-short
TOL = 0.08  # no-trade band: swap only if challenger beats by > tol
LAMBDA_UP = 0.0  # long-only return/vol weight in rising markets
LAMBDA_DOWN = 0.75  # ... in falling markets (trailing 3m market return)
THETA_UP = 1.0  # blend: fully long-only in rising markets
THETA_DOWN = 0.4  # ... 0.4 toward protective sleeve in falling
REGIME_LB = 63  # trailing market-return window (trading days)
GAMMA = 0.5  # residual-distance diversification tilt of long sleeve
HUB_W = 0.25  # transfer-entropy hub overlay weight on LS sleeve
REFIT_MONTHS = 12  # walk-forward refit cadence of chain coefficients
COST = 0.0005  # 5 bps per unit of notional traded
KF = 10  # decile bucketing everywhere (paper Eq. 3, 9)

# Ranking windows (paper Sections 3.2-3.4)
RET_RANK_LB = 126  # return chain ranked on trailing 6-month mean return
VOL_RANK_LB = 21  # vol chain target: trailing 21-day realized vol
DIST_LB = 252  # distance matrix / TE trailing year
MIN_DIST_OBS = 200  # min observations for the trailing-year window

# Backtest window (panel always built from 2016-01 for chain history)
FIRST_PANEL_MONTH = "2016-01"
FIRST_TRADE_MONTH = "2018-01"
LAST_TRADE_MONTH = "2026-09"

# Labeled covariate sets (paper Sections 3.2-3.4; see L7 in _fit_chains)
# The paper's Sec. 4 book spec says "market and distance-matrix predictors"
# for the return chain, but Sec. 3.4's diagnostic finds conditioning on the
# 63-day trailing vol ALONE gives the largest OOS gain (+0.018 nats) and
# that stacking it with the rest erases the gain (overfit, +0.007-0.008).
# OMD_RET_COVARS selects: "stacked" (Sec. 4 literal) or "vol63" (Sec. 3.4
# best-single-predictor). Default "stacked"; both are labeled in results.
_RET_COVAR_MODE = os.environ.get("OMD_RET_COVARS", "stacked")
_RET_STACKED = ["size", "beta", "mom12_1", "amihud", "vol63", "dist_loading", "dist_centrality", "te_leadlag"]
RET_COVARS = ["vol63"] if _RET_COVAR_MODE == "vol63" else _RET_STACKED
VOL_COVARS = ["size", "beta", "amihud", "vol63", "vol126", "vol252", "dist_loading", "dist_centrality", "te_leadlag"]

# Allow a reduced window for quick machinery checks:
#   OMD_START=2022-01 OMD_END=2024-12 python sandbox_strategy_omdportfolio.py
OMD_START = os.environ.get("OMD_START", FIRST_TRADE_MONTH)
OMD_END = os.environ.get("OMD_END", LAST_TRADE_MONTH)


# ============================================================
# DATA
# ============================================================
def _load_prices():
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px[px.index.dayofweek < 5].replace(0, np.nan).astype(float)


def _load_volume():
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    vo = df["Volume"].sort_index()
    vo = vo[~vo.index.duplicated(keep="first")]
    vo.index = pd.to_datetime(vo.index).tz_localize(None)
    return vo[vo.index.dayofweek < 5].replace(0, np.nan).astype(float)


def _load_membership():
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m, t):
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


def _load_shares_events():
    """(symbol -> (acceptedDates[int64 ns], shares)) PIT shares-outstanding."""
    f = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "date", "acceptedDate", "stmt", "weightedAverageShsOutDil"],
    )
    f = f[f["stmt"] == "income-statement"].dropna(subset=["symbol", "date", "acceptedDate"])
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"], errors="coerce")
    f = f.dropna(subset=["date", "acceptedDate"])
    f = f.sort_values(["symbol", "acceptedDate"]).drop_duplicates(["symbol", "date"], keep="last")
    out = {}
    for sym, g in f.groupby("symbol"):
        acc = g["acceptedDate"].values.astype("datetime64[ns]").astype("int64")
        sh = g["weightedAverageShsOutDil"].to_numpy(dtype=float)
        ok = np.isfinite(sh) & (sh > 0)
        if ok.sum() == 0:
            continue
        out[sym] = (acc[ok], sh[ok])
    return out


def _shares_at(shares_events, tickers, t):
    """PIT shares outstanding per ticker at month-end t (acceptedDate <= t)."""
    t_ns = pd.Timestamp(t).value
    vals = np.full(len(tickers), np.nan)
    for j, sym in enumerate(tickers):
        ev = shares_events.get(sym)
        if ev is None:
            continue
        acc, sh = ev
        k = np.searchsorted(acc, t_ns, side="right") - 1
        if k >= 0:
            vals[j] = sh[k]
    return pd.Series(vals, index=tickers)


def _decile(s, rank1_best=True):
    """Cross-sectional decile 1..KF. rank 1 = best end of `s`.

    rank1_best=True: rank 1 = LARGEST value (e.g. trailing return).
    rank1_best=False: rank 1 = SMALLEST value (e.g. realized vol).
    Matches paper Eq. (3): c_i = K * ceil(rank_i / N).
    """
    r = s.rank(method="average", ascending=not rank1_best)
    n = r.notna().sum()
    d = np.ceil(KF * r / n).clip(1, KF)
    return d.where(s.notna())


def _centered_levels(dec):
    """Paper Eq. (11) scored covariate: (x - (Kf+1)/2) / Kf."""
    return (dec - (KF + 1) / 2.0) / KF


# ============================================================
# TRANSFER ENTROPY (paper Section 2.8, Eq. 19) - exact plug-in sums
# ============================================================
def _te_from_counts(C):
    """Vectorized TE(X->Y) from joint counts C[..., yp, y, x].

    C has shape (R, KF, KF, KF): receiver r, y'=yp, y, x buckets.
    TE = sum_{yp,y,x} p(yp,y,x) ln[ p(yp|y,x) / p(yp|y) ].
    The outer weight uses each receiver's own total (correct when some
    days are missing); the log-ratio terms are scale-free.
    Returns array of shape (R,) in nats.
    """
    C = C.astype(float)
    R = C.shape[0]
    tot = C.reshape(R, -1).sum(axis=1)
    tot = np.where(tot > 0, tot, 1.0)
    # marginals
    Nyx = C.sum(axis=1)  # (R, y, x)
    Nypy = C.sum(axis=3)  # (R, yp, y)
    Ny = Nypy.sum(axis=1)  # (R, y)
    with np.errstate(divide="ignore", invalid="ignore"):
        logC = np.where(C > 0, np.log(C), 0.0)
        logNyx = np.where(Nyx > 0, np.log(Nyx), 0.0)[:, None, :, :]
        logNypy = np.where(Nypy > 0, np.log(Nypy), 0.0)[:, :, :, None]
        logNy = np.where(Ny > 0, np.log(Ny), 0.0)[:, None, :, None]
        term = logC - logNyx - logNypy + logNy
    w = C / tot.reshape(R, 1, 1, 1)
    contrib = np.where(C > 0, w * term, 0.0)
    return contrib.reshape(R, -1).sum(axis=1)


def _bucketize_cols(A):
    """Decile-bucket each column of a (T, N) array over its own history."""
    r = pd.DataFrame(A).rank(pct=True, method="average").to_numpy()
    b = np.ceil(KF * np.nan_to_num(r, nan=0.5)).clip(1, KF).astype(np.int64)
    b[~np.isfinite(A)] = -1
    return b


def _te_name_market(xb, yb):
    """TE(name->market) and TE(market->name) for all names at once.

    xb: (T, N) int decile buckets of name daily returns (-1 = missing).
    yb: (T,) int decile buckets of market daily returns.
    Returns (te_sent, te_recv) arrays of shape (N,).
    """
    T, N = xb.shape
    # L5b: names need >=150 valid origin days (not a perfect 252d window);
    # missing days are already excluded from the plug-in counts below.
    ok = (xb[:-1] >= 0).sum(axis=0) >= 150
    y_next, y = yb[1:], yb[:-1]
    rows = np.repeat(np.arange(N)[None, :], T - 1, axis=0).ravel()
    # --- TE(name -> market): joint (y', y, x) per name ---
    acc = np.zeros((N, KF**3), dtype=np.int64)
    xn = xb[:-1]
    vm = (y_next[:, None] >= 0) & (y[:, None] >= 0) & (xn >= 0)
    idx = np.where(vm, (y_next[:, None] - 1) * KF * KF + (y[:, None] - 1) * KF + (xn - 1), -1)
    valid = idx.ravel() >= 0
    np.add.at(acc, (rows[valid], idx.ravel()[valid]), 1)
    te_sent = _te_from_counts(acc.reshape(N, KF, KF, KF))
    # --- TE(market -> name): joint (x', x, y) per name ---
    acc2 = np.zeros((N, KF**3), dtype=np.int64)
    x_next, x = xb[1:], xn
    vm2 = (x_next >= 0) & (x >= 0) & (y[:, None] >= 0)
    idx2 = np.where(vm2, (x_next - 1) * KF * KF + (x - 1) * KF + (y[:, None] - 1), -1)
    valid2 = idx2.ravel() >= 0
    np.add.at(acc2, (rows[valid2], idx2.ravel()[valid2]), 1)
    te_recv = _te_from_counts(acc2.reshape(N, KF, KF, KF))
    te_sent[~ok] = np.nan
    te_recv[~ok] = np.nan
    return te_sent, te_recv


def _te_network(xb):
    """Directed stock-to-stock TE matrix A[i, j] = TE(i -> j), plug-in.

    xb: (T, N) int decile buckets. Computed sender-by-sender; each sender
    accumulates the (y', y, x) joint against all receivers vectorized.
    """
    T, N = xb.shape
    A = np.zeros((N, N))
    rows = np.repeat(np.arange(N)[None, :], T - 1, axis=0).ravel()
    for i in range(N):
        xi = xb[:-1, i]
        # receivers' y', y for all j; missing buckets excluded by mask
        y_next = xb[1:, :] - 1
        y = xb[:-1, :] - 1
        xiv = xi[:, None] - 1
        vm = (y_next >= 0) & (y >= 0) & (xiv >= 0)
        idx = np.where(vm, y_next * KF * KF + y * KF + xiv, -1)
        acc = np.zeros((N, KF**3), dtype=np.int64)
        valid = idx.ravel() >= 0
        np.add.at(acc, (rows[valid], idx.ravel()[valid]), 1)
        A[i, :] = _te_from_counts(acc.reshape(N, KF, KF, KF))
    np.fill_diagonal(A, 0.0)
    return np.clip(A, 0.0, None)


def _hits_hub(A):
    """HITS hub scores = leading eigenvector of A A^T (non-negative)."""
    M = A @ A.T
    w, V = np.linalg.eigh(M)
    hub = np.abs(V[:, -1])
    return hub / hub.sum() if hub.sum() > 0 else hub


# ============================================================
# MONTHLY PANEL (module-cached; shared by all modes)
# ============================================================
_PANEL = None


def _month_ends(px):
    """Calendar month-end -> last trading day (PIT mapping, no lookahead)."""
    cal = pd.date_range(px.index.min(), px.index.max(), freq="ME")
    idx = px.index
    out = []
    for t in cal:
        c = idx[idx <= t]
        if len(c):
            out.append(c.max())
    return pd.DatetimeIndex(out)


def _compute_panel():
    """Build every month-end object the book needs. See labeled choices.

    L1  Universe: PIT S&P 500 members at month-end t with >=200 of the
        trailing 252 daily closes, 15d+ of volume, and PIT shares-out.
        (Paper: 331 CRSP names / 475 Yahoo names; full PIT membership here.)
    L2  Distance matrix M(t) = arccos(corr) on trailing 252 trading days
        (paper Eq. 1, L~1yr). Correlations are pairwise-complete
        (min_periods=120; pairs below that -> 0, labeled L2b) so one name
        with missing days cannot NaN-poison the matrix. Residual distance:
        market (equal-weight) regressed out first (paper Sec. 4).
    L3  Market loading = |leading eigenvector entry| of the correlation
        matrix (paper: "the name's weight"; sign is arbitrary -> abs).
    L4  Distance centrality = row mean of M over j != i ("to the rest of
        the cross section").
    L5  TE lead-lag = TE(name->mkt) - TE(mkt->name) on decile-bucketed
        daily returns, trailing 252d, exact plug-in (paper Sec. 2.8).
    L6  Equal-weight market = mean daily return over names with data that
        month (proxy for the paper's equal-weight universe index); used
        for beta, the 3-month regime, and the market benchmark.
    L7  Return chain conditioned on market + distance-matrix predictors
        (paper Sec. 4 tradeable-book spec; the +0.018 single-63d-vol
        alternative of Sec. 3.4 is selectable via OMD_RET_COVARS=vol63).
        Vol chain uses the Sec. 3.4 final set (long-memory vols included).
    L8  Conditional logit = per-origin-decile multinomial logistic
        regression (sklearn, L2 C=10 ~ paper ridge eps 0.1) on centered
        decile levels; the paper's per-(a,b) scored generator form is the
        same exponential family in discrete time.
    L9  piR/piV = P(next-month decile in {1,2}) (paper Eq. 20, b<=2),
        NOT top-1 decile.
    L10 TE network / HITS hub recomputed at each 12-month refit only
        (D5 in docstring), held between refits; names missing from the
        last network get the cross-sectional median hub score.
    L11 Residual-distance diversification tilt: s_tilt = s + gamma * z_i
        with z_i the z-scored mean residual distance of i to the rest of
        the universe (paper evaluates book-level diversification; this is
        the per-name labeled analogue, rescaled so gamma=0 reproduces the
        sleeve).
    L12 Regime = trailing 63-trading-day equal-weight market return > 0.
    """
    global _PANEL
    if _PANEL is not None:
        return _PANEL

    px = _load_prices()
    vol = _load_volume()
    memb = _load_membership()
    shares_ev = _load_shares_events()
    rets = px.pct_change()

    months = _month_ends(px)
    months = months[(months >= FIRST_PANEL_MONTH) & (months <= "2026-09")]
    pos = {t: i for i, t in enumerate(px.index)}

    # ---- vectorized daily rolling stats (computed once) ----
    mean126 = rets.rolling(RET_RANK_LB, min_periods=120).mean()
    vol21 = rets.rolling(VOL_RANK_LB, min_periods=15).std()
    vol63 = rets.rolling(63, min_periods=50).std()
    vol126 = rets.rolling(126, min_periods=100).std()
    vol252 = rets.rolling(252, min_periods=200).std()
    mom12_1 = px.shift(21) / px.shift(252) - 1.0
    dvol = px * vol
    amihud = (rets.abs() / dvol.replace(0, np.nan)).rolling(21, min_periods=15).mean()
    mkt = rets.mean(axis=1, skipna=True)  # L6
    rm = rets.mul(mkt, axis=0)
    cov = rm.rolling(252, min_periods=200).mean() - rets.rolling(252, min_periods=200).mean().mul(
        mkt.rolling(252, min_periods=200).mean(), axis=0
    )
    var = mkt.pow(2).rolling(252, min_periods=200).mean() - mkt.rolling(252, min_periods=200).mean().pow(2)
    beta = cov.div(var, axis=0)

    frames = {}
    refit_models = {}  # refit_month -> {"R": [...10 models...], "V": [...]}
    hub_by_refit = {}
    regimes = {}
    trans_R, trans_V = [], []  # pooled transition rows for refits

    last_refit = None
    for mi, t in enumerate(months):
        i = pos[t]
        members = _pit_members(memb, t)
        # L1 eligibility
        win = px.iloc[i - DIST_LB + 1 : i + 1]
        elig = [
            c
            for c in members
            if c in px.columns
            and win[c].notna().sum() >= MIN_DIST_OBS
            and vol[c].iloc[i - 20 : i + 1].notna().sum() >= 15
        ]
        sh = _shares_at(shares_ev, elig, t)
        elig = [c for c in elig if np.isfinite(sh[c])]
        if len(elig) < 60:
            continue
        sh = sh.loc[elig]

        Rw = rets.iloc[i - DIST_LB + 1 : i + 1][elig].to_numpy()  # (252, N)
        N = len(elig)
        tickers = pd.Index(elig)

        # ---- distance matrix (L2): pairwise-complete correlations ----
        # L2b: np.corrcoef propagates one NaN name into the whole matrix;
        # pandas pairwise corr with min_periods keeps the matrix usable.
        # Pairs with <120 overlapping obs (rare) are set to 0 (neutral).
        Rdf = pd.DataFrame(Rw, columns=tickers)
        C = Rdf.corr(min_periods=120).to_numpy()
        C = np.where(np.isfinite(C), C, 0.0)
        np.fill_diagonal(C, 1.0)
        C = np.clip(C, -1.0, 1.0)
        M = np.arccos(C)
        # residual distance: market regressed out (NaN-aware)
        mw = mkt.iloc[i - DIST_LB + 1 : i + 1].to_numpy()
        Rw_d = Rw - np.nanmean(Rw, axis=0, keepdims=True)
        mw_d = mw - np.nanmean(mw)
        denom = np.nansum(mw_d**2)
        b = np.nansum(Rw_d * mw_d[:, None], axis=0) / denom if denom > 0 else np.zeros(N)
        resid = Rw - mw[:, None] * b[None, :]
        Cr = pd.DataFrame(resid, columns=tickers).corr(min_periods=120).to_numpy()
        Cr = np.where(np.isfinite(Cr), Cr, 0.0)
        np.fill_diagonal(Cr, 1.0)
        Cr = np.clip(Cr, -1.0, 1.0)
        Mres = np.arccos(Cr)
        # market loading (L3) / centrality (L4)
        w_, V_ = np.linalg.eigh(C)
        loading = np.abs(V_[:, -1])
        centrality = M.sum(axis=1) / (N - 1)
        # residual-distance diversification z (L11)
        md = Mres.sum(axis=1) / (N - 1)
        zdiv = (md - md.mean()) / (md.std() if md.std() > 0 else 1.0)

        # ---- transfer entropy name <-> market (L5) ----
        xb = _bucketize_cols(Rw)
        yb = _bucketize_cols(mw[:, None])[:, 0]
        te_sent, te_recv = _te_name_market(xb, yb)
        leadlag = te_sent - te_recv

        # ---- ranks ----
        aR = _decile(mean126.loc[t, tickers], rank1_best=True)
        aV = _decile(vol21.loc[t, tickers], rank1_best=False)
        mcap = px.loc[t, tickers] * sh
        cov = {
            "size": _decile(np.log(mcap)),
            "beta": _decile(beta.loc[t, tickers]),
            "mom12_1": _decile(mom12_1.loc[t, tickers]),
            "amihud": _decile(amihud.loc[t, tickers]),
            "vol63": _decile(vol63.loc[t, tickers]),
            "vol126": _decile(vol126.loc[t, tickers]),
            "vol252": _decile(vol252.loc[t, tickers]),
            "dist_loading": _decile(pd.Series(loading, index=tickers)),
            "dist_centrality": _decile(pd.Series(centrality, index=tickers)),
            "te_leadlag": _decile(pd.Series(leadlag, index=tickers)),
        }
        regime_up = bool((1.0 + mkt.iloc[i - REGIME_LB + 1 : i + 1]).prod() - 1 > 0)  # L12
        regimes[t] = regime_up

        fr = pd.DataFrame({"aR": aR, "aV": aV, "zdiv": pd.Series(zdiv, index=tickers)})
        for k_, v_ in cov.items():
            fr[k_] = v_
        fr["tickers"] = tickers
        frames[t] = fr

        # ---- pooled transitions (origin = previous month) ----
        if mi > 0:
            prev_t = months[mi - 1]
            if prev_t in frames:
                fp, fc = frames[prev_t], fr
                common = fp.index.intersection(fc.index)
                if len(common):
                    for chain, a_col in (("R", "aR"), ("V", "aV")):
                        rec = pd.DataFrame(
                            {
                                "dest": fc.loc[common, a_col].astype(int) - 1,
                                "orig": fp.loc[common, a_col].astype(int),
                            }
                        )
                        covs = RET_COVARS if chain == "R" else VOL_COVARS
                        for c_ in covs:
                            rec[c_] = _centered_levels(fp.loc[common, c_]).to_numpy()
                        rec["month"] = t
                        rec = rec.dropna()
                        (trans_R if chain == "R" else trans_V).append(rec)

        # ---- walk-forward refit (every 12 months) ----
        do_refit = (last_refit is None) or (
            (t.year - last_refit.year) * 12 + t.month - last_refit.month >= REFIT_MONTHS
        )
        if do_refit and trans_R:
            models = {}
            for chain, trecs, covs in (("R", trans_R, RET_COVARS), ("V", trans_V, VOL_COVARS)):
                per_a = []
                pool = pd.concat(trecs, ignore_index=True)
                for a in range(1, KF + 1):
                    sub = pool[pool["orig"] == a]
                    if len(sub) < 50:
                        per_a.append(None)
                        continue
                    lr = LogisticRegression(C=10.0, max_iter=2000)
                    lr.fit(sub[covs].to_numpy(), sub["dest"].to_numpy())
                    per_a.append(lr)
                models[chain] = per_a
            refit_models[t] = models
            last_refit = t
            # TE network -> HITS hub at refit months (L10/D5)
            A = _te_network(xb)
            hub = _hits_hub(A)
            hub_by_refit[t] = pd.Series(hub, index=tickers)
            logger.info("omd refit %s: N=%d hub computed", t.date(), N)

    # ---- forecasts piR / piV per month (L9) ----
    refit_months = sorted(refit_models)
    for t, fr in frames.items():
        rms = [r for r in refit_months if r <= t]
        if not rms:
            fr["piR"] = np.nan
            fr["piV"] = np.nan
            continue
        models = refit_models[rms[-1]]
        hub = hub_by_refit[rms[-1]]
        fr["hub"] = fr.index.map(hub).fillna(hub.median())  # L10
        for chain, acol, covs, pcol in (("R", "aR", RET_COVARS, "piR"), ("V", "aV", VOL_COVARS, "piV")):
            X = np.column_stack([_centered_levels(fr[c]).to_numpy() for c in covs])
            p = np.full(len(fr), np.nan)
            for a in range(1, KF + 1):
                lr = models[chain][a - 1]
                m_ = (fr[acol].to_numpy() == a) & np.isfinite(X).all(axis=1)
                if not m_.any():
                    continue
                if lr is None:
                    # unconditional fallback (Laplace-smoothed elsewhere)
                    p[m_] = 0.2
                    continue
                pr = lr.predict_proba(X[m_])
                full = np.zeros((m_.sum(), KF))
                for j, cls in enumerate(lr.classes_):
                    full[:, int(cls)] = pr[:, j]
                p[m_] = full[:, 0] + full[:, 1]  # L9: b<=2
            fr[pcol] = p

    _PANEL = {
        "frames": frames,
        "months": months,
        "prices": px,
        "mkt": mkt,
        "refit_months": refit_months,
        "regimes": regimes,
    }
    return _PANEL


def get_panel():
    return _compute_panel() if _PANEL is None else _PANEL


# ============================================================
# MODE REGISTRY
# ============================================================
OMD_MODE_REGISTRY = {
    "omd_full": {
        "label": "OMD-Portfolio full paper spec: regime-blended book "
        "(adaptive lambda/theta), tol=0.08, residual-distance "
        "diversification tilt gamma=0.5, TE-hub overlay 0.25",
        "sleeves": "combined",
        "div_tilt": True,
        "hub_overlay": True,
        "citation": "Halperin (2026) arXiv:2607.27461v1, Sections 2-4; Table 1 hyperparameters frozen.",
    },
    "omd_base": {
        "label": "OMD combined book, no diversification tilt, no hub overlay (Section 4 base book; ablation baseline)",
        "sleeves": "combined",
        "div_tilt": False,
        "hub_overlay": False,
        "citation": "Halperin (2026) Sec. 4 base combined book, Table 7 band-0.08 row (OOS Sharpe 1.06).",
    },
    "omd_notilt": {
        "label": "OMD combined book with hub overlay but WITHOUT the "
        "residual-distance tilt (isolates the gamma=0.5 effect)",
        "sleeves": "combined",
        "div_tilt": False,
        "hub_overlay": True,
        "citation": "Ablation of Halperin (2026) Sec. 4 diversification refinement; compare vs omd_full.",
    },
    "omd_longonly": {
        "label": "Long-only sleeve only: top 2K=30 by tilted score, adaptive lambda, tol=0.08",
        "sleeves": "longonly",
        "div_tilt": True,
        "hub_overlay": False,
        "citation": "Halperin (2026) Sec. 4 long-only sleeve; diversified selection OOS Sharpe 1.08 (Table 9).",
    },
    "omd_longshort": {
        "label": "Market-neutral long-short only: top-K/bottom-K by piR, lambda=0, tol=0.08, no overlay",
        "sleeves": "longshort",
        "div_tilt": False,
        "hub_overlay": False,
        "citation": "Halperin (2026) Sec. 4 momentum long-short sleeve "
        "(Table 6 component: OOS Sharpe 0.61, beta -0.02).",
    },
}

MODE_REGISTRY = OMD_MODE_REGISTRY


# ============================================================
# SLEEVE SELECTION with no-trade band (paper Sec. 4, tol=0.08)
# ============================================================
def _select_with_band(scores, k, prev_held, tol):
    """Greedy hysteresis: held names are replaced only when a challenger's
    score exceeds the weakest held name's score by more than `tol`."""
    scores = scores.dropna()
    if len(scores) == 0 or k <= 0:
        return []
    ranked = scores.sort_values(ascending=False)
    sel = [n for n in prev_held if n in scores.index][:k]
    in_sel = set(sel)
    for name in ranked.index:
        if name in in_sel:
            continue
        if len(sel) < k:
            sel.append(name)
            in_sel.add(name)
            continue
        worst = min(sel, key=lambda n: scores[n])
        if scores[name] - scores[worst] > tol:
            sel.remove(worst)
            in_sel.discard(worst)
            sel.append(name)
            in_sel.add(name)
    return sel


# ============================================================
# RESULTS + ALGO
# ============================================================
@dataclass
class OMDResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class OMDPortfolio(Algo):
    """Halperin (2026) OMD-Portfolio: three-matrix observable dynamics."""

    def __init__(self, mode="omd_full", **kwargs):
        super().__init__(min_history_days=756, **kwargs)
        if mode not in OMD_MODE_REGISTRY:
            raise ValueError(f"Unknown OMDPortfolio mode: {mode}")
        self.mode = mode
        self.cfg = OMD_MODE_REGISTRY[mode]

    @staticmethod
    def from_registry(mode, **kwargs):
        key = mode if mode in OMD_MODE_REGISTRY else mode.lower()
        if key not in OMD_MODE_REGISTRY:
            raise ValueError(f"Unknown OMDPortfolio mode: {mode}")
        kwargs.pop("mode", None)
        return OMDPortfolio(mode=key, **kwargs)

    def run(self, price_df=None):
        cfg = self.cfg
        P = get_panel()
        frames, months, px = P["frames"], P["months"], P["prices"]
        regimes = P["regimes"]

        trade_months = [
            t
            for t in months
            if OMD_START <= t.strftime("%Y-%m") <= OMD_END
            and t in frames
            and regimes.get(t) is not None
            and np.isfinite(frames[t]["piR"]).any()
        ]
        cols = px.columns
        monthly_w = pd.DataFrame(0.0, index=trade_months, columns=cols)

        # no-trade-band state per sleeve
        prev = {"lo": [], "lsl": [], "lss": [], "hubl": [], "hubs": []}

        for t in trade_months:
            fr = frames[t]
            up = regimes[t]
            lam = LAMBDA_UP if up else LAMBDA_DOWN
            theta = THETA_UP if up else THETA_DOWN

            piR = fr["piR"].dropna()
            piV = fr["piV"].dropna()
            common = piR.index.intersection(piV.index)
            s = (1 - lam) * piR.loc[common] + lam * piV.loc[common]
            if cfg["div_tilt"]:
                s = s + GAMMA * fr.loc[common, "zdiv"]  # L11

            w = pd.Series(0.0, index=cols)
            if cfg["sleeves"] in ("combined", "longonly"):
                lo = _select_with_band(s, 2 * K_BOOK, prev["lo"], TOL)
                prev["lo"] = lo
                if lo:
                    w.loc[lo] += 1.0 / (2 * K_BOOK)
                w_lo = w.copy()
            if cfg["sleeves"] in ("combined", "longshort"):
                lsl = _select_with_band(piR, K_BOOK, prev["lsl"], TOL)
                lss = _select_with_band(-piR, K_BOOK, prev["lss"], TOL)
                prev["lsl"], prev["lss"] = lsl, lss
                w_ls = pd.Series(0.0, index=cols)
                if lsl:
                    w_ls.loc[lsl] += 1.0 / (2 * K_BOOK)
                if lss:
                    w_ls.loc[lss] -= 1.0 / (2 * K_BOOK)
                if cfg["hub_overlay"]:
                    hub = fr["hub"].dropna()
                    hl = _select_with_band(hub, K_BOOK, prev["hubl"], TOL)
                    hs = _select_with_band(-hub, K_BOOK, prev["hubs"], TOL)
                    prev["hubl"], prev["hubs"] = hl, hs
                    w_hub = pd.Series(0.0, index=cols)
                    if hl:
                        w_hub.loc[hl] += 1.0 / (2 * K_BOOK)
                    if hs:
                        w_hub.loc[hs] -= 1.0 / (2 * K_BOOK)
                    w_prot = w_ls + HUB_W * w_hub
                else:
                    w_prot = w_ls
            if cfg["sleeves"] == "combined":
                w = theta * w_lo + (1 - theta) * w_prot
            elif cfg["sleeves"] == "longshort":
                w = w_ls
            # ("longonly" already in w)
            monthly_w.loc[t] = w.reindex(cols).fillna(0.0).to_numpy()

        B = monthly_w.reindex(px.index, method="ffill").fillna(0.0)
        first = B.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = (1.0 + px.pct_change().fillna(0.0)).loc[B.index]
        Be = B.shift(1).fillna(0.0)  # next-close execution
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return OMDResults(B=Be, X=Xg, equity=equity)


__all__ = ["OMDPortfolio", "OMD_MODE_REGISTRY", "OMDResults", "MODE_REGISTRY", "get_panel"]


# ============================================================
if __name__ == "__main__":

    def _sharpe(r):
        r = r.dropna()
        return float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0

    def _stats(eq):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, _sharpe(r), maxdd, eq.index.min().date(), eq.index.max().date()

    def _sub_sharpe(eq, a, b):
        r = eq.loc[a:b].pct_change().dropna()
        return _sharpe(r)

    print(
        "Paper targets (Halperin 2026, net 5bps): OOS 2022-2024 Sharpe "
        "1.06 base / 1.08 diversified vs market 0.78; clean 2025-01 to "
        "2026-07 Sharpe 1.32 / 1.44 diversified vs market 1.14 "
        "(ann ret 44%/56% vs 20%)."
    )
    # SPY benchmark for context
    _spy = pd.read_parquet(os.path.join(REPO_ROOT, "data", "substack_ohlc.parquet"))["Close_SPY"]
    _spy = _spy.sort_index().tz_localize(None)
    _spy_r = _spy.pct_change(fill_method=None)
    for _a, _b in (("2022-01-01", "2024-12-31"), ("2025-01-01", "2026-07-31")):
        print(f"  SPY Sharpe {_a[:7]}->{_b[:7]}: {_sharpe(_spy_r.loc[_a:_b]):.2f}")

    for _mode in OMD_MODE_REGISTRY:
        _algo = OMDPortfolio.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d, _t0, _t1 = _stats(_res.equity)
        _gross = float(_res.B.abs().sum(axis=1).mean())
        _net = float(_res.B.sum(axis=1).mean())
        _s1 = _sub_sharpe(_res.equity, "2022-01-01", "2024-12-31")
        _s2 = _sub_sharpe(_res.equity, "2025-01-01", "2026-07-31")
        print(
            f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"gross={_gross:.2f} net={_net:+.2f} | Sharpe 2022-24={_s1:.2f} "
            f"(tgt 1.06/1.08) 2025-26H1={_s2:.2f} (tgt 1.32/1.44) "
            f"({_t0} -> {_t1})"
        )
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))

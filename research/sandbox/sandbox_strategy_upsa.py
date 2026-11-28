#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Bryan T. Kelly, Semyon Malamud, Mohammad Pourmohammadi, and
    Fabio Trojani, "Universal Portfolio Shrinkage" (UPSA), NBER Working
    Paper 32004, December 2023, revised May 2026.
    https://www.nber.org/papers/w32004
  - PDF saved per the paper-saving rule:
    ~/workspace/taa-repo/docs/literature/upsa_nber_w32004.pdf
    (downloaded 2026-10-19; PDF document v1.6, 12.1 MB — NOT paywalled).
  - Replication status: FAITHFUL REPLICATION of the UPSA estimator
    (Definitions 2-3, Lemmas 1-2, eqs. 7-17) on a different test bed.
    What was implemented, equation by equation:
      * Grid Z = {10^i : i = -10..-1} (paper section 4.1, exact grid).
      * LOO ridge-portfolio returns via the Sherman-Morrison trick the
        paper itself prescribes (footnote 10, Golub et al. 1979):
        pi_T,t(fz) = (zI + Sigma_T,t)^{-1} mu_T,t, R_T,t = pi' F_t (eq. 14).
      * LOO out-of-sample moments mu(Z), Sigma(Z) of ridge-portfolio
        returns (eq. 15, Lemma 2).
      * UPSA ensemble weights W* = argmax_{W >= 0} {W'mu(Z) - 1/2 W'Sigma(Z)W}
        (eq. 17) — solved as a non-negative QP via NNLS on the Cholesky
        factor of Sigma(Z) (L-BFGS-B fallback).
      * Final shrinkage portfolio pi_UPSA = sum_i W*_i (z_i I + Sigma)^{-1} mu
        (eqs. 9 + 16) with the paper's footnote-17 normalization: weights are
        scaled so in-sample variance pi'Sigma pi equals trace(Sigma)
        (our reading of "the in-sample variance of the unshrunk empirical
        eigenvalues"; labeled D5 below).
      * Ridge benchmark: the single penalty in Z maximizing LOO quadratic
        utility (paper section 4.1 "Ridge" bullet) — the paper's own benchmark.
  - Our deviations (all labeled):
    (D1) Test bed: S&P 500 PIT constituents from the repo panel, not the
         paper's 153 Jensen et al. (2023) anomaly-factor portfolios
         (Nov 1971-Dec 2022). We cannot rebuild the factor zoo; the scout
         brief asked for the S&P 500 application explicitly.
    (D2) Training window T = 60 months, not the paper's T = 120: the repo
         panel starts 2015-01-02, so T = 120 would leave only ~21 OOS months.
         T = 60 gives Feb 2020 -> Sep 2026 OOS (~80 months, incl. the COVID
         crash, the 2022 bear, and the 2023-26 bull).
    (D3) Price-only returns (repo panel has no Adj Close): dividends excluded,
         ~1.5-2pp/yr level drag vs a total-return implementation. Relative
         UPSA-vs-ridge ordering unaffected.
    (D4) Mean vector for the mean-variance mode = the paper's own choice:
         the in-sample sample mean mu-bar over the training window
         (the paper's SDF uses factor sample means; we use stock sample
         means). Documented per the brief ("document the choice").
    (D5) Footnote-17 normalization implemented EXACTLY as in the authors'
         official reproduction code (github.com/pourmohammadimohammad/
         Universal_Portfolio_Shrinkage, get_upsa_weights/get_ridge_weights):
         scale = sum_j (1/f_j) / sum_j lambda_j where f_j is the ensemble
         shrinkage of eigenvalue lambda_j — i.e. shrunk covariance
         eigenvalues trace-scaled to the sample eigenvalues' total. Cross-
         checked 2026-10-19 against the published source.
    (D6) upsa_minvar_sp500 is OUR adaptation: the paper is mean-variance/SDF
         only. We apply the identical UPSA ridge-ensemble QP machinery to
         ridge-regularized GMV portfolios w(z) = (zI+Sigma)^{-1} 1 /
         (1'(zI+Sigma)^{-1} 1), with sum-to-1 (not footnote-17) normalization.
         This is an extension, not a replication.
    (D7) Jitter 1e-10 * mean(diag) added to regularized Gram matrices for
         numerical stability at the grid's small-z end (purely numerical).
    (D8) Only the positivity constraint W >= 0 is imposed (the paper's
         default); optional monotonicity shape constraints not implemented.
    (D9) Ridge-benchmark selection follows the authors' CODE (best z =
         argmax of LOO mean/vol), not the paper TEXT (§4.1: "maximizes
         expected quadratic utility"). The reproduction package's rule is
         what generated the paper's numbers, so we follow it.
    (D10) Our LOO implements the paper's eq. 14 EXACTLY (verified to 6e-11
         vs brute force). The authors' code uses a smoother-matrix shortcut
         whose implicit LOO penalty is zT rather than the paper's z(T-1)
         — a negligible ~1/T difference; we keep the paper-exact version.
    (D11) GRID_MODE="adapted" (default): the ridge grid is the authors'
         official package DEFAULT rule — 10 log-spaced points from
         min(eig)/10 to max(eig)*10 of the training window's second moment
         — instead of the paper §4.1 fixed grid {10^-10..10^-1}, which is
         calibrated to factor-portfolio eigenvalues. On S&P 500 stocks the
         §4.1 grid's bottom six points sit far below the smallest positive
         eigenvalue, yielding mutually redundant ridge portfolios (adjacent
         LOO-return correlation 1.000), a degenerate ensemble QP, and none
         of the cross-penalty heterogeneity (§4.2) that UPSA needs; a pilot
         run on the §4.1 grid gave upsa_meanvar Sharpe 0.50 vs ridge 0.56.
         Set GRID_MODE="paper" to reproduce that pilot. The paper's own
         earlier draft advised the grid should span the eigenvalues.
  - Validation: the paper reports UPSA Sharpe 1.92 vs 1.59 for the best
    single ridge, 1.31 LW, 1.45 PCA on the factor SDF (Nov 1981-Dec 2022);
    annual alpha vs ridge 4.46% with t-stat 3.72; gains strongest post-2000
    and in NBER recessions (Sharpe gap more than doubles in recessions);
    lower turnover than ridge ~3/4 of the time. Our OOS window is entirely
    post-2000, so the validation bar is: UPSA modes beat the ridge baseline
    on risk-adjusted terms (Sharpe), with lower turnover. See WHERE TO FIND
    RESULTS for measured numbers.

ALGORITHM INTUITION:
  Sample covariance eigenvectors are noisy; shrinking eigenvalues toward a
  target (ridge: add z to every eigenvalue; PCA: drop small ones) is the
  standard fix, but one penalty fits all components badly — the optimal
  shrinkage is a *nonlinear* function of the eigenvalues. UPSA's insight
  (Lemma 1): any admissible nonlinear shrinkage function can be written as
  a positively-weighted sum of simple ridge shrinkage functions
  1/(z_i + lambda), i.e. a ridge *ensemble*. And an ensemble of ridge
  *portfolios* is just a portfolio of ridge portfolios — so choosing the
  ensemble weights is itself a Markowitz problem, solvable in closed form
  once you know the out-of-sample mean and covariance of the ridge
  portfolios' returns. Those are estimated without look-ahead by
  leave-one-out cross-validation inside the training window. The optimizer
  then up-weights the penalties whose portfolios actually worked
  out-of-sample and kills the rest (W >= 0). In recessions, when the
  covariance structure shifts, the single LOO-chosen ridge penalty goes
  stale; the ensemble reweights instead of betting on one prior — that is
  where the paper's recession gains come from.

WHEN IT WORKS:
  High-dimensional cross-sections (N large relative to T) where the sample
  covariance's small eigenvalues are mostly noise — exactly the S&P 500
  with a 60-month window (N ~ 480 > T = 60). Regime shifts that break a
  single fixed ridge penalty: the paper shows the UPSA-vs-ridge Sharpe gap
  more than doubles in NBER recessions [observed by source]; our window
  contains the COVID recession and the 2022 bear. Post-2000 data generally
  (paper: relative outperformance similar pre/post-2000, strongest
  post-2000) [observed by source].

WHEN IT DOESN'T:
  When the LOO-selected single ridge penalty is already stable, the
  ensemble has little to add — the paper's own turnover figure shows ridge
  beating UPSA's turnover ~1/4 of the time, and the full-sample Sharpe gap
  (1.92 vs 1.59) is real but not dramatic [observed by source]. Very low
  dimensional problems (N << T): shrinkage barely matters and the LOO
  machinery is pure overhead. If the training window is too short for LOO
  to be stable, W* chases noise — our T = 60 (D2) is half the paper's.

PAPER-UNIQUE ITEMS:
  - The universal-approximation lemma: positive linear combinations of
    1/(z_i + lambda) approximate ANY admissible nonlinear spectral shrinkage
    (Lemma 1, eqs. 7-9). No other library strategy builds shrinkage this way
    (HRP is hierarchical clustering; Ledoit-Wolf-style nonlinear shrinkage
    is not in the library).
  - The "portfolio of ridge portfolios" reduction: ensemble-weight estimation
    IS a Markowitz problem on LOO ridge-portfolio returns (eqs. 12, 17).
  - LOO moments estimated with the Sherman-Morrison single-inversion trick
    (footnote 10) — we implement the vectorized form.
  - Footnote-17 variance normalization for cross-shrinkage comparability.
  - The paper's exact penalty grid {10^-10 ... 10^-1} and the W >= 0
    (matrix-monotone, risk-ordering-preserving) constraint.

DRAWDOWN ANATOMY:
  - 2022 bear market [observed by us, S&P 500 PIT, T=60, OOS]: the
    constant-leverage mean-var modes were catastrophic — the LOO-selected
    high-shrinkage (momentum-like) portfolios stayed levered into a grinding
    bear (cumulative monthly-return sum ≈ -1039%, equity MaxDD -5785% for
    BOTH upsa_meanvar and ridge_baseline; UPSA's 2022 Sharpe -1.16 vs
    ridge -1.19, i.e. only trivially less bad). The paper's recession
    ROBUSTNESS claim does NOT transfer: on stocks the estimator kept the
    same penalty that worked in the 2020-21 rebound and bled all through
    2022. Min-var modes were flat (UPSA -0.1% / ridge +1.7% cumulative).
  - COVID crash, Feb-Apr 2020 [observed by us, only 3 OOS months — weak
    evidence]: mean-var modes gained +86% (UPSA) / +84% (ridge) — the
    high-shrinkage portfolios were positioned defensive/momentum-short into
    the crash. Directionally consistent with the paper's recession claim,
    but N=3 months proves nothing.
  - Full-sample MaxDD [observed by us]: upsa_meanvar -5785% (constant
    leverage; equity went deeply negative), upsa_minvar -20.11%,
    ridge_baseline -5785%, ridge_minvar -19.19%.
  - Lesson [inferred]: the paper's footnote-17 normalization was calibrated
    for diversified factor SDFs; on 481 individual stocks it targets ~50x
    gross leverage and ~7000%/mo turnover — uninvestable scale. The
    estimator's VALUE (shrinkage direction) must be judged on Sharpe, which
    is scale-free: and on Sharpe it lost. The 60-month sample-mean signal on
    stocks is too weak for mean-variance optimization of any kind — naive
    equal-weight PIT returned Sharpe 0.60 / 9.82% CAGR over the same window,
    beating every optimized mode.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_upsa.py (this file).
  - Paper PDF: docs/literature/upsa_nber_w32004.pdf.
  - Source numbers (paper, 153-factor SDF, Nov 1981-Dec 2022): UPSA Sharpe
    1.92 vs ridge 1.59 / LW 1.31 / PCA 1.45 / FF5 1.13 / CAPM 0.54; annual
    alpha vs ridge 4.46%, t-stat 3.72; turnover lower than ridge ~75% of
    the 12m rolling windows.
  - Our smoke-run numbers (S&P 500 PIT, T=60, OOS Feb 2020->Sep 2026,
    price-only, gross of costs, GRID_MODE="adapted", 81 OOS months):
      upsa_meanvar_sp500: Sharpe 0.40 / MaxDD -5785.18% / turnover 7182.77%/mo
      ridge_baseline:     Sharpe 0.42 / MaxDD -5785.18% / turnover 7414.88%/mo
      upsa_minvar_sp500:  Sharpe 0.34 / MaxDD -20.11%   / turnover 35.73%/mo
      ridge_minvar_sp500: Sharpe 0.40 / MaxDD -19.19%   / turnover 41.96%/mo
      (CAGR not meaningful for the constant-leverage mean-var modes:
      equity went negative. Equal-weight PIT sanity benchmark over the same
      window: Sharpe 0.60 / 9.82% CAGR — beats every optimized mode.)
    Pilot on the paper-exact grid (GRID_MODE="paper", D11): upsa_meanvar
    Sharpe 0.50 vs ridge 0.56; upsa_minvar 0.35 vs ridge_minvar 0.36.
  - Smoke run 2026-10-19: VERDICT = HONEST NEGATIVE. UPSA does not beat the
    single-ridge benchmark on risk-adjusted terms in either flavor or
    either grid. Logged in research/sandbox/REJECTED.md 2026-10-19 with the
    mechanism (ridge-heterogeneity collapse). Do NOT promote without
    Maulin's explicit direction.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above (especially SOURCE deviations D1-D11, PAPER-UNIQUE
  ITEMS, and WHERE TO FIND RESULTS); stale docs are worse than no docs;
  mark "needs review" over wrong. The estimator core (_loo_portfolio_returns,
  _solve_ensemble_weights, _upsa_weights) mirrors paper eqs. 14/15/17/9+16 —
  any change there must cite the equation and re-validate UPSA-vs-ridge on
  the smoke window before commit.
"""

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# ---------------------------------------------------------------------------
# Per-algorithm parameters — the single place to update rules.
# ---------------------------------------------------------------------------
TRAIN_MONTHS = 60  # D2: paper uses 120; repo panel forces 60
PAPER_Z_GRID = np.array([10.0**i for i in range(-10, 0)])  # paper §4.1 grid
GRID_MODE = "adapted"  # D11: "paper" = exact §4.1 grid (factor-calibrated);
# "adapted" = authors' official package DEFAULT grid rule
# (logspace from min(eig)/10 to max(eig)*10), per the
# paper's own older guidance that the grid should span
# the second-moment eigenvalues. On S&P 500 stocks the
# §4.1 grid's bottom 6 points sit far below the smallest
# positive eigenvalue -> mutually redundant portfolios
# (pairwise corr 1.000), a degenerate ensemble QP, and
# no heterogeneity for UPSA to exploit (cf. paper §4.2).
JITTER = 1e-10  # D7: numerical stabilizer for the small-z end
MIN_VALID_MONTHS = 60  # stocks must have a full 60m history (PIT-clean)
COST = 0.0  # gross of costs, like the paper


def _z_grid(F: np.ndarray) -> np.ndarray:
    """Ridge-penalty grid for this formation month (D11)."""
    if GRID_MODE == "paper":
        return PAPER_Z_GRID
    lam = _sample_eigenvalues(F)
    lam = lam[lam > 0]
    return np.logspace(np.log10(lam.min() / 10.0), np.log10(lam.max() * 10.0), 10)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]


def _load_membership() -> pd.DataFrame:
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> list:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


def _month_end_dates(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Each calendar month-end mapped to the last available trading close."""
    me = px.resample("ME").last().index
    idx = px.index
    out = []
    for t in me:
        cands = idx[idx <= t]
        if len(cands):
            out.append(cands.max())
    return pd.DatetimeIndex(sorted(set(out)))


# ---------------------------------------------------------------------------
# UPSA estimator core (paper eqs. 9, 14-17)
# ---------------------------------------------------------------------------
def _loo_portfolio_returns(F: np.ndarray, z_grid: np.ndarray, flavor: str = "meanvar") -> np.ndarray:
    """Leave-one-out returns of ridge (or ridge-GMV) portfolios.

    Paper eq. 14: pi_T,t(fz) = (zI + Sigma_T,t)^{-1} mu_T,t, R_T,t = pi' F_t.
    Computed for all t at once via the Sherman-Morrison formula the paper
    prescribes (footnote 10, Golub et al. 1979): with S = F'F, m = sum F,
    G = z(T-1)I + S, (G - F_t F_t')^{-1} m_t =
        G^{-1} m_t + G^{-1}F_t (F_t' G^{-1} m_t) / (1 - F_t' G^{-1} F_t).
    For flavor="minvar" the target vector m is replaced by ones and each
    LOO portfolio is sum-to-1 normalized (our D6 adaptation).
    Returns (L, T): LOO return of each ridge penalty at each left-out month.
    """
    T, N = F.shape
    S = F.T @ F  # (N, N) uncentered second-moment sum
    m = F.sum(axis=0) if flavor == "meanvar" else np.ones(N)
    L = len(z_grid)
    R = np.empty((L, T))
    tj = JITTER * float(np.trace(S)) / max(N, 1)
    for i, z in enumerate(z_grid):
        G = z * (T - 1) * np.eye(N) + S
        G.flat[:: N + 1] += tj
        A = np.linalg.solve(G, F.T)  # G^{-1} F' : (N, T)
        b = np.linalg.solve(G, m)  # G^{-1} m (or G^{-1} 1)
        q = np.einsum("nt,nt->t", F.T, A)  # F_t' G^{-1} F_t
        p = F @ b  # F_t' G^{-1} m
        denom = 1.0 - q
        tiny = np.abs(denom) < 1e-12
        denom = np.where(tiny, np.where(denom >= 0, 1e-12, -1e-12), denom)
        coef_mv = p / denom  # target 1 (not m - x): x'c/(1-x'u)
        coef = (p - q) / denom if flavor == "meanvar" else coef_mv
        if flavor == "meanvar":
            V = b[:, None] - A + A * coef[None, :]
        else:
            V = b[:, None] + A * coef[None, :]  # (G - vv')^{-1} 1
            d = V.sum(axis=0)
            d = np.where(np.abs(d) < 1e-12, 1.0, d)
            V = V / d[None, :]
        R[i] = np.einsum("nt,nt->t", V, F.T)  # pi_t' F_t
    return R


def _solve_ensemble_weights(mu_z: np.ndarray, Sig_z: np.ndarray) -> np.ndarray:
    """W* = argmax_{W >= 0} {W'mu_z - 1/2 W'Sig_z W}  (paper eq. 17).

    Non-negative QP solved exactly via NNLS on the Cholesky factor
    (min ||L'W - L^{-1} mu||^2 s.t. W >= 0); L-BFGS-B fallback.
    """
    from scipy.optimize import minimize, nnls

    L = len(mu_z)
    Sj = Sig_z + np.eye(L) * JITTER * max(1.0, float(np.trace(Sig_z)) / L)
    try:
        Lc = np.linalg.cholesky(Sj)
        W, _ = nnls(Lc.T, np.linalg.solve(Lc, mu_z))
        return W
    except np.linalg.LinAlgError:
        pass

    def neg_util(W):
        return 0.5 * W @ Sj @ W - W @ mu_z

    x0 = np.full(L, 1.0 / L)
    res = minimize(neg_util, x0, method="L-BFGS-B", bounds=[(0.0, None)] * L, options={"maxiter": 5000})
    return np.clip(res.x, 0.0, None)


def _insample_ridge(F: np.ndarray, z_grid: np.ndarray, flavor: str = "meanvar") -> np.ndarray:
    """In-sample ridge portfolios pi(fz) = (zI + Sigma-bar)^{-1} mu-bar.

    Paper eq. 4/5 in PC-free form. For minvar: w(z) normalized sum-to-1.
    Returns (L, N).
    """
    T, N = F.shape
    S = F.T @ F / T  # Sigma-bar (uncentered, paper eq. 13)
    mu = F.mean(axis=0) if flavor == "meanvar" else np.ones(N)
    out = np.empty((len(z_grid), N))
    tj = JITTER * float(np.trace(S)) / max(N, 1)
    for i, z in enumerate(z_grid):
        G = z * np.eye(N) + S
        G.flat[:: N + 1] += tj
        w = np.linalg.solve(G, mu)
        if flavor == "minvar":
            s = w.sum()
            w = w / s if abs(s) > 1e-12 else w
        out[i] = w
    return out


def _sample_eigenvalues(F: np.ndarray) -> np.ndarray:
    """Eigenvalues of the uncentered second moment Sigma-bar = F'F/T.

    Dual-space trick when N > T (mirrors the authors' official
    implementation: sums run over the available eigenvalues).
    """
    T, N = F.shape
    if N <= T:
        return np.linalg.eigvalsh(F.T @ F / T)
    return np.linalg.eigvalsh(F @ F.T / T)


def _normalize_footnote17(w: np.ndarray, F: np.ndarray, z_grid: np.ndarray, ensemble: np.ndarray) -> np.ndarray:
    """Paper's footnote-17 normalization, implemented EXACTLY as in the
    authors' official reproduction code (github.com/pourmohammadimohammad/
    Universal_Portfolio_Shrinkage, src/upsa/upsa.py::get_upsa_weights):

        f_j   = sum_i ensemble[i] / (lambda_j + z_i)   # shrunk precision eigs
        scale = sum_j (1 / f_j) / sum_j lambda_j        # trace-scaled
        w     <- w * scale

    i.e. the shrunk covariance eigenvalues (1/f_j) are trace-scaled to sum
    to the same total as the sample eigenvalues. For the ridge benchmark,
    ensemble is a one-hot vector on the selected z (their get_ridge_weights).
    D5 (docstring) documents this reading of footnote 17.
    """
    lam = _sample_eigenvalues(F)
    lam = np.maximum(lam, 0.0)
    f = ensemble @ (1.0 / (lam.reshape(1, -1) + z_grid.reshape(-1, 1)))
    f = np.maximum(f, 1e-300)
    denom = lam.sum()
    scale = float((1.0 / f).sum() / denom) if denom > 0 else 1.0
    if np.isfinite(scale) and scale > 0:
        w = w * scale
    return w


def _upsa_weights(F: np.ndarray, flavor: str = "meanvar") -> tuple:
    """Full UPSA estimator: LOO moments -> W* -> ridge-ensemble portfolio.

    Paper eqs. 15 (LOO moments), 17 (W*), 9+16 (ensemble shrinkage
    portfolio). Returns (weights (N,), diagnostics dict).
    """
    z_grid = _z_grid(F)
    R = _loo_portfolio_returns(F, z_grid, flavor)  # (L, T)
    mu_z = R.mean(axis=1)
    Sig_z = (R @ R.T) / R.shape[1]
    W = _solve_ensemble_weights(mu_z, Sig_z)
    P = _insample_ridge(F, z_grid, flavor)  # (L, N)
    w = (W[:, None] * P).sum(axis=0)
    if flavor == "meanvar":
        w = _normalize_footnote17(w, F, z_grid, W)
    else:
        s = w.sum()
        w = w / s if abs(s) > 1e-12 else w
    return w, {"W": W, "mu_z": mu_z, "n_active": int((W > 1e-12).sum())}


def _ridge_baseline_weights(F: np.ndarray, flavor: str = "meanvar") -> tuple:
    """Paper's Ridge benchmark: single z in Z selected by LOO.

    Selection rule follows the authors' official reproduction code
    (_compute_upsa: best_z = argmax_z mean_z / vol_z); the paper TEXT
    (§4.1) says "maximizes expected quadratic utility" — the code's
    mean/vol rule is what the reproduction package actually implements,
    so we follow the code and note the discrepancy (D9).
    """
    z_grid = _z_grid(F)
    R = _loo_portfolio_returns(F, z_grid, flavor)  # (L, T)
    mu_z = R.mean(axis=1)
    vol_z = R.std(axis=1)
    vol_z = np.where(vol_z > 1e-12, vol_z, 1e-12)
    i = int(np.argmax(mu_z / vol_z))
    w = _insample_ridge(F, z_grid[i : i + 1], flavor)[0]
    if flavor == "meanvar":
        onehot = np.zeros(len(z_grid))
        onehot[i] = 1.0
        w = _normalize_footnote17(w, F, z_grid, onehot)
    else:
        s = w.sum()
        w = w / s if abs(s) > 1e-12 else w
    return w, {"z_star": float(z_grid[i]), "sharpe_star": float(mu_z[i] / vol_z[i])}


# ---------------------------------------------------------------------------
# Registry, Algo, results
# ---------------------------------------------------------------------------
UPSA_MODE_REGISTRY = {
    "upsa_meanvar_sp500": {
        "label": "UPSA mean-variance, S&P 500 PIT (paper-faithful)",
        "method": "upsa",
        "flavor": "meanvar",
    },
    "upsa_minvar_sp500": {
        "label": "UPSA min-variance, S&P 500 PIT (D6 adaptation)",
        "method": "upsa",
        "flavor": "minvar",
    },
    "ridge_baseline": {
        "label": "Single best-z ridge mean-variance (paper's benchmark)",
        "method": "ridge",
        "flavor": "meanvar",
    },
    "ridge_minvar_sp500": {
        "label": "Single best-z ridge min-variance (min-var comparator)",
        "method": "ridge",
        "flavor": "minvar",
    },
}
MODE_REGISTRY = UPSA_MODE_REGISTRY


@dataclass
class UpsaResults:
    mode: str
    dates: pd.DatetimeIndex  # OOS month-ends (returns realized over next month)
    equity: pd.Series
    weights: pd.DataFrame  # formation-date x ticker weights
    turnover: pd.Series  # monthly turnover
    stats: dict


class Upsa(Algo):
    """Universal Portfolio Shrinkage (Kelly-Malamud-Pourmohammadi-Trojani 2026)."""

    def __init__(self, method: str = "upsa", flavor: str = "meanvar", mode: str = "upsa_meanvar_sp500", **kwargs):
        super().__init__(min_history_days=252 * 5 + 30, **kwargs)
        self.method = method
        self.flavor = flavor
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Upsa":
        key = mode if mode in UPSA_MODE_REGISTRY else mode.lower()
        if key not in UPSA_MODE_REGISTRY:
            raise ValueError(f"Unknown UPSA mode: {mode}")
        cfg = UPSA_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Upsa(method=cfg["method"], flavor=cfg["flavor"], mode=key, **kwargs)

    def _weights_for(self, F: np.ndarray):
        if self.method == "upsa":
            return _upsa_weights(F, self.flavor)
        return _ridge_baseline_weights(F, self.flavor)

    def run(self, price_df: pd.DataFrame = None) -> UpsaResults:
        px = _load_panel().replace(0, np.nan)
        m = _load_membership()
        me = _month_end_dates(px)
        # Formation j uses month-ends j-60..j (60 monthly returns); OOS is j->j+1.
        form_idx = range(TRAIN_MONTHS, len(me) - 1)

        dates, rets, w_rows, turnos = [], [], [], []
        prev_w, prev_tickers = None, None
        n_univ = []
        for j in form_idx:
            t = me[j]
            t1 = me[j + 1]
            univ = [c for c in _pit_members(m, t) if c in px.columns]
            closes = px[univ].iloc[[px.index.get_loc(d) for d in me[j - TRAIN_MONTHS : j + 1]]]
            closes = closes.dropna(axis=1, how="any")
            if closes.shape[1] < 50:
                continue
            rets_m = closes.values[1:] / closes.values[:-1] - 1.0  # (60, N)
            if not np.isfinite(rets_m).all():
                continue
            tickers = closes.columns.tolist()
            F = rets_m
            w, _diag = self._weights_for(F)
            w = np.where(np.isfinite(w), w, 0.0)
            n_univ.append(len(tickers))

            # Next-month simple returns for the held tickers.
            p0 = px[tickers].loc[t].values
            p1 = px[tickers].loc[t1].values
            ok = np.isfinite(p0) & np.isfinite(p1) & (p0 > 0)
            rn = np.where(ok, p1 / np.where(p0 > 0, p0, np.nan) - 1.0, np.nan)
            wv = np.where(ok, w, 0.0)
            if self.flavor == "minvar":
                s = wv.sum()
                wv = wv / s if abs(s) > 1e-12 else wv
            rp = float(np.nansum(wv * np.where(np.isfinite(rn), rn, 0.0)))
            rp -= COST

            # Turnover vs drifted prior weights (aligned on common tickers).
            if prev_w is not None and len(prev_tickers):
                common = [c for c in tickers if c in prev_tickers]
                if common:
                    i0 = [prev_tickers.index(c) for c in common]
                    i1 = [tickers.index(c) for c in common]
                    pw = prev_w[i0]
                    r_c = rn[i1]
                    r_c = np.where(np.isfinite(r_c), r_c, 0.0)
                    drift = pw * (1.0 + r_c) / (1.0 + rp) if abs(1.0 + rp) > 1e-12 else pw
                    cw = wv[i1]
                    if self.flavor == "minvar":
                        s = cw.sum()
                        cw = cw / s if abs(s) > 1e-12 else cw
                    turno = 0.5 * float(np.abs(cw - drift).sum())
                else:
                    turno = 0.5 * float(np.abs(wv).sum())
            else:
                turno = 0.5 * float(np.abs(wv).sum())

            dates.append(t1)
            rets.append(rp)
            turnos.append(turno)
            w_rows.append(pd.Series(wv, index=tickers, name=t))
            prev_w, prev_tickers = wv, tickers

        dates = pd.DatetimeIndex(dates)
        rets = pd.Series(rets, index=dates)
        equity = (1.0 + rets).cumprod()
        equity.iloc[0] = 1.0 + rets.iloc[0]
        turnover = pd.Series(turnos, index=dates)
        weights = pd.DataFrame(w_rows)

        n = len(rets)
        years = n / 12.0
        cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0) if n else np.nan
        sharpe = float(rets.mean() / rets.std() * np.sqrt(12)) if n and rets.std() > 0 else np.nan
        roll_max = equity.cummax()
        maxdd = float((equity / roll_max - 1.0).min()) if n else np.nan
        stats = {
            "n_months": n,
            "oos_start": str(dates[0].date()) if n else None,
            "oos_end": str(dates[-1].date()) if n else None,
            "cagr": cagr,
            "sharpe": sharpe,
            "maxdd": maxdd,
            "mean_monthly_turnover": float(turnover.mean()) if n else np.nan,
            "mean_universe": float(np.mean(n_univ)) if n_univ else np.nan,
        }
        return UpsaResults(mode=self.mode, dates=dates, equity=equity, weights=weights, turnover=turnover, stats=stats)


def run_all_modes(verbose: bool = True) -> dict:
    """Run every registered mode; returns {mode: UpsaResults}."""
    out = {}
    for mode in UPSA_MODE_REGISTRY:
        algo = Upsa.from_registry(mode)
        res = algo.run()
        out[mode] = res
        if verbose:
            s = res.stats
            print(
                f"{mode:22s} n={s['n_months']:3d} "
                f"{s['oos_start']}->{s['oos_end']} "
                f"CAGR={s['cagr'] * 100:6.2f}% "
                f"Sharpe={s['sharpe']:5.2f} "
                f"MaxDD={s['maxdd'] * 100:6.2f}% "
                f"Turn={s['mean_monthly_turnover'] * 100:5.2f}%/mo "
                f"N~{s['mean_universe']:5.0f}"
            )
    return out


if __name__ == "__main__":
    run_all_modes()

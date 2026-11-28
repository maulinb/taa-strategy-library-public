#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASYM-STICKY-NCO — Supriadi (2026), arXiv:2611.05310.

Walk-forward sector rotation. Each month-end, an expanding two-state
Gaussian HMM on SPY and VIX, with a sticky transition prior, picks a
bull or bear objective. Downside semi-covariance is estimated on the
prior 24 months, Ward-clustered into three groups, and allocated with
nested clustered optimization. Weights known at the close earn the
next session (the runner's single shift).

ML-GATE EXCEPTION: The President approved an override of the 17 October
2026 ML gate for this strategy only, on November 8, 2026. The gate is
not changed anywhere else. AEGIS stays a data stub. No other module
may cite this approval.

PLACEMENT: this file is research/sandbox/sandbox_strategy_asymnco.py.
Promotion to the repo root has not been approved. Do not copy it to
strategy_asymnco.py.

SOURCE:
  - Paper: Supriadi, "Asymmetric Downside-Risk Nested Clustered
    Optimization with Sticky Regime Dynamics", arXiv:2611.05310 (2026).
    https://arxiv.org/abs/2611.05310 (HTML read 2026-11-08).
  - Replication status: RULE REPLICATION of Algorithm 1 and equations
    (2)-(10), Table I window August 2020-December 2025. Not the older
    Regime-NCO paper (arXiv:2610.27751).
  - What was implemented: 11 sector ETFs. Monthly decision at the last
    trading day. 24-month Bawa-Lindenberg downside semi-covariance
    against the lagged ^IRX monthly yield. Spectral ridge epsilon
    1e-6. Ward clustering on the angular distance into 3 groups.
    Expanding Gaussian HMM on [SPY monthly return, z-scored VIX],
    z-score computed on that same expanding history. Sticky prior
    kappa=0.30 applied to the fitted transition matrix. Regime
    switches only when the one-step-ahead bull probability crosses
    0.65, matching Algorithm 1 lines 6-11, not a hard relabel every
    month. Bull objective is equation (9), bear is equation (10).
    Turnover penalty 0.015 is intra-cluster only. Inter-cluster stage
    has no turnover penalty. Final weights are the product of the two
    stages, renormalized. EM initialization is a deterministic split
    on the SPY-return feature (no RNG). The state with the higher
    mean SPY return is labeled Bull.
  - Deviations: (D1) Yahoo adjusted closes versus the paper's Yahoo
    pull; the cache end may pass December 2025. The comparison window
    is clipped to August 2020-December 2025. (D2) State labels are
    identified by the SPY-return mean. The paper does not say how EM
    states are aligned. (D3) The one-step predictive probability
    P(S_next | history through the decision month) is used, because
    Algorithm 1 sets p_bull from X_1:t-1 for the weight that earns
    period t. (D4) Intra-cluster w_prev is the previous full-book
    weight restricted to the cluster and renormalized. A new cluster
    starts from equal weight. (D5) ^IRX is the annualized percent
    yield; the monthly hurdle is yield/100/12, known at the month-end.
    (D6) No transaction-cost drag beyond the turnover penalty inside
    the optimizer. The paper's Table I turnover is a statistic, not
    a cost. (D7) scipy Ward is run on the condensed angular distance,
    which is the usual NCO call. Ward is exactly Euclidean only when
    the distance is Euclidean.
  - Published Table I, Aug 2020-Dec 2025, 65 months: CAGR 13.41%,
    vol 17.71%, Sharpe 0.63, max DD -14.22%. Sharpe is excess of the
    monthly 13-week bill. SPY on that window: CAGR 16.36%, Sharpe
    0.86, max DD -23.93%.
  - Validation. The literature-scan daily cache is not in this
    checkout. On the pinned month-end file
    data/asymstickynco_monthly.csv, August 2020-December 2025, this
    engine prints CAGR 10.3419%, excess Sharpe 0.543, MaxDD -15.5603%
    (2026-11-10). That matches the earlier pinned-panel print of
    10.34% / 0.54 / -15.56%. The thread pin did not move it. The
    recorded litscan print remains 10.39% / 0.55 / -15.63%. Table I
    is 13.41 / 0.63 / -14.22. Partial. The sticky file's paper_author
    mode is the reading that reproduces the table.

ALGORITHM INTUITION:
  Sectors that fall together should sit in the same risk bucket, and
  the bucket should be built from downside co-movement rather than
  from ordinary correlation, so a rally does not look like risk.
  A slow two-state model then decides whether the book is allowed to
  chase return (bull) or must only minimize downside variance (bear).
  The model is sticky on purpose: it does not flip because one month
  was noisy.

WHEN IT WORKS:
  On the paper's 65-month sample the book has a smaller max drawdown
  than SPY (-14.22% vs -23.93%) and a higher Calmar, with a lower
  CAGR and a lower Sharpe than SPY. The claimed win is the 2022
  drawdown, not a higher Sharpe.

WHEN IT DOESN'T:
  The paper's own table: volatility 17.71% vs SPY 15.58%, Sharpe 0.63
  vs 0.86. PBO on the hyperparameter grid is 0.85. A 65-month window
  is short. EM state labels can swap if the SPY-return means cross.
  Eleven sector ETFs still all fall together in a crash, so the
  clustering cannot create a hedge the universe does not contain.

PAPER-UNIQUE ITEMS:
  - Universe: XLK XLF XLV XLE XLI XLY XLP XLU XLB XLRE XLC. SPY and
    ^VIX are signals. ^IRX is the hurdle. Not a stock basket.
  - Lookback: 24 months, rolling, for semi-covariance and means.
    HMM is expanding, not rolling.
  - kappa=0.30, delta=0.65, gamma=1.2, lambda_turn=0.015 intra only.
  - Bull objective is equation (9), a utility, not a Sortino ratio.
  - Clusters: 3, Ward, downside angular distance.
  - w_0 = 1/N, S_0 = Bull.
  - Decision at month-end close, earned next session. No inner shift.
  - ML-gate exception: President, November 8, 2026. This file only.

DRAWDOWN ANATOMY:
  Observed. Monthly equity over Aug 2020-Dec 2025 has max DD -15.63%
  (paper -14.22%). The daily path inside that window is deeper:
  1. 2025-02-19 to 2025-04-08, -23.18%, recovered 2025-06-16.
     This is also the full-sample daily max drawdown. The monthly
     marks do not show the April 2025 intra-month low, which is why
     the monthly DD is -15.63% rather than -23%.
  2. 2022-04-20 to 2022-10-07, -17.57% daily, recovered 2023-09-05.
     The paper's figure 2 attributes its -14.22% max to 2022. Our
     2022 leg is in that neighborhood and is not the deepest daily hole.
  3. 2024-04-05 to 2024-08-07, -15.44% daily, recovered 2024-11-07.

WHERE TO FIND RESULTS:
  - Placement: research/sandbox/sandbox_strategy_asymnco.py only.
    Not promoted. The runner does not load research/.
  - Paper map: data/paper_algorithm_map.csv (search "asymnco").
  - Validation script: python3 research/sandbox/sandbox_strategy_asymnco.py
    The script applies the runner's single shift to the AlgoResult.
  - Spec: docs/specs/strategy_asymnco.md
  - PDF: docs/literature/supriadi_2026_asymnco.pdf
  - Source note: docs/literature/supriadi_2026_asymnco/source.md

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import ctypes
import os
import sys

# Before numpy. See sandbox_strategy_asymstickynco for why the thread
# count has to be fixed at BLAS load time, not after the first GEMM.
for _thr_key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "RAYON_NUM_THREADS",
):
    os.environ[_thr_key] = "1"

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

# President, November 8, 2026: ML-gate override for this strategy only.
PRESIDENT_APPROVAL = "2026-11-08"

SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]
LOOKBACK = 24
KAPPA = 0.30
DELTA = 0.65
GAMMA = 1.2
LAMBDA_TURN = 0.015
N_CLUSTERS = 3
HMM_ITER = 30
RIDGE = 1e-6

ASYMNCO_MODE_REGISTRY = {
    "published": {
        "tickers": {
            "tech": "XLK",
            "financials": "XLF",
            "health": "XLV",
            "energy": "XLE",
            "industrials": "XLI",
            "discretionary": "XLY",
            "staples": "XLP",
            "utilities": "XLU",
            "materials": "XLB",
            "realestate": "XLRE",
            "communications": "XLC",
            "market": "SPY",
            "vix": "^VIX",
            "bill": "^IRX",
        },
        "params": {},
        "description": "Algorithm 1, published constants, 11 sector ETFs.",
    }
}

DATA_SOURCES = {
    "yahoo": SECTORS + ["SPY", "^VIX", "^IRX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv"],
}

# Clarabel 0.11 defaults, with the thread pool forced to 1. max_threads=0
# means "every core", and that reduction order moves a solved weight by
# ~1e-9. The tolerances are the solver defaults, written out so a later
# Clarabel default cannot move the book silently.
CLARABEL_OPTS = {
    "max_threads": 1,
    "max_iter": 200,
    "tol_gap_abs": 1e-8,
    "tol_gap_rel": 1e-8,
    "tol_feas": 1e-8,
    "tol_infeas_abs": 1e-8,
    "tol_infeas_rel": 1e-8,
    "verbose": False,
}


def _pin_blas_threads(n=1):
    """Same pin as the sticky file. See that docstring for the root cause."""
    n = int(n)
    for key in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
        "RAYON_NUM_THREADS",
    ):
        os.environ[key] = str(n)
    try:
        lines = open("/proc/self/maps", encoding="utf-8", errors="ignore").read().splitlines()
    except OSError:
        return
    seen = set()
    for line in lines:
        parts = line.split()
        if len(parts) < 6:
            continue
        path = parts[-1]
        if path in seen or not path.startswith("/"):
            continue
        low = path.lower()
        if "blas" not in low and "gomp" not in low and "mkl" not in low and "iomp" not in low:
            continue
        seen.add(path)
        try:
            dll = ctypes.CDLL(path)
        except OSError:
            continue
        for name in ("openblas_set_num_threads", "mkl_set_num_threads", "omp_set_num_threads"):
            fn = getattr(dll, name, None)
            if fn is None:
                continue
            fn.argtypes = [ctypes.c_int]
            fn.restype = None
            fn(n)


_pin_blas_threads(1)


def _log_emit(X, means, covs):
    """Log N(x | mean, cov) for each state. X is (T, D)."""
    T, D = X.shape
    K = means.shape[0]
    out = np.empty((T, K))
    for k in range(K):
        cov = covs[k]
        sign, logdet = np.linalg.slogdet(cov)
        if sign <= 0:
            cov = cov + 1e-3 * np.eye(D)
            sign, logdet = np.linalg.slogdet(cov)
        prec = np.linalg.inv(cov)
        d = X - means[k]
        quad = np.einsum("ti,ij,tj->t", d, prec, d)
        out[:, k] = -0.5 * (D * np.log(2 * np.pi) + logdet + quad)
    return out


def _forward_backward(log_start, log_trans, log_emit):
    """gamma (T, K), xi (T-1, K, K). log_trans[j, k] = log P(k | j)."""
    T, K = log_emit.shape
    log_alpha = np.empty((T, K))
    log_alpha[0] = log_start + log_emit[0]
    for t in range(1, T):
        for k in range(K):
            log_alpha[t, k] = log_emit[t, k] + np.logaddexp.reduce(log_alpha[t - 1] + log_trans[:, k])
    log_beta = np.zeros((T, K))
    for t in range(T - 2, -1, -1):
        for k in range(K):
            log_beta[t, k] = np.logaddexp.reduce(log_trans[k] + log_emit[t + 1] + log_beta[t + 1])
    log_gamma = log_alpha + log_beta
    log_gamma -= np.logaddexp.reduce(log_gamma, axis=1)[:, None]
    gamma = np.exp(log_gamma)
    xi = np.zeros((T - 1, K, K))
    for t in range(T - 1):
        log_xi = log_alpha[t][:, None] + log_trans + log_emit[t + 1][None, :] + log_beta[t + 1][None, :]
        log_xi -= np.logaddexp.reduce(log_xi.ravel())
        xi[t] = np.exp(log_xi)
    return gamma, xi


def fit_hmm(X):
    """Deterministic 2-state Gaussian HMM. Returns P(next state is Bull).

    No RNG. The init is a mergesort rank split. BLAS is pinned to one
    thread before the fit so the einsum / covariance GEMM cannot change
    the filtered probability with the process thread count.

    Init splits the sample on the SPY-return column. No RNG. The Bull
    state is the one with the higher fitted mean of that column. The
    sticky prior is applied to the transition matrix after EM. The
    returned probability is the one-step prediction from the filtered
    distribution of the last observation.
    """
    _pin_blas_threads(1)
    X = np.asarray(X, dtype=float)
    T, D = X.shape
    if T < 8:
        raise RuntimeError(f"HMM needs at least 8 months, got {T}")
    order = np.argsort(X[:, 0], kind="mergesort")
    mid = max(T // 2, 2)
    groups = [order[:mid], order[mid:]]
    means = np.stack([X[g].mean(axis=0) for g in groups])
    covs = []
    for g in groups:
        if len(g) < 2:
            covs.append(np.cov(X.T) + 1e-3 * np.eye(D))
        else:
            covs.append(np.atleast_2d(np.cov(X[g].T)) + 1e-3 * np.eye(D))
    covs = np.stack(covs)
    trans = np.array([[0.85, 0.15], [0.15, 0.85]])
    start = np.array([0.5, 0.5])
    for _ in range(HMM_ITER):
        log_b = _log_emit(X, means, covs)
        gamma, xi = _forward_backward(np.log(np.clip(start, 1e-6, None)), np.log(np.clip(trans, 1e-6, None)), log_b)
        if not np.isfinite(gamma).all():
            break
        start = np.clip(gamma[0], 1e-6, None)
        start = start / start.sum()
        acc = xi.sum(axis=0) + 1e-6
        trans = acc / acc.sum(axis=1, keepdims=True)
        nk = gamma.sum(axis=0) + 1e-8
        means = (gamma.T @ X) / nk[:, None]
        for k in range(2):
            d = X - means[k]
            cov = (d * gamma[:, k][:, None]).T @ d / nk[k]
            covs[k] = 0.5 * (cov + cov.T) + 1e-3 * np.eye(D)
    sticky = np.empty_like(trans)
    for j in range(2):
        for k in range(2):
            if j == k:
                sticky[j, k] = (trans[j, k] + KAPPA) / (1.0 + KAPPA)
            else:
                sticky[j, k] = trans[j, k] / (1.0 + KAPPA)
    sticky = sticky / sticky.sum(axis=1, keepdims=True)
    bull = int(np.argmax(means[:, 0]))
    log_b = _log_emit(X, means, covs)
    gamma, _ = _forward_backward(np.log(np.clip(start, 1e-6, None)), np.log(np.clip(sticky, 1e-6, None)), log_b)
    if not np.isfinite(gamma).all():
        raise RuntimeError("HMM forward-backward was not finite")
    pred = gamma[-1] @ sticky
    return float(pred[bull])


def _downside_cov(rets, tau):
    """Equation (3). rets is (T, N), tau is (T,) monthly hurdles."""
    short = np.minimum(rets - tau[:, None], 0.0)
    sigma = (short.T @ short) / short.shape[0]
    sigma = 0.5 * (sigma + sigma.T)
    eig = np.linalg.eigvalsh(sigma)
    lam = float(eig.min()) if len(eig) else 0.0
    sigma = sigma + max(0.0, RIDGE - lam) * np.eye(sigma.shape[0])
    return sigma


def _distance(sigma):
    d = sigma.shape[0]
    rho = np.eye(d)
    for i in range(d):
        for j in range(i + 1, d):
            den = np.sqrt(sigma[i, i] * sigma[j, j])
            val = 0.0 if den <= 0 else float(np.clip(sigma[i, j] / den, -1.0, 1.0))
            rho[i, j] = rho[j, i] = val
    dist = np.sqrt(np.maximum(0.5 * (1.0 - rho), 0.0))
    np.fill_diagonal(dist, 0.0)
    return 0.5 * (dist + dist.T)


def _clusters(sigma):
    dist = _distance(sigma)
    if dist.shape[0] <= N_CLUSTERS:
        return np.arange(1, dist.shape[0] + 1)
    condensed = squareform(dist, checks=False)
    # Numerical zeros can make condensed slightly negative.
    condensed = np.maximum(condensed, 0.0)
    tree = linkage(condensed, method="ward")
    return fcluster(tree, t=N_CLUSTERS, criterion="maxclust")


def _optimize(mu, sigma, w_prev, kind, rf, lam):
    """Long-only simplex. kind is 'bull' or 'bear'. lam is the L1 penalty."""
    _pin_blas_threads(1)
    import cvxpy as cp

    n = len(mu)
    if n == 1:
        return np.array([1.0])
    sigma = 0.5 * (sigma + sigma.T) + 1e-8 * np.eye(n)
    w = cp.Variable(n)
    excess = mu @ w - rf
    turn = cp.norm1(w - w_prev)
    if kind == "bull":
        obj = 0.5 * cp.quad_form(w, sigma) - GAMMA * excess + lam * turn
    elif kind == "bear":
        obj = cp.quad_form(w, sigma) + lam * turn
    else:
        raise ValueError(kind)
    prob = cp.Problem(cp.Minimize(obj), [cp.sum(w) == 1, w >= 0])
    # One solver. A second solver is a different book, which is the
    # failure mode §8.6 forbids. Clarabel's thread pool is pinned to 1.
    try:
        prob.solve(solver=cp.CLARABEL, **CLARABEL_OPTS)
    except cp.SolverError as exc:
        raise RuntimeError(f"NCO solver failed ({kind}, n={n})") from exc
    if w.value is None or not np.isfinite(w.value).all():
        raise RuntimeError(f"NCO solver failed ({kind}, n={n})")
    out = np.clip(np.asarray(w.value, dtype=float).ravel(), 0.0, None)
    total = out.sum()
    if total <= 0:
        raise RuntimeError(f"NCO solver returned an empty book ({kind})")
    return out / total


def _nco(rets, tau, mu, rf, kind, w_prev):
    """Nested clustered optimization. rets is (T, N)."""
    sigma = _downside_cov(rets, tau)
    labels = _clusters(sigma)
    n = rets.shape[1]
    intra = np.zeros(n)
    cluster_ids = sorted(set(int(x) for x in labels))
    cluster_rets = []
    cluster_prev = []
    for cid in cluster_ids:
        members = np.where(labels == cid)[0]
        prev = w_prev[members]
        if prev.sum() <= 1e-12:
            prev = np.full(len(members), 1.0 / len(members))
        else:
            prev = prev / prev.sum()
        w_i = _optimize(mu[members], sigma[np.ix_(members, members)], prev, kind, rf, LAMBDA_TURN)
        intra[members] = w_i
        cluster_rets.append(rets[:, members] @ w_i)
        cluster_prev.append(float(w_prev[members].sum()))
    c_rets = np.column_stack(cluster_rets)
    c_mu = c_rets.mean(axis=0)
    c_prev = np.asarray(cluster_prev, dtype=float)
    if c_prev.sum() <= 1e-12:
        c_prev = np.full(len(cluster_ids), 1.0 / len(cluster_ids))
    else:
        c_prev = c_prev / c_prev.sum()
    w_c = _optimize(c_mu, _downside_cov(c_rets, tau), c_prev, kind, rf, 0.0)
    out = np.zeros(n)
    for wgt, cid in zip(w_c, cluster_ids, strict=True):
        members = np.where(labels == cid)[0]
        out[members] = intra[members] * wgt
    total = out.sum()
    return out / total


def month_end_frame(prices, cols):
    """Last row of each calendar month for the requested columns."""
    px = prices[cols].dropna(how="any")
    if px.empty:
        raise RuntimeError(f"no complete month for {cols}")
    return px.groupby(px.index.to_period("M")).tail(1)


def decisions_from_monthly(sector_px, spy_px, vix_px, irx_px):
    """Month-end target weights. Index is the decision date.

    The weight at month-end m uses returns and the HMM through m, and is
    the book for the following month. Leading months without a full
    24-month window are absent, not zero.
    """
    _pin_blas_threads(1)
    sec = sector_px[SECTORS].astype(float)
    r = sec.pct_change()
    spy_r = spy_px.astype(float).pct_change()
    vix = vix_px.astype(float)
    # ^IRX is an annualized percent. Monthly hurdle.
    tau = irx_px.astype(float) / 100.0 / 12.0
    dates = list(sec.index)
    w_prev = np.full(len(SECTORS), 1.0 / len(SECTORS))
    state = "Bull"
    rows = []
    idx = []
    for i, dt in enumerate(dates):
        if i < LOOKBACK:
            continue
        window = r.iloc[i - LOOKBACK + 1 : i + 1]
        if window.isna().any().any() or not np.isfinite(tau.iloc[i]):
            continue
        hist = pd.DataFrame({"spy": spy_r, "vix": vix}).iloc[: i + 1].dropna()
        if len(hist) < LOOKBACK:
            continue
        z = (hist["vix"] - hist["vix"].mean()) / hist["vix"].std(ddof=1)
        X = np.column_stack([hist["spy"].to_numpy(), z.to_numpy()])
        if not np.isfinite(X).all():
            continue
        p_bull = fit_hmm(X)
        if state == "Bull" and (1.0 - p_bull) >= DELTA:
            state = "Bear"
        elif state == "Bear" and p_bull >= DELTA:
            state = "Bull"
        rets = window.to_numpy(dtype=float)
        hurdles = tau.reindex(window.index).to_numpy(dtype=float)
        mu = rets.mean(axis=0)
        rf = float(hurdles[-1])
        kind = "bull" if state == "Bull" else "bear"
        w = _nco(rets, hurdles, mu, rf, kind, w_prev)
        rows.append(w)
        idx.append(dt)
        w_prev = w
    out = pd.DataFrame(rows, index=pd.DatetimeIndex(idx), columns=SECTORS)
    out.attrs["last_state_count"] = len(rows)
    return out


def weights_on_daily(prices):
    """Decision-date daily weights. NaN before the first month-end decision."""
    sec_m = month_end_frame(prices, SECTORS)
    spy_m = month_end_frame(prices, ["SPY"])["SPY"].reindex(sec_m.index)
    vix_m = month_end_frame(prices, ["^VIX"])["^VIX"].reindex(sec_m.index).ffill()
    irx_m = month_end_frame(prices, ["^IRX"])["^IRX"].reindex(sec_m.index).ffill()
    common = sec_m.dropna().index.intersection(spy_m.dropna().index)
    common = common.intersection(vix_m.dropna().index).intersection(irx_m.dropna().index)
    dec = decisions_from_monthly(sec_m.loc[common], spy_m.loc[common], vix_m.loc[common], irx_m.loc[common])
    daily = pd.DataFrame(np.nan, index=prices.index, columns=SECTORS)
    daily.loc[dec.index.intersection(daily.index)] = dec
    # Forward-fill the decision onto later sessions. The runner shifts once,
    # so the month-end close's weight earns the next day and stays until
    # the next decision replaces it. Leading NaNs stay NaN.
    return daily.ffill(), dec


class AsymNCO(Algo):
    """Walk-forward Asym-Sticky-NCO. ML-gate exception, November 8, 2026."""

    def __init__(self, mode="published"):
        super().__init__()
        if mode not in ASYMNCO_MODE_REGISTRY:
            raise ValueError(f"Unknown asymnco mode: {mode}")
        self.mode = mode
        cfg = ASYMNCO_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @classmethod
    def from_registry(cls, mode, **kwargs):
        if mode not in ASYMNCO_MODE_REGISTRY:
            raise ValueError(f"Unknown asymnco mode: {mode}")
        cfg = ASYMNCO_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        return cls(mode=mode)

    def prepare_panel(self, panel):
        """Keep sector history. Forward-fill VIX and the T-bill yield onto
        the sector calendar before the common-row drop, so one missing
        yield print does not delete a session. Signals still use only
        month-end values known on that date.
        """
        out = panel.copy()
        for col in ("^VIX", "^IRX"):
            if col in out.columns:
                out[col] = out[col].ffill()
        need = [c for c in SECTORS + ["SPY", "^VIX", "^IRX"] if c in out.columns]
        return out.dropna(subset=need)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        """Decision-date weights. The runner applies the one shift.

        Disk reads sit inside ``if prices_daily is None``. A supplied
        panel is the price source.
        """
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            path = os.path.join(REPO, "data", "litscan_20261108_prices.csv")
            prices_daily = pd.read_csv(path, index_col=0, parse_dates=True)
        need = list(self.tickers.values())
        missing = [c for c in need if c not in prices_daily.columns]
        if missing:
            raise RuntimeError(f"asymnco prices_daily missing {missing}")
        panel = self.prepare_panel(prices_daily)
        b, _dec = weights_on_daily(panel)
        x = panel[SECTORS] / panel[SECTORS].shift(1)
        return AlgoResult(x, b, initial_wealth=initial_wealth)

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def _stats_from_b(prices, B):
    """Economic returns with the runner's single shift, for main()."""
    X = prices[SECTORS] / prices[SECTORS].shift(1)
    rets = (B.shift(1) * (X - 1.0)).sum(axis=1, min_count=1).dropna()
    eq = (1.0 + rets).cumprod()
    years = len(rets) / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else float("nan")
    vol = float(rets.std(ddof=1) * np.sqrt(252.0))
    sharpe = float(rets.mean() / rets.std(ddof=1) * np.sqrt(252.0))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return rets, {"cagr": cagr, "vol": vol, "sharpe": sharpe, "maxdd": maxdd, "n": int(len(rets))}


def _paper_window_stats(rets, irx):
    """Monthly excess Sharpe, August 2020 through December 2025."""
    r = rets.loc["2020-08-01":"2025-12-31"]
    if r.empty:
        return None
    monthly = (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0
    monthly.index = monthly.index.to_timestamp("M")
    hurdle = irx.reindex(r.index).ffill() / 100.0 / 12.0
    h_m = hurdle.groupby(hurdle.index.to_period("M")).last()
    h_m.index = h_m.index.to_timestamp("M")
    both = pd.concat([monthly.rename("p"), h_m.rename("f")], axis=1).dropna()
    excess = both["p"] - both["f"]
    eq = (1.0 + both["p"]).cumprod()
    n = len(both)
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    vol = float(both["p"].std(ddof=1) * np.sqrt(12.0))
    sharpe = float(excess.mean() / both["p"].std(ddof=1) * np.sqrt(12.0))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"n": n, "cagr": cagr, "vol": vol, "sharpe": sharpe, "maxdd": maxdd}


def main():
    path = os.path.join(REPO, "data", "litscan_20261108_prices.csv")
    if not os.path.exists(path):
        raise RuntimeError(f"missing {path}; the ETF cache from the literature-scan build is required for main()")
    tickers = SECTORS + ["SPY", "^VIX", "^IRX"]
    px = pd.read_csv(path, index_col=0, parse_dates=True)
    missing = [t for t in tickers if t not in px.columns]
    if missing:
        raise RuntimeError(f"{path} missing {missing}")
    px = px[tickers].sort_index()
    px["^VIX"] = px["^VIX"].ffill()
    px["^IRX"] = px["^IRX"].ffill()
    px = px.dropna()
    algo = AsymNCO.from_registry("published")
    panel = algo.prepare_panel(px)
    res = algo.run(panel)
    rets, st = _stats_from_b(panel, res.B)
    paper = _paper_window_stats(rets, panel["^IRX"])
    print("ASYM-STICKY-NCO full:", st)
    print("paper window Aug 2020-Dec 2025:", paper)
    print("PRESIDENT_APPROVAL", PRESIDENT_APPROVAL)
    sys.path.insert(0, os.path.dirname(__file__))
    from litscan_common import fmp_report

    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared regime-model utilities for the strategy library (numpy + numba).

Used by:
  - strategy_shu_jump.py  (statistical jump model 0/1 + HMM 0/1 benchmark)
  - strategy_verma_hmm.py (3-state Gaussian HMM rotation)

Two estimators:
  1. Gaussian HMM via EM (Rabiner; Zucchini, MacDonald & Langrock).
     fit_gaussian_hmm(X, n_states) -> dict with pi, A, means, covs, loglik.
     forward_filter(...) -> causal filtered state probabilities (Hamilton filter).
     viterbi(...) -> most-likely path (non-causal; for in-sample replication only).
  2. Statistical jump model (Bemporad et al. 2018; Nystrup et al. 2020a,b).
     min_{Theta,S} sum_t ||x_t - theta_{s_t}||^2 + lambda * sum_t 1(s_t != s_{t-1})
     fit_jump_model(X, lam) via coordinate descent (DP for S | Theta, closed-form
     centroids for Theta | S). jump_dp_path(X, centroids, lam) for online
     inference with fixed centroids (run on a trailing window, take last state).

Conventions: X is (T, D) float64, states are 0..K-1. All randomness seeded.

Speed (FX-SPEED-SHUJUMP-01, Oct 16 2026): the K=2 jump-model DP loop
(_jump_dp_k2) is compiled with numba.njit (no fastmath, so the IEEE
arithmetic and comparisons are unchanged and results are bitwise
identical). _jump_dp_k2_py is the same loop uncompiled, kept as the
reference. numba is a required dependency (requirements.txt, §6.5).
"""

import numpy as np

try:
    from numba import njit

    _HAS_NUMBA = True
except ImportError:
    # numba is optional: without it we fall back to the pure-Python
    # _jump_dp_k2_py (same results, slower). Keeps the library importable
    # in environments without numba (e.g. partial installs).
    _HAS_NUMBA = False
    njit = None


# ---------------------------------------------------------------------------
# Gaussian helpers
# ---------------------------------------------------------------------------
def _log_gaussian(X, means, covs, reg=1e-6):
    """Log N(x; mean_k, cov_k) for each t, k. X: (T,D), means: (K,D), covs: (K,D,D)."""
    T, D = X.shape
    K = means.shape[0]
    out = np.empty((T, K))
    for k in range(K):
        C = covs[k] + reg * np.eye(D)
        try:
            L = np.linalg.cholesky(C)
        except np.linalg.LinAlgError:
            C = C + 1e-4 * np.eye(D)
            L = np.linalg.cholesky(C)
        diff = X - means[k]
        # solve L z = diff'
        z = np.linalg.solve(L, diff.T).T
        quad = np.sum(z * z, axis=1)
        logdet = 2.0 * np.sum(np.log(np.diag(L)))
        out[:, k] = -0.5 * (D * np.log(2 * np.pi) + logdet + quad)
    return out


def _stationary(A):
    """Stationary distribution of a row-stochastic matrix."""
    w, v = np.linalg.eig(A.T)
    p = np.real(v[:, np.argmin(np.abs(w - 1.0))])
    p = np.maximum(p, 1e-12)
    return p / p.sum()


# ---------------------------------------------------------------------------
# Fast forward-backward (scalar Python loops; K is tiny so this beats
# per-step numpy dispatch by ~100x on T=3000).
# ---------------------------------------------------------------------------
def _lse2(a, b):
    m = a if a > b else b
    return m + np.log1p(np.exp(-abs(a - b)))


def _lse_list(vals):
    m = vals[0]
    for v in vals[1:]:
        if v > m:
            m = v
    s = 0.0
    for v in vals:
        s += np.exp(v - m)
    return m + np.log(s)


def _forward_backward(logE, logA, logpi):
    """Scaled forward-backward. Returns (loglik, gamma (T,K), xi_sum (K,K)).

    Python loop over t (sequential recursion) with numpy vectorization over
    the tiny K dimension; gamma/xi fully vectorized.
    """
    import math

    T, K = logE.shape
    log_alpha = np.empty((T, K))
    log_beta = np.empty((T, K))
    la = logpi + logE[0]
    m0 = la.max()
    ll = m0 + math.log(np.exp(la - m0).sum())
    log_alpha[0] = la - ll
    # forward
    for t in range(1, T):
        M = log_alpha[t - 1][:, None] + logA  # (K,K)
        mx = M.max(axis=0)
        new = logE[t] + mx + np.log(np.exp(M - mx).sum(axis=0))
        mx2 = new.max()
        s = mx2 + math.log(np.exp(new - mx2).sum())
        ll += s
        log_alpha[t] = new - s
    # backward
    log_beta[T - 1] = 0.0
    for t in range(T - 2, -1, -1):
        M = logA + logE[t + 1][None, :] + log_beta[t + 1][None, :]
        mx = M.max(axis=1)
        log_beta[t] = mx + np.log(np.exp(M - mx).sum(axis=1))
    # gamma (vectorized)
    lg = log_alpha + log_beta
    mx = lg.max(axis=1, keepdims=True)
    gamma = np.exp(lg - mx - np.log(np.exp(lg - mx).sum(axis=1, keepdims=True)))
    # xi summed over t (vectorized)
    tmp = log_alpha[:-1][:, :, None] + logA[None, :, :] + logE[1:][:, None, :] + log_beta[1:][:, None, :] - ll
    mx = tmp.max(axis=(1, 2), keepdims=True)
    xi_sum = np.exp(tmp - mx - np.log(np.exp(tmp - mx).sum(axis=(1, 2), keepdims=True))).sum(axis=0)
    return ll, gamma, xi_sum


# ---------------------------------------------------------------------------
# Gaussian HMM via EM
# ---------------------------------------------------------------------------
def fit_gaussian_hmm(X, n_states, n_restarts=5, max_iter=200, tol=1e-4, seed=0, reg=1e-6, verbose=False, init=None):
    """Fit a Gaussian HMM by EM. Returns dict(pi, A, means, covs, loglik, gamma).

    init: optional dict(pi, A, means, covs) to warm-start a single EM run
    (n_restarts is ignored when init is given).
    """
    rng = np.random.default_rng(seed)
    T, D = X.shape

    def _em_from(pi, A, means, covs):
        prev_ll = -np.inf
        it = 0
        for it in range(max_iter):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            logE = _log_gaussian(X, means, covs, reg)
            logA = np.log(np.maximum(A, 1e-300))
            logpi = np.log(np.maximum(pi, 1e-300))
            ll, gamma, xi_sum = _forward_backward(logE, logA, logpi)
            # M-step
            pi = gamma[0] / gamma[0].sum()
            A = xi_sum / np.maximum(gamma[:-1].sum(axis=0), 1e-300)[:, None]
            A = np.maximum(A, 1e-6)
            A = A / A.sum(axis=1, keepdims=True)
            Nk = gamma.sum(axis=0)
            means = (gamma.T @ X) / np.maximum(Nk, 1e-300)[:, None]
            for k in range(n_states):
                diff = X - means[k]
                covs[k] = (gamma[:, k][:, None] * diff).T @ diff / max(Nk[k], 1e-300)
                covs[k] += reg * np.eye(D)
            if abs(ll - prev_ll) < tol:
                break
            prev_ll = ll
        return dict(pi=pi, A=A, means=means, covs=covs, loglik=ll, gamma=gamma, iters=it)

    if init is not None:
        return _em_from(init["pi"].copy(), init["A"].copy(), init["means"].copy(), init["covs"].copy())

    best = None
    for r in range(n_restarts):
        # k-means++-style init for means
        idx = [rng.integers(T)]
        for _ in range(1, n_states):
            d2 = np.min(
                np.sum((X[:, None, :] - X[np.array(idx)][None, :, :]) ** 2, axis=2),
                axis=1,
            )
            probs = d2 / d2.sum()
            idx.append(rng.choice(T, p=probs))
        means = X[np.array(idx)].copy()
        covs = np.array([np.cov(X.T) + reg * np.eye(D) for _ in range(n_states)])
        pi = np.full(n_states, 1.0 / n_states)
        A = np.full((n_states, n_states), 1.0 / n_states)
        A = A * 0.9 + np.eye(n_states) * 0.1  # slight persistence bias
        A = A / A.sum(axis=1, keepdims=True)
        res = _em_from(pi, A, means, covs)
        if verbose:
            print(f"  restart {r}: loglik={res['loglik']:.1f} iters={res['iters']}")
        if best is None or res["loglik"] > best["loglik"]:
            best = res
    return best



def smoothed_probs(X, pi, A, means, covs, reg=1e-6):
    """Forward-backward posterior P(s_t | x_1..T) for fixed HMM parameters.

    Unlike forward_filter, this is non-causal and must only be used for
    in-sample regime-conditional estimation. The parameters are assumed to
    have already been fitted; this recomputes gamma after the final M-step.
    """
    logE = _log_gaussian(X, means, covs, reg)
    logA = np.log(np.maximum(A, 1e-300))
    logpi = np.log(np.maximum(pi, 1e-300))
    _, gamma, _ = _forward_backward(logE, logA, logpi)
    return gamma


def forward_filter(X, pi, A, means, covs, reg=1e-6):
    """Hamilton (forward) filter: P(s_t | x_1..t), causal. Returns (T, K)."""
    import math

    logE = _log_gaussian(X, means, covs, reg)
    logA = np.log(np.maximum(A, 1e-300))
    logpi = np.log(np.maximum(pi, 1e-300))
    T, K = logE.shape
    alpha = np.empty((T, K))
    la = logpi + logE[0]
    m0 = la.max()
    s = m0 + math.log(np.exp(la - m0).sum())
    alpha[0] = np.exp(la - s)
    for t in range(1, T):
        M = np.log(np.maximum(alpha[t - 1], 1e-300))[:, None] + logA
        mx = M.max(axis=0)
        new = logE[t] + mx + np.log(np.exp(M - mx).sum(axis=0))
        mx2 = new.max()
        s = mx2 + math.log(np.exp(new - mx2).sum())
        alpha[t] = np.exp(new - s)
    return alpha


def viterbi(X, pi, A, means, covs, reg=1e-6):
    """Most-likely state path (non-causal). Returns int array (T,)."""
    logE = _log_gaussian(X, means, covs, reg)
    logA = np.log(np.maximum(A, 1e-300))
    logpi = np.log(np.maximum(pi, 1e-300))
    T, K = logE.shape
    delta = np.empty((T, K))
    psi = np.empty((T, K), dtype=int)
    delta[0] = logpi + logE[0]
    for t in range(1, T):
        cand = delta[t - 1][:, None] + logA
        psi[t] = np.argmax(cand, axis=0)
        delta[t] = logE[t] + cand[psi[t], np.arange(K)]
    path = np.empty(T, dtype=int)
    path[-1] = int(np.argmax(delta[-1]))
    for t in range(T - 2, -1, -1):
        path[t] = psi[t + 1, path[t + 1]]
    return path


# ---------------------------------------------------------------------------
# Statistical jump model
# ---------------------------------------------------------------------------
def _jump_dp_k2_py(d0, d1, lam):
    """Specialized DP for K=2. d0, d1: (T,) squared distances to centroids.

    Pure-Python reference; _jump_dp_k2 below is this exact function
    compiled by numba (fastmath off)."""
    T = len(d0)
    C0 = np.empty(T)
    C1 = np.empty(T)
    p0 = np.empty(T, dtype=np.int8)
    p1 = np.empty(T, dtype=np.int8)
    C0[0] = d0[0]
    C1[0] = d1[0]
    for t in range(1, T):
        s0, j0 = C0[t - 1], C1[t - 1] + lam
        if s0 <= j0:
            C0[t] = d0[t] + s0
            p0[t] = 0
        else:
            C0[t] = d0[t] + j0
            p0[t] = 1
        s1, j1 = C1[t - 1], C0[t - 1] + lam
        if s1 <= j1:
            C1[t] = d1[t] + s1
            p1[t] = 1
        else:
            C1[t] = d1[t] + j1
            p1[t] = 0
    path = np.empty(T, dtype=np.int8)
    path[-1] = 0 if C0[-1] <= C1[-1] else 1
    for t in range(T - 2, -1, -1):
        path[t] = p0[t + 1] if path[t + 1] == 0 else p1[t + 1]
    return path


if _HAS_NUMBA:
    _jump_dp_k2 = njit(cache=True, fastmath=False)(_jump_dp_k2_py)
else:
    _jump_dp_k2 = _jump_dp_k2_py  # pure-Python fallback; same results, slower


def jump_dp_path(X, centroids, lam):
    """Optimal state sequence for fixed centroids via DP. X: (T,D), centroids: (K,D)."""
    if centroids.shape[0] == 2:
        d = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        return _jump_dp_k2(d[:, 0], d[:, 1], lam).astype(int)
    T = X.shape[0]
    K = centroids.shape[0]
    d2 = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)  # (T,K)
    C = np.empty((T, K))
    prev = np.empty((T, K), dtype=int)
    C[0] = d2[0]
    for t in range(1, T):
        stay = C[t - 1]
        # jump cost: min over j != k of C[t-1,j] + lam
        best_jump = np.empty(K)
        for k in range(K):
            mask = np.ones(K, dtype=bool)
            mask[k] = False
            best_jump[k] = np.min(C[t - 1][mask]) + lam if mask.any() else np.inf
        switch = np.minimum(stay, best_jump)
        for k in range(K):
            if best_jump[k] < stay[k]:
                cand = C[t - 1].copy()
                cand[k] = np.inf
                prev[t, k] = int(np.argmin(cand))
            else:
                prev[t, k] = k
        C[t] = d2[t] + switch
    path = np.empty(T, dtype=int)
    path[-1] = int(np.argmin(C[-1]))
    for t in range(T - 2, -1, -1):
        path[t] = prev[t + 1, path[t + 1]]
    return path


def _jump_objective(X, centroids, path, lam):
    d2 = np.sum((X - centroids[path]) ** 2)
    jumps = np.sum(path[1:] != path[:-1])
    return d2 + lam * jumps


def fit_jump_model(X, lam, n_states=2, max_iter=100, tol=1e-8, n_restarts=5, seed=0, verbose=False):
    """Coordinate descent for the statistical jump model. Returns (centroids, path, obj)."""
    rng = np.random.default_rng(seed)
    T, D = X.shape
    best = None
    for r in range(n_restarts):
        # farthest-point init
        idx = [int(rng.integers(T))]
        for _ in range(1, n_states):
            d2 = np.min(
                np.sum((X[:, None, :] - X[np.array(idx)][None, :, :]) ** 2, axis=2),
                axis=1,
            )
            idx.append(int(np.argmax(d2)))
        centroids = X[np.array(idx)].copy()
        prev_obj = np.inf
        for it in range(max_iter):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            path = jump_dp_path(X, centroids, lam)
            for k in range(n_states):
                sel = X[path == k]
                if len(sel) > 0:
                    centroids[k] = sel.mean(axis=0)
                else:  # empty state -> farthest point from other centroids
                    others = [j for j in range(n_states) if j != k]
                    d2 = np.min(
                        np.sum((X[:, None, :] - centroids[others][None, :, :]) ** 2, axis=2),
                        axis=1,
                    )
                    centroids[k] = X[int(np.argmax(d2))]
            obj = _jump_objective(X, centroids, path, lam)
            if prev_obj - obj < tol * max(1.0, prev_obj):
                break
            prev_obj = obj
        if verbose:
            print(f"  restart {r}: obj={obj:.3f} iters={it}")
        if best is None or obj < best[2]:
            best = (centroids.copy(), path.copy(), obj)
    return best


def jump_online_state(X_hist, centroids, lam, window=250):
    """Causal online regime: DP on trailing `window` days with fixed centroids,
    return last state. X_hist: (T,D) with the latest observation last."""
    w = X_hist[-window:] if len(X_hist) > window else X_hist
    path = jump_dp_path(w, centroids, lam)
    return int(path[-1])

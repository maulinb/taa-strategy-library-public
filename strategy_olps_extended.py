#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): rmr moved to research/sandbox/sandbox_strategy_olps_extended.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Extended Online Portfolio Selection: CORN / RMR / WMAMR / UP / EG / TPPT.

SOURCE:
  - Bin Li, Steven C. H. Hoi, Vivekanand Gopalkrishnan, "CORN:
    Correlation-driven Nonparametric Learning Approach for Portfolio
    Selection," ACM Trans. Intelligent Systems and Technology 2(3),
    2011 (doi 10.1145/1961189.1961193).
    Local PDF: docs/literature/priority/corn.pdf
    Status (corn / corn_w10 modes): RECONSTRUCTION FROM PAPER TEXT +
    SURVEY FORMULA. The correlation similarity set
      C_C(x_1^t, w) = { i : corr(x_{i-w}^{i-1}, x_{t-w+1}^t) >= rho }
    is the survey's Eq. (Li & Hoi, arXiv:1212.2129, Sec. 6.3); the
    paper then plays the log-optimal (BCRP) portfolio on the similar
    windows' next-day relatives. We approximate that log-optimal step
    with 50 exponentiated-gradient iterations (documented below).
  - Dingjiang Huang, Junlong Zhou, Bin Li, Shuigeng Zhou, Steven C. H.
    Hoi, "Robust Median Reversion Strategy for On-Line Portfolio
    Selection," 2013.
    Status (rmr / rmr_w10 modes): RECONSTRUCTION FROM PAPER TEXT +
    MLFINLAB DOCS. Prediction = L1 (geometric) median of the last w
    closes via the Modified Weiszfeld algorithm; portfolio update is
    the paper's Algorithm 2 (same PA form as OLMAR):
      b_{t+1} = b_t - min(0, (x~.b_t - eps)/||x~ - xbar 1||^2)(x~-xbar 1)
    Paper params: w = 5, eps = 5.
  - Tieming Gao, Yueting Zhang, "Weighted Moving Average Mean
    Reversion" (WMAMR), 2013.
    Status (wmamr / wmamr_w10 modes): RECONSTRUCTION FROM SECONDARY
    DESCRIPTIONS. Predicted relative from a linearly-weighted moving
    average (recent prices weighted more), then the OLMAR-style PA
    update. eps = 10, w = 5 (OLMAR's settings; the WMAMR paper's exact
    eps is not confirmed from the sources available).
  - Thomas M. Cover, "Universal Portfolios," Mathematical Finance 1(1),
    1991, pp. 1-29.
    Status (up / up_norand modes): FAITHFUL TO THE PUBLISHED FORMULA,
    FINITE-EXPERT APPROXIMATION. b^U_{t+1} = sum_omega b^omega
    W_t(b^omega) / sum_omega W_t(b^omega). The integral over the simplex
    is replaced by a finite expert set (uniform + all single-stock CRPs
    + random Dirichlet CRPs); log-wealth bookkeeping avoids underflow.
  - David P. Helmbold, Robert E. Schapire, Yoram Singer, Manfred K.
    Warmuth, "On-Line Portfolio Selection Using Multiplicative
    Updates," Mathematical Finance 8(4), 1998.
    Status (eg / eg_agg modes): FAITHFUL TO THE PUBLISHED UPDATE.
      b_{t+1,j} = b_{t,j} exp(eta x_{t,j}/(b_t.x_t)) / Z_t
    Paper's experimental eta = 0.05 (eg); eg_agg uses eta = 0.5.
  - H. L. Dai et al., "An online portfolio strategy based on trend
    promote price tracing ensemble learning algorithm," Knowledge-Based
    Systems 239 (2022), 107957.
    Status (tppt / tppt_ens modes): RECONSTRUCTION FROM THE PAPER'S
    DESCRIPTION. Three-state trend classifier on the recent window
    (uptrend -> follow-the-winner prediction, downtrend ->
    follow-the-loser prediction, flat -> neutral), PA portfolio update
    on the state-conditional prediction; tppt_ens wealth-weights
    experts over w in {5, 10, 20}. The full paper text was not
    accessible; the three-state + ensemble structure follows the
    paper's abstract/title description.
  - What was implemented: see MODE_PARAMS below (14 modes).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware
        — each day's X_d encodes the EXACT honest next-open daily return
        (overnight on the old portfolio + intraday on the new, minus
        gamma on turnover), so the runner's close-to-close recomputation
        (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
        Verified Nov 14 (Nov 11 data vintage): corn 10.49%, corn_w10
        10.49%, eg 10.56%, eg_agg 11.87%, rmr_w10 27.52%, tppt 10.51%,
        tppt_ens 10.73%, up 13.77%, up_norand 14.44%, wmamr 0.72%,
        wmamr_w10 15.93% CAGR; MaxDD −40.79% / −40.78% / −40.58% /
        −38.63% / −86.61% / −40.58% / −39.60% / −37.49% / −36.84% /
        −91.49% / −88.62% — identical to the Oct 12 standalone
        validation CSV. Before the fix the runner reported rmr_w10
        34.86%, wmamr 7.37%, wmamr_w10 22.64%: the old close-to-close X
        overstated the mean-reversion modes by ~7pp; the others were
        nearly exact (+0.1pp).
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' NYSE(O)/NYSE(N)/TSE/DJIA/MSCI benchmark datasets.
      * CORN: the paper's exact log-optimal solve on the similarity set
        is replaced by 50 EG steps from uniform (eta=0.1); empty
        similarity set -> hold previous portfolio. Correlation computed
        on flattened w-day relative windows, vectorized.
      * RMR: Modified Weiszfeld capped at 200 iterations, tol 1e-8;
        falls back to the componentwise median if it stalls.
      * UP: finite experts, not the simplex integral; wealth in log
        space (max-subtracted) to avoid underflow over 2500+ days.
      * EG: pure multiplicative update; the paper's uniform-mixing
        variant (for the "no junk bonds" theorem condition) is NOT
        applied -- documented, not silently added.
      * Warmup 30 trading days (uniform hold) so CORN/RMR/WMAMR/TPPT
        windows and UP expert wealths have history; papers do not
        specify a warmup.
      * TPPT ensemble (tppt_ens) expert scoring is causal: each expert
        is scored on today's return with the portfolio it chose
        yesterday, and only then updated; the ensemble mix uses the
        updated wealths. Fixed Nov 17, 2026 — previously each expert's
        same-day-updated portfolio was scored on the very return it had
        just been fitted to (in-sample wealth weighting).
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS. Paper headlines (cited, not verified):
    CORN beats the market index and best stock "substantially" on the
    classic datasets; RMR "significantly" beats PAMR/CWMR/OLMAR; UP
    asymptotically matches the best CRP in hindsight; EG has the
    O(sqrt(T)) regret bound.

ALGORITHM INTUITION:
  CORN is "find days like today, do what worked then." It scans history
  for w-day windows whose relative pattern correlates with the current
  window, then plays the log-optimal portfolio on what happened the day
  AFTER each similar window. Pure pattern matching, no parametric model.
  RMR is OLMAR with a tougher center: instead of reverting to the
  w-day MEAN price (fragile to one crazy print), it reverts to the L1
  MEDIAN price vector (geometric median -- breakdown point 0.5 vs the
  mean's 0). Same PA machinery, sturdier forecast.
  WMAMR is OLMAR with a smarter average: the predicted "fair" price is
  a linearly-weighted MA (recent days count more), then the same
  revert-to-the-forecast PA update.
  UP is "bet on every constant-rebalanced portfolio at once, weighted by
  who's winning." Each expert (a fixed mix) accrues hypothetical wealth;
  tomorrow's portfolio is the wealth-weighted average of all experts'
  mixes. Asymptotically matches the best fixed mix in hindsight -- the
  original universal guarantee.
  EG is "tilt toward what just beat your own portfolio." Multiplicative
  weights: b_{t+1} propto b_t * exp(eta * x_t/(b_t.x_t)). Winners get
  exponentially more weight; eta controls aggression. One line, O(n).
  TPPT is "read the trend, then pick your religion." A three-state
  classifier labels each stock's recent window as uptrend (play
  follow-the-winner: tomorrow continues today), downtrend (play
  follow-the-loser: revert to the window mean), or flat (no bet); the
  state-conditional forecast feeds a PA update, and experts over several
  windows are wealth-weighted.

WHEN IT WORKS:
  CORN: markets with repeating short-horizon patterns -- the paper's
  1962-2010 datasets where similar windows genuinely predicted similar
  next days.
  RMR/WMAMR: choppy markets with outlier prints (gaps, flash moves)
  where the median/weighted forecast beats the plain mean.
  UP: any market -- the guarantee is distribution-free; in practice it
  tracks the best CRP, which shines in volatile sideways markets
  (volatility pumping).
  EG: trending markets where yesterday's winners keep winning; the
  multiplicative tilt compounds the drift.
  TPPT: markets with identifiable short trends punctuated by reversals
  -- the classifier earns its keep when trends are real but finite.

WHEN IT DOESN'T:
  CORN: pattern-less or regime-shifting markets -- spurious high
  correlations produce confident, wrong portfolios; empty similarity
  sets leave it frozen. See DRAWDOWN ANATOMY.
  RMR/WMAMR: sustained trends (the forecast mean/median is always
  "behind" -- it buys losers into a waterfall, like OLMAR).
  UP: strong single-stock trends -- the wealth weight concentrates on
  the best-stock expert, so UP becomes a lagging, diluted version of
  just holding the winner; high turnover across 500 experts at 2bps.
  EG: choppy markets -- the multiplicative tilt whipsaws, buying each
  day's winner just in time for the reversal.
  TPPT: trendless noise -- the classifier fires randomly and the
  ensemble just averages noise; whipsaw like EG in chop.

PAPER-UNIQUE ITEMS:
  - CORN similarity: corr >= rho on flattened w-day relative windows;
    paper's (w, rho) grid ensembled as CORN-K -- we run single (w, rho)
    per mode: (5, 0.1) and (10, 0.1).
  - RMR: L1-median via Modified Weiszfeld; paper w=5, eps=5.
  - WMAMR: linear weights (w-i)/sum; eps=10, w=5 (OLMAR's settings).
  - UP: experts = uniform + m single-stock + 100 Dirichlet(1) CRPs
    (up); up_norand drops the random ones.
  - EG: b_{t+1} propto b_t exp(eta x_t/(b_t.x_t)); eta=0.05 / 0.5.
  - TPPT: trend state from sign(p_t - MA_w) with a flat band at
    |p_t/MA_w - 1| < 0.5%; predictions x~=x_t (up), MA_w/p_t (down),
    1 (flat); tppt_ens wealth-weights w in {5,10,20}. eps=1.0
    (PAMR-style: rebalance only when predicted return < 1).

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution;
exact depths per mode: data/olps_extended_validation_20261012.csv):
  - CORN COVID crash (peak 2020-01-17, trough 2020-03-23, -40.79%):
    similarity sets built on pre-crash windows kept finding "similar"
    calm periods; the log-optimal portfolios were fully invested into
    the waterfall. Pattern matching assumes the future rhymes; in a
    regime break it confidently plays the wrong rhyme. (Observed.)
  - RMR/WMAMR secular grind (peaks 2020-08-14 / 2021-01-20, troughs
    2023-10/11, -86% to -91%): the L1-median / weighted-MA "fair price"
    lagged the multi-year mega-cap trend; the PA update kept buying
    losers into a drift. rmr_w10's 27.56% CAGR is real but driven by a
    few massive single-day reversals (+74.6% best day, -52.4% worst) --
    lottery-ticket mean reversion, not a tradeable edge. (Observed.)
  - UP COVID crash (peak 2020-02-19, trough 2020-03-23, -37.49%):
    wealth weights concentrated on the best-stock experts into the
    crash; the universal mixture lagged the drawdown like a diluted
    winner's portfolio. Best-behaved drawdown of the six. (Observed.)
  - EG COVID crash (peak 2020-01-17, trough 2020-03-23, -40.58%):
    multiplicative tilt had loaded up on pre-crash winners (growth);
    whipsawed into the reversal. (Observed.)
  - TPPT COVID crash (peak 2020-01-17, trough 2020-03-23, -40.58%):
    trend classifier labeled the pre-crash drift as uptrend and played
    follow-the-winner into the break. (Observed.)
  - Lesson: all six are long-volatility-pattern bets; none has a crash
    filter, so 2020 dominates every drawdown. UP's expert averaging
    gives the shallowest drawdown; the mean-reversion trio (RMR/WMAMR)
    are untradeable without a trend filter.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (CORN / RMR / WMAMR / UP /
    EG / TPPT rows).
  - Full-library run: data/final_summary_report.csv (modes corn,
    corn_w10, rmr, rmr_w10, wmamr, wmamr_w10, up, up_norand, eg,
    eg_agg, tppt, tppt_ens -- plus warmup variants).
  - Mode-level validation: data/olps_extended_validation_20261012.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. CORN's
  50-step EG log-optimal approximation is deliberate -- do not replace
  it with a single EG step and call it the paper's optimum. RMR's
  Weiszfeld fallback (componentwise median) only triggers on
  non-convergence; do not "simplify" it away. UP's expert set is finite
  by necessity (the simplex integral is intractable at m=400) -- do
  not claim it implements the continuous form. Mark "needs review"
  over wrong.
"""

import os

import numpy as np
import pandas as pd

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

HERE = os.path.dirname(os.path.abspath(__file__))

GAMMA = 0.0002  # default transaction cost rate (2bps)
WARMUP = 30  # uniform-hold days before trading


# --------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------

MODE_PARAMS = {
    # CORN: (window w, correlation threshold rho)
    "corn": {"algo": "corn", "w": 5, "rho": 0.10, "eps": None, "eta": None},
    "corn_w10": {"algo": "corn", "w": 10, "rho": 0.10, "eps": None, "eta": None},
    # RMR: (window w, reversion threshold eps)
    "rmr_w10": {"algo": "rmr", "w": 10, "rho": None, "eps": 5.0, "eta": None},
    # WMAMR: (window w, reversion threshold eps)
    "wmamr": {"algo": "wmamr", "w": 5, "rho": None, "eps": 10.0, "eta": None},
    "wmamr_w10": {"algo": "wmamr", "w": 10, "rho": None, "eps": 10.0, "eta": None},
    # UP: (n_random Dirichlet experts; None => no random experts)
    "up": {"algo": "up", "w": None, "rho": None, "eps": None, "eta": None, "n_rand": 100},
    "up_norand": {"algo": "up", "w": None, "rho": None, "eps": None, "eta": None, "n_rand": 0},
    # EG: (learning rate eta)
    "eg": {"algo": "eg", "w": None, "rho": None, "eps": None, "eta": 0.05},
    "eg_agg": {"algo": "eg", "w": None, "rho": None, "eps": None, "eta": 0.5},
    # TPPT: (trend window w; tppt_ens wealth-weights w in {5,10,20}).
    # eps=1.0 (PAMR-style: only rebalance when predicted return < 1).
    "tppt": {"algo": "tppt", "w": 5, "rho": None, "eps": 1.0, "eta": None, "ensemble": False},
    "tppt_ens": {"algo": "tppt", "w": 5, "rho": None, "eps": 1.0, "eta": None, "ensemble": True},
}

EXTENDED_MODE_REGISTRY = {
    mode: {
        "label": f"Extended OLPS ({p['algo']})",
        "algo": p["algo"],
        "w": p["w"],
        "rho": p["rho"],
        "eps": p["eps"],
        "eta": p["eta"],
        # Ticker ROLES (per-algorithm): the "universe" role is the PIT
        # index whose members form the stock pool.
        "tickers": {"universe": "sp500"},
    }
    for mode, p in MODE_PARAMS.items()
}
# Back-compat alias.
MODE_REGISTRY = EXTENDED_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "OLPSExtended": [
        "corn",
        "corn_w10",
        "rmr_w10",
        "wmamr",
        "wmamr_w10",
        "up",
        "up_norand",
        "eg",
        "eg_agg",
        "tppt",
        "tppt_ens",
    ],
}


# --------------------------------------------------------------------------
# State machines (one per algorithm; all learn from close-to-close
# relatives x_t and output the portfolio b_{t+1} for the next day)
# --------------------------------------------------------------------------


class _CORNState:
    """CORN (Li, Hoi & Gopalkrishnan 2011): correlation similarity set +
    log-optimal (EG-approximated) portfolio on similar windows."""

    def __init__(self, n, w=5, rho=0.10):
        self.n = n
        self.w = w
        self.rho = rho
        self.b = np.full(n, 1.0 / n)
        # Past relative vectors, oldest first: rows [0, self._T) of a
        # preallocated (capacity, n) buffer (FX-SPEED-OLPSEXT-01; replaces
        # a list re-stacked every day). Values are identical to stacking.
        self._buf = np.empty((256, n))
        self._T = 0
        # Per-candidate centered windows and their squared norms never
        # change once observed, so they are computed once per candidate
        # (rows [0, self._nc) of _wc_buf / _ss_buf) instead of daily.
        self._wc_buf = None
        self._ss_buf = None
        self._nc = 0

    @property
    def hist(self):
        """(T, n) view of the observed relatives, oldest first."""
        return self._buf[: self._T]

    def _append(self, x):
        if self._T == self._buf.shape[0]:
            nb = np.empty((2 * self._buf.shape[0], self.n))
            nb[: self._T] = self._buf[: self._T]
            self._buf = nb
        self._buf[self._T] = x
        self._T += 1

    def _similarity_set(self):
        """Indices (into self.hist) of the next-day relatives following
        w-windows whose flattened relative pattern correlates >= rho
        with the current w-window. All next-days are observed (no
        lookahead)."""
        w = self.w
        T = self._T
        if T < w + 1:
            return []
        H = self._buf[:T]  # (T, n), C-contiguous
        cur = H[T - w : T].reshape(-1)  # current w-window
        cur = cur - cur.mean()
        nc = float(cur @ cur)
        if nc < 1e-20:
            return []
        # Candidate starts s in [0, T-w-1]; W[s] = H[s:s+w].reshape(-1);
        # next-day relative after candidate s is hist[s+w] (<= yesterday).
        n_cand = T - w
        if n_cand <= 0:
            return []
        # H is C-contiguous: H[s:s+w] occupies flat [(s*n), (s+w)*n), so
        # W[s,j] = H.flat[s*n + j] via strides (row_stride, item_stride).
        W = np.lib.stride_tricks.as_strided(H, shape=(n_cand, w * self.n), strides=(H.strides[0], H.strides[1]))
        k0 = self._nc
        if n_cand > k0:  # center/norm only the newly observed candidates
            if self._wc_buf is None or n_cand > self._wc_buf.shape[0]:
                cap = max(256, 2 * n_cand)
                wc = np.empty((cap, w * self.n))
                ss = np.empty(cap)
                if k0:
                    wc[:k0] = self._wc_buf[:k0]
                    ss[:k0] = self._ss_buf[:k0]
                self._wc_buf, self._ss_buf = wc, ss
            Wn = W[k0:n_cand]
            Wcn = Wn - Wn.mean(axis=1, keepdims=True)
            self._wc_buf[k0:n_cand] = Wcn
            self._ss_buf[k0:n_cand] = (Wcn * Wcn).sum(axis=1)
            self._nc = n_cand
        Wc = self._wc_buf[:n_cand]
        denom = np.sqrt(np.maximum(self._ss_buf[:n_cand], 1e-40) * nc)
        corr = (Wc @ cur) / denom
        return [s + w for s in np.nonzero(corr >= self.rho)[0] if s + w < T]

    def _log_optimal_eg(self, X_sim, steps=50, eta=0.1):
        """Approx argmax_b sum log(b.x) over the similarity set via
        exponentiated gradient from uniform."""
        b = np.full(self.n, 1.0 / self.n)
        for _ in range(steps):
            r = X_sim @ b  # (S,)
            r = np.maximum(r, 1e-12)
            grad = (X_sim / r[:, None]).mean(axis=0)  # d/db mean log(b.x)
            b = b * np.exp(eta * grad)
            s = b.sum()
            if s <= 0 or not np.isfinite(s):
                return np.full(self.n, 1.0 / self.n)
            b /= s
        return b

    def step(self, x):
        x = np.asarray(x, dtype=float)
        self._append(x)
        sim_idx = self._similarity_set()
        if sim_idx:
            X_sim = self._buf[[i for i in sim_idx if i < self._T]]
            if len(X_sim):
                self.b = self._log_optimal_eg(X_sim)
        # else: hold previous portfolio (frozen on empty similarity set)
        return self.b.copy()


def _weiszfeld_l1_median(P, max_iter=200, tol=1e-8):
    """Geometric (L1) median of rows of P via Modified Weiszfeld.

    P: (k, n) price vectors. Returns (n,) median. Falls back to the
    componentwise median on non-convergence."""
    mu = P.mean(axis=0)
    for _ in range(max_iter):
        diff = P - mu  # (k, n)
        dist = np.sqrt((diff * diff).sum(axis=1))  # (k,)
        zero = dist < 1e-12
        if zero.any():
            # Modified Weiszfeld correction for mu coinciding with data.
            nz = ~zero
            if not nz.any():
                return mu
            w = np.zeros(len(P))
            w[nz] = 1.0 / np.maximum(dist[nz], 1e-12)
            t_tilde = (w[:, None] * P).sum(axis=0) / w.sum()
            eta = float(zero.sum())
            gamma = float(np.sqrt((((P[nz] - mu) / np.maximum(dist[nz, None], 1e-12)).sum(axis=0) ** 2).sum()))
            if gamma < 1e-12:
                return mu
            a = max(0.0, 1.0 - eta / gamma)
            b_ = min(1.0, eta / gamma)
            mu_new = a * t_tilde + b_ * mu
        else:
            w = 1.0 / np.maximum(dist, 1e-12)
            mu_new = (w[:, None] * P).sum(axis=0) / w.sum()
        if float(np.sqrt(((mu_new - mu) ** 2).sum())) < tol:
            return mu_new
        mu = mu_new
    # Non-converged: robust fallback.
    return np.median(P, axis=0)


class _RMRState:
    """RMR (Huang et al. 2013): L1-median price forecast + PA update."""

    def __init__(self, n, w=5, eps=5.0):
        self.n = n
        self.w = w
        self.eps = eps
        self.b = np.full(n, 1.0 / n)
        self.prices = []

    def step(self, x, close_px):
        self.prices.append(np.asarray(close_px, dtype=float))
        if len(self.prices) > self.w:
            self.prices.pop(0)
        if len(self.prices) < self.w:
            return self.b.copy()
        P = np.stack(self.prices)  # (w, n)
        mu = _weiszfeld_l1_median(P)  # robust "fair" price
        px = np.maximum(P[-1], 1e-12)
        x_pred = mu / px
        xbar = x_pred.mean()
        d = x_pred - xbar
        denom = float(d @ d)
        loss = max(0.0, self.eps - float(self.b @ x_pred))
        lam = loss / denom if denom > 1e-16 and loss > 0 else 0.0
        self.b = simplex_proj(self.b + lam * d)
        return self.b.copy()


class _WMAMRState:
    """WMAMR (Gao & Zhang 2013): linearly-weighted MA forecast + PA."""

    def __init__(self, n, w=5, eps=10.0):
        self.n = n
        self.w = w
        self.eps = eps
        self.b = np.full(n, 1.0 / n)
        self.prices = []
        wts = np.arange(w, 0, -1, dtype=float)  # w, w-1, ..., 1
        self.wts = wts / wts.sum()

    def step(self, x, close_px):
        self.prices.append(np.asarray(close_px, dtype=float))
        if len(self.prices) > self.w:
            self.prices.pop(0)
        if len(self.prices) < self.w:
            return self.b.copy()
        P = np.stack(self.prices)  # (w, n), last = today
        ma = (self.wts[:, None] * P).sum(axis=0)
        x_pred = ma / np.maximum(P[-1], 1e-12)
        xbar = x_pred.mean()
        d = x_pred - xbar
        denom = float(d @ d)
        loss = max(0.0, self.eps - float(self.b @ x_pred))
        lam = loss / denom if denom > 1e-16 and loss > 0 else 0.0
        self.b = simplex_proj(self.b + lam * d)
        return self.b.copy()


class _UPState:
    """Cover (1991) Universal Portfolio over a finite expert set.

    Experts: uniform + all single-stock CRPs + n_rand Dirichlet(1) CRPs.
    Wealth tracked in log space; portfolio = wealth-weighted expert mix."""

    def __init__(self, n, n_rand=100, seed=0):
        self.n = n
        rng = np.random.default_rng(seed)
        experts = [np.full(n, 1.0 / n)]  # uniform
        for i in range(n):  # single-stock CRPs
            e = np.zeros(n)
            e[i] = 1.0
            experts.append(e)
        for _ in range(n_rand):  # random CRPs
            e = rng.dirichlet(np.ones(n))
            experts.append(e)
        self.E = np.stack(experts)  # (K, n)
        self.logW = np.zeros(len(experts))  # log wealth
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        x = np.asarray(x, dtype=float)
        r = self.E @ x
        r = np.maximum(r, 1e-300)
        self.logW += np.log(r)
        m = self.logW.max()
        w = np.exp(self.logW - m)
        s = w.sum()
        if s <= 0 or not np.isfinite(s):
            return self.b.copy()
        w /= s
        self.b = (w[:, None] * self.E).sum(axis=0)
        return self.b.copy()


class _EGState:
    """EG (Helmbold et al. 1998): multiplicative weights update."""

    def __init__(self, n, eta=0.05):
        self.n = n
        self.eta = eta
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        x = np.asarray(x, dtype=float)
        port_ret = float(self.b @ x)
        if port_ret <= 1e-12:
            return self.b.copy()
        # eta * x / (b.x); clip the exponent for numerical safety.
        expo = np.clip(self.eta * x / port_ret, -50.0, 50.0)
        b_new = self.b * np.exp(expo)
        s = b_new.sum()
        if s <= 0 or not np.isfinite(s):
            return self.b.copy()
        self.b = b_new / s
        return self.b.copy()


class _TPPTState:
    """TPPT (Dai et al. 2022, reconstruction): three-state trend
    classifier -> state-conditional price forecast -> PA update.

    Per stock: s = +1 (uptrend: p_t > MA_w * (1+band)) -> follow the
    winner, x~ = x_t; s = -1 (downtrend) -> follow the loser,
    x~ = MA_w / p_t; s = 0 (flat) -> x~ = 1."""

    def __init__(self, n, w=5, eps=10.0, band=0.005):
        self.n = n
        self.w = w
        self.eps = eps
        self.band = band
        self.b = np.full(n, 1.0 / n)
        self.prices = []
        self.rels = []

    def _forecast(self, P, x_t):
        ma = P.mean(axis=0)
        px = np.maximum(P[-1], 1e-12)
        dev = px / np.maximum(ma, 1e-12) - 1.0
        x_pred = np.ones(self.n)
        up = dev > self.band
        dn = dev < -self.band
        x_pred[up] = x_t[up]  # follow-the-winner
        x_pred[dn] = ma[dn] / px[dn]  # follow-the-loser (revert to mean)
        return x_pred

    def step(self, x, close_px):
        x = np.asarray(x, dtype=float)
        self.prices.append(np.asarray(close_px, dtype=float))
        self.rels.append(x)
        if len(self.prices) > self.w:
            self.prices.pop(0)
            self.rels.pop(0)
        if len(self.prices) < self.w:
            return self.b.copy()
        P = np.stack(self.prices)
        x_pred = self._forecast(P, x)
        xbar = x_pred.mean()
        d = x_pred - xbar
        denom = float(d @ d)
        loss = max(0.0, self.eps - float(self.b @ x_pred))
        lam = loss / denom if denom > 1e-16 and loss > 0 else 0.0
        self.b = simplex_proj(self.b + lam * d)
        return self.b.copy()


class _TPPTEnsState:
    """TPPT ensemble: wealth-weighted _TPPTState experts over
    w in {5, 10, 20}."""

    def __init__(self, n, eps=10.0):
        self.n = n
        self.experts = [_TPPTState(n, w=w, eps=eps) for w in (5, 10, 20)]
        self.logW = np.zeros(len(self.experts))
        self.b = np.full(n, 1.0 / n)

    def step(self, x, close_px):
        x = np.asarray(x, dtype=float)
        # Score each expert's *yesterday-chosen* portfolio on today's move:
        # the portfolio it held coming into today, captured BEFORE the
        # expert observes x. Only then do the experts update, and their
        # new portfolios are mixed by the updated wealths below. Before
        # Nov 17, 2026 the experts were stepped first and their
        # same-day-updated portfolios scored on the very return they had
        # just been fitted to — in-sample expert weighting, contradicting
        # this comment (verdict burn-down batch C1 fix).
        prev = [e.b.copy() for e in self.experts]
        r = np.array([max(float(b @ x), 1e-300) for b in prev])
        self.logW += np.log(r)
        b_list = [e.step(x, close_px) for e in self.experts]
        m = self.logW.max()
        w = np.exp(self.logW - m)
        s = w.sum()
        if s <= 0 or not np.isfinite(s):
            return self.b.copy()
        w /= s
        self.b = sum(wi * bi for wi, bi in zip(w, b_list, strict=False))
        return self.b.copy()


# --------------------------------------------------------------------------
# Strategy
# --------------------------------------------------------------------------


class OLPSExtended(Algo):
    """CORN / RMR / WMAMR / UP / EG / TPPT OLPS, daily, next-open."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="corn", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.w = p["w"]
        self.rho = p["rho"]
        self.eps = p["eps"]
        self.eta = p["eta"]
        self.n_rand = p.get("n_rand", 0)
        self.ensemble = p.get("ensemble", False)
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="corn", **kwargs):
        cfg = EXTENDED_MODE_REGISTRY.get(mode, {})
        kw = dict(kwargs)
        kw.setdefault("index", cfg.get("tickers", {}).get("universe", "sp500"))
        return cls(mode=mode, **kw)

    # -- data ------------------------------------------------------------
    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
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

    def _make_state(self, n):
        if self.algo_kind == "corn":
            return _CORNState(n, w=self.w, rho=self.rho)
        if self.algo_kind == "rmr":
            return _RMRState(n, w=self.w, eps=self.eps)
        if self.algo_kind == "wmamr":
            return _WMAMRState(n, w=self.w, eps=self.eps)
        if self.algo_kind == "up":
            return _UPState(n, n_rand=self.n_rand)
        if self.algo_kind == "eg":
            return _EGState(n, eta=self.eta)
        if self.algo_kind == "tppt":
            if self.ensemble:
                return _TPPTEnsState(n, eps=self.eps)
            return _TPPTState(n, w=self.w, eps=self.eps)
        raise ValueError(f"Unknown algo {self.algo_kind}")

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule), same structure as
        strategy_olps_meanreversion.py.

        Signal at close t (learn from x_t, output b_{t+1}) -> hold old
        portfolio overnight t->t+1 -> trade to new weights at open t+1
        paying gamma on turnover -> hold new weights intraday t+1.
        """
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

        state = self._make_state(n)
        needs_px = self.algo_kind in ("rmr", "wmamr", "tppt")
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        # Warmup: observe, hold uniform.
        for d in range(1, min(WARMUP + 1, n_days)):
            if needs_px:
                state.step(X[:, d - 1], P[:, d])
            else:
                state.step(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(WARMUP, n_days - 1):
            # b_next was decided from data through close t (state observed
            # X[:, t-1] at the end of the previous iteration). No lookahead:
            # X[:, t] (day t+1's move) is only observed below, after it
            # closes. Every state class maintains .b = portfolio for next day.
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
            if needs_px:
                state.step(X[:, t], P[:, t + 1])
            else:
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
    for _smoke_mode in EXTENDED_MODE_REGISTRY:
        _smoke_algo = OLPSExtended.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    _P = 100 * np.cumprod(_X, axis=0)

    # EG: weights stay on the simplex and tilt toward winners.
    _s = _EGState(_n, eta=0.5)
    _x = np.array([1.10, 0.90, 1.0, 1.0, 1.0])
    _b = _s.step(_x)
    assert abs(_b.sum() - 1.0) < 1e-10 and (_b >= 0).all(), "EG simplex"
    assert _b[0] > 1.0 / _n > _b[1], "EG should tilt to the winner"

    # UP: starts uniform, stays on simplex.
    _u = _UPState(_n, n_rand=10, seed=1)
    assert np.allclose(_u.b, 1.0 / _n), "UP should start uniform"
    _bu = _u.step(_x)
    assert abs(_bu.sum() - 1.0) < 1e-10 and (_bu >= 0).all(), "UP simplex"

    # RMR: L1 median of constant prices = the constant; no trade.
    _r = _RMRState(_n, w=5, eps=5.0)
    _Pc = np.full((5, _n), 100.0)
    for _k in range(5):
        _br = _r.step(np.ones(_n), _Pc[_k])
    assert np.allclose(_br, 1.0 / _n), "RMR flat prices -> hold uniform"

    # WMAMR: same flat-price behavior.
    _w = _WMAMRState(_n, w=5, eps=10.0)
    for _k in range(5):
        _bw = _w.step(np.ones(_n), _Pc[_k])
    assert np.allclose(_bw, 1.0 / _n), "WMAMR flat prices -> hold uniform"

    # TPPT: flat prices -> all states flat -> hold uniform.
    _t = _TPPTState(_n, w=5, eps=1.0)
    for _k in range(5):
        _bt = _t.step(np.ones(_n), _Pc[_k])
    assert np.allclose(_bt, 1.0 / _n), "TPPT flat prices -> hold uniform"

    # CORN: similarity set on random data shouldn't crash; empty set holds.
    _c = _CORNState(_n, w=5, rho=0.99)
    for _d in range(30):
        _bc = _c.step(1 + _rng.normal(0, 0.01, _n))
    assert abs(_bc.sum() - 1.0) < 1e-10, "CORN simplex"

    # Weiszfeld: L1 median of symmetric points ~= center.
    _Psym = np.array([[0.0, 0.0], [2.0, 0.0], [0.0, 2.0], [2.0, 2.0]])
    _med = _weiszfeld_l1_median(_Psym)
    assert np.allclose(_med, [1.0, 1.0], atol=1e-4), f"Weiszfeld: {_med}"

    print("all unit tests passed")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Classic Online Portfolio Selection: Anticor (2004) and ONS (2006).

SOURCE:
  - Allan Borodin, Ran El-Yaniv, Vincent Gogan, "Can We Learn to Beat
    the Best Stock?", Journal of Artificial Intelligence Research 21
    (2004), pp. 579-594.
    https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume21/borodin04a.pdf
    (open access).
    Status (anticor_w10 / anticor_w30 modes): RECONSTRUCTION FROM PAPER
    TEXT. The claim/transfer formulas below are transcribed from the
    paper's Section 4 definitions and Figure 1 pseudocode as extracted
    2026-10-12; the JAIR PDF itself could not be fetched for a final
    cross-check, so this is labeled reconstruction, not verified
    replication.
  - Amit Agarwal, Elad Hazan, Satyen Kale, Robert E. Schapire,
    "Algorithms for Portfolio Management based on the Newton Method",
    Proc. 23rd ICML (2006).
    http://rob.schapire.net/papers/newton_portfolios.pdf
    Status (ons / ons_lowreg modes): RECONSTRUCTION FROM PAPER +
    SURVEY FORMULA. We implement Hazan's textbook ONS recursion (the
    canonical form); Bin Li & Steven Hoi's OLPS survey
    (arXiv:1212.2129, section 3.2.4) gives the equivalent FTRL closed
    form b_{t+1} = Proj^{A_t}(delta * A_t^{-1} p_t), which we used to
    cross-check the recursion's fixed point.
  - What was implemented:
      anticor_w10 / anticor_w30
          Exact Anticor_w from the paper: two consecutive w-day windows
          of LOG price relatives (LX1 older, LX2 recent); cross-
          correlation matrix Mcor(i,j); negative-autocorrelation terms
          A(h) = |Mcor(h,h)| when Mcor(h,h) < 0 else 0; a transfer
          claim i->j exists iff mean_2(i) > mean_2(j) AND Mcor(i,j) > 0,
          with claim = Mcor(i,j) + A(i) + A(j); transfers normalized per
          source stock; b_{t+1}(i) = bhat_t(i) + in - out.
      ons / ons_lowreg
          Textbook Online Newton Step on f_t(b) = -log(b . x_t):
          A_0 = delta*I; grad_t = -x_t/(b_t . x_t);
          A_t = A_{t-1} + grad_t grad_t';
          b_{t+1} = Proj^{A_t}_{simplex}(b_t - eta * A_t^{-1} grad_t),
          with the EXACT A_t-norm simplex projection (active-set QP),
          not the Euclidean-projection simplification some codebases use.
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); the papers assume close execution.
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history. The papers'
        benchmark datasets (NYSE(O) 1962-1984, NYSE(N), TSE, SP500
        1998-2003) are not available to us, so paper numbers below are
        cited, not replicated.
      * SURVIVORSHIP IMPLICATION (labeled Nov 17, 2026, verdict
        burn-down batch E1): the complete-history requirement above
        conditions the universe on survival to the panel end -- a
        member that delisted, was acquired, or stopped trading
        mid-panel is excluded from the start. Reported returns are
        therefore UPPER BOUNDS relative to a survivorship-free
        universe; the size of the bias is unquantified.
      * ONS learning update uses close-to-close relatives with the
        day's target portfolio (the papers' single-period portfolio);
        P&L accounting keeps the overnight/intraday split.
      * Anticor warmup = 2w uniform-hold days (needs two full windows);
        ONS warmup = 20 uniform-hold days while A_t accumulates (paper:
        starts immediately; warmup only affects P&L, not the recursion).
      * ONS defaults delta=1.0, eta=1.0 (delta=1 matches the survey's
        "+ I_m"; eta=1 is the unit Newton step). ons_lowreg uses
        delta=1e-3 (less regularization -> more aggressive).
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS. Anticor's paper headline (cited, not
    verified): ~$17M terminal wealth on 1962-1984 NYSE(O) (w=30) vs
    ~$250 for the best constant-rebalanced portfolio and ~$54 for the
    best single stock. ONS paper headline (cited): beats EG/UP on the
    classic NYSE/TSE/SP500/DJIA datasets on APY and Sharpe in nearly
    all experiments.

ALGORITHM INTUITION:
  Anticor is a "buy the laggard the leader predicts" machine. For every
  pair of stocks it asks: does stock i's most-recent w days look like
  stock j's w days before that? If yes (positive cross-correlation) and
  i recently out-earned j, the bet is that j is about to do what i just
  did -- so move money from i (already moved) to j (hasn't yet). The
  negative-autocorrelation terms A(i), A(j) strengthen the claim when
  either stock is itself mean-reverting. It is pure cross-sectional
  mean reversion, no trend component at all.
  ONS is second-order follow-the-leader. It minimizes cumulative
  -log wealth; the Newton step scales each direction by the inverse
  curvature accumulated so far (A_t), so directions that have been
  volatile get smaller steps. Theory gives O(log T) regret -- the best
  known for this problem -- but the guarantee assumes the "no junk
  bonds" bounded-relative condition, not real markets.

WHEN IT WORKS:
  Anticor: markets with persistent daily cross-sectional mean
  reversion -- the paper's 1962-2010 NYSE datasets, where its famous
  multi-million-x results come from. Short-horizon reversals that play
  out within days.
  ONS: any market where adapting to recent curvature beats fixed
  rules; the paper shows it dominating EG and Cover's UP across four
  classic datasets.

WHEN IT DOESN'T:
  Anticor: trending/momentum regimes (it systematically buys losers
  into downtrends); crashes -- it transfers INTO falling knives
  because the losers' windows look "due". High turnover on 400+
  names eats the edge at 2bps. See DRAWDOWN ANATOMY.
  ONS: efficient modern large-cap markets where daily predictability
  is near zero -- the curvature adaptation chases noise and the
  portfolio hugs the index while paying turnover. No crash brake.

PAPER-UNIQUE ITEMS:
  - Anticor uses LOG price relatives (paper: "we would rather deal
    with arithmetic instead of geometric means"), two consecutive
    w-day windows, sample covariance with 1/(w-1), zero-guard on zero
    std, the mu2(i) > mu2(j) gate, and the A(i)+A(j) negative-auto-
    correlation augmentation -- all implemented exactly as stated.
  - w=30 is the paper's headline setting (the ~$17M NYSE(O) run);
    w=10 is a faster variant.
  - ONS uses the EXACT A_t-norm simplex projection via active-set QP
    (KKT: x_S = y_S - lambda*A_S^{-1} 1_S). Some implementations
    substitute a Euclidean projection ("standard simplification");
    we do not -- the log-regret proof needs the A_t geometry.
  - ONS is long-only by construction (simplex projection); Anticor is
    long-only by transfer normalization (never shorts, can zero out a
    name entirely -- the paper notes it is "aggressive" vs CBAL).
  - Execution accounting (#100 Pattern-A, Nov 2026): the honest
    engine's daily return (overnight on the old portfolio x intraday
    on the new, net of 2bps) is encoded into the returned X_d
    uniformly across columns, so the runner's (B.shift(1)*(X-1))
    reproduces equity_net exactly; X_d is NOT plain close-to-close
    relatives. The internal X used by the Anticor/ONS state machine
    is unaffected. Runner numbers now match the honest numbers in
    WHERE TO FIND RESULTS (previously e.g. anticor_w30 runner
    13.00% CAGR vs honest 19.42%).

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution):
  All four modes are high-CAGR / catastrophic-drawdown profiles -- the
  signature of OLPS on modern data. Episodes below are measured from
  equity_net curves (see data/olps_classic_validation_20261012.csv).
  - anticor_w10 worst: peak 2018-11-08 -> trough 2020-03-12, -84.8%,
    recovered 2020-11-10. The algorithm entered 2018-Q4 already
    bleeding and kept buying the dip through the COVID crash: each
    window printed "due for reversal" while the market fell ~34% in
    four weeks. Mechanism: mean reversion assumes the next window
    resembles the last two; a crash breaks that within days.
  - anticor_w10 second: peak 2021-11-16 -> trough 2023-10-09, -56.3%,
    recovered 2025-01-06. The 2022 grinding bear: the short window
    whipsawed, buying every 2-3 day bounce into a 9-month downtrend;
    turnover drag compounded the directional loss.
  - anticor_w30 worst: peak 2019-04-05 -> trough 2020-04-22, -73.5%,
    recovered 2020-11-20. Same COVID mechanism as w10 but the longer
    window transferred more slowly, slightly shallower but longer.
    Second: 2015-06-04 -> 2016-01-13, -65.8% (the 2015-16
    correction) -- mean reversion failed for months, not days.
  - ons worst: peak 2021-01-27 -> trough 2021-02-18, -60.3%,
    recovered 2021-06-02. The meme-stock reversal: the Newton step
    had concentrated into the explosive January winners; when they
    snapped back, the position -- sized by pre-reversal (low)
    curvature -- lost three-fifths in three weeks. A_t re-learned
    within weeks but the damage was done.
  - ons_lowreg worst: same Jan-2021 episode, -63.4% (peak 2021-01-27
    -> trough 2021-02-04), but recovery took until 2024-08-06 --
    3.5 years underwater. With delta=1e-3 the Hessian forgets
    nothing and adapts slowly, so the wound compounded. Lesson:
    online methods assume the near future resembles the near past
    at the adaptation timescale; neither algorithm has a crash
    brake.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (OLPS / Borodin 2004 and
    Agarwal et al. 2006 rows).
  - Full-library run: data/final_summary_report.csv (modes anticor_w10,
    anticor_w30, ons, ons_lowreg). Since the #100 fill-aware-X fix
    (Nov 2026) the runner figures equal the honest equity_net figures;
    pre-fix runner rows (Nov 11, 2026) understated them.
  - Mode-level validation: data/olps_classic_validation_20261012.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  Anticor claim formula (Mcor + A(i) + A(j), mu2 gate, log relatives)
  is transcribed from the paper -- do not "simplify" it to plain
  cross-correlation without re-reading SOURCE. The ONS projection MUST
  stay in the A_t norm; replacing it with a Euclidean simplex
  projection silently breaks the algorithm's theoretical basis (see
  PAPER-UNIQUE ITEMS). delta/eta/w are paper/default choices; mark
  "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.linalg import LinAlgError, cho_factor, cho_solve

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult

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
WARMUP_ONS = 20  # uniform-hold days before ONS trading (A_t accumulates)

MODE_PARAMS = {
    "anticor_w10": {"kind": "anticor", "w": 10},
    "anticor_w30": {"kind": "anticor", "w": 30},
    "ons": {"kind": "ons", "delta": 1.0, "eta": 1.0},
    "ons_lowreg": {"kind": "ons", "delta": 1e-3, "eta": 1.0},
}


# --------------------------------------------------------------------------
# Anticor
# --------------------------------------------------------------------------


def anticor_weights(Y_hist, b_hat, w):
    """One Anticor_w step.

    Y_hist: (m, 2w) log price relatives, columns = days t-2w+1 .. t
            (column -1 is the most recent day t).
    b_hat:  (m,) current portfolio drifted to close t (sums to 1).
    Returns b_next on the simplex.
    Paper (Borodin et al. 2004, Sec. 4 / Fig. 1):
      LX1 = older w cols, LX2 = recent w cols;
      Mcov(i,j) = 1/(w-1) * (LX1(i)-mu1(i))' (LX2(j)-mu2(j));
      Mcor(i,j) = Mcov(i,j)/(sig1(i)*sig2(j)) (0 if either sig is 0);
      A(h) = |Mcor(h,h)| if Mcor(h,h) < 0 else 0;
      claim(i->j) exists iff mu2(i) > mu2(j) and Mcor(i,j) > 0:
          claim = Mcor(i,j) + A(i) + A(j);
      transfer(i->j) = b_hat(i)*claim(i->j)/sum_k claim(i->k);
      b_next(i) = b_hat(i) + sum_j transfer(j->i) - sum_j transfer(i->j).
    """
    Y_hist.shape[0]
    Y1 = Y_hist[:, :w]  # older window
    Y2 = Y_hist[:, w:]  # recent window
    mu1 = Y1.mean(axis=1)
    mu2 = Y2.mean(axis=1)
    s1 = Y1.std(axis=1, ddof=1)
    s2 = Y2.std(axis=1, ddof=1)
    Y1c = Y1 - mu1[:, None]
    Y2c = Y2 - mu2[:, None]
    Mcov = (Y1c @ Y2c.T) / (w - 1)
    ok = (s1 > 0)[:, None] & (s2 > 0)[None, :]
    Mcor = np.where(ok, Mcov / np.where(ok, s1[:, None] * s2[None, :], 1.0), 0.0)
    diag = np.diag(Mcor)
    A = np.where(diag < 0, -diag, 0.0)  # negative-autocorr terms
    gate = (mu2[:, None] > mu2[None, :]) & (Mcor > 0)
    np.fill_diagonal(gate, False)
    claim = np.where(gate, Mcor + A[:, None] + A[None, :], 0.0)
    row_sum = claim.sum(axis=1, keepdims=True)
    safe = np.where(row_sum > 0, row_sum, 1.0)
    transfer = np.where(row_sum > 0, b_hat[:, None] * claim / safe, 0.0)
    b_next = b_hat + transfer.sum(axis=0) - transfer.sum(axis=1)
    # Numerical hygiene (formulas already keep it on the simplex).
    b_next = np.maximum(b_next, 0.0)
    s = b_next.sum()
    if s > 0:
        b_next = b_next / s
    else:  # degenerate fallback; paper: move nothing
        b_next = b_hat.copy()
    return b_next


# --------------------------------------------------------------------------
# ONS
# --------------------------------------------------------------------------


def _solve_psd(M, rhs):
    """Solve M x = rhs for symmetric positive-(semi)definite M."""
    try:
        c, low = cho_factor(M)
        return cho_solve((c, low), rhs)
    except LinAlgError:
        pass
    jitter = 1e-8 * max(1.0, np.trace(M) / M.shape[0])
    try:
        c, low = cho_factor(M + jitter * np.eye(M.shape[0]))
        return cho_solve((c, low), rhs)
    except LinAlgError:
        return np.linalg.lstsq(M, rhs, rcond=None)[0]


def project_simplex_A(y, A, B=None):
    """Exact projection of y onto the simplex in the A-norm.

    min  (x-y)'A(x-y)  s.t. sum x = 1, x >= 0,  A symmetric PD.
    Primal-dual active set on the KKT conditions.  On support S:
    x_S = y_S - lam * A_S^{-1} 1_S with lam = (sum y_S - 1)/(1'A_S^{-1}1).
    Primal step drops ALL negative coordinates at once (bulk); dual
    step re-adds the most-violated dropped index if dual feasibility
    (mu_j = (A(x-y))_j - lam >= 0 for j not in S) fails.  Bulk drops
    make far-from-simplex projections (large Newton steps) fast; the
    dual repair keeps it exact.  Falls back to one-at-a-time drops if
    the bulk loop ever stalls.
    """
    m = y.shape[0]
    if np.all(y >= 0) and abs(float(y.sum()) - 1.0) < 1e-12:
        return y.copy()

    # Precompute A@y once per projection (O(m^2)).
    Ay_full = A @ y

    def _primal_direct(idx):
        # KKT on support S: A_SS x_S = (A y)_S + lam*1_S,
        # lam = (1 - 1_S'A_SS^{-1}(Ay)_S) / (1_S'A_SS^{-1} 1_S).
        # Direct Cholesky on the submatrix: O(|S|^3).
        k = len(idx)
        As = A[np.ix_(idx, idx)]
        v = _solve_psd(As, np.ones(k))
        w = _solve_psd(As, Ay_full[idx])
        denom = float(v.sum())
        lam = ((1.0 - float(w.sum())) / denom) if abs(denom) > 1e-15 else 0.0
        return w + lam * v, lam

    def _primal_schur(S_mask, Bm):
        # Same KKT solve via Schur complement using the maintained
        # inverse Bm ~= A^{-1}: A_SS^{-1} = B_SS - B_SD B_DD^{-1} B_DS.
        # O(|S|^2 + |S||D| + |D|^3) -- fast when few coordinates are
        # dropped (|D| small).  Exact up to B's drift (refreshed
        # every 500 days in ONSState).
        idx = np.where(S_mask)[0]
        ddx = np.where(~S_mask)[0]
        s, d = len(idx), len(ddx)
        ones_s = np.ones(s)
        Ay_s = Ay_full[idx]
        if d == 0:
            v = Bm @ np.ones(m)
            w = Bm @ Ay_full
            denom = float(v.sum())
            lam = ((1.0 - float(w.sum())) / denom) if abs(denom) > 1e-15 else 0.0
            return w + lam * v, lam
        B_SS = Bm[np.ix_(idx, idx)]
        B_SD = Bm[np.ix_(idx, ddx)]
        B_DS = Bm[np.ix_(ddx, idx)]
        B_DD = Bm[np.ix_(ddx, ddx)]
        # Solve B_DD z = rhs via Cholesky (d small in the fast regime).
        rhs1 = B_DS @ ones_s
        rhs2 = B_DS @ Ay_s
        try:
            c, low = cho_factor(B_DD)
            z1 = cho_solve((c, low), rhs1)
            z2 = cho_solve((c, low), rhs2)
        except LinAlgError:
            z1 = np.linalg.lstsq(B_DD, rhs1, rcond=None)[0]
            z2 = np.linalg.lstsq(B_DD, rhs2, rcond=None)[0]
        v = B_SS @ ones_s - B_SD @ z1
        w = B_SS @ Ay_s - B_SD @ z2
        denom = float(v.sum())
        lam = ((1.0 - float(w.sum())) / denom) if abs(denom) > 1e-15 else 0.0
        return w + lam * v, lam

    def _primal(idx, S_mask):
        # Schur wins when d^3 < s^3/3, i.e. d < 0.69*s.
        d = m - len(idx)
        if B is not None and (d == 0 or d < 0.69 * len(idx)):
            return _primal_schur(S_mask, B)
        return _primal_direct(idx)

    S = np.ones(m, dtype=bool)
    lam = 0.0
    for _ in range(4 * m):
        idx = np.where(S)[0]
        if len(idx) == 0:
            return np.full(m, 1.0 / m)
        xs, lam = _primal(idx, S)
        neg = idx[xs < -1e-10]
        if len(neg) == 0:
            x = np.zeros(m)
            x[idx] = np.maximum(xs, 0.0)
            s = x.sum()
            if s > 0:
                x /= s
            # Dual feasibility for dropped indices:
            # mu_j = (A(x-y))_j - lam >= 0 required.
            dropped = np.where(~S)[0]
            if len(dropped):
                mu = (A[dropped] @ (x - y)) - lam
                j = int(np.argmin(mu))
                if mu[j] < -1e-9:
                    S[dropped[j]] = True
                    continue
            return x
        if len(neg) == len(idx):
            # All negative: drop all but the least-negative one.
            keep = idx[np.argmax(xs)]
            S[:] = False
            S[keep] = True
            continue
        S[neg] = False
    # Emergency fallback: one-at-a-time active set (slow but sure).
    S = np.ones(m, dtype=bool)
    for _ in range(m):
        idx = np.where(S)[0]
        if len(idx) == 0:
            return np.full(m, 1.0 / m)
        xs, lam = _primal(idx, S)
        if np.all(xs >= -1e-10):
            x = np.zeros(m)
            x[idx] = np.maximum(xs, 0.0)
            s = x.sum()
            return x / s if s > 0 else np.full(m, 1.0 / m)
        S[idx[np.argmin(xs)]] = False
    return np.full(m, 1.0 / m)


def project_simplex_A_fast(y, A, B):
    """Exact A-norm simplex projection with an O(m^2) fast path.

    Tries the full-support closed form first using the maintained
    inverse B ~= A^{-1}: v = B@1, w = B@(A@y), lam = (1-w.sum())/v.sum(),
    x = w + lam*v.  If x >= 0 this IS the projection (KKT satisfied).
    Otherwise falls back to the bulk active-set project_simplex_A.
    """
    m = y.shape[0]
    if np.all(y >= 0) and abs(float(y.sum()) - 1.0) < 1e-12:
        return y.copy()
    v = B @ np.ones(m)
    w = B @ (A @ y)
    denom = float(v.sum())
    if abs(denom) > 1e-15:
        lam = (1.0 - float(w.sum())) / denom
        x = w + lam * v
        if np.all(x >= -1e-9):
            x = np.maximum(x, 0.0)
            s = x.sum()
            if s > 0:
                x = x / s
            # Confirm KKT (B may have drifted): stationarity on support.
            S = x > 1e-8
            if S.sum() == m or S.sum() == 0:
                return x
            r = A @ (x - y) - lam
            if np.abs(r[S]).max() < 1e-6 and (r[~S] >= -1e-6).all():
                return x
    return project_simplex_A(y, A, B)


class ONSState:
    """Textbook Online Newton Step state (Agarwal et al. 2006).

    f_t(b) = -log(b . x_t); grad_t = -x_t/(b_t . x_t);
    A_t = A_{t-1} + grad_t grad_t';  A_0 = delta*I;
    b_{t+1} = Proj^{A_t}_{simplex}(b_t - eta * A_t^{-1} grad_t).

    Performance: A_t^{-1} is maintained as B via Sherman-Morrison
    rank-1 updates (O(m^2)/day instead of O(m^3) Cholesky), refreshed
    from scratch every 500 days to kill floating-point drift.  The
    Newton direction is then a single matvec; the exact A-norm simplex
    projection tries a fast full-support path via B before falling back
    to the bulk active set.
    """

    _REFRESH_EVERY = 500

    def __init__(self, m, delta=1.0, eta=1.0):
        self.m = m
        self.delta = delta
        self.eta = eta
        self.A = delta * np.eye(m)
        self.B = (1.0 / delta) * np.eye(m)
        self.b = np.full(m, 1.0 / m)
        self._since_refresh = 0

    def observe(self, x, b_held):
        """Accumulate curvature from close relatives x with portfolio
        b_held held that day; no portfolio update (warmup helper)."""
        d = float(np.dot(b_held, x))
        if d <= 0:
            return
        grad = -x / d
        Bg = self.B @ grad
        denom = 1.0 + float(grad @ Bg)
        if abs(denom) > 1e-12:
            self.B -= np.outer(Bg, Bg) / denom
        self.A += np.outer(grad, grad)
        self._since_refresh += 1
        if self._since_refresh >= self._REFRESH_EVERY:
            try:
                c, low = cho_factor(self.A)
                self.B = cho_solve((c, low), np.eye(self.m))
            except LinAlgError:
                pass
            self._since_refresh = 0

    def step(self, x, b_held):
        """Observe close relatives x with portfolio b_held held that day;
        return next portfolio."""
        self.observe(x, b_held)
        d = float(np.dot(b_held, x))
        if d <= 0:
            return self.b.copy()
        grad = -x / d
        direction = self.B @ grad
        y = self.b - self.eta * direction
        self.b = project_simplex_A_fast(y, self.A, self.B)
        return self.b.copy()


# --------------------------------------------------------------------------
# Algo
# --------------------------------------------------------------------------


class OLPSClassic(Algo):
    """Classic OLPS: Anticor (Borodin et al. 2004) and ONS (Agarwal et al. 2006)."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="anticor_w30", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        self.kind = MODE_PARAMS[mode]["kind"]
        self.index = index
        self.gamma = gamma
        if self.kind == "anticor":
            self.w = MODE_PARAMS[mode]["w"]
        else:
            self.delta = MODE_PARAMS[mode]["delta"]
            self.eta = MODE_PARAMS[mode]["eta"]

    @classmethod
    def from_registry(cls, mode="anticor_w30", **kwargs):
        return cls(mode=mode, **kwargs)

    # -- data ------------------------------------------------------------
    def _load_ohlcv(self):
        path = os.path.join(HERE, "data", f"{self.index}_ohlcv.parquet")
        if not os.path.exists(path):
            raise RuntimeError(f"Missing {path}. Generate it with:\n  python3 data/pull_ohlcv.py --index {self.index}")
        df = pd.read_parquet(path)
        return df["Open"], df["Close"], df["Volume"]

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
        """Next-open execution (Maulin's rule).

        Signal at close t -> hold old portfolio overnight t->t+1 ->
        trade to new weights at open t+1 paying gamma on turnover from
        the drifted portfolio -> hold new weights intraday t+1.
        Anticor's b_next comes from the paper's transfer rule on the
        drifted portfolio; ONS's b_next from the Newton recursion.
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
        Y = np.log(X)  # log relatives; Y[:,d] = day d+1

        uni = np.full(n, 1.0 / n)
        if self.kind == "anticor":
            warmup = 2 * self.w
            ons_state = None
        else:
            warmup = WARMUP_ONS
            ons_state = ONSState(n, delta=self.delta, eta=self.eta)

        b_hat = uni.copy()  # drifted portfolio at close (P&L accounting)
        b_tgt = uni.copy()  # target portfolio for the current day (ONS learning)

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: warmup + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        # Warmup: observe, hold uniform.
        for d in range(1, min(warmup + 1, n_days)):
            if ons_state is not None:
                # Accumulate curvature from what was actually held
                # (uniform), but skip the projection: with A ~= delta*I
                # the Newton step is huge and the exact A-norm projection
                # is pathologically slow. By warmup end A is
                # data-dominated in the gradient direction, so steps are
                # small and projections cheap. P&L is uniform either way.
                ons_state.observe(X[:, d - 1], uni)
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(warmup, n_days - 1):
            # Target portfolio for day t+1, decided at close t.
            if self.kind == "anticor":
                # Log relatives of days t-2w+1 .. t -> Y cols t-2w .. t-1.
                Y_hist = Y[:, t - 2 * self.w : t]
                b_next = anticor_weights(Y_hist, b_hat, self.w)
            else:
                b_next = ons_state.step(X[:, t - 1], b_tgt)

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
            b_tgt = b_next

            B_d.iloc[t, :] = b_next

        B_d = B_d.ffill().fillna(1.0 / n)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth

        # Fill-aware X (#100 Pattern-A): encode the EXACT honest daily
        # return R[d] into X_d[d] so the runner's (B.shift(1)*(X-1))
        # reproduces the honest equity to machine precision. The honest
        # engine compounds overnight (close->open on the OLD portfolio)
        # and intraday (open->close on the NEW portfolio) separately,
        # net of 2bps costs; plain close-to-close relatives credit the
        # new portfolio with the overnight gap it never earned. Uniform
        # X across columns is intended: the runner only uses the
        # weighted sum. The internal X used by the Anticor/ONS state
        # machine above is untouched.
        honest_rets = equity_net.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in X_d.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B = 0 but honest return non-zero; runner will miss it.
                n_cash_mismatch += 1

        res = AlgoResult(
            X_d.loc[equity_net.index],
            B_d.loc[equity_net.index],
            initial_wealth=initial_wealth,
        )
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True, opens=None):
        if opens is None:
            opens, closes, _ = self._load_ohlcv()
            res = self._run_open(closes, opens)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


MODE_REGISTRY = {k: OLPSClassic for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSClassic": ["anticor_w10", "anticor_w30", "ons", "ons_lowreg"]}

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSClassic.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")

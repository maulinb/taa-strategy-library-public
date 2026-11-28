#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED (Oct 31, 2026): moved whole from the repo root — see QUARANTINE.md.

RELP-Adap: Adaptive Robust Online Portfolio Selection (Tsang, Sit & Wong, 2022).

SOURCE:
  - Tsang, M.Y., Sit, T., Wong, H.Y., "Adaptive Robust Online Portfolio
    Selection," arXiv:2206.01064 [q-fin.PM], 2 Jun 2022.
    https://arxiv.org/abs/2206.01064
  - Status: FAITHFUL RECONSTRUCTION from the paper's equations and
    Appendix C pseudocode. No author code was available; the SOCP is our
    own numerical implementation of the paper's model (8).
  - What was implemented:
      * Base model (paper Eq. 8): max_b b'x~-t - lam*||b^-_{t-1}-b||_1
        - kap*||U b||_2  s.t. b>=0, sum(b)+gam*||b^-_{t-1}-b||_1 <= 1,
        where x~_t is the OLMAR-style moving-average-reversion predictor
        (paper Eq. 2, W=5), U is the Cholesky factor of the sample
        covariance of the most recent price relatives, lam = 10*gam is
        the rebalancing (L1) penalty, kap is the robustness (risk)
        parameter, gam the proportional transaction-cost rate.
      * RELP-Adap-1 ("RELP Adap (Top 5)" in the paper): kap chosen by the
        top-K adaptive scheme (paper Alg. 3, K=5) -- N experts run the
        SOCP with fixed kap values; each day the tracking portfolio
        solves the SOCP with kap_{t-1} = geometric mean of the top-5
        experts' kap by cumulative wealth.
      * RELP-Adap-2 ("RELP Adap (SB)" in the paper): kap chosen by the
        selection-of-the-best (SB) scheme (paper Alg. 2 applied to kap,
        W=5, delta=0, z=1.96) -- the strategy holds the currently
        selected expert's portfolio, switching only when another
        expert's trailing-W mean wealth exceeds the current expert's by
        max(delta, 1.96*sigma-hat).
  - Deviations / reconstruction choices:
      * kap grid: paper uses 31 log-spaced values in [0.1, 10]; we use
        7 (computational feasibility: each expert solves a daily SOCP on
        397 assets). Range and log-spacing match the paper.
      * SOCP solver: paper uses MATLAB coneprog (interior point). We
        solve via cvxpy/CLARABEL on a rank-30 eigendecomposition of the
        sample covariance (||U b||_2 ~= ||diag(sqrt(w_30)) V_30' b||_2),
        which cuts the cone dimension 397 -> 30. On 2015-2026 S&P 500
        data the top-30 PCs capture ~67% of the sample variance; the
        objective gap vs the full SOCP is ~4-5% on test days.
      * Covariance window: paper uses the most recent m+1 price
        relatives (398 days here) to guarantee positive definiteness for
        Cholesky. Since we use the eigendecomposition (no Cholesky
        needed), we use a 252-day window -- more responsive, documented.
        The eigenpairs are refreshed every 5 trading days (forward-
        filled in between) vs the paper's daily update -- a practical
        deviation for computational feasibility on 397 assets.
      * Warmup: paper holds b^_{t-1} for t = 2..m+1 (no covariance
        yet). We hold uniform for the first 252 + 5 days (covariance
        window + predictor window), then trade.
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); the paper assumes close-to-close execution.
      * Universe: PIT S&P 500 members at the test start intersected with
        tickers having complete open+close history (397 stocks) -- NOT
        the paper's NYSE(O)/NYSE(N)/TSE/DJIA/MSCI benchmark datasets.
      * Expert wealth accounting uses the turnover-cost approximation
        (1 - gam*turnover) * (b'x) rather than solving the paper's
        Eq. (1) balance equation exactly; the difference is second-order
        in gam = 2bp.
  - REPORTING BASIS — KNOWN DISCREPANCY (disclosed Nov 2026): the
    next-open, 2bps-costed accounting above describes the strategy's
    internal validation curve (res.equity_net). The runner-facing
    B_d/X_d pair returned alongside it is plain close-to-close and
    costless (Convention A): X_d is NOT given the fill-aware encoding
    the root OLPS siblings received in the Nov 2026 Pattern-A fix, so
    if this file is ever run by the library runner, the reported
    figures would be close-execution/costless, not the equity_net
    basis. This file is QUARANTINED (see QUARANTINE.md) and is not in
    full library runs; the discrepancy is disclosed here so a future
    promotion must resolve it (fill-aware X, as in the siblings)
    rather than inherit it silently.
  - Validation: honest -- the paper's datasets are unavailable, so no
    verified replication is claimed. Paper headline (cited, not
    verified): top cumulative wealth in 13/18 dataset x cost settings
    vs EG, OLMAR, RMR, TCO1/2, CORN, Anticor, ONS, PAMR, CWMR. Our
    2015->2026 S&P 500 numbers are in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  RELP is "robust OLMAR with a turnover brake and an autopilot for the
  knobs." Each day it predicts tomorrow's price relatives by
  mean-reversion to the 5-day moving average (cheap when a stock just
  dipped below its MA, expensive when it just spiked above). Instead of
  betting the farm on the single best prediction (which is what the raw
  linear model does -- it collapses to one stock), it wraps the
  prediction in an ellipsoidal uncertainty set: it maximizes the
  worst-case return over all return vectors within kappa standard
  deviations of the prediction. That worst case works out to the
  prediction minus kappa times the portfolio volatility -- so kappa is
  a risk-aversion dial. An L1 penalty on the change in weights keeps
  turnover (and thus transaction costs) in check. The adaptive schemes
  remove the need to pre-commit to kappa: they run a panel of experts
  (one per kappa value) and let recent cumulative wealth pick the
  risk dial -- leaning aggressive (small kappa) in steady uptrends,
  defensive (large kappa) when volatility bites.

WHEN IT WORKS:
  Trending-then-choppy markets where the right risk dial changes over
  time -- the adaptive kappa tracks it. The paper's MSCI test (which
  covers the 2008 crisis) is the showcase: the adaptive scheme cuts
  risk into the downturn and re-levers into the 2020 rebound. Mean-
  reverting single-stock behavior (the OLMAR predictor's home turf).

WHEN IT DOESN'T:
  Sustained momentum regimes where mean-reversion predictions are
  systematically wrong -- the predictor fights the tape daily and the
  L1 brake just slows the bleeding. Very high kappa experts can
  underperform badly in long bull markets (paper's NYSE-N sensitivity:
  small kappa preferred). Like all daily-rebalanced OLPS, it pays
  turnover on every whipsaw; the L1 penalty mitigates but at 2bp/day
  the drag is real if the signal is weak.

PAPER-UNIQUE ITEMS:
  - Ellipsoidal uncertainty set with the SAMPLE COVARIANCE as shape
    (paper Eq. 7) -- second-order information, not just a box.
  - Transaction-cost-adjusted return INSIDE the objective (wb'x), not
    just an L1 penalty bolted on (paper Eq. 3 vs Li et al. 2018's TCO).
  - The adaptive parameter scheme itself (Section 4): experts +
    selection-of-the-best / top-K averaging, no a priori calibration.
    lam = 10*gam fixed; kap in [0.1, 10] log-spaced (31 values paper,
    15 here); top-K with K=5 (geometric mean); SB with W=5, delta=0.
  - SOCP reformulation of the robust model (paper Thm. 5, Eq. 8).

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  Expect the standard OLPS drawdown signature: the mean-reversion
  predictor buys dips that keep dipping (momentum crashes, e.g. the
  March-2020 waterfall where "cheap vs 5-day MA" kept getting
  cheaper). The robust (kappa) term diversifies across ~100+ names so
  single-stock blowups are muted, but a correlated drawdown still
  hits. The adaptive kappa should shorten these episodes vs fixed-
  kappa experts -- verify in the results CSV, not hard-coded here.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_relp.py rows).
  - Full library run: NOT included while quarantined (no rows in
    data/final_summary_report.csv).
  - Strategy-specific validation: research/olps_relp_20261012.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale. The kap grid
  size (7 vs paper's 31) and rank-30 covariance approximation are
  load-bearing performance choices -- do not "simplify" them without
  re-timing a full run.
"""

import os

import numpy as np
import pandas as pd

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

# Sandbox copy: anchor at the repo root (two levels up), so data/ and
# plots/ paths resolve exactly as when this file lived in root.
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GAMMA = 0.0002  # proportional transaction cost rate (2 bps)
W_PRED = 5  # OLMAR predictor window (paper Eq. 2)
COV_WIN = 252  # sample-covariance window (paper: m+1; see docstring)
EIG_RANK = 30  # rank of covariance approximation for the SOCP cone
KAPPA_GRID = np.exp(np.linspace(np.log(0.1), np.log(10.0), 7))  # paper: 31
TOP_K = 5  # top-K averaging (paper Alg. 3)
SB_W = 5  # SB window (paper Alg. 2)
SB_DELTA = 0.0  # SB indifference zone (paper Sec. 5.2.1)
SB_Z = 1.96  # SB confidence multiplier

# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "relp_adap1": dict(scheme="topk", label="RELP-Adap-1: robust OLPS, kap via top-5 geometric mean"),
    "relp_adap2": dict(scheme="sb", label="RELP-Adap-2: robust OLPS, kap via selection-of-the-best"),
}

MODE_REGISTRY = {
    key: {
        "algo": "RELP",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


# ============================================================
# SOCP solver (rank-reduced, via cvxpy/CLARABEL)
# ============================================================
def _solve_relp(xt_pred, b_hat, Vk, lk_sqrt, lam, kappa, gamma):
    """Solve paper Eq. (8) with a rank-EIG_RANK covariance approximation.

    max_b b'x~ - lam*||b^- - b||_1 - kap*||diag(sqrt(w)) V' b||_2
    s.t. b >= 0, sum(b) + gam*||b^- - b||_1 <= 1
    Returns a simplex vector; falls back to b_hat on solver failure.
    """
    try:
        import cvxpy as cp

        m = len(b_hat)
        b = cp.Variable(m)
        u = cp.Variable(m)
        risk = cp.norm(cp.multiply(lk_sqrt, Vk.T @ b), 2)
        obj = cp.Maximize(b @ xt_pred - lam * cp.sum(u) - kappa * risk)
        cons = [b >= 0, u >= b - b_hat, u >= b_hat - b, cp.sum(b) + gamma * cp.sum(u) <= 1]
        cp.Problem(obj, cons).solve(solver=cp.CLARABEL, verbose=False)
        if b.value is None:
            return b_hat.copy()
        bv = np.maximum(np.asarray(b.value).flatten(), 0.0)
        s = bv.sum()
        if s > 1e-12 and np.all(np.isfinite(bv)):
            return bv / s
    except Exception as e:
        print(f"  [olps_relp] CVXPY solve failed ({e}); falling back to previous weights")
    return b_hat.copy()


# ============================================================
# Daily feature precomputation (shared across experts)
# ============================================================
def _precompute_features(P):
    """P: (n, T) closes. Returns list per day t of (x_pred, Vk, lk_sqrt)
    for t >= COV_WIN + W_PRED, else None. No lookahead: day t's features
    use closes only through t-1... (see indices).

    The OLMAR predictor x_pred is updated daily (cheap). The covariance
    eigenpairs (expensive ARPACK) are refreshed every 5 trading days and
    forward-filled in between -- a practical deviation from the paper's
    daily update, documented in the module docstring.
    """
    from scipy.sparse.linalg import eigsh

    n, T = P.shape
    feats = [None] * T
    last_eig = None
    # OLMAR predictor needs W_PRED closes ending at t-1; covariance
    # needs COV_WIN relatives ending at t-1.
    for t in range(COV_WIN + W_PRED, T):
        # predictor: mean of last W_PRED closes (through t-1) / close[t-1]
        win = P[:, t - W_PRED : t]
        x_pred = win.mean(axis=1) / np.maximum(P[:, t - 1], 1e-12)
        # refresh eigenpairs every 5 days
        if last_eig is None or (t - (COV_WIN + W_PRED)) % 5 == 0:
            Xw = P[:, t - COV_WIN : t] / np.maximum(P[:, t - COV_WIN - 1 : t - 1], 1e-12)
            Xw = Xw - Xw.mean(axis=1, keepdims=True)
            Sigma = (Xw @ Xw.T) / (Xw.shape[1] - 1)
            Sigma = (Sigma + Sigma.T) / 2.0
            try:
                w, V = eigsh(Sigma, k=EIG_RANK, which="LA")
                w = np.maximum(w, 0.0)
                idx = np.argsort(w)[::-1]
                last_eig = (np.ascontiguousarray(V[:, idx]), np.sqrt(w[idx]))
            except Exception as e:
                print(f"  [olps_relp] eigsh failed for {t} ({e}); reusing stale eigendecomposition")
        if last_eig is not None:
            feats[t] = (x_pred, last_eig[0], last_eig[1])
    return feats


_FEATS_CACHE = {}
# Perf (FX-SPEED-OLPSRELP-01): the kappa experts depend only on the close
# panel P (features and X are derived from it), gamma, lam and KAPPA_GRID,
# none of which vary by mode, so relp_adap1 and relp_adap2 share one
# simulation. One entry (latest panel/params); results identical.
_EXPERTS_CACHE = {}


def _panel_key(P):
    import hashlib

    return (P.shape, hashlib.sha1(np.ascontiguousarray(P).tobytes()).hexdigest())


def _precompute_features_cached(P, key=None):
    """Perf (timeout fix): every RELP variant on the same universe needs the
    same features (the ARPACK eigenpairs dominate runtime), so compute them
    once per distinct close panel. Keyed by a hash of P; results identical."""
    if key is None:
        key = _panel_key(P)
    if key not in _FEATS_CACHE:
        _FEATS_CACHE.clear()
        _FEATS_CACHE[key] = _precompute_features(P)
    return _FEATS_CACHE[key]


# ============================================================
# Expert simulation (one fixed kappa) -- parallelized across kappas
# ============================================================
# Globals for expert workers (set per-worker by _init_expert_worker;
# NOT inherited under forkserver -- see below).
_G_FEATS = None
_G_XC = None
_G_GAMMA = None
_G_LAM = None


def _init_expert_worker(feats, Xc, gamma, lam):
    """Pool initializer: publish shared arrays as worker globals.

    Python 3.14 changed the default multiprocessing start method on Linux
    from fork to forkserver, so workers no longer inherit the parent's
    module globals -- passing them via initargs works under both fork
    and forkserver. (Without this, _G_XC is None in workers and the
    kappa-expert simulation dies with
    AttributeError: 'NoneType' object has no attribute 'shape'.)
    """
    global _G_FEATS, _G_XC, _G_GAMMA, _G_LAM
    _G_FEATS, _G_XC, _G_GAMMA, _G_LAM = feats, Xc, gamma, lam


def _simulate_expert_kappa(kappa):
    """Simulate one kappa expert forward. Returns (portfolios, wealth).

    portfolios[t] = b_t decided at close t-1 for day t (None before
    warmup). wealth[t] = cumulative wealth at end of day t.
    Execution here is close-to-close for expert RANKING only; the final
    strategy backtest re-applies next-open execution (see _run_open).
    Reads features from worker globals published by _init_expert_worker
    (pickled once per worker via initargs, not per task).
    """
    feats, Xc, gamma, lam = _G_FEATS, _G_XC, _G_GAMMA, _G_LAM
    n = Xc.shape[1]
    T = Xc.shape[0] + 1
    Xt = Xc.T  # (n, T-1); Xt[:, d] = close_{d+1}/close_d
    b_hat = np.full(n, 1.0 / n)
    ports = [None] * T
    wealth = np.ones(T)
    for t in range(1, T):
        f = feats[t] if t < len(feats) else None
        if f is None:
            b = b_hat  # warmup: hold (paper Remark 3)
        else:
            x_pred, Vk, lk_sqrt = f
            # paper Thm. 5 condition: max(x~) > kap*sig + lam else hold
            sig = float(np.sqrt((lk_sqrt**2).sum()))
            if float(x_pred.max()) > kappa * sig + lam:
                b = _solve_relp(x_pred, b_hat, Vk, lk_sqrt, lam, kappa, gamma)
            else:
                b = b_hat
        ports[t] = b.copy()
        # close-to-close wealth with turnover cost (ranking only)
        x = Xt[:, t - 1]
        to = np.abs(b - b_hat).sum() / 2.0
        wealth[t] = wealth[t - 1] * (1.0 - gamma * to) * float(b @ x)
        # drift to end-of-day weights
        d = float(b @ x)
        b_hat = b * x / d if d > 0 else b
    return kappa, ports, wealth


# ============================================================
# Algo
# ============================================================
class RELP(Algo):
    """Adaptive Robust OLPS (Tsang, Sit & Wong 2022), next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel. Source scan finds only junk strings
        # (e.g. "RELP", "LA") that are all-NaN in the shared panel, so the
        # PIT SPY injection never fires -> "insufficient data (0 tickers)".
        return ["SPY"]

    PRICE_TYPE = "absolute"

    def __init__(self, mode="relp_adap1", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        self.scheme = MODE_PARAMS[mode]["scheme"]
        self.index = index
        self.gamma = gamma
        self.lam = 10.0 * gamma  # paper Sec. 5.2.1

    @classmethod
    def from_registry(cls, mode="relp_adap1", **kwargs):
        cfg = MODE_REGISTRY.get(mode, {})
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

    def _adaptive_kappa_topk(self, expert_wealth, t):
        """Geometric mean of top-TOP_K experts' kappa by wealth through t-1.

        The tracking portfolio is decided at close t-1, so expert ranking
        must use wealth available at that time (through t-1), not t.
        """
        w = np.array([ew[t - 1] for ew in expert_wealth])
        top = np.argsort(w)[-TOP_K:]
        return float(np.exp(np.log(KAPPA_GRID[top]).mean()))

    def _adaptive_pick_sb(self, expert_wealth, cur, t):
        """SB scheme: switch from expert cur if another's trailing-SB_W
        mean wealth exceeds cur's by max(SB_DELTA, SB_Z*sigma-hat).

        Uses wealth through t-1 (decision at close t-1)."""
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

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0, n_jobs=2):
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T  # (n, T)
        O = op.to_numpy().T  # (n, T)
        X = P[:, 1:] / P[:, :-1]  # (n, T-1)

        # 1) Shared daily features (predictor + covariance eigenpairs).
        pkey = _panel_key(P)
        feats = _precompute_features_cached(P, pkey)

        # 2) Simulate kappa experts in parallel (close-to-close, for
        #    ranking). Each expert is sequential in time; experts are
        #    independent -> parallelize over kappa. Features are shared
        #    via the Pool initializer (works under fork and forkserver).
        #    The experts are mode-independent, so they are simulated once
        #    per (panel, gamma, lam, KAPPA_GRID) and reused (read-only).
        ekey = (pkey, float(self.gamma), float(self.lam), KAPPA_GRID.tobytes())
        exp_results = _EXPERTS_CACHE.get(ekey)
        if exp_results is None:
            from multiprocessing import Pool

            # NB: initializer (not fork-inherited globals): Python 3.14
            # defaults to forkserver, under which workers do NOT inherit
            # the parent's module globals.
            with Pool(
                min(n_jobs, len(KAPPA_GRID)),
                initializer=_init_expert_worker,
                initargs=(feats, np.ascontiguousarray(X.T), self.gamma, self.lam),
            ) as pool:
                exp_results = pool.map(_simulate_expert_kappa, [float(k) for k in KAPPA_GRID])
            exp_results.sort(key=lambda r: r[0])
            _EXPERTS_CACHE.clear()
            _EXPERTS_CACHE[ekey] = exp_results
        [r[0] for r in exp_results]
        exp_ports = [r[1] for r in exp_results]  # [k][t]
        exp_wealth = [r[2] for r in exp_results]  # [k][t]

        # 3) Adaptive tracking portfolio b_t (decided at close t-1).
        t0 = COV_WIN + W_PRED
        track_b = [None] * n_days
        uni = np.full(n, 1.0 / n)
        if self.scheme == "topk":
            # Tracking portfolio solves the SOCP with adaptive kappa.
            b_hat_tr = uni.copy()
            kappa_tr = float(np.exp(np.log(KAPPA_GRID).mean()))  # init
            for t in range(1, n_days):
                f = feats[t] if t < len(feats) else None
                if f is None:
                    b = b_hat_tr
                else:
                    x_pred, Vk, lk_sqrt = f
                    sig = float(np.sqrt((lk_sqrt**2).sum()))
                    if float(x_pred.max()) > kappa_tr * sig + self.lam:
                        b = _solve_relp(x_pred, b_hat_tr, Vk, lk_sqrt, self.lam, kappa_tr, self.gamma)
                    else:
                        b = b_hat_tr
                track_b[t] = b.copy()
                # update adaptive kappa from experts' wealth through t
                kappa_tr = self._adaptive_kappa_topk(exp_wealth, t)
                d = float(b @ X[:, t - 1])
                b_hat_tr = b * X[:, t - 1] / d if d > 0 else b
        else:  # sb: hold the SB-selected expert's portfolio
            cur = int(np.argmax([ew[t0 - 1] for ew in exp_wealth]))
            for t in range(1, n_days):
                if t >= t0:
                    cur = self._adaptive_pick_sb(exp_wealth, cur, t)
                b = exp_ports[cur][t]
                track_b[t] = b.copy()

        # 4) Next-open backtest on the tracking portfolio.
        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: t0 + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)
        b_hat = uni.copy()
        for d in range(1, min(t0 + 1, n_days)):
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])
        for t in range(t0, n_days - 1):
            b_next = track_b[t + 1] if track_b[t + 1] is not None else b_hat
            o_rel = O[:, t + 1] / P[:, t]
            on_rets[t + 1] = np.dot(b_hat, o_rel)
            b_open = self._drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            c_rel = P[:, t + 1] / O[:, t + 1]
            id_rets[t + 1] = np.dot(b_next, c_rel)
            b_hat = self._drift(c_rel, b_next)
            B_d.iloc[t, :] = b_next
        B_d = B_d.ffill().fillna(1.0 / n)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets_gross = pd.Series(on_rets * id_rets - 1.0, index=px.index)
        to_s = pd.Series(turnover, index=px.index).fillna(0.0)
        rets_net = (1.0 + rets_gross) * (1.0 - self.gamma * to_s) - 1.0
        equity_net = (1.0 + rets_net).cumprod() * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
        return res

    def run(self, S, n_jobs=2, log_progress=True, opens=None):
        if opens is None:
            opens, closes = self._load_ohlcv()
            res = self._run_open(closes, opens, n_jobs=n_jobs)
        else:
            res = self._run_open(S, opens, n_jobs=n_jobs)
        self._last_result = res
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = RELP.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit test: SOCP solver returns a valid simplex vector.
    _rng = np.random.default_rng(0)
    _m = 20
    _xp = 1 + _rng.normal(0, 0.02, _m)
    _bh = np.full(_m, 1.0 / _m)
    _A = _rng.normal(0, 0.01, (_m, _m))
    _S = _A @ _A.T + 1e-6 * np.eye(_m)
    _w, _V = np.linalg.eigh(_S)
    _idx = np.argsort(_w)[::-1][:10]
    _b = _solve_relp(_xp, _bh, _V[:, _idx], np.sqrt(np.maximum(_w[_idx], 0)), 0.002, 1.0, 0.0002)
    assert np.all(_b >= -1e-9) and abs(_b.sum() - 1) < 1e-6, "bad simplex"
    print(f"solver smoke OK: sum={_b.sum():.6f} nnz={(_b > 1e-6).sum()}")

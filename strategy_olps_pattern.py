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
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' NYSE(O)/NYSE(N)/TSE benchmark datasets.
      * Log-optimal sub-solves use softmax parameterization +
        L-BFGS-B warm-started (shared helper, same as
        strategy_olps_ftl.py); empty similarity set -> hold previous
        portfolio (as the papers do).
      * B^H: histogram cells via per-asset quantile bins (n_bins=3) on
        the w-day window -- the papers' exact discretization is not
        reproduced; documented.
      * B^K: Gaussian kernel K(u)=exp(-u^2/2), bandwidth h=0.1 on
        standardized window distances; experts over w in {5} only
        (single expert per mode -- the papers ensemble over (w,h);
        documented simplification).
      * B^NN: ell = max(10, sqrt(T)) nearest neighbors by Euclidean
        distance on flattened w-day relative windows.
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
  the OLPS library. See DRAWDOWN ANATOMY.

PAPER-UNIQUE ITEMS:
  - B^H: histogram-cell match on w-day windows, log-optimal on matches.
  - B^K: Gaussian kernel weights, bandwidth h=0.1, log-optimal.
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

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_pattern.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_pattern_20261012.csv.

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


# ============================================================
# Objective solvers on a selected (weighted) sample
# ============================================================
def _solve_sample(X_sel, wts, objective="log", b0=None, maxiter=150):
    """Optimize the portfolio on a selected sample of relatives.

    X_sel: (n, k) price relatives of the selected next-days.
    wts: (k,) non-negative weights (kernel weights or uniform).
    objective: log | semilog | markowitz | gv.
    """
    n = X_sel.shape[0]
    if b0 is None:
        b0 = np.full(n, 1.0 / n)
    wts = np.asarray(wts, dtype=float)
    wts = wts / wts.sum() if wts.sum() > 0 else np.full(len(wts), 1.0 / len(wts))
    z0 = np.log(np.maximum(b0, 1e-12))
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
            mean = np.dot(wts, Bx)
            np.dot(wts, (Bx - mean) ** 2)
            # gradient needs care; use autograd-free chain rule below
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
        res = minimize(_obj, z0, jac=True, method="L-BFGS-B", options={"maxiter": maxiter, "ftol": 1e-9})
        zc = res.x - res.x.max()
        e = np.exp(zc)
        b = e / e.sum()
        if np.all(np.isfinite(b)) and (b >= 0).all():
            return simplex_proj(b)
    except Exception as e:
        print(f"  [olps_pattern] optimizer failed ({e}); falling back to 1/n")
    return np.full(n, 1.0 / n)


# ============================================================
# Pattern-matching state
# ============================================================
class _PatternState:
    """Shared pattern-matching engine; objective selects the variant."""

    def __init__(self, n, w=5, algo="bk", h=0.1, n_bins=3):
        self.n = n
        self.w = w
        self.algo = algo
        self.h = h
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

    def _current_window(self):
        return np.array(self._buf[-self.w :]).reshape(-1)

    def _select(self):
        """Return (X_sel (n,k), wts (k,)) of selected next-day relatives."""
        if len(self.windows) < 10:
            return None, None
        W = self._W[: self._T]  # (T_hist, w*n), view
        cur = self._current_window()
        if self.algo == "bh":
            # histogram cells: per-coordinate quantile bins of history
            qs = np.quantile(W, [1 / 3, 2 / 3], axis=0)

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
        std = W.std(axis=0) + 1e-8
        Wn = W / std
        curn = cur / std
        d2 = ((Wn - curn) ** 2).sum(axis=1)
        if self.algo in ("bk", "bsemi", "bmark", "bgv"):
            wts = np.exp(-d2 / (2 * self.h**2))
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

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.daily_turnover = to_s
        res.equity_net = equity_net
        res.tickers_used = tickers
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
    print("pattern unit tests passed")

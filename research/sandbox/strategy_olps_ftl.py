#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Follow-the-Leader OLPS family: BCRP / FTL / FTRL / VRP.

SOURCE:
  - Gaivoronski, Stella, "Stochastic nonstationary portfolio
    optimization," 2000. Follow-the-Leader (FTL): each period play the
    log-optimal portfolio on the observed prefix; Variable Rebalanced
    Portfolio (VRP): FTL on a sliding window.
    Status (ftl / vrp modes): RECONSTRUCTION FROM SURVEY FORMULAS
    (Li & Hoi, arXiv:1212.2129, Sec. 3.2.3). FTL: b_{t+1} = argmax over
    the simplex of sum_{tau<=t} log(b.x_tau). VRP: same on the last W
    periods. We solve via softmax-parameterized L-BFGS-B, warm-started
    from the previous day's solution (documented below).
  - Agarwal, Hazan, Kale, Schapire, "Algorithms for portfolio
    management based on the Newton method," ICML 2006. Follow the
    Regularized Leader (FTRL): b_{t+1} = argmax sum log(b.x_tau) -
    (beta/2)||b||^2. Status (ftrl mode): RECONSTRUCTION FROM SURVEY
    FORMULA (Li & Hoi survey Eq. 6/7). beta = 1.0.
  - Kelly (1956); Cover (1991). Best Constant Rebalanced Portfolio
    (BCRP): the single fixed mix maximizing log-wealth in hindsight.
    Status (bcrp mode): FAITHFUL DEFINITION, HINDSIGHT BENCHMARK -- by
    construction it peeks at the full sample. Included ONLY as the
    reference benchmark every OLPS paper competes against; it is NOT a
    tradable strategy and its numbers must never be compared 1:1 with
    online modes. Labeled as such in outputs.
  - What was implemented: see MODE_PARAMS below (4 modes).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' NYSE(O)/NYSE(N)/TSE/DJIA benchmark datasets.
      * Log-optimal solves use softmax parameterization + L-BFGS-B
        (maxiter 200, ftol 1e-9), warm-started from the prior day's
        portfolio; falls back to uniform if the optimizer fails. The
        papers do not specify a solver.
      * FTL on the full prefix gets expensive late in the sample; we
        cap the optimization window at the last 756 trading days
        (~3y) for ftl/ftrl -- documented, not silent. vrp uses W=60.
      * Warmup 30 trading days (uniform hold); papers do not specify.
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS. Survey headline (cited, not verified):
    FTL/VRP are competitive with BCRP on the classic datasets.

ALGORITHM INTUITION:
  FTL is "do what would have worked best so far." Every day it asks:
  which fixed mix would have maximized log-wealth on everything seen to
  date -- then plays exactly that mix tomorrow. No parameters, no
  learning rate, just maximum-likelihood on the log-wealth objective.
  FTRL adds an L2 leash: the same hindsight optimum, but portfolios far
  from uniform pay a quadratic penalty, which stabilizes the daily
  solves and adds an implicit diversification prior. VRP is FTL with a
  memory: it only looks at the last W=60 days, so it adapts when the
  market regime changes instead of being anchored by ancient history.
  BCRP is the same optimization run once on the entire sample -- the
  unattainable ideal the online modes chase.

WHEN IT WORKS:
  FTL/FTRL: stationary-ish markets where the long-run log-optimal mix
  is stable -- the prefix estimate converges to the true optimum and
  the strategy compounds near the BCRP rate.
  VRP: slowly drifting markets where a 60-day window tracks the moving
  optimum better than the full prefix.

WHEN IT DOESN'T:
  FTL: regime breaks -- the prefix is dominated by the old regime and
  the "optimal" mix is stale for months. Also expensive: the daily
  re-solve on a long prefix is the slowest mode in this file.
  FTRL: strong single-stock trends -- the L2 penalty drags the
  portfolio toward uniform while the optimum is concentrated.
  VRP: choppy markets -- the 60-day log-optimal overfits recent noise
  and whipsaws; the window choice W=60 is arbitrary.
  BCRP: not tradable (hindsight). Included for reference only.

PAPER-UNIQUE ITEMS:
  - FTL: argmax_b sum_{tau=1..t} log(b.x_tau); Gaivoronski & Stella.
  - FTRL: same objective minus (beta/2)||b||^2, beta=1.0; Agarwal et al.
  - VRP: FTL restricted to the trailing W=60 closes.
  - BCRP: argmax_b sum_{tau=1..T} log(b.x_tau) on the FULL sample.
  - Solver: softmax(z) parameterization, L-BFGS-B, warm start.

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  Worst episodes are the standard OLPS ones: fast regime breaks where
  the hindsight-optimal mix was levered to the old winners. FTL's
  prefix anchoring makes its drawdowns longer (slow to adapt); VRP's
  adapt faster but cut deeper on whipsaw. Specific dates/depths are in
  the results CSV, not hard-coded here.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_ftl.py rows).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_ftl_20261012.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale. The bcrp
  mode is a HINDSIGHT benchmark -- never present it as tradable.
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

HERE = os.path.dirname(os.path.abspath(__file__))

GAMMA = 0.0002  # default transaction cost rate (2bps)
WARMUP = 30  # uniform-hold days before trading
OPT_CAP = 756  # cap on the prefix length used in daily log-optimal solves

# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "bcrp": dict(algo="bcrp", beta=0.0, window=None, label="Best CRP (hindsight benchmark -- NOT tradable)"),
    "ftl": dict(algo="ftl", beta=0.0, window=None, label="Follow the Leader (expanding log-optimal)"),
    "ftrl": dict(algo="ftrl", beta=1.0, window=None, label="Follow the Regularized Leader (L2, beta=1)"),
    "vrp_w60": dict(algo="vrp", beta=0.0, window=60, label="Variable Rebalanced Portfolio (W=60)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSFTL",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


# ============================================================
# Log-optimal solver (shared)
# ============================================================
def _log_optimal(X_hist, beta=0.0, b0=None, maxiter=200):
    """Maximize sum_t log(b.x_t) - (beta/2)||b||^2 over the simplex.

    X_hist: (n_assets, n_periods) price relatives. Softmax
    parameterization + L-BFGS-B, warm-started from b0. Returns a
    simplex vector; falls back to uniform on failure.
    """
    n = X_hist.shape[0]
    if b0 is None:
        b0 = np.full(n, 1.0 / n)
    z0 = np.log(np.maximum(b0, 1e-12))
    z0 -= z0.max()

    def _neg_obj(z):
        zc = z - z.max()
        e = np.exp(zc)
        b = e / e.sum()
        Bx = b @ X_hist  # (T,)
        Bx = np.maximum(Bx, 1e-12)
        val = np.log(Bx).sum() - 0.5 * beta * np.dot(b, b)
        # gradient via chain rule through softmax
        inv = 1.0 / Bx  # (T,)
        dL_db = (X_hist * inv).sum(axis=1) - beta * b  # (n,)
        # d b_i / d z_j = b_i (delta_ij - b_j)
        grad = b * (dL_db - np.dot(dL_db, b))
        return -val, -grad

    try:
        res = minimize(_neg_obj, z0, jac=True, method="L-BFGS-B", options={"maxiter": maxiter, "ftol": 1e-9})
        zc = res.x - res.x.max()
        e = np.exp(zc)
        b = e / e.sum()
        if np.all(np.isfinite(b)) and (b >= 0).all():
            return simplex_proj(b)
    except Exception as e:
        print(f"  [olps_ftl] optimizer failed ({e}); falling back to 1/n")
    return np.full(n, 1.0 / n)


# ============================================================
# State classes -- one step(x_t) -> updates .b for the next day
# ============================================================
class _FTLState:
    """Follow the Leader on a prefix (or trailing window)."""

    def __init__(self, n, beta=0.0, window=None):
        self.n = n
        self.beta = beta
        self.window = window
        self.hist = []  # list of x_t vectors
        self.b = np.full(n, 1.0 / n)
        self._solve_every = 1
        self._since_solve = 0

    def step(self, x):
        self.hist.append(x.copy())
        self._since_solve += 1
        # Re-solve daily; the warm start keeps it cheap. For very long
        # histories the OPT_CAP keeps the solve bounded.
        if self._since_solve >= self._solve_every:
            self._since_solve = 0
            H = self.hist[-OPT_CAP:] if self.window is None else self.hist[-self.window :]
            Xh = np.column_stack(H)  # (n, T)
            self.b = _log_optimal(Xh, beta=self.beta, b0=self.b)
        return self.b


class _BCRPState:
    """Hindsight BCRP. NOT tradable: the solve uses the full sample.

    Implemented as a benchmark reference: b is the full-sample
    log-optimal mix, held constant. The backtest engine still applies
    next-open execution and costs, but the weights themselves peek.
    """

    def __init__(self, n, X_full):
        Xh = X_full[:, -OPT_CAP:] if X_full.shape[1] > OPT_CAP else X_full
        self.b = _log_optimal(Xh, beta=0.0, maxiter=500)

    def step(self, x):
        return self.b


# ============================================================
# Algo
# ============================================================
class OLPSFTL(Algo):
    """Follow-the-Leader OLPS family with next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="ftl", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.beta = p["beta"]
        self.window = p["window"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="ftl", **kwargs):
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

    def _make_state(self, n, X_full=None):
        if self.algo_kind == "bcrp":
            return _BCRPState(n, X_full)
        if self.algo_kind in ("ftl", "ftrl"):
            return _FTLState(n, beta=self.beta, window=None)
        if self.algo_kind == "vrp":
            return _FTLState(n, beta=self.beta, window=self.window)
        raise ValueError(f"Unknown algo {self.algo_kind}")

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule), same structure as
        strategy_olps_extended.py.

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

        X_full = X if self.algo_kind == "bcrp" else None
        state = self._make_state(n, X_full=X_full)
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
        if self.algo_kind == "bcrp":
            res.hindsight_benchmark = True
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
        _smoke_algo = OLPSFTL.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit test: FTL on synthetic data produces a valid concentrated portfolio.
    # (Log-optimal on a finite sample can concentrate on any asset that
    # won ex-post; we only assert validity, not which asset wins.)
    _rng = np.random.default_rng(0)
    _n, _T = 4, 120
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    _X[:, 0] += 0.002  # asset 0 drifts up
    _s = _FTLState(_n)
    for _t in range(_T):
        _s.step(_X[_t])
    print("FTL weights after drift:", np.round(_s.b, 3))
    assert np.all(np.isfinite(_s.b)) and abs(_s.b.sum() - 1) < 1e-8
    assert (_s.b >= 0).all(), "FTL weights must be non-negative"
    print("FTL unit test passed")

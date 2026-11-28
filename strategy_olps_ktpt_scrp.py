#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KTPT (Kernel-based Trend Pattern Tracking) and SCRP (Successive Constant
Rebalanced Portfolio) — OLPS algorithms from the FinOL benchmark suite.

SOURCE:
  - KTPT: Zhao-Rong Lai et al., kernel-based trend pattern tracking
    system for portfolio optimization. Per FinOL (shenrun/finol, fork
    of jiahaoli57/finol): "KTPT | Classic OLPS: Pattern-matching |
    Lai et al. 2018 | Data Mining and Knowledge Discovery".
    Three-state price prediction (following / reverting / neutral
    patterns from asset price trends) + kernel-based tracking that
    measures similarity between the current portfolio and predicted
    price relatives to control each asset's influence.
    Status: LABELED RECONSTRUCTION — implemented from the FinOL
    baseline description and the paper abstract's characterization.
    No verified replication claimed.
  - SCRP: Gaivoronski & Stella (2000), "Stochastic Nonstationary
    Optimization for Finding Universal Portfolios". Successive CRP:
    at each time t, directly adopt the Best Constant Rebalanced
    Portfolio computed on data up to t as the portfolio for t+1.
    Status: LABELED RECONSTRUCTION — BCRP sub-solve uses our standard
    log-optimal solver; the paper's stochastic-optimization details
    are not reproduced.
  - What was implemented: KTPT with 3-state trend prediction
    (uptrend-following / downtrend-reverting / neutral via short-window
    momentum), Gaussian kernel on predicted-vs-current relatives,
    portfolio = kernel-weighted blend of predicted tilt and uniform.
    SCRP with rolling BCRP via log-optimal solve on expanding window.
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' NYSE(O)/TSE benchmark datasets.
      * KTPT: the paper's exact three-state classifier and kernel
        tracking update are not publicly specified in accessible
        sources; we implement the described spirit. Documented.
      * SCRP: BCRP recomputed every `refresh` days on the expanding
        window to bound cost; the paper recomputes every period.
      * Warmup 60 trading days (uniform hold).
  - Validation: honest -- papers' datasets unavailable; our 2015->2026
    S&P 500 numbers are in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  KTPT is "predict each stock's next move from its trend state, then
  let a kernel decide how much to trust each prediction." SCRP is
  simpler: "hold whatever fixed mix would have been best so far" --
  the ultimate follow-the-winner, recomputed as history grows.

WHEN IT WORKS:
  KTPT: trending markets with persistent short-horizon states.
  SCRP: long steady bull markets where the ex-post best fixed mix is
  stable.

WHEN IT DOESN'T:
  KTPT: choppy markets where trend states flip daily.
  SCRP: regime breaks -- the BCRP is backward-looking by construction.

PAPER-UNIQUE ITEMS:
  - KTPT: three-state prediction + kernel-based portfolio tracking.
  - SCRP: BCRP-on-expanding-window as the live portfolio.
  - Neither was in our library before this file (verified by grep).

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  KTPT drawdowns come from trend-state misclassification clusters.
  SCRP drawdowns mirror the BCRP's own drawdown.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_ktpt_scrp.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_ktpt_scrp_20261012.csv.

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
    "fred": ["OLPSKTPTSCRP"],
    "parquet": ["_ohlcv.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

GAMMA = 0.0002  # 2bps transaction cost
WARMUP = 60  # uniform-hold days before trading


# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "ktpt_w5": dict(algo="ktpt", w=5, label="KTPT kernel trend-pattern tracking (w=5)"),
    "ktpt_w10": dict(algo="ktpt", w=10, label="KTPT kernel trend-pattern tracking (w=10)"),
    "scrp": dict(algo="scrp", w=20, label="Successive CRP (BCRP refresh 20d)"),
    "scrp_60": dict(algo="scrp", w=60, label="Successive CRP (BCRP refresh 60d)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSKTPTSCRP",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


# ============================================================
# Solvers and state
# ============================================================
def _log_optimal(X, b0=None, maxiter=200):
    """Log-optimal portfolio on sample X (n_assets x n_obs relatives)."""
    n = X.shape[0]
    if b0 is None:
        b0 = np.full(n, 1.0 / n)
    z0 = np.log(np.maximum(b0, 1e-12))
    z0 -= z0.max()

    def _obj(z):
        zc = z - z.max()
        e = np.exp(zc)
        b = e / e.sum()
        Bx = b @ X
        Bx = np.maximum(Bx, 1e-12)
        vals = np.log(Bx)
        d_vals = 1.0 / Bx
        obj = vals.mean()
        dL_db = (X * d_vals).mean(axis=1)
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
        print(f"  [olps_ktpt_scrp] optimizer failed ({e}); falling back to 1/n")
    return np.full(n, 1.0 / n)


class _KTPTState:
    """Kernel-based Trend Pattern Tracking state."""

    def __init__(self, n, w=5, h=0.5):
        self.n = n
        self.w = w
        self.h = h
        self.hist = []
        self.b = np.ones(n) / n

    def _trend_state(self, rel_window):
        wmean = rel_window.mean(axis=1)
        wstd = rel_window.std(axis=1) + 1e-12
        z = (wmean - 1.0) / wstd
        pred = np.ones(self.n)
        follow = z > 0.5
        revert = z < -0.5
        pred[follow] = wmean[follow]
        pred[revert] = 1.0 / np.maximum(wmean[revert], 1e-6)
        return np.clip(pred, 0.5, 2.0)

    def step(self, rel_window):
        """rel_window: (n, w) relatives. Updates and returns weights."""
        pred = self._trend_state(rel_window)
        if len(self.hist) >= 10:
            cur = rel_window.ravel()
            sims = np.array([np.exp(-0.5 * (np.linalg.norm(cur - p.ravel()) / self.h) ** 2) for p in self.hist])
            trust = float(np.clip(sims.mean(), 0.05, 0.95))
        else:
            trust = 0.5
        b_pred = pred / pred.sum()
        b_unif = np.ones(self.n) / self.n
        self.b = simplex_proj(trust * b_pred + (1.0 - trust) * b_unif)
        self.hist.append(rel_window.copy())
        if len(self.hist) > 500:
            self.hist.pop(0)
        return self.b.copy()


class _SCRPState:
    """Successive CRP: hold BCRP on expanding window."""

    def __init__(self, n, refresh=20):
        self.n = n
        self.refresh = refresh
        self.rels = []
        self.b = np.ones(n) / n
        self.t = 0

    def step(self, rel_today):
        self.rels.append(rel_today.copy())
        self.t += 1
        if self.t % self.refresh == 0 and len(self.rels) > 30:
            X = np.stack(self.rels, axis=1)
            self.b = _log_optimal(X, b0=self.b)
        return self.b.copy()


# ============================================================
# Algo
# ============================================================
class OLPSKTPTSCRP(Algo):
    """KTPT / SCRP OLPS algorithms."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    def __init__(self, mode="ktpt_w5", index="sp500", gamma=GAMMA):
        super().__init__()
        self.mode = mode
        p = MODE_PARAMS.get(mode, MODE_PARAMS["ktpt_w5"])
        self.algo_kind = p["algo"]
        self.w = p["w"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="ktpt_w5", **kwargs):
        cfg = MODE_REGISTRY.get(mode, {})
        kw = dict(kwargs)
        kw.setdefault("index", cfg.get("tickers", {}).get("universe", "sp500"))
        return cls(mode=mode, **kw)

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

    def _run_open(self, closes, opens, initial_wealth=1.0):
        tickers = self._universe(closes, opens)
        if len(tickers) < 2:
            raise ValueError(f"Need >=2 tickers; got {len(tickers)}")
        px = closes[tickers].copy()
        op = opens[tickers].copy().reindex(index=px.index)
        n_days = len(px)
        n = len(tickers)
        P = px.to_numpy().T
        O = op.to_numpy().T
        X = P[:, 1:] / P[:, :-1]

        if self.algo_kind == "ktpt":
            state = _KTPTState(n, w=self.w)
        else:
            state = _SCRPState(n, refresh=self.w)

        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()
        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        for d in range(1, min(WARMUP + 1, n_days)):
            if self.algo_kind == "ktpt":
                win = X[:, max(0, d - self.w) : d].T
                if win.shape[0] < self.w:
                    pad = np.ones((self.w - win.shape[0], n))
                    win = np.vstack([pad, win])
                state.step(win.T)
            else:
                state.step(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(WARMUP, n_days - 1):
            if self.algo_kind == "ktpt":
                # Window ends at t-1 (exclude day t): portfolio for t+1
                # chosen with information available at close t.
                win = X[:, t - self.w : t].T
                b_next = state.step(win.T)
            else:
                b_next = state.step(X[:, t - 1])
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

    def run(self, S=None, n_jobs=1, log_progress=True, opens=None):
        opens, closes = self._load_ohlcv()
        res = self._run_open(closes, opens)
        self._last_result = res
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSKTPTSCRP.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit test on synthetic data
    _rng = np.random.default_rng(0)
    _n, _T = 5, 120
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    _s = _KTPTState(_n, w=5)
    for _t in range(10, _T):
        _b = _s.step(_X[_t - 5 : _t].T)
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
    print("ktpt: OK")
    _s2 = _SCRPState(_n, refresh=20)
    for _t in range(_T):
        _b2 = _s2.step(_X[_t])
    assert np.all(np.isfinite(_b2)) and abs(_b2.sum() - 1) < 1e-8
    print("scrp: OK")
    print("unit tests passed")

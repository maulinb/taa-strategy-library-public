#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Meta-learning OLPS: AA / Fast Universalization / OGU / ONU / FLH.

SOURCE:
  - V. Vovk, "Aggregating strategies," 1990; Vovk & Watkins (1998).
    Aggregating Algorithm (AA): wealth-weighted mixture over a finite
    expert set of constant rebalanced portfolios.
    Status (aa modes): RECONSTRUCTION FROM SURVEY DESCRIPTION (Li &
    Hoi, arXiv:1212.2129, Sec. 3.5). Experts = uniform + single-stock
    CRPs; weights proportional to hypothetical wealth (eta=1).
  - K. Akcoglu et al., "Fast universalization" (2002, 2004): like UP
    but experts are sampled efficiently; we implement the expert-mixture
    form over a Dirichlet CRP pool with performance-weighted
    aggregation.
    Status (fu modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
  - P. Das, N. Banerjee, "Online gradient updates / Online Newton
    updates" (2011): first- and second-order online updates for the
    log-wealth objective.
    Status (ogu / onu modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
    OGU: b_{t+1} = proj_simplex(b_t + eta * x_t/(b_t.x_t)), eta=0.5.
    ONU: b_{t+1} = proj^A_t(b_t + (1/beta) A_t^{-1} x_t/(b_t.x_t)),
    A_t = sum x_tau x_tau^T/(b_tau.x_tau)^2 + I, beta=1.
  - E. Hazan, C. Seshadhri, "Efficient learning algorithms for
    changing environments" (2009). Follow the Leading History (FLH):
    maintain ONS instances started at different times; each period
    output the wealth-weighted average, pruning weak starters.
    Status (flh modes): RECONSTRUCTION FROM SURVEY DESCRIPTION.
    Base learner = ONS-style second-order update; max 8 live instances.
  - What was implemented: see MODE_PARAMS below (7 modes).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' benchmark datasets.
      * AA/FU expert sets are finite (uniform + m single-stock + 50
        Dirichlet CRPs); the papers' theory uses richer sets.
      * FLH base learners use the ONS update from strategy_olps_classic
        (Agarwal et al.); pruning keeps the top-8 by wealth.
      * Warmup 30 trading days (uniform hold); papers do not specify.
  - Validation: honest -- the papers' datasets are unavailable, so no
    verified replication is claimed. Our 2015->2026 S&P 500 numbers are
    in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  All five are "don't pick a strategy, mix over strategies."
  AA and FU keep a zoo of fixed-mix experts and let hypothetical
  wealth decide who to trust -- the mixture automatically tilts toward
  whatever fixed mix is winning lately. OGU/ONU skip the zoo: they
  directly hill-climb the log-wealth objective, OGU with first-order
  steps (projected gradient) and ONU with second-order steps
  (Newton-like, using the accumulated outer-product matrix). FLH is
  the adaptive one: it runs many ONS learners started at different
  dates, so when the market regime changes, a recently-started learner
  takes over -- strongly adaptive regret without knowing the change
  points in advance.

WHEN IT WORKS:
  AA/FU: volatile sideways markets where the best fixed mix wins by
  volatility pumping -- the mixture tracks it.
  OGU/ONU: smooth log-wealth landscapes where gradient/Newton steps
  converge quickly to the moving optimum.
  FLH: markets with regime changes -- fresh learners adapt while old
  ones are pruned.

WHEN IT DOESN'T:
  AA/FU: strong trends -- the mixture dilutes the winner (same
  pathology as UP); expert-set choice drives everything.
  OGU: the projected-gradient step whipsaws in chop; eta is arbitrary.
  ONU: the A_t matrix over ~400 assets is heavy and can go stale.
  FLH: calm markets -- the learner zoo is pure overhead vs plain ONS.

PAPER-UNIQUE ITEMS:
  - AA: expert weights proportional to wealth (eta=1); Vovk 1990.
  - FU: Dirichlet CRP pool, performance-weighted; Akcoglu et al.
  - OGU: projected gradient on log-wealth, eta=0.5; Das & Banerjee.
  - ONU: Newton-style with A_t accumulation, beta=1; Das & Banerjee.
  - FLH: multi-start ONS learners, wealth-weighted, prune to 8;
    Hazan & Seshadhri 2009.

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  Mixture methods (AA/FU) draw down when the expert zoo collectively
  mis-tracks -- typically fast momentum episodes where no fixed mix
  helps. OGU/ONU draw down on sharp reversals that invalidate the
  local quadratic model. FLH's drawdowns cluster at regime breaks
  before fresh learners take over. Specific dates/depths are in the
  results CSV.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_meta.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_meta_20261012.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale.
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


# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "aa": dict(algo="aa", eta=1.0, n_rand=50, label="Aggregating Algorithm (Vovk, wealth-weighted CRPs)"),
    "fu": dict(algo="fu", eta=1.0, n_rand=50, label="Fast Universalization (expert mixture)"),
    "ogu": dict(algo="ogu", eta=0.5, n_rand=0, label="Online Gradient Updates (Das & Banerjee)"),
    "ogu_agg": dict(algo="ogu", eta=1.0, n_rand=0, label="Online Gradient Updates (eta=1.0)"),
    "onu": dict(algo="onu", eta=1.0, n_rand=0, label="Online Newton Updates (Das & Banerjee)"),
    "flh": dict(algo="flh", eta=1.0, n_rand=0, label="Follow the Leading History (Hazan & Seshadhri)"),
    "flh_wide": dict(algo="flh", eta=1.0, n_rand=0, max_live=16, label="Follow the Leading History (16 learners)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSMeta",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


# ============================================================
# State classes
# ============================================================
class _ExpertMixtureState:
    """Wealth-weighted mixture over CRP experts (AA / FU).

    Experts: uniform + m single-stock + n_rand Dirichlet(1) CRPs.
    Log-wealth bookkeeping (max-subtracted) avoids underflow.
    AA and FU differ in the papers' weighting details; we implement the
    common wealth-weighted form and label the reconstruction.
    """

    def __init__(self, n, n_rand=50, eta=1.0, seed=0):
        self.n = n
        rng = np.random.default_rng(seed)
        experts = [np.full(n, 1.0 / n)]
        for i in range(n):
            e = np.zeros(n)
            e[i] = 1.0
            experts.append(e)
        for _ in range(n_rand):
            experts.append(rng.dirichlet(np.ones(n)))
        self.experts = np.array(experts)  # (E, n)
        self.logW = np.zeros(len(experts))  # log hypothetical wealth
        self.eta = eta
        self._update_b()

    def _update_b(self):
        lw = self.logW - self.logW.max()
        w = np.exp(self.eta * lw)
        w /= w.sum()
        self.b = w @ self.experts
        self.b = simplex_proj(self.b)

    def step(self, x):
        # expert returns on today's relatives
        r = self.experts @ x  # (E,)
        self.logW += np.log(np.maximum(r, 1e-12))
        # recenter to avoid drift
        self.logW -= self.logW.max()
        self._update_b()
        return self.b


class _OGUState:
    """Online Gradient Updates: projected gradient on log-wealth."""

    def __init__(self, n, eta=0.5):
        self.n = n
        self.eta = eta
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        bx = np.dot(self.b, x)
        grad = x / max(bx, 1e-12)
        self.b = simplex_proj(self.b + self.eta * grad)
        return self.b


class _ONUState:
    """Online Newton Updates: second-order update with A_t accumulation."""

    def __init__(self, n, beta=1.0):
        self.n = n
        self.beta = beta
        self.b = np.full(n, 1.0 / n)
        self.A = np.eye(n)

    def step(self, x):
        bx = np.dot(self.b, x)
        inv = 1.0 / max(bx, 1e-12)
        self.A += np.outer(x, x) * inv * inv
        try:
            step = np.linalg.solve(self.A, x * inv) / self.beta
        except np.linalg.LinAlgError:
            step = x * inv / self.beta
        # project onto simplex in the A-norm: approximate with Euclidean
        # projection of (b + step) -- documented simplification
        self.b = simplex_proj(self.b + step)
        return self.b


class _ONSLearner:
    """Single ONS learner for FLH (Agarwal et al. update)."""

    def __init__(self, n, beta=1.0, delta=0.125):
        self.n = n
        self.beta = beta
        self.delta = delta
        self.b = np.full(n, 1.0 / n)
        self.A = np.eye(n)
        self.logW = 0.0

    def step(self, x):
        bx = np.dot(self.b, x)
        inv = 1.0 / max(bx, 1e-12)
        self.A += np.outer(x, x) * inv * inv
        # p_t accumulation done incrementally via gradient sum
        if not hasattr(self, "_p"):
            self._p = np.zeros(self.n)
        self._p += x * inv
        try:
            raw = np.linalg.solve(self.A, self._p)
        except np.linalg.LinAlgError:
            raw = self._p
        self.b = simplex_proj(self.delta * raw)
        self.logW += np.log(max(bx, 1e-12))
        return self.b


class _FLHState:
    """Follow the Leading History: multi-start ONS learners."""

    def __init__(self, n, max_live=8):
        self.n = n
        self.max_live = max_live
        self.learners = [_ONSLearner(n)]
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        # start a new learner each period (pruned below)
        self.learners.append(_ONSLearner(self.n))
        for L in self.learners:
            L.step(x)
        # prune to max_live by wealth
        if len(self.learners) > self.max_live:
            ws = np.array([L.logW for L in self.learners])
            keep = np.argsort(-ws)[: self.max_live]
            self.learners = [self.learners[i] for i in keep]
        # wealth-weighted average
        ws = np.array([L.logW for L in self.learners])
        ws -= ws.max()
        w = np.exp(ws)
        w /= w.sum()
        B = np.array([L.b for L in self.learners])
        self.b = simplex_proj(w @ B)
        return self.b


# ============================================================
# Algo
# ============================================================
class OLPSMeta(Algo):
    """Meta-learning OLPS family with next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="aa", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.eta = p["eta"]
        self.n_rand = p.get("n_rand", 0)
        self.max_live = p.get("max_live", 8)
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="aa", **kwargs):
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

    def _make_state(self, n):
        if self.algo_kind == "aa":
            return _ExpertMixtureState(n, n_rand=self.n_rand, eta=self.eta)
        if self.algo_kind == "fu":
            return _ExpertMixtureState(n, n_rand=self.n_rand, eta=self.eta, seed=1)
        if self.algo_kind == "ogu":
            return _OGUState(n, eta=self.eta)
        if self.algo_kind == "onu":
            return _ONUState(n, beta=1.0)
        if self.algo_kind == "flh":
            return _FLHState(n, max_live=self.max_live)
        raise ValueError(f"Unknown algo {self.algo_kind}")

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

        state = self._make_state(n)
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
        _smoke_algo = OLPSMeta.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    for _cls, _kw in [(_ExpertMixtureState, {}), (_OGUState, {}), (_ONUState, {}), (_FLHState, {})]:
        _s = _cls(_n, **_kw)
        for _t in range(_T):
            _b = _s.step(_X[_t])
        assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
        print(f"{type(_s).__name__}: OK")
    print("meta unit tests passed")

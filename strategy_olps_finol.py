#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): ppt_w5 moved to research/sandbox/sandbox_strategy_olps_finol.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

FinOL-benchmark OLPS algorithms missing from the library:
PPT / SSPO (Lai et al.) and SP / WAAS / CW-OGD (meta-learning).

SOURCE:
  - PPT ("A Peak Price Tracking-Based Learning System for Portfolio
    Selection", Zhao-Rong Lai, Dao-Qing Dai, Chuan-Xian Ren, Ke-Kun
    Huang, IEEE Transactions on Neural Networks and Learning Systems,
    2017/2018). Reference implementation by the authors:
    https://github.com/laizhr/ppt (PPT.m / PPT_run.m).
    Status: RECONSTRUCTION FROM AUTHOR REFERENCE CODE -- the MATLAB
    reference was ported line-by-line (prediction, centering, epsilon
    update, simplex projection). Timing adapted to our next-OPEN
    execution (signal at close t, trade at open t+1); the paper assumes
    close-to-close.
  - SSPO ("Short-term Sparse Portfolio Optimization based on
    Alternating Direction Method of Multipliers", Zhao-Rong Lai,
    Pei-Yi Yang, Liangda Fang, Xiaotian Wu, Journal of Machine
    Learning Research, vol. 19, no. 63, 2018).
    Reference implementation by the authors:
    https://github.com/laizhr/sspo (SSPO_fun.m / SSPO_run.m).
    Status: RECONSTRUCTION FROM AUTHOR REFERENCE CODE -- ADMM loop
    ported directly (soft-thresholding, Sherman-Morrison solve,
    zeta-scaled simplex projection). ADMM max_iter capped at 1000
    (reference: 1e4) for speed; convergence is on the sum-to-one
    primal residual exactly as in the reference.
  - SP ("Switching Portfolios", Y. Singer, International Journal of
    Neural Systems, 1997). FinOL lists it under Classic OLPS:
    Meta-learning. Update per Li & Hoi's OLPS survey (arXiv:1212.2129),
    Singer 1997 Eq. (6), fixed switching parameter gamma:
        b_{t+1} = (1-g-g/(m-1)) * w_t + g/(m-1),
      where w_t is the drifted (post-return) portfolio. The survey's
      typeset formula omits the drift term; the drifted form is the
      standard "fixed-share to a different expert" implementation.
    Status: LABELED RECONSTRUCTION -- gamma=0.01/0.001 are our
    choices; the paper's experimental gamma is not stated in
    accessible sources.
  - WAAS ("Online Portfolio Selection Strategy Based on Combining
    Experts' Advice", Yong Zhang & Xingyu Yang, Computational
    Economics, vol. 50(1), pp. 141-159, 2017). FinOL lists it under
    Classic OLPS: Meta-learning. WAAS applies the Weak Aggregating
    Algorithm with single-stock experts (each expert = all-in on one
    stock); with log-loss this is the Hedge / exponential-weights
    update w <- w * x^eta, renormalized.
    Status: LABELED RECONSTRUCTION -- the paper's exact WAA learning
    schedule is not reproduced from accessible sources; we implement
    the standard Hedge form the paper's analysis reduces to for
    single-stock experts.
  - CW-OGD ("Combining expert weights for online portfolio selection
    based on the gradient descent algorithm", Y. Zhang, H. Lin,
    X. Yang, W. Long, Knowledge-Based Systems, vol. 234, 107533,
    2021). FinOL lists it under Classic OLPS: Meta-learning.
    Online gradient descent on the simplex over single-stock experts
    with log-loss: w <- proj(w - lr * grad(-log(w'x))).
    Status: LABELED RECONSTRUCTION -- step-size schedule is our
    choice; the paper's exact schedule is not in accessible sources.
  - GRW (Levina & Shafer 2008) was NOT built: no accessible source
    gives the exact update rule (only the "Gaussian random walk in
    the simplex" description). Skipped rather than guessed.
  - Universe: PIT S&P 500 members at the test start intersected with
    tickers having complete open+close history -- NOT the papers'
    NYSE(O)/TSE benchmark datasets.
  - SURVIVORSHIP IMPLICATION (labeled Nov 17, 2026, verdict burn-down
    batch E1): the complete-history requirement conditions the
    universe on survival to the panel end -- a member that delisted,
    was acquired, or stopped trading mid-panel is excluded from the
    start. Reported returns are therefore UPPER BOUNDS relative to a
    survivorship-free universe; the size of the bias is unquantified.
  - Warmup 60 trading days (uniform hold). Transaction cost 2bps.

ALGORITHM INTUITION:
  PPT is "buy what's furthest below its recent peak" -- it predicts
  each asset's next relative as (recent peak price)/(current price),
  a pure mean-reversion bet, then shoves the portfolio hard
  (epsilon=100) toward the centered prediction.
  SSPO is PPT's disciplined sibling: same peak-tracking prediction,
  but the portfolio comes from a sparse ADMM optimization that
  concentrates wealth on a few names instead of tilting everything.
  SP/WAAS/CW-OGD are meta-learners: they don't predict prices at
  all, they just track which single-stock "expert" is winning and
  shift weight toward it -- SP with a switching prior (expect
  leadership to change), WAAS with exponential weighting, CW-OGD
  with gradient steps.

WHEN IT WORKS:
  PPT/SSPO: sharp V-recoveries where laggards snap back to recent
  peaks; short-horizon mean reversion regimes.
  SP/WAAS/CW-OGD: trending markets with persistent winners; markets
  where leadership rotates on a timescale matching their adaptation
  rate.

WHEN IT DOESN'T:
  PPT/SSPO: grinding downtrends -- "far below peak" keeps getting
  further below peak; the peak prediction is a falling knife.
  SP/WAAS/CW-OGD: choppy rotation with no persistent winner; they
  bleed on whipsaw and transaction costs.

PAPER-UNIQUE ITEMS:
  - PPT: peak-price prediction max(close window)/close, centered
    update with epsilon=100, per author reference.
  - SSPO: 1.1*log(peak-ratio)+1 prediction transform, ADMM with
    soft-thresholding (sparsity), zeta=500 pre-projection scaling.
  - SP: fixed-share switching to a *different* expert (gamma/(m-1)
    term), Singer 1997.
  - WAAS: WAA/Hedge over single-stock experts (Zhang & Yang 2017).
  - CW-OGD: OGD on expert simplex with log-loss gradient
    (Zhang et al. 2021).
  - Execution accounting (#100 Pattern-A, Nov 2026): the honest
    engine's daily return (overnight on the old portfolio x intraday
    on the new, net of 2bps) is encoded into the returned X_d
    uniformly across columns, so the runner's (B.shift(1)*(X-1))
    reproduces equity_net exactly; X_d is NOT plain close-to-close
    relatives. The internal X used by the OLPS state machine is
    unaffected. Runner numbers now match the honest numbers (previously
    e.g. ppt_w10 runner +21.52% CAGR vs honest −4.16%; sspo_w10
    runner +17.25% vs honest +0.52%).
  - None of these modes existed in the library before this file
    (verified by grep; PPTA in strategy_olps_modern2.py is a
    different algorithm).

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 PIT S&P 500 run; see WHERE TO FIND
  RESULTS.) PPT/SSPO drawdowns cluster in sustained drawdowns of
  the laggards they load up on (e.g. 2020 crash, 2022 bear).
  Meta-learner drawdowns come from chasing winners into reversals.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv
    (strategy_olps_finol.py).
  - Full library run: data/final_summary_report.csv (after re-run).
    Since the #100 fill-aware-X fix (Nov 2026) the runner figures
    equal the honest equity_net figures; pre-fix runner rows
    (Nov 11, 2026) overstated PPT/SSPO/CW-OGD badly.
  - Strategy-specific validation:
    research/olps_finol_validate_20261014.csv.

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

GAMMA = 0.0002  # 2bps transaction cost
WARMUP = 60  # uniform-hold days before trading


# ============================================================
# Mode configuration
# ============================================================
MODE_PARAMS = {
    "ppt_w10": dict(algo="ppt", w=10, eps=100.0, label="PPT peak-price tracking (w=10)"),
    "sspo": dict(algo="sspo", w=5, label="SSPO sparse ADMM (w=5)"),
    "sspo_w10": dict(algo="sspo", w=10, label="SSPO sparse ADMM (w=10)"),
    "sp": dict(algo="sp", gamma=0.01, label="Singer switching portfolios (gamma=0.01)"),
    "sp_lowg": dict(algo="sp", gamma=0.001, label="Singer switching portfolios (gamma=0.001)"),
    "waas": dict(algo="waas", eta=1.0, label="WAAS weak-aggregating single-stock experts (eta=1)"),
    "waas_e05": dict(algo="waas", eta=0.5, label="WAAS weak-aggregating single-stock experts (eta=0.5)"),
    "cwogd": dict(algo="cwogd", lr=0.5, label="CW-OGD gradient expert weights (lr=0.5)"),
    "cwogd_l01": dict(algo="cwogd", lr=0.1, label="CW-OGD gradient expert weights (lr=0.1)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSFinOL",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSFinOL": ["ppt_w10", "sspo", "sspo_w10", "sp", "sp_lowg", "waas", "waas_e05", "cwogd", "cwogd_l01"]}


# ============================================================
# State classes
# ============================================================
def _soft_thresh(v, thr):
    return np.sign(v) * np.maximum(np.abs(v) - thr, 0.0)


class _PPTState:
    """Peak Price Tracking (Lai et al. 2017/2018, author reference)."""

    def __init__(self, n, w=5, eps=100.0):
        self.n = n
        self.w = w
        self.eps = eps
        self.closes = []
        self.b = np.ones(n) / n

    def step(self, close_t, x_t):
        """close_t: closes at t; x_t: relative t-1 -> t. Returns b for t+1."""
        self.closes.append(np.asarray(close_t, dtype=float))
        if len(self.closes) > self.w:
            self.closes.pop(0)
        H = np.stack(self.closes)
        if len(self.closes) < self.w:
            x_pred = np.asarray(x_t, dtype=float)
        else:
            x_pred = H.max(axis=0) / np.maximum(H[-1], 1e-12)
        xc = x_pred - x_pred.mean()
        nrm = float(np.linalg.norm(xc))
        if nrm > 1e-12:
            b_ = self.b + self.eps * xc / nrm
            self.b = simplex_proj(b_)
        return self.b.copy()


class _SSPOState:
    """Short-term Sparse Portfolio Optimization (Lai et al. 2018, JMLR)."""

    def __init__(self, n, w=5, lam=0.5, gamma=0.01, eta=0.005, zeta=500.0, max_iter=1000):
        self.n = n
        self.w = w
        self.lam = lam
        self.gamma = gamma
        self.eta = eta
        self.zeta = zeta
        self.max_iter = max_iter
        self.tao = lam / gamma
        self.closes = []
        self.b = np.ones(n) / n

    def _admm(self, x_pred):
        n = self.n
        x = -np.asarray(x_pred, dtype=float)
        g = self.b.copy()
        b = self.b.copy()
        rho = 0.0
        a = self.tao
        c = self.eta
        # (aI + c*11')^{-1} v via Sherman-Morrison
        denom_sm = a * (a + c * n)
        for _ in range(self.max_iter):
            rhs = a * g + (c - rho) * np.ones(n) - x
            one_rhs = rhs.sum()
            b = rhs / a - (c / denom_sm) * one_rhs
            g = _soft_thresh(b, self.gamma)
            pres = b.sum() - 1.0
            rho = rho + c * pres
            if abs(pres) < 1e-4:
                break
        return simplex_proj(self.zeta * b)

    def step(self, close_t, x_t):
        self.closes.append(np.asarray(close_t, dtype=float))
        if len(self.closes) > self.w + 1:
            self.closes.pop(0)
        H = np.stack(self.closes)
        if len(self.closes) < self.w + 1:
            x_pred = np.asarray(x_t, dtype=float)
        else:
            Rbefore = H[-self.w :]
            x_pred = Rbefore.max(axis=0) / np.maximum(H[-1], 1e-12)
        x_pred = 1.1 * np.log(np.maximum(x_pred, 1e-12)) + 1.0
        self.b = self._admm(x_pred)
        return self.b.copy()


class _SPState:
    """Singer (1997) Switching Portfolios, fixed gamma (survey Eq. 6)."""

    def __init__(self, n, gamma=0.01):
        self.n = n
        self.gamma = gamma
        self.b = np.ones(n) / n

    def step(self, x_t):
        x = np.asarray(x_t, dtype=float)
        bx = float(self.b @ x)
        w = self.b * x / bx if bx > 1e-16 else self.b.copy()
        g = self.gamma
        m = self.n
        b_ = (1.0 - g - g / (m - 1)) * w + g / (m - 1)
        self.b = np.clip(b_, 0.0, 1.0)
        s = self.b.sum()
        self.b = self.b / s if s > 1e-16 else np.ones(m) / m
        return self.b.copy()


class _WAASState:
    """WAAS (Zhang & Yang 2017): Hedge over single-stock experts."""

    def __init__(self, n, eta=1.0):
        self.n = n
        self.eta = eta
        self.b = np.ones(n) / n

    def step(self, x_t):
        x = np.maximum(np.asarray(x_t, dtype=float), 1e-12)
        w_ = self.b * np.power(x, self.eta)
        s = w_.sum()
        self.b = w_ / s if s > 1e-16 else np.ones(self.n) / self.n
        return self.b.copy()


class _CWOGDState:
    """CW-OGD (Zhang et al. 2021): OGD on expert simplex, log-loss."""

    def __init__(self, n, lr=0.5):
        self.n = n
        self.lr = lr
        self.b = np.ones(n) / n

    def step(self, x_t):
        x = np.asarray(x_t, dtype=float)
        denom = float(self.b @ x)
        if denom > 1e-16:
            grad = -x / denom
            self.b = simplex_proj(self.b - self.lr * grad)
        return self.b.copy()


# ============================================================
# Algo
# ============================================================
class OLPSFinOL(Algo):
    """PPT / SSPO / SP / WAAS / CW-OGD OLPS algorithms (FinOL baselines)."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode='ppt_w10', index="sp500", gamma=GAMMA):
        super().__init__()
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.index = index
        self.gamma = gamma
        self._p = p

    @classmethod
    def from_registry(cls, mode='ppt_w10', **kwargs):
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

    def _make_state(self, n):
        p = self._p
        k = self.algo_kind
        if k == "ppt":
            return _PPTState(n, w=p["w"], eps=p["eps"])
        if k == "sspo":
            return _SSPOState(n, w=p["w"])
        if k == "sp":
            return _SPState(n, gamma=p["gamma"])
        if k == "waas":
            return _WAASState(n, eta=p["eta"])
        if k == "cwogd":
            return _CWOGDState(n, lr=p["lr"])
        raise ValueError(f"unknown algo {k}")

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

        state = self._make_state(n)
        needs_px = self.algo_kind in ("ppt", "sspo")
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()
        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        for d in range(1, min(WARMUP + 1, n_days)):
            if needs_px:
                state.step(P[:, d], X[:, d - 1])
            else:
                state.step(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(WARMUP, n_days - 1):
            b_next = state.b.copy()
            o_rel = O[:, t + 1] / P[:, t]
            on_rets[t + 1] = np.dot(b_hat, o_rel)
            b_open = self._drift(o_rel, b_hat)
            turnover[t + 1] = np.abs(b_next - b_open).sum() / 2.0
            c_rel = P[:, t + 1] / O[:, t + 1]
            id_rets[t + 1] = np.dot(b_next, c_rel)
            b_hat = self._drift(c_rel, b_next)
            if needs_px:
                state.step(P[:, t + 1], X[:, t])
            else:
                state.step(X[:, t])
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
        # weighted sum. The internal X used by the OLPS state machine
        # above is untouched.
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

    def run(self, S=None, n_jobs=1, log_progress=True, opens=None):
        opens, closes = self._load_ohlcv()
        res = self._run_open(closes, opens)
        self._last_result = res
        return res


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSFinOL.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data
    _rng = np.random.default_rng(0)
    _n, _T = 8, 120
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    _P = 100 * np.cumprod(_X, axis=0)
    _s = _PPTState(_n, w=5)
    for _t in range(1, _T):
        _b = _s.step(_P[_t], _X[_t] / _X[_t - 1] if _t > 1 else _X[_t])
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
    print("ppt: OK")
    _s2 = _SSPOState(_n, w=5, max_iter=200)
    for _t in range(1, 40):
        _b2 = _s2.step(_P[_t], _X[_t])
    assert np.all(np.isfinite(_b2)) and abs(_b2.sum() - 1) < 1e-8
    print("sspo: OK")
    _s3 = _SPState(_n, gamma=0.01)
    for _t in range(_T):
        _b3 = _s3.step(_X[_t])
    assert np.all(np.isfinite(_b3)) and abs(_b3.sum() - 1) < 1e-8
    print("sp: OK")
    _s4 = _WAASState(_n, eta=1.0)
    for _t in range(_T):
        _b4 = _s4.step(_X[_t])
    assert np.all(np.isfinite(_b4)) and abs(_b4.sum() - 1) < 1e-8
    print("waas: OK")
    _s5 = _CWOGDState(_n, lr=0.5)
    for _t in range(_T):
        _b5 = _s5.step(_X[_t])
    assert np.all(np.isfinite(_b5)) and abs(_b5.sum() - 1) < 1e-8
    print("cwogd: OK")
    print("unit tests passed")

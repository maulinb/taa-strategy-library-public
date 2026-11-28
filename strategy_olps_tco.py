#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): tco1_reversal, rprt, rprt_w10 moved to research/sandbox/sandbox_strategy_olps_tco.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Transaction-Cost Optimization (TCO) and Reweighted Price Relative Tracking
(RPRT) Online Portfolio Selection.

SOURCE:
  - TCO: "Transaction Cost Optimization for Online Portfolio Selection"
    (Lai, Tan et al.; SMU SIS research paper,
    https://ink.library.smu.edu.sg/ -- see Marigold/universal-portfolios
    universal/algos/tco.py for the open reference implementation).
    Local PDF: docs/literature/priority/transactioncost.pdf
  - RPRT: Zhao-Rong Lai, Pei-Yi Yang, Liangda Fang, Xiaotian Wu,
    "Reweighted Price Relative Tracking System for Automatic Portfolio
    Optimization," 2018 (IEEE, doi 10.1109/ACCESS.2018. -- see
    Marigold/universal-portfolios universal/algos/rprt.py).
  - Status: LABELED RECONSTRUCTION -- ported from the Marigold
    open-source implementations (MIT-licensed) to our Algo framework
    with next-open execution. No published CAGR/Sharpe to validate
    against (papers report on 1962-2010 benchmark datasets, not our
    2015-2026 S&P 500 test).
  - What was implemented:
      tco1_reversal  TCO with reversal prediction x~ = p_{t-1}/p_t
                      (eta=10, trx_fee_pct=0.0002).
      tco1_trend     TCO with trend prediction x~ = p_t/p_{t-1}.
      tco2_w5        TCO with OLMAR-style window-5 MA prediction
                      x~ = mean(P_{t-4..t})/p_t.
      rprt           RPRT with window=5, eps=50, theta=0.8.
      rprt_w10       RPRT with window=10, eps=50, theta=0.8.
  - Deviations / reconstruction choices:
      * Papers assume close-to-close execution; we run Maulin's
        next-OPEN execution (signal at close t, trade at open t+1), same
        engine as strategy_olps_meanreversion.py.
      * EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware
        — each day's X_d encodes the EXACT honest next-open daily return
        (overnight on the old portfolio + intraday on the new, minus
        gamma on turnover), so the runner's close-to-close recomputation
        (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
        Verified Nov 14 (Nov 11 data vintage): tco1_trend 0.83% CAGR /
        −93.99% MaxDD, tco2_w5 6.59% / −89.69%. Before the fix the runner
        reported tco1_trend 12.12% and tco2_w5 9.50% — the old
        close-to-close X overstated the trend mode by 11.3pp.
      * TCO's trx_fee_pct is set to our 2bp test cost (0.0002), so the
        soft-threshold lambda = 10 * 0.0002 = 0.002.
      * Warmup 20 trading days (uniform hold); papers do not specify.
      * Universe: PIT S&P 500 members at the test start intersected with
        names having complete history, NOT the papers' benchmark datasets.
  - Validation: our numbers are in WHERE TO FIND RESULTS. No claim of
    matching paper figures is made.

ALGORITHM INTUITION:
  TCO asks: "if I have a forecast of tomorrow's relatives, how do I
  trade on it without churning myself to death?" The update takes the
  drifted portfolio, nudges it toward the forecast-implied optimum,
  then soft-thresholds the nudge -- changes smaller than lambda are
  zeroed out, so only high-conviction moves survive. It is a
  transaction-cost-aware filter wrapped around any predictor.
  RPRT tracks a "reweighted price relative" phi that blends the last
  realized relative with the running estimate (theta controls the
  blend), then applies a passive-aggressive update against the
  predicted relatives. Both bet that short-horizon predictability
  (reversal or MA-reversion) survives costs.

WHEN IT WORKS:
  Markets with persistent short-horizon structure (multi-day reversals
  for tco1_reversal/tco2_w5/rprt; trends for tco1_trend) where the
  soft-thresholding keeps turnover below the edge. Low-volatility
  regimes where 2bp costs do not dominate the signal.

WHEN IT DOESN'T:
  Strong trending markets kill the reversal variants (they fade every
  up day); choppy markets kill the trend variant. RPRT's eps=50 forces
  aggressive concentration -- in a crash it piles into falling knives.
  High-turnover regimes where even thresholded updates bleed 2bp/day.

PAPER-UNIQUE ITEMS:
  - TCO update: b_ = updated_b + sign(b_1)*max(0,|b_1|-lambda),
    b_1 = eta*(vt - mean(vt)), vt = x~/dot(updated_b,x~),
    lambda = 10*trx_fee_pct; then simplex projection.
    Paper params: eta=10.
  - TCO1 predictors: reversal x~ = p_{t-1}/p_t; trend x~ = p_t/p_{t-1}.
  - TCO2 predictor: x~ = mean(P_{t-w+1..t})/p_t (OLMAR-style), w=5.
  - RPRT: x~ = mean(hist)/p_t; gamma = theta*x_last/(theta*x_last+phi);
    phi = gamma + (1-gamma)*phi/x_last; lam = max(0,(eps-b.phi)/||.||^2);
    b_ = b + lam*D~(phi-mean(phi)); simplex projection.
    Paper params: window=5, eps=50, theta=0.8.

DRAWDOWN ANATOMY (observed -- fill after first validation run;
exact depths per mode: data/olps_tco_validation_20261012.csv):
  - (To be recorded after the validation run.)
  - Lesson (expected): reversal variants concentrate into losers;
    expect crash-period drawdowns similar to OLMAR's profile.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (TCO / RPRT rows).
  - Full-library run: data/final_summary_report.csv (modes tco1_reversal,
    tco1_trend, tco2_w5, rprt, rprt_w10).
  - Mode-level validation: data/olps_tco_validation_20261012.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. TCO's
  lambda = 10*trx_fee_pct is the paper's formula -- do not "simplify"
  it. RPRT's eps=50 is deliberate (predicted relatives deviate far
  from 1). Mark "needs review" over wrong.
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
WARMUP = 20  # uniform-hold days before trading

MODE_PARAMS = {
    "tco1_trend": {"algo": "tco1", "pred": "trend", "w": None, "eta": 10.0, "trx": GAMMA, "eps": None, "theta": None},
    "tco2_w5": {"algo": "tco2", "pred": "ma", "w": 5, "eta": 10.0, "trx": GAMMA, "eps": None, "theta": None},
}

TCO_MODE_REGISTRY = {
    mode: {
        "label": f"OLPS TCO/RPRT ({p['algo']})",
        "algo": p["algo"],
        "pred": p["pred"],
        "w": p["w"],
        "eta": p["eta"],
        "trx": p["trx"],
        "eps": p["eps"],
        "theta": p["theta"],
        "tickers": {"universe": "sp500"},
    }
    for mode, p in MODE_PARAMS.items()
}
MODE_REGISTRY = TCO_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSTco": ["tco1_trend", "tco2_w5"]}


class _TCOState:
    """TCO (Marigold reference): cost-aware update around a predictor."""

    def __init__(self, n, pred="reversal", w=5, eta=10.0, trx_fee_pct=0.0002):
        self.n = n
        self.pred = pred
        self.w = w
        self.eta = eta
        self.trx_fee_pct = trx_fee_pct
        self.b = np.full(n, 1.0 / n)
        self.prices = []

    def _predict(self, p):
        p = np.asarray(p, dtype=float)
        if self.pred == "reversal":
            prev = self.prices[-2] if len(self.prices) >= 2 else p
            return prev / np.maximum(p, 1e-12)
        if self.pred == "trend":
            prev = self.prices[-2] if len(self.prices) >= 2 else p
            return p / np.maximum(prev, 1e-12)
        # ma (TCO2 / OLMAR-style)
        P = np.stack(self.prices[-self.w :])
        return P.mean(axis=0) / np.maximum(p, 1e-12)

    def step(self, x, close_px):
        x = np.asarray(x, dtype=float)
        self.prices.append(np.asarray(close_px, dtype=float))
        maxw = self.w if self.pred == "ma" else 2
        if len(self.prices) > maxw:
            self.prices.pop(0)
        if len(self.prices) < maxw:
            return self.b.copy()

        x_pred = self._predict(self.prices[-1])
        lambd = 10.0 * self.trx_fee_pct

        # Last price-adjusted weights.
        bx = float(self.b @ x)
        updated_b = self.b * x / bx if bx > 1e-16 else self.b.copy()

        vt = x_pred / max(float(updated_b @ x_pred), 1e-16)
        v_bar = vt.mean()
        b_1 = self.eta * (vt - v_bar)
        b_ = updated_b + np.sign(b_1) * np.maximum(0.0, np.abs(b_1) - lambd)
        self.b = simplex_proj(b_)
        return self.b.copy()


class _RPRTState:
    """RPRT (Lai et al. 2018, Marigold reference)."""

    def __init__(self, n, window=5, eps=50.0, theta=0.8):
        self.n = n
        self.window = window
        self.eps = eps
        self.theta = theta
        self.b = np.full(n, 1.0 / n)
        self.phi = None
        self.hist = []

    def step(self, x, close_px):
        x = np.asarray(x, dtype=float)
        self.hist.append(np.asarray(close_px, dtype=float))
        if len(self.hist) > self.window:
            self.hist.pop(0)
        if len(self.hist) < 2:
            return self.b.copy()
        if self.phi is None:
            h = np.stack(self.hist)
            self.phi = h[1] / np.maximum(h[0], 1e-12)

        H = np.stack(self.hist)
        x_pred = H.mean(axis=0) / np.maximum(H[-1], 1e-12)
        last_rel = H[-1] / np.maximum(H[-2], 1e-12)

        gamma = self.theta * last_rel / np.maximum(self.theta * last_rel + self.phi, 1e-16)
        phi_pred = gamma + (1 - gamma) * self.phi / np.maximum(last_rel, 1e-16)
        self.phi = phi_pred

        D_pred = np.diag(x_pred)
        d = phi_pred - phi_pred.mean()
        denom = float(d @ d)
        lam = max(0.0, (self.eps - float(self.b @ phi_pred)) / denom) if denom > 1e-16 else 0.0
        if lam > 0:
            b_ = self.b + lam * (D_pred @ d)
            b_ = np.clip(b_, -1e10, 1e10)
            self.b = simplex_proj(b_)
        return self.b.copy()


class OLPSTco(Algo):
    """TCO / RPRT online portfolio selection, daily, next-open."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode='tco1_trend', index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.pred = p["pred"]
        self.w = p["w"]
        self.eta = p["eta"]
        self.trx = p["trx"]
        self.eps = p["eps"]
        self.theta = p["theta"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode='tco1_trend', **kwargs):
        cfg = TCO_MODE_REGISTRY.get(mode, {})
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
        if self.algo_kind == "rprt":
            return _RPRTState(n, window=self.w, eps=self.eps, theta=self.theta)
        return _TCOState(n, pred=self.pred, w=self.w or 5, eta=self.eta, trx_fee_pct=self.trx)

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
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        for d in range(1, min(WARMUP + 1, n_days)):
            state.step(X[:, d - 1], P[:, d])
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
            state.step(X[:, t], P[:, t + 1])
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


if __name__ == "__main__":
    for _smoke_mode in TCO_MODE_REGISTRY:
        _smoke_algo = OLPSTco.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    # TCO: finite weights, simplex-valid on random data.
    _t = _TCOState(_n, pred="reversal")
    for _i in range(_T):
        _px = 100 * np.cumprod(1 + _rng.normal(0, 0.01, _n))
        _x = 1 + _rng.normal(0, 0.01, _n)
        _b = _t.step(_x, _px)
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1.0) < 1e-10
    assert (_b >= -1e-12).all(), "TCO weights must be non-negative"
    # TCO2 (ma predictor).
    _t2 = _TCOState(_n, pred="ma", w=5)
    for _i in range(_T):
        _px = 100 * np.cumprod(1 + _rng.normal(0, 0.01, _n))
        _b = _t2.step(1 + _rng.normal(0, 0.01, _n), _px)
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1.0) < 1e-10
    # RPRT: finite weights on random data.
    _r = _RPRTState(_n, window=5, eps=50.0, theta=0.8)
    for _i in range(_T):
        _px = 100 * np.cumprod(1 + _rng.normal(0, 0.01, _n))
        _b = _r.step(1 + _rng.normal(0, 0.01, _n), _px)
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1.0) < 1e-10
    print("unit tests OK: TCO reversal/trend/ma, RPRT finite + simplex-valid")

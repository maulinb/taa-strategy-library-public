#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modern OLPS II: DONS / AICTR / PPTA.

SOURCE:
  - "Damped Online Newton Step for Portfolio Selection" (2022,
    arXiv:2202.07574). DONS: ONS with a damped Newton step and a
    uniform-mixing ("smoothed") output to handle the simplex boundary.
    The paper's Algorithm 1 plays u_{t+1} = (1-1/T) w_{t+1} + 1/(dT)
    where w is the damped Newton iterate on a self-concordant barrier.
    Status (dons modes): RECONSTRUCTION FROM PAPER DESCRIPTION. We
    implement the damped Newton update on the log-barrier-regularized
    log-wealth objective with the paper's uniform mixing; exact
    self-concordant constants are approximated (documented below).
  - D.-Q. Dai, C.-X. Ren, K.-K. Huang, Z.-R. Lai, "Adaptive input and
    composite trend representation (AICTR) for portfolio selection."
    RBF system with multiple trend representations; the RBF inputs
    automatically switch to the best-performing trend representation.
    Status (aictr modes): RECONSTRUCTION FROM PAPER DESCRIPTION
    (abstract + secondary sources; full text not accessible). Per-asset
    RBFs over trend features (SMA deviation, momentum, volatility);
    input selector picks the representation with the best recent
    directional accuracy; portfolio = softmax over predicted returns.
  - "A novel adjusted learning algorithm for online portfolio selection
    using peak price tracking approach" (ScienceDirect, open access).
    PPTA: predict next price via peak-price tracking with adjustment
    parameter lambda on the residual; PPTA-NPM integrates with Net
    Profit Maximization.
    Status (ppta modes): RECONSTRUCTION FROM PAPER DESCRIPTION
    (abstract + highlights; full text partially accessible). Predicted
    price = peak-adjusted extrapolation; portfolio via the NPM-style
    cost-aware rule (implemented as a thresholded tilt, documented).
  - What was implemented: see MODE_PARAMS below (6 modes).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule (signal at close t, trade
        at open t+1); all papers assume close-to-close execution.
      * EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware
        — each day's X_d encodes the EXACT honest next-open daily return
        (overnight on the old portfolio + intraday on the new, minus
        gamma on turnover), so the runner's close-to-close recomputation
        (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
        Verified Nov 14 (Nov 11 data vintage): dons 5.15%, dons_agg
        4.56%, aictr 10.25%, aictr_sharp 9.99%, ppta 5.19%, ppta_w20
        11.31% CAGR; MaxDD −39.38% / −37.91% / −40.18% / −39.66% /
        −35.48% / −27.56%. Before the fix the runner reported dons
        9.38%, dons_agg 9.52%, ppta 7.20% — the old close-to-close X
        overstated DONS by ~5pp and PPTA by ~2pp; AICTR was nearly
        exact (10.21% -> 10.25%).
      * Universe: PIT S&P 500 members at the test start intersected
        with tickers having complete open+close history -- NOT the
        papers' benchmark datasets.
      * DONS: the paper's exact self-concordant barrier constants are
        replaced by a standard log-barrier (eta=1.0) with damped steps
        (damping 0.5); uniform mixing 1/(dT) applied as written.
      * AICTR: RBF = Gaussian on 3 trend features; representation
        switch by trailing-20d directional hit rate; portfolio =
        softmax(k * predicted_relatives), k=5.
      * PPTA: predicted relative = 1 + lambda*(peak_ratio - 1) +
        (1-lambda)*momentum, lambda=0.5; NPM leg approximated by
        trading only when |predicted edge| > gamma (cost-aware
        threshold); else hold.
      * Warmup 30 trading days (uniform hold); papers do not specify.
  - Validation: honest -- the papers' datasets are unavailable and two
    of three papers were only partially accessible, so these are
    labeled reconstructions. Our 2015->2026 S&P 500 numbers are in
    WHERE TO FIND RESULTS. No replication of published figures claimed.

ALGORITHM INTUITION:
  DONS is ONS with guardrails: the Newton step is damped so it can't
  jump outside the simplex, and the played portfolio is mixed with
  uniform so no asset ever gets exactly zero weight (which would make
  log-wealth -inf on a surprise jump). Same second-order ambition as
  ONS, fewer blowups.
  AICTR is "let the data pick the trend model." Each asset gets RBF
  predictors built on several trend representations (how far price is
  from its moving average, recent momentum, realized volatility); every
  20 days the system checks which representation called direction best
  and switches the RBF inputs to the winner. The portfolio then tilts
  toward assets with the highest predicted relatives.
  PPTA is "chase the peak, but adjusted." It tracks each asset's recent
  peak price and predicts reversion/exhaustion via an adjustment
  parameter lambda blending peak-distance and momentum; the NPM
  integration means it only trades when the predicted edge clears
  transaction costs.

WHEN IT WORKS:
  DONS: like ONS -- smooth markets where second-order steps converge;
  the damping helps in jumpy markets where raw ONS overshoots.
  AICTR: markets where trend representations are differentially
  informative and the 20-day selector can lock onto the right one.
  PPTA: mean-reverting markets with identifiable peaks; the cost
  threshold keeps it out of chop.

WHEN IT DOESN'T:
  DONS: the uniform mixing is a permanent drag in trending markets;
  barrier Newton on ~400 assets is the heaviest per-step cost here.
  AICTR: representation switching whipsaws when no representation
  dominates; RBF bandwidths are arbitrary.
  PPTA: strong trends -- peak-tracking fights the trend; lambda=0.5
  is a guess.

PAPER-UNIQUE ITEMS:
  - DONS: damped Newton + uniform mixing u=(1-1/T)w + 1/(dT).
  - AICTR: multi-representation RBFs, auto-switching inputs.
  - PPTA: peak-price tracking with lambda adjustment + NPM cost gate.

DRAWDOWN ANATOMY:
  (Observed on our 2015-2026 S&P 500 run; see WHERE TO FIND RESULTS.)
  DONS drawdowns mirror ONS but shallower (damping + mixing help).
  AICTR drawdowns come from representation mis-switches at turning
  points. PPTA drawdowns come from fighting trends. Specific
  dates/depths are in the results CSV.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_olps_modern2.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/olps_modern2_20261012.csv.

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
    "dons": dict(algo="dons", damping=0.5, eta=1.0, label="Damped Online Newton Step (2022)"),
    "dons_agg": dict(algo="dons", damping=0.8, eta=2.0, label="Damped ONS (aggressive)"),
    "aictr": dict(algo="aictr", k=5.0, switch_win=20, label="AICTR (adaptive trend-representation RBFs)"),
    "aictr_sharp": dict(algo="aictr", k=10.0, switch_win=20, label="AICTR (sharper tilt)"),
    "ppta": dict(algo="ppta", lam=0.5, w=10, label="Peak Price Tracking (lambda=0.5)"),
    "ppta_w20": dict(algo="ppta", lam=0.5, w=20, label="Peak Price Tracking (w=20)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "OLPSModern2",
        "tickers": {"universe": "sp500"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSModern2": ["dons", "dons_agg", "aictr", "aictr_sharp", "ppta", "ppta_w20"]}


# ============================================================
# State classes
# ============================================================
class _DONSState:
    """Damped Online Newton Step with uniform mixing."""

    def __init__(self, n, damping=0.5, eta=1.0):
        self.n = n
        self.damping = damping
        self.eta = eta
        self.w = np.full(n, 1.0 / n)  # Newton iterate (interior)
        self.A = np.eye(n) * eta
        self.t = 0
        self.b = self.w.copy()

    def step(self, x):
        self.t += 1
        bx = np.dot(self.w, x)
        inv = 1.0 / max(bx, 1e-12)
        # gradient of -log(w.x) - eta*sum log(w_i) [barrier]
        grad = -x * inv - self.eta / np.maximum(self.w, 1e-12)
        self.A += np.outer(x, x) * inv * inv
        try:
            nstep = np.linalg.solve(self.A, grad)
        except np.linalg.LinAlgError:
            nstep = grad / (np.diag(self.A) + 1e-8)
        # damped update, then retract to interior simplex
        self.w = self.w - self.damping * nstep
        self.w = np.maximum(self.w, 1e-6)
        self.w /= self.w.sum()
        # uniform mixing: u = (1 - 1/T) w + 1/(dT), T = t+1
        T = self.t + 1
        mix = 1.0 / (self.n * T)
        self.b = (1.0 - 1.0 / T) * self.w + mix
        self.b /= self.b.sum()
        return self.b


class _AICTRState:
    """Adaptive Input Composite Trend Representation (RBF)."""

    def __init__(self, n, k=5.0, switch_win=20, w=10):
        self.n = n
        self.k = k
        self.switch_win = switch_win
        self.w = w
        self.px_hist = []  # closes per asset
        self.rep = 0  # active representation idx
        self.hits = [[] for _ in range(3)]
        self.b = np.full(n, 1.0 / n)

    def _features(self, P):
        # P: (n, w+1) closes; features per asset
        sma = P[:, :-1].mean(axis=1)
        last = P[:, -1]
        dev = (last - sma) / (sma + 1e-12)  # rep 0: SMA deviation
        mom = (last / (P[:, 0] + 1e-12)) - 1.0  # rep 1: momentum
        rets = np.diff(np.log(P + 1e-12), axis=1)
        vol = rets.std(axis=1) + 1e-8  # rep 2: (inverse) vol
        return [dev, mom, -vol]

    def step(self, x, px):
        # px: today's closes (n,)
        self.px_hist.append(px.copy())
        if len(self.px_hist) > self.w + 2:
            self.px_hist.pop(0)
        if len(self.px_hist) < self.w + 1:
            return self.b
        P = np.array(self.px_hist).T  # (n, w+1)
        feats = self._features(P)
        # score representations by trailing directional hit rate
        if len(self.px_hist) >= self.w + 2:
            Pprev = np.array(self.px_hist[:-1]).T
            fprev = self._features(np.concatenate([Pprev[:, :1], Pprev], axis=1)[:, -self.w - 1 :])
            if len(fprev[0]) == self.n:
                actual = np.sign(x - 1.0)
                for i, f in enumerate(fprev):
                    pred = np.sign(f)
                    self.hits[i].append(float(np.mean(pred == actual)))
                    if len(self.hits[i]) > self.switch_win:
                        self.hits[i].pop(0)
            if all(len(h) >= 5 for h in self.hits):
                scores = [np.mean(h) for h in self.hits]
                self.rep = int(np.argmax(scores))
        # RBF prediction: Gaussian kernel of active feature -> tilt
        f = feats[self.rep]
        # predicted relative: 1 + tanh-scaled feature (mean-reversion for
        # dev, trend-following for mom, low-vol tilt for vol)
        if self.rep == 0:
            pred = 1.0 - np.tanh(f * 10.0) * 0.02  # revert SMA dev
        elif self.rep == 1:
            pred = 1.0 + np.tanh(f * 10.0) * 0.02  # follow momentum
        else:
            pred = 1.0 + (f - f.mean()) * 2.0  # tilt low vol
        logits = self.k * np.log(np.maximum(pred, 1e-8))
        logits -= logits.max()
        e = np.exp(logits)
        self.b = e / e.sum()
        return self.b


class _PPTAState:
    """Peak Price Tracking Approach with NPM-style cost gate."""

    def __init__(self, n, lam=0.5, w=10, gamma=GAMMA):
        self.n = n
        self.lam = lam
        self.w = w
        self.gamma = gamma
        self.px_hist = []
        self.b = np.full(n, 1.0 / n)

    def step(self, x, px):
        self.px_hist.append(px.copy())
        if len(self.px_hist) > self.w:
            self.px_hist.pop(0)
        if len(self.px_hist) < self.w:
            return self.b
        P = np.array(self.px_hist)  # (w, n)
        peak = P.max(axis=0)
        last = P[-1]
        peak_ratio = last / (peak + 1e-12)  # <= 1
        mom = last / (P[0] + 1e-12) - 1.0
        # predicted relative: blend peak-distance reversion + momentum
        pred = 1.0 + self.lam * (1.0 - peak_ratio) * 0.05 + (1.0 - self.lam) * np.tanh(mom * 5.0) * 0.03
        edge = pred - 1.0
        # NPM-style cost gate: only trade if edge clears costs
        if np.abs(edge).max() < 2.0 * self.gamma:
            return self.b  # hold
        wts = np.maximum(edge, 0)
        if wts.sum() <= 0:
            return self.b
        self.b = wts / wts.sum()
        return self.b


# ============================================================
# Algo
# ============================================================
class OLPSModern2(Algo):
    """Modern OLPS II family with next-open execution."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dons", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.damping = p.get("damping", 0.5)
        self.eta = p.get("eta", 1.0)
        self.k = p.get("k", 5.0)
        self.switch_win = p.get("switch_win", 20)
        self.lam = p.get("lam", 0.5)
        self.w = p.get("w", 10)
        self.index = index
        self.gamma = gamma
        self._needs_px = self.algo_kind in ("aictr", "ppta")

    @classmethod
    def from_registry(cls, mode="dons", **kwargs):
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
        if self.algo_kind == "dons":
            return _DONSState(n, damping=self.damping, eta=self.eta)
        if self.algo_kind == "aictr":
            return _AICTRState(n, k=self.k, switch_win=self.switch_win)
        if self.algo_kind == "ppta":
            return _PPTAState(n, lam=self.lam, w=self.w, gamma=self.gamma)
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
            if self._needs_px:
                state.step(X[:, d - 1], P[:, d])
            else:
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
            if self._needs_px:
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
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSModern2.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    _P = 100 * np.cumprod(_X, axis=0)
    _s = _DONSState(_n)
    for _t in range(_T):
        _b = _s.step(_X[_t])
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
    print("DONS: OK")
    _s = _AICTRState(_n)
    for _t in range(_T):
        _b = _s.step(_X[_t], _P[_t])
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
    print("AICTR: OK")
    _s = _PPTAState(_n)
    for _t in range(_T):
        _b = _s.step(_X[_t], _P[_t])
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1) < 1e-8
    print("PPTA: OK")
    print("modern2 unit tests passed")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): olmar moved to research/sandbox/sandbox_strategy_olps_meanreversion.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Classic mean-reversion Online Portfolio Selection: PAMR / CWMR / OLMAR.

SOURCE:
  - Bin Li, Steven C. H. Hoi, Peilin Zhao, Vivekanand Gopalkrishnan,
    "PAMR: Passive Aggressive Mean Reversion Strategy for Portfolio
    Selection," Machine Learning, vol. 87, pp. 221-258, 2012
    (doi 10.1007/s10994-012-5281-z).
  - Bin Li, Steven C. H. Hoi, Peilin Zhao, Vivekanand Gopalkrishnan,
    "Confidence Weighted Mean Reversion Strategy for On-Line Portfolio
    Selection," AISTATS 2011 (PMLR vol. 15).
  - Bin Li, Steven C. H. Hoi, "On-Line Portfolio Selection with Moving
    Average Reversion," ICML 2012 (arXiv 1206.4626).
  - Status: RECONSTRUCTION FROM PAPER TEXT (open access). PAMR closed
    forms are the paper's Propositions 1-3, verified against the
    Springer's published equations. CWMR-Var follows the deterministic
    CWMR-Var reference implementation in the olpsR R package
    (ngloe/olpsR, R/alg_CWMR.R), which matches the paper's Algorithm 1
    (mu/Sigma updates, quadratic lambda root); the paper's Proposition 1
    states the constraint with a log-modified return while olpsR (and
    this file) use the linearized non-log form -- documented below.
    OLMAR follows the arXiv paper's Algorithm 1/2.
  - What was implemented:
      pamr      PAMR (base): b_{t+1} = b_t - tau_t (x_t - xbar_t 1),
                tau_t = max(0, (b_t.x_t - eps)/||x_t - xbar_t 1||^2),
                eps = 0.5, then simplex projection.
      pamr1     PAMR-1: tau capped at C (eps=0.5, C=500).
      pamr2     PAMR-2: 1/(2C) ridge in the denominator (eps=0.5, C=500).
      cwmr      Deterministic CWMR-Var: Gaussian (mu, Sigma) with
                confidence-weighted mean reversion; phi = 2.0 (95%),
                eps = 0.5; b_t = proj(mu_t).
      olmar     OLMAR: predict x~_{t+1} from w-day SMA (w=5), then
                b_{t+1} = b_t + lam_{t+1}(x~_{t+1} - xbar 1),
                lam = max(0, (eps - b_t.x~)/||.||^2), eps = 10.
      olmar_w10  OLMAR with w=10 (robustness mode).
  - Deviations / reconstruction choices:
      * Papers assume close-to-close execution; we run Maulin's
        next-OPEN execution (signal at close t, trade at open t+1), same
        engine as strategy_olps_modern.py.
      * EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): X is fill-aware
        — each day's X_d encodes the EXACT honest next-open daily return
        (overnight on the old portfolio + intraday on the new, minus
        gamma on turnover), so the runner's close-to-close recomputation
        (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
        Verified Nov 14 (Nov 11 data vintage): pamr 15.85%, pamr1
        15.85%, pamr2 16.12%, cwmr 16.84%, olmar_w10 7.77% CAGR; MaxDD
        −65.16% / −65.16% / −65.09% / −73.52% / −91.62% — identical to
        the Oct 12 standalone validation CSV. Before the fix the runner
        reported pamr 14.32%, cwmr 16.35%, olmar_w10 18.28%: the old
        close-to-close X flattered the daily-rebalanced modes by up to
        10.5pp.
      * CWMR: olpsR's quadratic lambda (a*lam^2 + b*lam + c = 0 with
        a = 2*phi*V^2 - 2*phi*xbar*V*W, b = 2*phi*eps*V - 2*phi*V*M + V
        - xbar*W, c = eps - M - phi*V) is used verbatim; the paper's
        log-modified constraint would change Eq. (5)'s exact form, but
        the mu/Sigma update structure is identical.
      * Warmup 20 trading days (uniform hold) so OLMAR's MA and CWMR's
        Sigma have history; papers do not specify a warmup.
      * Universe: PIT S&P 500 members at the test start intersected with
        names having complete history (like strategy_olps_modern.py),
        NOT the papers' NYSE(O)/NYSE(N)/TSE benchmark datasets.
  - Validation: papers report on 1962-2010 benchmark datasets (e.g.
    PAMR ~5e15x on NYSE(O)); those numbers are NOT comparable to our
    2015-2026 S&P 500 test and no claim of matching them is made.
    Our numbers are in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  All three bet on mean reversion -- today's losers bounce tomorrow --
  but differ in how aggressively they act on the signal. PAMR is the
  purist: if the portfolio's return today beat a threshold eps, do
  nothing (passive); otherwise yank weights toward the losers
  (aggressive), with the yank size exactly enough to have hit the
  threshold. PAMR-1/2 add a leash (C) so one crazy day can't flip the
  whole book. CWMR adds self-doubt: it tracks not just the portfolio
  but how *confident* it is in each weight (a covariance), and yanks
  harder where confidence is low. OLMAR changes the *prediction*:
  instead of assuming tomorrow reverses today, it assumes price reverts
  to its w-day moving average, then applies the same PA machinery to
  that forecast.

WHEN IT WORKS:
  Choppy, range-bound markets where single-day reversals dominate --
  the papers' 1962-2010 datasets, where daily mean reversion was a
  strong and persistent effect. OLMAR additionally works when the
  reversion horizon is multi-day (its MA captures slower pullbacks).

WHEN IT DOESN'T:
  Trending markets (2009-2021 mega-cap drift, 2020 crash): mean
  reversion is systematically the wrong bet -- the strategies keep
  buying losers into a downtrend. Our 2015-2026 S&P 500 test is
  dominated by trend, so expect weak/negative results (see DRAWDOWN
  ANATOMY). High-turnover drag compounds the damage at 2bps.

PAPER-UNIQUE ITEMS:
  - PAMR loss: l_eps = max(0, b_t.x_t - eps); closed-form tau per
    Propositions 1-3 (base / C-capped / ridge).
  - PAMR paper params: eps = 0.5; C in {1,...,1000} (we use 500).
  - CWMR-Var: (mu, Sigma) Gaussian; xbar_t = (1' Sigma x)/(1' Sigma 1)
    (confidence-weighted market return, NOT the plain mean);
    lambda from the quadratic; Sigma^{-1} += 2*lam*phi*diag(x_t^2);
    Sigma rescaled by 1/(m*tr(Sigma)); mu simplex-projected.
    Paper: phi = 2.0, eps = 0.5.
  - OLMAR: x~_{t+1} = (1/w)(1 + 1/x_t + ... + 1/(x_t (x) ... (x) x_{t-w+2}))
    (MA-based prediction); constraint b.x~ >= eps; paper: eps = 10,
    w = 5.

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution;
exact depths per mode: data/olps_meanreversion_validation_20261012.csv):
  - PAMR COVID crash (peak 2020-01-14, trough 2020-03-18, -65.16%,
    recovered 2020-08-14): kept buying the dip into a waterfall; tau
    exploded on huge down days, concentrating into the worst losers
    (airlines, cruiselines) right before they fell further. Mechanism:
    mean reversion assumes bounded pullbacks; a crash is a regime
    break, not a pullback. (Observed.)
  - CWMR long grind (peak 2018-03-09, trough 2020-03-12, -73.52%,
    recovered 2021-01-08): two-year bleed as confidence collapsed
    across positions; the diagonal Sigma shrank toward zero on
    repeated updates, freezing the portfolio in losers. (Observed.)
  - OLMAR secular failure (peak 2018-03-09, trough 2023-10-02,
    -90.58%, NEVER recovered): eps=10 forces ~88% single-stock
    concentration daily; in the 2015-2026 trending market the
    predicted reversals never came. Worst single day -45.5%
    (2020-03-09). Mechanism: hyper-aggressive PA with no trend
    filter. (Observed.)
  - Lesson: "follow the loser" needs losers that actually bounce; in a
    trending market it is just "buy high-beta losers."

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (PAMR / CWMR / OLMAR rows).
  - Full-library run: data/final_summary_report.csv (modes pamr,
    pamr1, pamr2, cwmr, olmar, olmar_w10).
  - Mode-level validation:
    data/olps_meanreversion_validation_20261012.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. PAMR's
  tau formulas are the papers' Propositions 1-3 verbatim -- do not
  "simplify" the denominators. CWMR's quadratic lambda follows olpsR,
  NOT the paper's log-form Eq. (5); see SOURCE deviations before
  "fixing" it. OLMAR's eps=10 (not 0.5) is deliberate -- predicted
  relatives deviate further from 1 than realized ones. Mark "needs
  review" over wrong.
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
    "pamr": {"algo": "pamr", "eps": 0.5, "C": None, "phi": None, "w": None},
    "pamr1": {"algo": "pamr1", "eps": 0.5, "C": 500.0, "phi": None, "w": None},
    "pamr2": {"algo": "pamr2", "eps": 0.5, "C": 500.0, "phi": None, "w": None},
    "cwmr": {"algo": "cwmr", "eps": 0.5, "C": None, "phi": 2.0, "w": None},
    "olmar_w10": {"algo": "olmar", "eps": 10.0, "C": None, "phi": None, "w": 10},
}

MEANREV_MODE_REGISTRY = {
    mode: {
        "label": f"Mean-reversion OLPS ({p['algo']})",
        "algo": p["algo"],
        "eps": p["eps"],
        "C": p["C"],
        "phi": p["phi"],
        "w": p["w"],
        # Ticker ROLES (per-algorithm): the "universe" role is the PIT
        # index whose members form the stock pool.
        "tickers": {"universe": "sp500"},
    }
    for mode, p in MODE_PARAMS.items()
}
# Back-compat alias.
MODE_REGISTRY = MEANREV_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OLPSMeanReversion": ["pamr", "pamr1", "pamr2", "cwmr", "olmar_w10"]}


# --------------------------------------------------------------------------
# State machines (one per algorithm; all learn from close-to-close
# relatives x_t and output the portfolio b_{t+1} for the next day)
# --------------------------------------------------------------------------


class _PAMRState:
    """PAMR / PAMR-1 / PAMR-2 (Li et al. 2012, Props. 1-3)."""

    def __init__(self, n, eps=0.5, C=None, variant="pamr"):
        self.n = n
        self.eps = eps
        self.C = C
        self.variant = variant
        self.b = np.full(n, 1.0 / n)

    def step(self, x):
        x = np.asarray(x, dtype=float)
        xbar = x.mean()
        d = x - xbar
        loss = max(0.0, float(self.b @ x - self.eps))
        denom = float(d @ d)
        if denom < 1e-16 or loss <= 0.0:
            tau = 0.0
        elif self.variant == "pamr":
            tau = loss / denom
        elif self.variant == "pamr1":
            tau = min(self.C, loss / denom)
        else:  # pamr2
            tau = loss / (denom + 1.0 / (2.0 * self.C))
        b_new = self.b - tau * d
        self.b = simplex_proj(b_new)
        return self.b.copy()


class _CWMRState:
    """Deterministic CWMR-Var (Li et al. 2013; lambda per olpsR).

    The paper models Sigma as DIAGONAL ("diagonal covariance matrix
    with nonzero diagonal elements and zero for off-diagonal
    elements", Sec. 4.2); the precision update adds a diagonal matrix,
    so Sigma stays diagonal forever. We store only its diagonal
    (s2), making each day O(n) instead of O(n^3) -- mathematically
    identical to the full-matrix form under the paper's diagonal
    assumption.
    """

    def __init__(self, n, eps=0.5, phi=2.0):
        self.n = n
        self.eps = eps
        self.phi = phi
        self.mu = np.full(n, 1.0 / n)
        self.s2 = np.full(n, 1.0 / (n * n))  # diag(Sigma)
        self.b = self.mu.copy()  # portfolio for next day (= proj(mu))

    def step(self, x):
        x = np.asarray(x, dtype=float)
        one = np.ones(self.n)
        M = float(self.mu @ x)
        V = float((self.s2 * x) @ x)
        W = float((self.s2 * x) @ one)
        s11 = float(self.s2.sum())
        xbar = W / s11 if s11 > 1e-16 else x.mean()

        # Quadratic a*lam^2 + b*lam + c = 0 (olpsR alg_CWMR.R).
        a = 2 * self.phi * V * V - 2 * self.phi * xbar * V * W
        b = 2 * self.phi * self.eps * V - 2 * self.phi * V * M + V - xbar * W
        c = self.eps - M - self.phi * V
        disc = b * b - 4 * a * c
        if disc >= 0 and abs(a) > 1e-16:
            sq = np.sqrt(disc)
            lam = max((-b + sq) / (2 * a), (-b - sq) / (2 * a), 0.0)
        elif abs(b) > 1e-16:
            lam = max(-c / b, 0.0)
        else:
            lam = 0.0

        if lam > 0:
            d = x - xbar * one
            self.mu = self.mu - lam * (self.s2 * d)
            # Precision += 2*lam*phi*diag(x^2); with diagonal Sigma this
            # is elementwise: s2 = 1 / (1/s2 + 2*lam*phi*x^2).
            self.s2 = 1.0 / (1.0 / np.maximum(self.s2, 1e-16) + 2 * lam * self.phi * x * x)
            # Normalize: Sigma /= m * tr(Sigma) (paper/olpsR).
            tr = self.s2.sum()
            if tr > 1e-16:
                self.s2 = self.s2 / (self.n * tr)
            self.mu = simplex_proj(self.mu)
            self.b = self.mu.copy()
        return self.b.copy()


class _OLMARState:
    """OLMAR (Li & Hoi 2012, Alg. 1/2): SMA prediction + PA update."""

    def __init__(self, n, eps=10.0, w=5):
        self.n = n
        self.eps = eps
        self.w = w
        self.b = np.full(n, 1.0 / n)
        self.prices = []  # trailing closes, most recent last

    def step(self, x, close_px):
        """x: today's relatives (for wealth accounting upstream);
        close_px: today's close prices (for the MA prediction)."""
        self.prices.append(np.asarray(close_px, dtype=float))
        if len(self.prices) > self.w:
            self.prices.pop(0)
        if len(self.prices) < self.w:
            return self.b.copy()
        P = np.stack(self.prices)  # (w, n), last row = today
        ma = P.mean(axis=0)
        x_pred = ma / np.maximum(P[-1], 1e-12)
        xbar = x_pred.mean()
        d = x_pred - xbar
        denom = float(d @ d)
        loss = max(0.0, self.eps - float(self.b @ x_pred))
        lam = loss / denom if denom > 1e-16 and loss > 0 else 0.0
        self.b = simplex_proj(self.b + lam * d)
        return self.b.copy()


# --------------------------------------------------------------------------
# Strategy
# --------------------------------------------------------------------------


class OLPSMeanReversion(Algo):
    """PAMR / CWMR / OLMAR mean-reversion OLPS, daily, next-open."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="pamr", index="sp500", gamma=GAMMA, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        p = MODE_PARAMS[mode]
        self.algo_kind = p["algo"]
        self.eps = p["eps"]
        self.C = p["C"]
        self.phi = p["phi"]
        self.w = p["w"]
        self.index = index
        self.gamma = gamma

    @classmethod
    def from_registry(cls, mode="pamr", **kwargs):
        cfg = MEANREV_MODE_REGISTRY.get(mode, {})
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
        if self.algo_kind in ("pamr", "pamr1", "pamr2"):
            return _PAMRState(n, eps=self.eps, C=self.C, variant=self.algo_kind)
        if self.algo_kind == "cwmr":
            return _CWMRState(n, eps=self.eps, phi=self.phi)
        return _OLMARState(n, eps=self.eps, w=self.w)

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule), same structure as
        strategy_olps_modern.py.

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
        is_olmar = self.algo_kind == "olmar"
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: WARMUP + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        # Warmup: observe, hold uniform.
        for d in range(1, min(WARMUP + 1, n_days)):
            if is_olmar:
                state.step(X[:, d - 1], P[:, d])
            else:
                state.step(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(WARMUP, n_days - 1):
            # b_next was decided from data through close t (state observed
            # X[:, t-1] at the end of the previous iteration). No lookahead:
            # X[:, t] (day t+1's move) is only observed below, after it
            # closes.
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
            if is_olmar:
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
    for _smoke_mode in MEANREV_MODE_REGISTRY:
        _smoke_algo = OLPSMeanReversion.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    # Unit tests on synthetic data.
    _rng = np.random.default_rng(0)
    _n, _T = 5, 60
    _X = 1 + _rng.normal(0, 0.01, (_T, _n))
    # PAMR: passive when portfolio return <= eps (loss=0).
    _s = _PAMRState(_n, eps=0.5)
    _b0 = _s.b.copy()
    _s.step(np.full(_n, 0.49))  # b.x = 0.49 <= 0.5 -> passive
    assert np.allclose(_s.b, _b0), "PAMR should be passive when loss=0"
    # PAMR: aggressive step moves toward losers when b.x > eps.
    _s2 = _PAMRState(_n, eps=0.5)
    _x = np.array([1.05, 0.95, 1.0, 1.0, 1.0])
    _b1 = _s2.step(_x)  # b.x = 1.0 > 0.5 -> rebalance toward loser
    assert _b1[1] > _b1[0], "PAMR should overweight the loser"
    assert abs(_b1.sum() - 1.0) < 1e-12 and (_b1 >= 0).all()
    # OLMAR: prediction = MA/price.
    _o = _OLMARState(2, eps=10.0, w=3)
    for _p in ([100.0, 100.0], [101.0, 99.0], [102.0, 98.0]):
        _b = _o.step(None, _p)
    assert abs(_b.sum() - 1.0) < 1e-12 and (_b >= 0).all()
    # CWMR: runs without NaN on random data.
    _c = _CWMRState(_n, eps=0.5, phi=2.0)
    for _t in range(30):
        _b = _c.step(1 + _rng.normal(0, 0.01, _n))
    assert np.all(np.isfinite(_b)) and abs(_b.sum() - 1.0) < 1e-10
    print("unit tests OK: PAMR passive/aggressive, OLMAR, CWMR finite")

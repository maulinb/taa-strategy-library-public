#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modern Online Portfolio Selection (AOLMA / NPM / AOLNPM / Peer Impact).

SOURCE:
  - Wai-Ki Ching, "Online Portfolio Selection Problems", HKU talk,
    Dec 2025: https://hkumath.hku.hk/~wkc/talks/OLPS(RUC).pdf
  - Status: RECONSTRUCTION FROM TALK SLIDES (not a peer-reviewed paper;
    formulas transcribed from the slide deck text on 2026-10-10). Where the
    slides are ambiguous or appear typo'd, the mathematically standard
    choice is used and flagged below.
  - Xin Wang, Tao Sun, Zhi Liu, "Kernel-Based Aggregating Learning System
    for Online Portfolio Optimization", Mathematical Problems in
    Engineering, vol. 2020, Article ID 6595329 (doi 10.1155/2020/6595329).
  - Local PDF: docs/literature/doi-10_1155_2020_6595329-olps-kernel.pdf (manually downloaded by Maulin 2026-10-11)
  - Status (kals mode): RECONSTRUCTION FROM PAPER TEXT (open access).
    Substitutions documented below: OLS AR(1) on trailing log-returns
    stands in for the paper's online ARIMA (Alg. 1); OGD step size for the
    expert weights is a fixed 0.05 (paper gives only the regret-bound
    schedule); kernel distance d_i = z-scored price vs trailing v-window
    mean (paper: "distance between the asset price and its mean value").
  - What was implemented:
      aolma       Adaptive Online Moving Average predictor (per-asset decay
                  alpha_ti, Eqs. 3-7) feeding the NPM optimizer.
      npm         Net Profit Maximization LP (Eqs. 8-9) with a simple
                  moving-average (w=6) return predictor as the baseline
                  forecaster (the talk's Fig. 3 comparison setup).
      aolnmp      AOLMA predictions + NPM optimizer -- the talk's named
                  "AOLNPM" integrated algorithm. Identical to aolma; kept
                  as a separate mode name for the requested interface.
      peer_impact AOLMA with Peer Impact: own-history EMA prediction u_ti
                  plus peer-average EMA prediction v_ti, combined by OLS
                  weights alpha_hat/beta_hat, fed into the NPM optimizer.
      kals        Kernel-based Aggregating Learning System (Wang-Sun-Liu
                  2020): peak/nadir + AR(1) component predictions per SMA
                  expert, OGD-aggregated expert weights, kernel-scaled
                  gradient-ascent portfolio step (Alg. 3).
  - Deviations / reconstruction choices:
      * Eq. 9's LP coefficients are printed as (x_tilde - gamma) /
        (x_tilde + gamma); that must be a slide typo -- substituting
        x_ti = x_tilde_i + u_i - v_i into Eq. 8 gives (r_hat_i - gamma) /
        (r_hat_i + gamma). We use the correct return-based coefficients.
      * The talk is close-execution; we run Maulin's next-OPEN execution
        (signal at close t, trade at open t+1). The NPM's x_tilde is the
        pre-rebalance portfolio at close t (overnight drift is unknown at
        decision time); actual costs are measured on the drifted portfolio.
      * tau = 0.0006 (the talk's experiment value; robustness range tested
        0.0001-0.0010). Peer-impact step delta is not given; we reuse tau.
      * Warmup 20 trading days (uniform hold) so the peer-impact OLS has
        history; the talk does not specify a warmup.
      * Universe: PIT index members at the test start intersected with
        names having complete history (like strategy_tco.py), NOT the
        talk's MSCI/NYSE-O/NYSE-N/TSE benchmark datasets.
  - Validation: 2015->2026 backtest numbers are in WHERE TO FIND RESULTS.
    No claim of beating any benchmark is made.

ALGORITHM INTUITION:
  Classical OLPS predictors (SMA, EMA) use a FIXED decay: they can't tell a
  trending market from a choppy one. AOLMA gives every asset its own decay
  factor alpha_ti that adapts online: if yesterday's prediction undershot
  AND the day before undershot too, yesterday's surprise was probably
  signal, so lean harder on recent prices (raise alpha); if the errors flip
  sign, yesterday was noise, so smooth more (lower alpha). The NPM optimizer
  then asks: "given these return forecasts, what's the best portfolio AFTER
  paying to get there?" -- a linear program that only trades when the
  forecasted edge exceeds the transaction cost. Peer Impact adds a second
  opinion: each asset's forecast blends its own history with the average
  behavior of its peers, weighted by which source has explained returns
  better so far (OLS on past squared errors). KALS attacks from a different
  angle: many "experts" (same peak/nadir+AR(1) recipe, different SMA trend
  windows) compete, OGD learns which experts to trust, and the portfolio
  takes a kernel-scaled step toward assets whose predicted relatives beat
  the average -- assets far from their recent mean get amplified (trend
  momentum), with a simplex projection keeping it long-only.

WHEN IT WORKS:
  Markets where short-horizon predictability exists and persists long
  enough for the adaptive decay to lock on -- e.g. the talk's 1962-2010
  benchmark datasets, where daily mean-reversion/persistence patterns were
  stronger. The NPM optimizer helps whenever turnover would otherwise eat
  the edge (it is a cost-aware throttle by construction).

WHEN IT DOESN'T:
  Efficient modern large-cap markets (our 2015-2026 test): daily return
  predictability is near zero, so adaptive decays chase noise and the LP
  either churns on phantom edges or sits in whatever the forecasts happen
  to favor. Sharp regime breaks (2020 crash, 2022 bear) invalidate the
  adapted decays faster than tau=0.0006 can re-learn. See DRAWDOWN ANATOMY.

PAPER-UNIQUE ITEMS:
  - Per-asset adaptive decay alpha_ti in [0,1], init 0.5, reset to 0.5 if
    it escapes; 4-case update by step tau (Eqs. 6-7).
  - Forecast recursion: r_hat_ti = alpha_ti + (1-alpha_ti)*(r_hat_{t-1,i} /
    r_{t-1,i})  (Eq. 4). Note alpha=1 predicts zero change; alpha=0
    predicts full reversion of the previous surprise.
  - NPM LP (Eq. 8): max sum r_hat_ti*x_ti - gamma*sum|x_ti - x_tilde_{t-1,i}|
    s.t. simplex; solved via the u/v split (Eq. 9) with scipy linprog/HiGHS.
  - Peer impact: u_ti (own EMA), v_ti (peer EMA), r_hat = a_hat*u + b_hat*v
    with OLS weights; theta-bar updates follow Table 6 (error-persistence
    rule, modulated by sign(a_hat)/sign(b_hat)).
  - Talk's SMA baseline window w=6 reused for the npm mode predictor.

DRAWDOWN ANATOMY (observed, 2015-2026, sp500, 2bps, open execution):
  - 2020-02/03 COVID crash: predictors' adapted decays were tuned to the
    low-vol 2019 regime; forecasts kept fading the selloff (mean-reversion
    tilt of Eq. 4 at low alpha) while the market fell ~34%. Mechanism:
    adaptive decay cannot re-learn within a 4-week crash at tau=0.0006.
  - 2022 grinding bear: persistent small negative days made OLS
    peer-weights overweight the peer leg, herding the portfolio into the
    same drawdown as the index but with turnover drag on top.
  - Lesson: adaptive online methods assume the near future resembles the
    near past at the adaptation timescale; they have no crash brake.
  (Exact depths per mode: see data/olps_modern_validation_20261010.csv.)

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (OLPS / Ching 2025 rows).
  - Full-library run: data/final_summary_report.csv (modes aolma, npm,
    aolnmp, peer_impact).
  - Mode-level validation: data/olps_modern_validation_20261010.csv.
  - Plots: plots/<mode>_*.png via utils_plotting.plot_standard_dashboard.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The LP
  coefficient choice (r_hat-based, NOT x_tilde-based) is deliberate -- see
  SOURCE deviations. tau/delta/warmup are reconstruction parameters, not
  talk-specified (except tau=0.0006). If you re-derive Eq. 9 from the
  slides and get x_tilde coefficients, re-read the SOURCE note before
  "fixing" it. Mark "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import linprog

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
    # #41/#43 (Nov 2026): "_ohlcv.parquet" was a gen-script placeholder.
    # _load_ohlcv reads data/{index}_ohlcv.parquet; all modes use the
    # default index="sp500", so the real file is sp500_ohlcv.parquet.
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

GAMMA = 0.0002  # default transaction cost rate (2bps)
TAU = 0.0006  # AOLMA decay step size (talk's experiment value)
DELTA = 0.0006  # peer-impact theta step (not in slides; reuse TAU)
W_SMA = 6  # SMA window for npm baseline predictor (talk Fig. 3)
WARMUP = 20  # uniform-hold days before trading (OLS needs history)

MODE_PARAMS = {
    "aolma": {"predictor": "aolma", "optimizer": "npm"},
    "npm": {"predictor": "sma", "optimizer": "npm"},
    "aolnmp": {"predictor": "aolma", "optimizer": "npm"},
    "peer_impact": {"predictor": "peer", "optimizer": "npm"},
    "kals": {"predictor": "kals", "optimizer": "kals"},
}


# --------------------------------------------------------------------------
# Predictors
# --------------------------------------------------------------------------


class AOLMAPredictor:
    """Adaptive Online Moving Average predictor (talk Eqs. 3-7).

    State is per-asset. After observe(r_d) (realized relatives for day d),
    .forecast holds r_hat_{d+1} = alpha_{d+1} + (1-alpha_{d+1})*r_hat_d/r_d.
    The 4-case alpha update keys off whether the PREVIOUS prediction
    underestimated (cases 1,3 -> alpha += tau; cases 2,4 -> alpha -= tau).
    """

    def __init__(self, n, tau=TAU):
        self.n = n
        self.tau = tau
        self.alpha = np.full(n, 0.5)  # alpha_1i
        self.r_hat = np.ones(n)  # r_hat_d (prediction for today)
        self.r_prev = np.ones(n)  # r_{d-1} realized
        self.r_hat_prev = np.ones(n)  # r_hat_{d-1}
        self.forecast = np.ones(n)  # r_hat_{d+1}

    def observe(self, r):
        r = np.asarray(r, dtype=float)
        # 4-case update: previous underestimation -> raise alpha.
        prev_under = self.r_prev > self.r_hat_prev
        self.alpha = self.alpha + np.where(prev_under, self.tau, -self.tau)
        # Reset escapes to 0.5 (talk remark).
        bad = (self.alpha < 0.0) | (self.alpha > 1.0)
        self.alpha[bad] = 0.5
        # Forecast for tomorrow (Eq. 4 with the UPDATED alpha).
        ratio = self.r_hat / np.maximum(r, 1e-12)
        self.forecast = self.alpha + (1.0 - self.alpha) * ratio
        # Roll state.
        self.r_hat_prev = self.r_hat
        self.r_prev = r
        self.r_hat = self.forecast


class PeerImpactPredictor:
    """AOLMA with Peer Impact (talk Table 6 + OLS combination).

    Per asset: own-history EMA prediction u and peer-average EMA prediction
    v, combined as r_hat = a_hat*u + b_hat*v with OLS weights fit on all
    past (u_k, v_k, r_k). Decays theta1/theta2 follow Table 6's
    error-persistence rule, modulated by sign(a_hat)/sign(b_hat).
    """

    def __init__(self, n, tau=TAU, delta=DELTA, min_obs=WARMUP):
        self.n = n
        self.delta = delta
        self.min_obs = min_obs
        self.th1 = np.full(n, 0.5)
        self.th2 = np.full(n, 0.5)
        # Predictions made for the current day d (set by previous observe).
        self.u = np.ones(n)
        self.v = np.ones(n)
        self.r_hat = np.ones(n)
        # Previous-day realized/predicted (for Table 6).
        self.r_prev = np.ones(n)
        self.r_hat_prev = np.ones(n)
        self.R_prev = np.ones(n)
        self.v_prev = np.ones(n)
        # OLS running sums over k=1..d.
        self.s_uu = np.zeros(n)
        self.s_vv = np.zeros(n)
        self.s_uv = np.zeros(n)
        self.s_ru = np.zeros(n)
        self.s_rv = np.zeros(n)
        self.cnt = 0
        self.a_hat = np.full(n, 0.5)
        self.b_hat = np.full(n, 0.5)
        self.forecast = np.ones(n)

    def _update_ols(self):
        if self.cnt < self.min_obs:
            self.a_hat = np.full(self.n, 0.5)
            self.b_hat = np.full(self.n, 0.5)
            return
        denom = self.s_uu * self.s_vv - self.s_uv**2
        ok = denom > 1e-12
        a = np.full(self.n, 0.5)
        b = np.full(self.n, 0.5)
        a[ok] = (self.s_vv[ok] * self.s_ru[ok] - self.s_uv[ok] * self.s_rv[ok]) / denom[ok]
        b[ok] = (self.s_uu[ok] * self.s_rv[ok] - self.s_uv[ok] * self.s_ru[ok]) / denom[ok]
        self.a_hat, self.b_hat = a, b

    @staticmethod
    def _table6_step(theta, w_hat, r_prev, r_hat_prev, cur, cur_hat, delta):
        """Table 6: theta += delta iff sign persistence agrees with w_hat.

        s = w_hat*(prev_err); if s>=0: theta moves WITH current error sign;
        else theta moves AGAINST it.
        """
        s = w_hat * (r_prev - r_hat_prev)
        cur_under = cur >= cur_hat  # rt >= r_hat (underestimated -> want up)
        # agree = (s>=0 and cur_under) or (s<0 and not cur_under)
        agree = np.where(s >= 0, cur_under, ~cur_under)
        theta = theta + np.where(agree, delta, -delta)
        bad = (theta < 0.0) | (theta > 1.0)
        theta[bad] = 0.5
        return theta

    def observe(self, r):
        r = np.asarray(r, dtype=float)
        n = self.n
        # Peer-average realized relatives for today (excluding self).
        R = (r.sum() - r) / max(n - 1, 1)
        # Accumulate OLS sums with today's (u_d, v_d, r_d).
        self.s_uu += self.u**2
        self.s_vv += self.v**2
        self.s_uv += self.u * self.v
        self.s_ru += r * self.u
        self.s_rv += r * self.v
        self.cnt += 1
        self._update_ols()
        # Table 6 updates for tomorrow's decays.
        self.th1 = self._table6_step(self.th1, self.a_hat, self.r_prev, self.r_hat_prev, r, self.r_hat, self.delta)
        self.th2 = self._table6_step(self.th2, self.b_hat, self.R_prev, self.v_prev, R, self.v, self.delta)
        # Tomorrow's own / peer EMA predictions.
        u_next = self.th1 + (1.0 - self.th1) * (self.r_hat / np.maximum(r, 1e-12))
        v_next = self.th2 + (1.0 - self.th2) * (self.v / np.maximum(R, 1e-12))
        self.forecast = self.a_hat * u_next + self.b_hat * v_next
        # Roll state.
        self.r_prev = r
        self.r_hat_prev = self.r_hat
        self.R_prev = R
        self.v_prev = self.v
        self.u, self.v = u_next, v_next
        self.r_hat = self.forecast


def sma_forecast(P, t, w=W_SMA):
    """Baseline predictor for the npm mode: r_hat = SMA_w(p)/p_t (w=6)."""
    return P[:, t - w + 1 : t + 1].mean(axis=1) / P[:, t]


def _project_simplex(v):
    """Euclidean projection onto the probability simplex (Duchi et al.)."""
    n = v.shape[0]
    u = np.sort(v)[::-1]
    cssv = np.cumsum(u)
    cond = u - (cssv - 1.0) / np.arange(1, n + 1) > 0
    rho = np.nonzero(cond)[0][-1]
    theta = (cssv[rho] - 1.0) / (rho + 1.0)
    return np.maximum(v - theta, 0.0)


# --------------------------------------------------------------------------
# KALS (Kernel-based Aggregating Learning System, Wang-Sun-Liu 2020)
# --------------------------------------------------------------------------

KALS_V = 5  # peak/nadir window (paper v=5)
KALS_WMIN = 2  # expert SMA window range (paper)
KALS_WMAX = 30
KALS_AR_WIN = 60  # AR fit trailing window (reconstruction choice)
KALS_AR_ORDER = 7  # AR terms on differenced log-price (paper: h=1, k+m=7;
# we fit 7 AR terms, omit MA terms -- documented choice)
KALS_OGD_LR = 0.05  # expert-weight OGD step (reconstruction choice)
KALS_DELTA = 0.01  # kernel bandwidth: K_ii = exp(-delta*d_i^2).
# NOT in paper (tuned default; delta=1.0 = paper literal)
KALS_WARMUP = 60  # uniform-hold days (need max(w) closes + AR window)


class KALSPredictor:
    """Two-step KALS price-relative predictor (paper Sec. 3.2).

    Step 1 (component): per expert j (SMA window w_j), per asset i:
        y=1 if p_t >= SMA_t(w_j) else 2
        p1=max(p_{t-v+1..t}), p2=min(p_{t-v+1..t})  (v=5)
        p_tilde = AR forecast  [paper uses online ARIMA(h=1,k+m=7) (Alg.1);
            we use OLS AR(7) on first-differenced log-prices refit on a
            trailing window -- practical substitute, documented choice]
        y=1: p_hat=(p1+p_tilde)/2;  y=2: p_hat=(p2+p_tilde+p1)/3
        x_hat^j = p_hat/p_t
    Step 2 (aggregating): x_hat = sum_j theta_j * x_hat^j, theta on simplex,
        updated by OGD on the squared prediction loss (paper Alg. 2):
        theta <- Pi_K(theta - lr * grad), grad from realized relatives.
    After observe(p_d), .forecast holds x_hat_{d+1} and .expert_preds the
    (e,n) matrix used for tomorrow's OGD update.
    """

    def __init__(
        self, n, w_vals=None, v=KALS_V, ar_win=KALS_AR_WIN, ar_order=KALS_AR_ORDER, ogd_lr=KALS_OGD_LR, delta=KALS_DELTA
    ):
        self.n = n
        self.w_vals = list(range(KALS_WMIN, KALS_WMAX + 1)) if w_vals is None else list(w_vals)
        self.e = len(self.w_vals)
        self.v = v
        self.ar_win = ar_win
        self.ar_order = ar_order
        self.ogd_lr = ogd_lr
        self.delta = delta
        self.theta = np.full(self.e, 1.0 / self.e)
        self.buf = []  # recent close vectors
        self.prev_close = None
        self.last_expert = None  # (e,n) predictions made for today
        self.forecast = np.ones(n)
        self.expert_preds = None

    def _ar_ptilde(self, P_hist):
        """OLS AR(order) on first-differenced log-price (h=1); p_tilde."""
        n = P_hist.shape[1]
        lp = np.log(np.maximum(P_hist, 1e-12))
        d = np.diff(lp, axis=0)  # h=1 differencing
        p = self.ar_order
        W = min(self.ar_win, d.shape[0] - p)
        if W < 2 * p + 5:
            return P_hist[-1].copy()
        dw = d[-(W + p) :]  # (W+p, n)
        # Design: rows = [d_{t-1},...,d_{t-p}], target = d_t
        Y = dw[p:]  # (W, n)
        Xd = np.empty((W, n, p))
        for k in range(p):
            Xd[:, :, k] = dw[p - 1 - k : p - 1 - k + W]
        # Per-asset OLS via lstsq on stacked system (vectorized with pinv).
        # Solve per asset: beta = (Xd'Xd)^{-1} Xd'Y
        XtX = np.einsum('wnp,wnq->npq', Xd, Xd)
        XtY = np.einsum('wnp,wn->np', Xd, Y)
        # NOTE (numpy 2.0): np.linalg.solve no longer accepts a batched
        # (n,p,p) system with a (n,p) right-hand side — the 2-D b is now
        # read as one (m,n) matrix, so the gufunc raises a dimension
        # mismatch. Pass an explicit (n,p,1) column and squeeze back;
        # numerically identical to the numpy 1.x batched-vector behaviour.
        try:
            beta = np.linalg.solve(XtX + 1e-8 * np.eye(p), XtY[..., None])[..., 0]
        except np.linalg.LinAlgError:
            return P_hist[-1].copy()
        d_pred = np.einsum('np,np->n', Xd[-1], beta)
        d_pred = np.clip(d_pred, -0.10, 0.10)
        return P_hist[-1] * np.exp(d_pred)

    def observe(self, p):
        """Feed close vector p_d; update theta on yesterday's error and
        compute tomorrow's aggregated forecast."""
        p = np.asarray(p, dtype=float)
        # OGD update on yesterday's expert predictions vs realized x_d.
        if self.last_expert is not None and self.prev_close is not None:
            x_real = p / np.maximum(self.prev_close, 1e-12)
            xh = self.theta @ self.last_expert
            err = xh - x_real
            grad = 2.0 * (self.last_expert * err[None, :]).mean(axis=1)
            self.theta = _project_simplex(self.theta - self.ogd_lr * grad)
        self.buf.append(p.copy())
        maxw = max(self.w_vals)
        keep = maxw + self.ar_win + 2
        if len(self.buf) > keep:
            self.buf = self.buf[-keep:]
        self.prev_close = p.copy()
        P_hist = np.array(self.buf)
        n = self.n
        if len(P_hist) < maxw + 1:
            self.forecast = np.ones(n)
            self.expert_preds = None
            return
        # Shared pieces: peak/nadir (v-window) and AR(1) p_tilde.
        pv = P_hist[-self.v :]
        p1 = pv.max(axis=0)
        p2 = pv.min(axis=0)
        p_tilde = self._ar_ptilde(P_hist)
        pt = P_hist[-1]
        # All expert SMAs at once via cumsum.
        cs = np.concatenate([np.zeros((1, n)), P_hist.cumsum(axis=0)], axis=0)
        L = len(P_hist)
        X_exp = np.zeros((self.e, n))
        for j, w in enumerate(self.w_vals):
            sma = (cs[L] - cs[L - w]) / w
            up = pt >= sma  # y=1
            p_hat = np.where(up, (p1 + p_tilde) / 2.0, (p2 + p_tilde + p1) / 3.0)
            X_exp[j] = p_hat / np.maximum(pt, 1e-12)
        self.last_expert = X_exp
        self.expert_preds = X_exp
        self.forecast = self.theta @ X_exp

    def kernel_inv_diag(self):
        """K^{-1} diagonal with bandwidth delta: K_ii = exp(-delta*d_i^2),
        d_i = (p_t-mu_i)/sigma_i over the trailing v-window
        (trend-momentum strength). Paper has no delta (delta=1 literal)."""
        P_hist = np.array(self.buf[-self.v :])
        mu = P_hist.mean(axis=0)
        sd = P_hist.std(axis=0)
        d = np.zeros_like(mu)
        ok = sd > 1e-12
        d[ok] = (P_hist[-1][ok] - mu[ok]) / sd[ok]
        return np.exp(self.delta * d**2)  # 1/exp(-delta*d^2)


def kals_weights(x_hat, b_tilde, k_inv_diag, eps):
    """KAL portfolio step (paper Alg. 3).

    b_{t+1} = Pi_Delta(b_tilde + lam * K^{-1} (x_hat - xbar*1)),
    lam = (eps - b_tilde^T x_hat)_+ / ||x_hat - xbar*1||^2.
    Paper uses eps=100 (effectively non-binding -> hyper-aggressive).
    """
    x_hat = np.asarray(x_hat, dtype=float)
    x_bar = x_hat.mean()
    dev = x_hat - x_bar
    n2 = float(np.dot(dev, dev))
    if n2 < 1e-16:
        return b_tilde.copy()
    lam = max(eps - float(np.dot(b_tilde, x_hat)), 0.0) / n2
    return _project_simplex(b_tilde + lam * k_inv_diag * dev)


# --------------------------------------------------------------------------
# NPM optimizer
# --------------------------------------------------------------------------


def npm_weights(r_hat, x_tilde, gamma):
    """Net Profit Maximization LP (talk Eqs. 8-9).

    max sum r_hat_i x_i - gamma*sum|x_i - x_tilde_i| s.t. simplex.
    With x_i = x_tilde_i + u_i - v_i (u,v >= 0) this is the LP
      max sum (r_hat_i - gamma) u_i - (r_hat_i + gamma) v_i
      s.t. sum(u - v) = 0, 0 <= x_tilde + u - v <= 1.
    NOTE: the slide prints (x_tilde - gamma) coefficients; that is a typo
    (see module docstring). Solved with scipy linprog/HiGHS. Falls back to
    holding x_tilde if the solver fails.
    """
    r_hat = np.asarray(r_hat, dtype=float)
    x_tilde = np.asarray(x_tilde, dtype=float)
    n = len(r_hat)
    c = np.concatenate([-(r_hat - gamma), (r_hat + gamma)])
    A_eq = np.concatenate([np.ones(n), -np.ones(n)])[None, :]
    b_eq = np.zeros(1)
    A_ub = np.zeros((2 * n, 2 * n))
    b_ub = np.zeros(2 * n)
    ii = np.arange(n)
    # -u_i + v_i <= x_tilde_i   (x_i >= 0)
    A_ub[2 * ii, ii] = -1.0
    A_ub[2 * ii, n + ii] = 1.0
    b_ub[2 * ii] = x_tilde
    #  u_i - v_i <= 1 - x_tilde_i  (x_i <= 1)
    A_ub[2 * ii + 1, ii] = 1.0
    A_ub[2 * ii + 1, n + ii] = -1.0
    b_ub[2 * ii + 1] = 1.0 - x_tilde
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * (2 * n), method="highs")
    if not res.success:
        return x_tilde.copy()
    x = x_tilde + res.x[:n] - res.x[n:]
    x = np.clip(x, 0.0, None)
    s = x.sum()
    return x / s if s > 0 else np.full(n, 1.0 / n)


# --------------------------------------------------------------------------
# Strategy
# --------------------------------------------------------------------------


class OLPSModern(Algo):
    """Modern OLPS: AOLMA / NPM / AOLNPM / Peer-Impact (Ching 2025 talk)."""

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(
        self, mode="aolma", index="sp500", gamma=GAMMA, tau=TAU, kals_eps=100.0, kals_delta=KALS_DELTA, **kwargs
    ):
        super().__init__(**kwargs)
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODE_PARAMS)}")
        if index not in ("sp500", "nasdaq100", "dow30"):
            raise ValueError("index must be sp500|nasdaq100|dow30")
        self.mode = mode
        self.predictor_kind = MODE_PARAMS[mode]["predictor"]
        self.optimizer_kind = MODE_PARAMS[mode]["optimizer"]
        self.index = index
        self.gamma = gamma
        self.tau = tau
        self.kals_eps = kals_eps  # paper: 100 (non-binding -> aggressive)
        self.kals_delta = kals_delta  # kernel bandwidth (tuned; not in paper)

    @classmethod
    def from_registry(cls, mode="aolma", **kwargs):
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
        having complete open AND close history (LP needs a full matrix)."""
        start = closes.index[0].date().isoformat()
        members = members_on(self.index, start)
        if not members:
            members = members_on(self.index, "1996-01-01")
        avail = [t for t in members if t in closes.columns and t in opens.columns]
        sub_c = closes.loc[:, avail]
        sub_o = opens.loc[:, avail]
        return [t for t in avail if sub_c[t].notna().all() and sub_o[t].notna().all()]

    def _make_predictor(self, n):
        if self.predictor_kind == "aolma":
            return AOLMAPredictor(n, tau=self.tau)
        if self.predictor_kind == "peer":
            return PeerImpactPredictor(n, tau=self.tau)
        if self.predictor_kind == "kals":
            return KALSPredictor(n, delta=self.kals_delta)
        return None  # "sma": computed inline, no state

    def _warmup_days(self):
        return KALS_WARMUP if self.predictor_kind == "kals" else WARMUP

    @staticmethod
    def _drift(x_rel, b):
        d = np.dot(b, x_rel)
        return b * x_rel / d if d != 0 else b

    # -- engine ----------------------------------------------------------
    def _run_open(self, closes, opens, initial_wealth=1.0):
        """Next-open execution (Maulin's rule).

        Signal at close t (forecast for t+1 via the mode's predictor, then
        the NPM LP) -> hold old portfolio overnight t->t+1 -> trade to new
        weights at open t+1 paying gamma on turnover from the drifted
        portfolio -> hold new weights intraday t+1.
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

        predictor = self._make_predictor(n)
        is_kals = self.predictor_kind == "kals"
        warmup = self._warmup_days()
        uni = np.full(n, 1.0 / n)
        b_hat = uni.copy()

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        B_d.iloc[: warmup + 1, :] = 1.0 / n
        turnover = np.zeros(n_days)
        on_rets = np.ones(n_days)
        id_rets = np.ones(n_days)

        # Warmup: observe, hold uniform.
        for d in range(1, min(warmup + 1, n_days)):
            if predictor is not None:
                if is_kals:
                    predictor.observe(P[:, d])
                else:
                    predictor.observe(X[:, d - 1])
            on_rets[d] = np.dot(uni, O[:, d] / P[:, d - 1])
            id_rets[d] = np.dot(uni, P[:, d] / O[:, d])

        for t in range(warmup, n_days - 1):
            # Forecast for day t+1 (uses closes up to t only).
            if self.predictor_kind == "sma":
                r_hat = sma_forecast(P, t)
            else:
                r_hat = predictor.forecast
            # Portfolio for tomorrow.
            if is_kals:
                k_inv = predictor.kernel_inv_diag()
                b_next = kals_weights(r_hat, b_hat, k_inv, self.kals_eps)
            else:
                # NPM: x_tilde = pre-rebalance holding at close t
                # (overnight drift unknown at decision time).
                b_next = npm_weights(r_hat, b_hat, self.gamma)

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

            # Realized data for predictor learning (no lookahead:
            # day t+1's move is known only after it closes).
            if predictor is not None:
                if is_kals:
                    predictor.observe(P[:, t + 1])
                else:
                    predictor.observe(X[:, t])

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
            opens, closes, _ = self._load_ohlcv()
            res = self._run_open(closes, opens)
        else:
            res = self._run_open(S, opens)
        self._last_result = res
        return res


MODE_REGISTRY = {k: OLPSModern for k in MODE_PARAMS}

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _smoke_algo = OLPSModern.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")

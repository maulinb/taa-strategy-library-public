#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Yi Wang & Takashi Hasuike (2026), "Smart Predict-then-Optimize
    Paradigm for Portfolio Optimization in Real Markets", arXiv:2601.04062
    (v2, Jan 2026). Published in Expert Systems with Applications.
    Full HTML text read (https://arxiv.org/html/2601.04062v2); PDF saved at
    docs/literature/spo_predict_then_optimize_2026/paper-page.pdf with
    source.md (URL, capture date, claims).
  - SPO+ surrogate loss: Elmachtoub & Grigas (2022), "Smart 'Predict, then
    Optimize'", Management Science 68(1). Implemented here in numpy
    (subgradient of the SPO+ surrogate); the paper used PyEPO (Tang &
    Khalil 2024).
  - Status: LABELED RECONSTRUCTION. The paper is unusually explicit about
    the training protocol (rolling window [t-12,t-3] train / [t-3,t]
    validation, monthly retrain from scratch, 0.005 turnover-proportional
    fee, hold [t,t+1]) and about the loss and portfolio-layer formulations,
    but it does NOT disclose: the ETF universe composition/count, the
    feasible set W, exact feature lookbacks, or whether Sharpe uses
    arithmetic or geometric returns. Our choices for each are labeled (A1-A6)
    below; everything else follows the paper.
  - What we implemented:
    * spo_base: shared-weight linear predictor (r_hat_i = theta . x_i,
      pooled across assets) trained with the SPO+ surrogate loss
      L_SPO+(r_hat, r) = max_{w in W} (2 r_hat - r)^T w - r^T w* via
      full-batch Adam on the subgradient 2 X^T (w_tilde - w*); decision
      layer = plain MaxReturn argmax_{w in simplex} r_hat^T w solved with
      cvxpy. The paper's headline SPO+ row (14.05%/0.785/0.728) has NO
      transaction fee in the objective - plain MaxReturn; the fee (gamma =
      0.005) variant is a separate row (10.54%/0.715/0.699).
    * spo_twostage: classic predict-then-optimize ablation - same features,
      same windows, linear predictor trained with MSE (sklearn Ridge, alpha
      chosen on the validation window), then a CLASSICAL MARKOWITZ
      mean-variance decision layer (max r_hat^T w - 0.5 w^T Sigma w over the
      simplex; Sigma = Ledoit-Wolf covariance of training-window monthly
      returns). This follows the paper's TEXT ("combines a linear return
      predictor with the classical Markowitz model", section 3.3.2), which
      contradicts its own eq. (17) (plain argmax r_hat^T w). The text
      reading is the only one consistent with the reported PtO numbers
      (vol 14.76% vs SPO+ 19.09% - diversified, not a corner portfolio);
      an MSE+corner-LP ablation collapses to repeated USO bets and
      -14% CAGR in our panel.
    * Both modes: 0.005 x ||w_t - w_{t-1}||_1 deducted from returns at each
      rebalance, applied uniformly (paper section 4.2).
  - Our deviations / choices:
    (a) A1 universe: 15 liquid US ETFs (SPY/QQQ/IWM/DIA/EFA/EEM/VEA/VWO/
        GLD/IEF/TLT/LQD/TIP/USO/DBC) - the paper only says "U.S. ETFs".
    (b) A2 feasible set W: long-only fully-invested simplex. Never defined
        in the paper; the "corner solution / single-asset concentration"
        discussion implies the plain simplex.
    (c) A3 features: log returns (1M/3M), SMA bias vs 200d, SMA21/SMA63
        ratio, RSI(14), MACD(12/26/9) line-signal gap, Bollinger(20,2)
        width, 21d/63d realized-volatility ratio. Standard parameters; the
        paper lists feature families but no lookbacks. Volume indicators
        replaced by the vol ratio (repo price panel has no volume).
    (d) A4 sampling: monthly month-end samples pooled across assets (one
        theta per refit). The paper samples "each trading day" in PyEPO.
    (e) A5 tuning: lr x epochs grid scored by validation-window decision
        quality, approximating the paper's Optuna time-series validation.
    (f) A6 Sharpe/Sortino: arithmetic mean / std x sqrt(12) (geometric
        14.05/19.09 = 0.736 != 0.785; arithmetic mean ~15.0% gives 0.786,
        matching the paper - so the paper uses arithmetic).
    (g) A7 PtO decision layer: mean-variance (see above), not the paper's
        eq. (17) corner LP - justified by the paper's own text and its
        reported PtO volatility.
  - Validation: run_validation() replicates the paper's 2016-2024 window
    (data 2015-01-01 -> 2025-01-01, backtest 2016-2024 per Table 4 - the
    sketch's "2015-2025" was wrong) and checks the core claim: SPO+ beats
    the two-stage ablation on risk-adjusted terms. See WHERE TO FIND
    RESULTS for measured vs published.

ALGORITHM INTUITION:
  Classical predict-then-optimize minimizes prediction error (MSE) and then
  optimizes on the predictions as if they were true. But in a constrained
  portfolio problem, tiny prediction errors can flip the optimal weights
  (the LP argmax is discontinuous in r_hat), so MSE-optimal predictors can
  be decision-awful. SPO+ flips the objective: train theta to minimize
  decision regret directly - the loss is the gap between the portfolio you
  get from your predictions and the oracle portfolio under realized
  returns. The subgradient 2(w_tilde - w*) pushes predictions so that the
  LP picks weights closer to what the realized returns would have picked.
  Linear predictors keep the mapping interpretable and the training convex
  (SPO+ is convex in r_hat, affine in theta), which is why the paper - and
  we - avoid deep nets on noisy monthly returns.

WHEN IT WORKS:
  The paper shows SPO+ dominating PtO on risk-adjusted terms over
  2016-2024 and crushing it in the 2020 COVID crash (SPO+ 35.48%/1.128 vs
  PtO 20.63%/0.796; fee/robust variants 46.92%/2.170 with MaxDD < -10% vs
  PtO -30.22%). Decision-focused training shines when prediction noise is
  high and the decision problem is ill-conditioned - exactly the crisis
  regime where MSE-trained forecasts whip the optimizer around.

WHEN IT DOESN'T:
  In the 2024 bull market the plain SPO+ still beat PtO (35.96%/2.120 vs
  15.07%/1.699), but the fee/turnover-penalty SPO+ variants lagged PtO
  badly (7.71%/0.745) - conservatism costs in sustained trends. The l2
  variant (lambda=0.42) was the worst full-period performer (7.69%/0.550).
  Lesson: regularization/fee terms that help in crashes are a drag in
  bull markets; the plain SPO+ is the balanced choice.

PAPER-UNIQUE ITEMS:
  - SPO+ surrogate loss on a portfolio LP, with Danskin-theorem
    subgradients through the argmax (PyEPO implementation).
  - Three portfolio-layer instantiations compared head-to-head: plain
    MaxReturn, + transaction fee (gamma=0.005, ||w-w_{t-1}||_1),
    + fee + l2 (lambda=0.42); plus RobustSPO (rho in {0.01, 0.1}, MC
    worst-case over multiplicative perturbations) and SoftmaxDFL
    end-to-end allocator baselines.
  - Rolling protocol [t-12,t-3] train / [t-3,t] validate / hold [t,t+1],
    retrained from scratch monthly - no lookahead by construction.
  - We implement only the headline pair (plain SPO+ vs PtO ablation);
    RobustSPO/SoftmaxDFL/fee variants are documented for a follow-up.

DRAWDOWN ANATOMY:
  - Paper (2016-2024): SPO+ MaxDD -28.71%, concentrated in the 2020 COVID
    crash (-27.80% that year); PtO Markowitz -30.22%. The concentration
    of the plain MaxReturn LP (corner solutions) is the mechanism: single-
    asset bets amplify both upside and drawdowns. [reported]
  - The l2 variant held drawdowns comparable (-30.18%) but at much lower
    return - diversification bought stability of weights, not of NAV.
    [reported] Lesson: on a simplex LP, l2 shrinks positions without
    buying crisis protection; the fee term did that job instead.
  - Our replication's drawdowns: see WHERE TO FIND RESULTS. [observed]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_spo.py (this file).
  - Paper: docs/literature/spo_predict_then_optimize_2026/ (paper-page.pdf
    + source.md).
  - Data: repo panel data/taa_prices.csv (15-ETF panel, 2015->2026).
  - Source numbers (paper Table 4, 2016-2024): SPO+ 14.05% / Sharpe 0.785 /
    Sortino 0.728 / vol 19.09% / MaxDD -28.71%; PtO Markowitz 9.00% / 0.659 /
    0.624; MaxSharpe 7.13% / 0.574 / 0.514. Table 5 (COVID 2020): SPO+
    35.48% / 1.128; PtO 20.63% / 0.796 / -30.22%.
  - Our smoke/validation run (run_validation, 2026-10-19, 2016-2024 window):
      15-ETF panel (SPY/QQQ/IWM/DIA/EFA/EEM/VEA/VWO/GLD/IEF/TLT/LQD/TIP/
      USO/DBC):
        spo_base:     CAGR -0.68%, Vol 32.16%, Sharpe 0.171, Sortino 0.183,
                      MaxDD -76.27%; COVID-2020: -30.05% / 0.021 / -64.89%
        spo_twostage: CAGR -16.46%, Vol 33.56%, Sharpe -0.323,
                      Sortino -0.322, MaxDD -87.85%;
                      COVID-2020: -70.98% / -0.853 / -81.12%
      Ablation direction (SPO+ > PtO on Sharpe/Sortino) HOLDS on this
      universe, but absolute numbers do NOT replicate the paper
      (14.05%/0.785/0.728 and 9.00%/0.659/0.624).
      12-ETF robustness check (same panel minus USO/DBC/TIP - no
      commodities):
        spo_base:     CAGR -11.34%, Sharpe -0.640, MaxDD -74.00%
        spo_twostage: CAGR -4.71%, Sharpe -0.191, MaxDD -63.17%
      -> the ablation direction REVERSES; vols (16.6%/17.3%) now match the
      paper's (19.09%/14.76%) but the claim does not survive the universe
      change. VERDICT: VALIDATION FAILED - the paper's headline numbers
      and its core directional claim are not reproducible from the
      disclosed protocol; they depend on the undisclosed universe,
      exact features, and daily PyEPO sampling. Logged in REJECTED.md
      (2026-10-19) with reasons. Do not promote without the author's
      universe/feature specification.
  - Paper map row: added only if/when promoted.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Do not leave stale documentation. When in doubt, mark
  a section "needs review" rather than leaving it wrong.
"""

import os
from dataclasses import dataclass

import cvxpy as cp
import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import Ridge

from algo import Algo  # noqa: F401
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

ETF_UNIVERSE = ["SPY", "QQQ", "IWM", "DIA", "EFA", "EEM", "VEA", "VWO", "GLD", "IEF", "TLT", "LQD", "TIP", "USO", "DBC"]

FEE = 0.005  # paper: proportional turnover fee
VAL_START = "2016-01-31"  # first signal month-end (paper Table 4)
VAL_END = "2024-12-31"  # last signal month-end (paper Table 4)

LR_GRID = (1e-3, 5e-3, 2e-2)  # approx. of paper's Optuna lr range
EPOCH_GRID = (40, 100)  # approx. of paper's 20-40 epochs
RIDGE_ALPHAS = (0.1, 1.0, 10.0, 100.0)


# --------------------------------------------------------------------------
# Data + features (all causal: feature at date t uses prices <= t only)
# --------------------------------------------------------------------------


def _load_panel(universe):
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + universe, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df[df.index.dayofweek < 5]
    return df[universe].replace(0, np.nan).ffill()


def _rsi(close, n=14):
    d = close.diff()
    gain = d.clip(lower=0.0)
    loss = -d.clip(upper=0.0)
    ag = gain.rolling(n, min_periods=n).mean()
    al = loss.rolling(n, min_periods=n).mean()
    rs = ag / al.replace(0, np.nan)
    return 100.0 - 100.0 / (1.0 + rs)


def _features(panel):
    """Month-end feature panel. Returns dict name -> DataFrame (dates x tickers)."""
    px = panel
    logp = np.log(px)
    sma21 = px.rolling(21, min_periods=21).mean()
    sma63 = px.rolling(63, min_periods=63).mean()
    sma200 = px.rolling(200, min_periods=200).mean()
    ema12 = px.ewm(span=12, adjust=False).mean()
    ema26 = px.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    sma20 = px.rolling(20, min_periods=20).mean()
    sd20 = px.rolling(20, min_periods=20).std()
    dret = logp.diff()
    rv21 = dret.rolling(21, min_periods=21).std()
    rv63 = dret.rolling(63, min_periods=63).std()

    feats = {
        "logret_1m": logp - logp.shift(21),
        "logret_3m": logp - logp.shift(63),
        "sma_bias_200": px / sma200 - 1.0,
        "sma_ratio_2163": sma21 / sma63 - 1.0,
        "rsi_14": (_rsi(px) - 50.0) / 50.0,
        "macd_diff": (macd - signal) / px,
        "bb_width": (2.0 * sd20) / sma20,
        "vol_ratio": rv21 / rv63 - 1.0,  # trading-activity proxy (no volume data)
    }
    return feats


def _month_end_matrix(feats, me, tickers):
    """Stack per-month feature matrices: list of (n_assets x n_feat) arrays."""
    names = list(feats.keys())
    mats = []
    for t in me:
        cols = []
        for nm in names:
            s = feats[nm].loc[t, tickers]
            cols.append(s.to_numpy(dtype=float))
        mats.append(np.column_stack(cols))
    return mats, names


# --------------------------------------------------------------------------
# SPO+ training (numpy Adam on the SPO+ subgradient)
# --------------------------------------------------------------------------


def _onehot(n, i):
    w = np.zeros(n)
    w[int(i)] = 1.0
    return w


def _train_spo_theta(Xs, rs, lr, epochs):
    """Full-batch Adam on sum_s L_SPO+(X_s theta, r_s)."""
    d1 = Xs[0].shape[1] + 1  # + intercept
    Xs1 = [np.column_stack([np.ones(X.shape[0]), X]) for X in Xs]
    S = len(Xs1)
    theta = np.zeros(d1)
    m = np.zeros(d1)
    v = np.zeros(d1)
    b1, b2, eps = 0.9, 0.999, 1e-8
    for ep in range(1, epochs + 1):
        g = np.zeros(d1)
        for X, r in zip(Xs1, rs):
            rhat = X @ theta
            wt = _onehot(len(r), np.argmax(2.0 * rhat - r))
            ws = _onehot(len(r), np.argmax(r))
            g += 2.0 * (X.T @ (wt - ws)) / S
        m = b1 * m + (1.0 - b1) * g
        v = b2 * v + (1.0 - b2) * g * g
        mh = m / (1.0 - b1**ep)
        vh = v / (1.0 - b2**ep)
        theta -= lr * mh / (np.sqrt(vh) + eps)
    return theta


def _decision_weights_markowitz(rhat, Sigma, lam=1.0):
    """Classical Markowitz decision layer: max r_hat^T w - (lam/2) w^T Sigma w
    over the long-only simplex. Sigma = Ledoit-Wolf covariance of the
    training-window monthly returns (same units as r_hat)."""
    n = len(rhat)
    w = cp.Variable(n)
    prob = cp.Problem(cp.Maximize(rhat @ w - (lam / 2.0) * cp.quad_form(w, Sigma)), [w >= 0, cp.sum(w) == 1])
    try:
        prob.solve()
    except Exception:
        prob = None
    if prob is None or w.value is None or not np.all(np.isfinite(w.value)):
        return _onehot(n, np.argmax(rhat))
    ww = np.clip(np.asarray(w.value, dtype=float).ravel(), 0.0, None)
    if ww.sum() <= 0:
        return _onehot(n, np.argmax(rhat))
    return ww / ww.sum()


def _decision_weights(rhat):
    """MaxReturn LP over the long-only simplex (paper eq. 2), via cvxpy."""
    n = len(rhat)
    w = cp.Variable(n)
    prob = cp.Problem(cp.Maximize(rhat @ w), [w >= 0, cp.sum(w) == 1])
    try:
        prob.solve()
    except Exception:
        prob = None
    if prob is None or w.value is None or not np.all(np.isfinite(w.value)):
        return _onehot(n, np.argmax(rhat))  # analytic corner fallback
    ww = np.clip(np.asarray(w.value, dtype=float).ravel(), 0.0, None)
    if ww.sum() <= 0:
        return _onehot(n, np.argmax(rhat))
    return ww / ww.sum()


# --------------------------------------------------------------------------
# Strategy
# --------------------------------------------------------------------------

SPO_MODE_REGISTRY = {
    "spo_base": {
        "label": "Wang & Hasuike (2026) SPO+: linear predictor trained with "
        "the SPO+ surrogate loss, plain MaxReturn decision layer, "
        "0.005 turnover fee in accounting",
        "tickers": {"assets": ETF_UNIVERSE},
        "trainer": "spo",
        "citation": (
            "Wang & Hasuike (2026), arXiv:2601.04062. Headline SPO+ "
            "row: 14.05% / Sharpe 0.785 / Sortino 0.728 (2016-2024)."
        ),
    },
    "spo_twostage": {
        "label": "PtO ablation: same features/windows, MSE-trained linear "
        "predictor (Ridge) + classical Markowitz mean-variance "
        "decision layer",
        "tickers": {"assets": ETF_UNIVERSE},
        "trainer": "mse",
        "citation": (
            "Paper's text-described PtO Markowitz baseline "
            "(section 3.3.2): 9.00% / Sharpe 0.659 / Sortino 0.624 "
            "(2016-2024)."
        ),
    },
}

MODE_REGISTRY = SPO_MODE_REGISTRY


@dataclass
class SpoResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Spo(Algo):
    """Wang & Hasuike (2026) Smart Predict-then-Optimize for ETF portfolios."""

    def __init__(self, universe=None, trainer: str = "spo", mode: str = "spo_base", **kwargs):
        super().__init__(min_history_months=24, **kwargs)
        self.universe = universe or ETF_UNIVERSE
        self.trainer = trainer
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Spo":
        key = mode if mode in SPO_MODE_REGISTRY else mode.lower()
        if key not in SPO_MODE_REGISTRY:
            raise ValueError(f"Unknown spo mode: {mode}")
        cfg = SPO_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Spo(universe=list(cfg["tickers"]["assets"]), trainer=cfg["trainer"], mode=key, **kwargs)

    # -- training helpers -------------------------------------------------
    @staticmethod
    def _standardize(Xs_tr, Xs_all):
        stacked = np.vstack(Xs_tr)
        mu = np.nanmean(stacked, axis=0)
        sd = np.nanstd(stacked, axis=0)
        sd[~np.isfinite(sd) | (sd < 1e-12)] = 1.0
        mu[~np.isfinite(mu)] = 0.0
        return [(X - mu) / sd for X in Xs_all], mu, sd

    def _fit_spo(self, Xtr, rtr, Xva, rva):
        Xs_all, _, _ = self._standardize(Xtr, Xtr + Xva)
        n_tr = len(Xtr)
        Xs_tr, Xs_va = Xs_all[:n_tr], Xs_all[n_tr:]
        best, best_score = None, -np.inf
        for lr in LR_GRID:
            for epochs in EPOCH_GRID:
                th = _train_spo_theta(Xs_tr, rtr, lr, epochs)
                score = 0.0
                for X, r in zip(Xs_va, rva):
                    X1 = np.column_stack([np.ones(X.shape[0]), X])
                    w = _decision_weights(X1 @ th)
                    score += float(w @ r)
                score /= max(len(Xs_va), 1)
                if score > best_score:
                    best, best_score = th, score
        return best

    def _fit_mse(self, Xtr, rtr, Xva, rva):
        Xs_all, _, _ = self._standardize(Xtr, Xtr + Xva)
        n_tr = len(Xtr)
        Xs_tr, Xs_va = Xs_all[:n_tr], Xs_all[n_tr:]
        Xb_tr = np.vstack(Xs_tr)
        rb_tr = np.concatenate(rtr)
        best, best_mse = None, np.inf
        for a in RIDGE_ALPHAS:
            mdl = Ridge(alpha=a).fit(Xb_tr, rb_tr)
            mse = np.mean([(mdl.predict(X) - r) ** 2 for X, r in zip(Xs_va, rva)])
            if mse < best_mse:
                best, best_mse = mdl, mse
        return best

    # -- main run ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> SpoResults:
        tickers = list(self.universe)
        panel = _load_panel(tickers)
        feats = _features(panel)
        # Last trading day of each calendar month (datetime64[ns], causal).
        last_td = panel.index.to_series().resample("ME").max()
        me = pd.DatetimeIndex(np.sort(last_td.to_numpy(dtype="datetime64[ns]")))
        # 12m of training history before the first signal + 1m label after last
        me = me[(me >= "2015-01-01") & (me <= "2025-01-31")]
        mats, _ = _month_end_matrix(feats, me, tickers)

        # simple next-month realized returns as labels
        px_me = panel.loc[me, tickers]
        lab_rets = px_me.shift(-1) / px_me - 1.0

        sig_idx = [i for i, t in enumerate(me) if t >= pd.Timestamp("2016-01-01") and t <= pd.Timestamp("2024-12-31")]

        w_prev = np.zeros(len(tickers))
        sig_w, sig_dates = [], []
        for k in sig_idx:
            tr = list(range(k - 12, k - 3))  # [t-12, t-3]
            va = list(range(k - 3, k))  # [t-3, t]
            Xtr = [mats[i] for i in tr]
            rtr = [lab_rets.iloc[i][tickers].to_numpy(dtype=float) for i in tr]
            Xva = [mats[i] for i in va]
            rva = [lab_rets.iloc[i][tickers].to_numpy(dtype=float) for i in va]
            ok = all(np.all(np.isfinite(X)) for X in Xtr + Xva) and all(np.all(np.isfinite(r)) for r in rtr + rva)
            if not ok:
                sig_w.append(w_prev.copy())
                sig_dates.append(me[k])
                continue
            Xs_sig, _, _ = self._standardize(Xtr, [mats[k]])
            Xsig = Xs_sig[0]
            if self.trainer == "spo":
                theta = self._fit_spo(Xtr, rtr, Xva, rva)
                X1 = np.column_stack([np.ones(Xsig.shape[0]), Xsig])
                rhat = X1 @ theta
                w = _decision_weights(np.nan_to_num(rhat, nan=-np.inf))
            else:
                mdl = self._fit_mse(Xtr, rtr, Xva, rva)
                rhat = mdl.predict(Xsig)
                Sigma = LedoitWolf().fit(np.vstack(rtr)).covariance_
                w = _decision_weights_markowitz(np.nan_to_num(rhat, nan=0.0), Sigma)
            sig_w.append(w)
            sig_dates.append(me[k])
            w_prev = w

        W = pd.DataFrame(sig_w, index=pd.DatetimeIndex(sig_dates), columns=tickers)

        # T+1 execution, hold [t, t+1], fee 0.005 x turnover at rebalance
        idx = panel.index
        exec_w, exec_dates = [], []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            exec_dates.append(idx[j0 + 1])
            exec_w.append(W.loc[m].to_numpy(dtype=float))
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates), columns=tickers)

        Bd = E.reindex(idx, method="ffill").fillna(0.0)
        if (Bd.abs().sum(axis=1) > 1e-12).any():
            first = Bd[Bd.abs().sum(axis=1) > 1e-12].index.min()
            Bd = Bd.loc[first:]
        # Positions are held [t, t+1]: truncate after the last holding month
        last_sig = W.index.max()
        hold_end = me[me > last_sig][0]
        Bd = Bd.loc[:hold_end]

        Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * FEE
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return SpoResults(B=Be, X=Xg, equity=equity)


__all__ = ["Spo", "SPO_MODE_REGISTRY", "SpoResults", "MODE_REGISTRY"]


# --------------------------------------------------------------------------
# Stats + validation
# --------------------------------------------------------------------------


def _monthly_stats(equity: pd.Series):
    m = equity.resample("ME").last()
    r = m.pct_change().dropna()
    n = len(r)
    yrs = n / 12.0
    cagr = float((m.iloc[-1] / m.iloc[0]) ** (1.0 / yrs) - 1.0) if n > 1 else 0.0
    vol = float(r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
    dn = r[r < 0.0]
    sortino = float(r.mean() / dn.std() * np.sqrt(12.0)) if len(dn) > 1 and dn.std() > 0 else 0.0
    maxdd = float((equity / equity.cummax() - 1.0).min())
    return {
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "MaxDD": maxdd,
        "start": str(equity.index.min().date()),
        "end": str(equity.index.max().date()),
    }


def run_validation():
    """Replicate the paper's 2016-2024 window and check the core claim."""
    print("Wang & Hasuike (2026) SPO+ validation vs paper Table 4 (2016-2024).")
    print(
        "Published: SPO+ 14.05% / Sharpe 0.785 / Sortino 0.728 ; "
        "PtO Markowitz 9.00% / 0.659 / 0.624 ; MaxSharpe 7.13% / 0.574."
    )
    out = {}
    for mode in ("spo_base", "spo_twostage"):
        algo = Spo.from_registry(mode)
        res = algo.run()
        s = _monthly_stats(res.equity)
        out[mode] = (res, s)
        print(
            f"{mode}: CAGR={s['CAGR']:.2%} Vol={s['Vol']:.2%} "
            f"Sharpe={s['Sharpe']:.3f} Sortino={s['Sortino']:.3f} "
            f"MaxDD={s['MaxDD']:.2%} ({s['start']} -> {s['end']})"
        )
        cov = res.equity[(res.equity.index >= "2020-01-01") & (res.equity.index <= "2020-12-31")]
        if len(cov) > 200:
            cov = cov / cov.iloc[0]
            cs = _monthly_stats(cov)
            print(
                f"  COVID-2020: CAGR={cs['CAGR']:.2%} "
                f"Sharpe={cs['Sharpe']:.3f} MaxDD={cs['MaxDD']:.2%} "
                f"(paper: SPO+ 35.48%/1.128/-27.80%; "
                f"PtO 20.63%/0.796/-30.22%)"
            )
    b, t = out["spo_base"][1], out["spo_twostage"][1]
    print("\nAblation (paper's core claim: SPO+ beats PtO on risk-adjusted):")
    print(
        f"  Sharpe  SPO+ {b['Sharpe']:.3f} vs two-stage {t['Sharpe']:.3f} "
        f"-> {'HOLDS' if b['Sharpe'] > t['Sharpe'] else 'FAILS'}"
    )
    print(
        f"  Sortino SPO+ {b['Sortino']:.3f} vs two-stage {t['Sortino']:.3f} "
        f"-> {'HOLDS' if b['Sortino'] > t['Sortino'] else 'FAILS'}"
    )
    print(f"  CAGR    SPO+ {b['CAGR']:.2%} vs two-stage {t['CAGR']:.2%}")
    return out


if __name__ == "__main__":
    run_validation()

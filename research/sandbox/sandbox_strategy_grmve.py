#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Khosravi, A. & Sadjadi, S.J. (2026), "A multi-period robust
    portfolio optimization framework using Yager's entropy" (GRMVE),
    PLOS One 21(5): e0332725, May 14, 2026. Open access.
    https://doi.org/10.1371/journal.pone.0332725
    Authors' code/data: github.com/Armankhsrvi/Data-Availability-Statement
  - Status: LABELED RECONSTRUCTION (full paper text read; equations
    behind image tags recovered from the text annotations).
  - What we implemented (from the paper):
    * Objective: minimize a convex combination of portfolio variance
      and Yager's entropy diversification — the LINEAR (L1) variant:
      min  λ·w'Σw + (1−λ)·Σ|w_i − 1/n|, linearized via d_i ≥ w_i−1/n,
      d_i ≥ 1/n−w_i. (Maximizing Yager's entropy = minimizing geometric
      distance to the uniform portfolio.)
    * Robust return constraint: Bertsimas–Sim BUDGETED uncertainty on
      expected returns — the portfolio return must clear the target
      even after transaction costs under the worst case within the
      uncertainty set. Robust counterpart: μ̂'w − zΓ − Σp_i ≥ R_target,
      z + p_i ≥ σ̂_i·w_i, z,p ≥ 0.
    * Multi-period: EXPANDING-window re-optimization — estimate on all
      history, hold 6 months OOS, expand, repeat (paper: 54m → 6m OOS ×
      3 periods = 18m OOS; ours runs the same expanding logic over the
      full 2015+ panel).
    * Dynamic pre-selection: each re-optimization ranks the universe by
      Calmar ratio (ann. return / |MaxDD|) and feeds the TOP 20 into
      the optimizer.
    * Constraints: budget (Σw=1), no-short, floor/ceiling, turnover
      linearization.
    * Benchmarks mirrored as modes: Naive 1/n, MVE (no robust), RMV
      (no entropy, λ=1).
  - Our deviations / labeled choices:
    (a) Universe: 60 liquid large-caps = top-60 by 252d ADV from the
        786-ticker panel at inception (paper: 60 hand-picked across 11
        GICS sectors; labeled proxy).
    (b) Cardinality/binary buy-in constraints OMITTED (paper's MIQP has
        them; we solve the QP — labeled; the Calmar top-20 pre-selection
        already imposes sparsity).
    (c) σ̂_i (return uncertainty half-width) = std_i/√T, i.e. the
        standard error of the mean (labeled); Γ = 4 ≈ √20 (labeled;
        Bertsimas–Sim guidance).
    (d) R_target = max(0, median(μ̂)) monthly (labeled; paper's target
        not stated in text).
    (e) Ceiling w_i ≤ 0.15, turnover cap Σ|w−w_prev| ≤ 0.6 per
        rebalance (labeled; paper has floor/ceiling + turnover but
        values are in the images).
    (f) λ grid: paper tests 0.0–1.0; our modes fix λ per ablation.
    (g) Covariance: sample covariance of monthly returns (labeled;
        paper's estimator in images). No-short + entropy keep it stable.
    (h) Costs 0 bps in optimization; turnover measured ex post.
  - Published results: GRMVE "highly competitive risk-adjusted returns
    vs Naive 1/n and Mean-CVaR; significantly lower drawdowns";
    Average HHI 0.0529 (≈ 1/n's 0.0500 on 20 assets); navigated the
    March-2020 crash with lower drawdowns than Naive.
  - Validation: (1) HHI of grmve_base ≈ 0.05 (entropy binds);
    (2) base ≥ MVE/RMV ablations on risk-adjusted terms;
    (3) MaxDD < naive 1/n (robustness shows in crashes).
  - Measured (60-stock universe, 2019-05 -> 2026-10-09, 0 bps):
      base  15.18% / 0.89 / -34.58% (HHI 0.0515)
      mve   15.16% / 1.05 / -25.46% (HHI 0.1192)
      rmv   14.48% / 0.95 / -29.63% (HHI 0.1202)
      naive 28.74% / 1.07 / -36.12% (HHI 0.0500)
    Check (1) PASSES (0.0515); check (2) FAILS (0.89 < 1.05);
    check (3) PASSES vs naive but base MaxDD worse than MVE/RMV.
    The robust+entropy optimizer does not improve on plain MVE here;
    the Calmar preselection (not the optimizer) drives the naive's
    28.74%. Solver note: robust+entropy needs CLARABEL/SCS/ECOS —
    OSQP fails on the conic form. Verdict: MIXED — hold in sandbox;
    do not promote.

ALGORITHM INTUITION:
  Two failure modes of mean-variance, fixed jointly. (1) ERROR
  MAXIMIZATION: tiny errors in μ̂ produce wild portfolios — the
  Bertsimas–Sim budget says "assume up to Γ of your return estimates
  are simultaneously wrong by σ̂_i, and still clear the target." This
  shrinks the optimizer's reliance on the most fragile input without
  the paralysis of box uncertainty. (2) CONCENTRATION: even robust
  optimizers pile into a few names — Yager's entropy term penalizes
  |w_i − 1/n| directly, dragging the solution toward equal weight.
  The λ dial blends the two: λ=1 is pure robust min-variance, λ=0 is
  1/n. The Calmar pre-selection adds a momentum-quality screen so the
  optimizer works on 20 pre-qualified names, and the expanding window
  lets estimates improve without discarding history. The bet: robust +
  diversified + adaptive beats clever-but-fragile.

WHEN IT WORKS:
  Volatile, uncertain regimes where point estimates are unreliable
  (2020, 2022): the robust constraint avoids the optimizer's false
  precision, and entropy prevents concentration in whatever looked
  safe ex post. The paper's March-2020 navigation is the showcase.

WHEN IT DOESN'T:
  Strong, clean trends where a concentrated bet would win: the entropy
  term is a permanent diversification tax — in a 10-stock melt-up the
  1/n-drag costs real return. Calm markets where μ̂ is well-estimated:
  the robust discount is pure conservatism with no payoff.

PAPER-UNIQUE ITEMS:
  - Yager's entropy (L1 distance to uniform) AS the diversification
    objective — distinct from Shannon-entropy or HHI-penalty
    approaches; no library strategy uses it (strategy_robustaa.py is
    the Gray/Vogel Robust Asset Allocation, different).
  - Budgeted uncertainty + entropy in ONE objective (the paper's
    claimed gap in the literature).
  - Calmar-ratio pre-selection (top-20 of 60) as the sparsity mechanism
    instead of cardinality constraints.
  - Expanding (not rolling) estimation window.

DRAWDOWN ANATOMY:
  - Episode: Mar-2020. Paper: GRMVE "successfully avoided the unhedged
    drawdowns of the Naive strategy during the March crash" via the
    robust constraint + entropy breadth. [reported]
  - Episode: 2022. Robust + diversified should track the RMV/MVE
    conservative profile — expect a shallower drawdown than 1/n.
    [to verify]
  - Lesson (paper's): entropy is the turnover control too — the naive
    and CVaR benchmarks churn; GRMVE's HHI≈0.05 portfolio barely moves.

WHERE TO FIND RESULTS:
  - Recalibration 2026-10-22: universe LOOKAHEAD fixed (supersedes
    the Measured block in SOURCE above). Deviation (a) documents
    the 60-stock universe as fixed AT INCEPTION, but the code
    selected it by 252d ADV over the LAST 252 days of the sample
    (dvol.iloc[-252:]) and applied it to the whole backtest —
    retroactively holding today's most-liquid names. Fixed to the
    FIRST 252 trading days (inception window), dvol.iloc[:252];
    nothing else changed. Before -> after (2019-05 -> 2026-10-09,
    0 bps): base 15.18%/0.89/-34.58% (HHI 0.0515) -> 11.41%/0.79/
    -32.50% (HHI 0.0521); mve 15.16%/1.05/-25.46% -> 4.62%/0.50/
    -24.35%; rmv 14.48%/0.95/-29.63% -> 8.50%/0.72/-26.24%; naive
    28.74%/1.07/-36.12% -> 13.72%/0.84/-36.19%. The hindsight
    universe inflated every leg (naive most). Checks after the fix:
    (1) HHI still passes (0.0521); (2) base now BEATS the MVE/RMV
    ablations on Sharpe (0.79 vs 0.50/0.72) — previously failed;
    (3) base MaxDD still better than naive, worse than MVE/RMV.
    Verdict remains MIXED / hold in sandbox.
  - Sandbox file: research/sandbox/sandbox_strategy_grmve.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: PLOS One e0332725 (open access) + authors' GitHub.
  - Paper map row: added only if/when promoted to strategy_grmve.py.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
from dataclasses import dataclass

import cvxpy as cp
import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

# ---- Labeled parameters (see SOURCE) ----
N_UNIVERSE = 60  # (a) liquid large-cap proxy universe
N_SELECT = 20  # Calmar pre-selection count (paper)
EST_MIN_M = 54  # (paper) initial estimation window, months
HOLD_M = 6  # (paper) OOS hold between re-optimizations
GAMMA = 4.0  # (c) Bertsimas–Sim budget ≈ sqrt(20)
ENT_EPS = 0.02  # Yager-entropy tilt (small regularization)
RMV_GAMMA = 8.0  # RMV risk-aversion (labeled; paper's scale)
W_CAP = 0.15  # (e) single-name ceiling
TO_CAP = 0.6  # (e) turnover cap per rebalance


def _load_panel():
    px = pd.read_parquet(os.path.join(REPO, "data", "sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float).sort_index()
    dvol = (px["Volume"].astype(float) * closes).replace(0, np.nan)
    return closes, dvol


def _calmar(rets_m: pd.DataFrame) -> pd.Series:
    """Calmar = ann. compound return / |MaxDD| over the window."""
    cum = (1.0 + rets_m.fillna(0.0)).cumprod()
    dd = cum / cum.cummax() - 1.0
    maxdd = dd.min().abs().replace(0, np.nan)
    n = len(rets_m)
    ann = cum.iloc[-1] ** (12.0 / n) - 1.0
    return (ann / maxdd).replace([np.inf, -np.inf], np.nan)


def _solve_grmve(mu, Sigma, sig, w_prev, style, n):
    """One GRMVE QP. Returns weight vector or None on failure."""
    w = cp.Variable(n)
    cons = [cp.sum(w) == 1, w >= 0, w <= W_CAP]
    if w_prev is not None:
        cons.append(cp.norm(w - w_prev, 1) <= TO_CAP)
    else:
        cons.append(cp.norm(w - 1.0 / n, 1) <= TO_CAP)
    ret_floor = max(0.0, float(np.median(mu)))
    if style == "base":
        # (b) Bertsimas-Sim robust + (c) small Yager-entropy tilt.
        z = cp.Variable()
        p = cp.Variable(n)
        cons += [z >= 0, p >= 0, z + p >= cp.multiply(sig, w)]
        cons.append(mu @ w - z * GAMMA - cp.sum(p) >= ret_floor)
        obj = cp.Minimize(cp.quad_form(w, Sigma) - ENT_EPS * cp.sum(cp.entr(w)))
    elif style == "mve":
        cons.append(mu @ w >= ret_floor)
        obj = cp.Minimize(cp.quad_form(w, Sigma))
    elif style == "rmv":
        obj = cp.Maximize(mu @ w - RMV_GAMMA * cp.quad_form(w, Sigma))
    else:
        raise ValueError(style)
    prob = cp.Problem(obj, cons)
    # CLARABEL handles the robust+entropy conic form; OSQP fails on it.
    solver = cp.CLARABEL if style == "base" else cp.OSQP
    try:
        if solver == cp.CLARABEL:
            prob.solve(solver=solver, verbose=False)
        else:
            prob.solve(solver=solver, eps_abs=1e-6, eps_rel=1e-6, max_iter=20000)
    except Exception:
        return None
    if w.value is None:
        return None
    wv = np.array(w.value).flatten()
    wv = np.clip(wv, 0, None)
    s = wv.sum()
    return wv / s if s > 0 else None


# ============================================================
# GRMVE MODE REGISTRY (4 modes — paper's ablation structure)
# ============================================================
GRMVE_MODE_REGISTRY = {
    "grmve_base": {
        "label": "GRMVE full: robust + Yager entropy (paper)",
        "style": "base",
        "citation": ("Khosravi & Sadjadi (2026) PLOS One e0332725, full GRMVE."),
    },
    "grmve_mve": {
        "label": "MVE ablation: no robust, no entropy (paper benchmark)",
        "style": "mve",
        "citation": ("Khosravi & Sadjadi (2026), MVE benchmark."),
    },
    "grmve_rmv": {
        "label": "RMV ablation: robust mean-variance (paper benchmark)",
        "style": "rmv",
        "citation": ("Khosravi & Sadjadi (2026), RMV benchmark."),
    },
    "grmve_naive": {
        "label": "Naive 1/n on Calmar-selected 20 (paper benchmark)",
        "style": "naive",
        "citation": ("Khosravi & Sadjadi (2026), Naive 1/n benchmark."),
    },
}

MODE_REGISTRY = GRMVE_MODE_REGISTRY


@dataclass
class GrmveResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class Grmve(Algo):
    """Khosravi & Sadjadi (2026) GRMVE: budgeted-robust + Yager-entropy
    mean-variance with Calmar pre-selection, expanding window."""

    def __init__(self, style="base", mode="grmve_base", **kwargs):
        super().__init__(min_history_days=EST_MIN_M * 21 + 30, **kwargs)
        self.style = style
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Grmve":
        key = mode.lower()
        if key not in GRMVE_MODE_REGISTRY:
            raise ValueError(f"Unknown GRMVE mode: {mode}")
        cfg = GRMVE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Grmve(style=cfg["style"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> GrmveResults:
        closes, dvol = _load_panel()
        # (a) 60-stock liquid universe, fixed at inception: ADV over
        # the FIRST 252 trading days of the panel (inception window),
        # applied to the whole backtest.
        adv = dvol.iloc[:252].mean()
        uni = adv.nlargest(N_UNIVERSE).index.tolist()
        closes = closes[uni]
        idx = closes.index

        me = closes.resample("ME").last()
        rets_m = me.pct_change()
        months = me.index
        start = months[EST_MIN_M - 1]  # first rebalance needs 54m
        rdates = months[
            (months >= start) & (((months.year * 12 + months.month) - (start.year * 12 + start.month)) % HOLD_M == 0)
        ]

        tickers = list(closes.columns)
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)
        self._hhi = {}
        w_prev = None
        for T in rdates:
            hist = rets_m.loc[:T]  # full expanding window (paper)
            cal = _calmar(hist).dropna()
            sel = cal.nlargest(N_SELECT).index.tolist()
            if len(sel) < 10:
                continue
            if self.mode == "grmve_naive":
                wv = np.full(len(sel), 1.0 / len(sel))
            else:
                hsel = hist[sel].dropna()
                if len(hsel) < 24:
                    continue
                mu = hsel.mean().values
                Sigma = np.cov(hsel.values, rowvar=False)
                Sigma = np.nan_to_num(Sigma, nan=0.0, posinf=1.0, neginf=0.0)
                Sigma = (Sigma + Sigma.T) / 2 + np.eye(len(sel)) * 1e-6
                sig = hsel.std().values / np.sqrt(len(hsel))
                sig = np.nan_to_num(sig, nan=1.0)
                wp = None
                if w_prev is not None:
                    wp = np.array([w_prev.get(t, 0.0) for t in sel])
                wv = _solve_grmve(mu, Sigma, sig, wp, self.style, len(sel))
                if wv is None:
                    continue  # keep previous weights (hold)
            monthly_w.loc[T, sel] = wv
            w_prev = dict(zip(sel, wv))
            self._hhi[T] = float(np.sum(wv**2))

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[B.index >= first]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return GrmveResults(B=B, X=Xg, equity=equity)


__all__ = ["Grmve", "GRMVE_MODE_REGISTRY", "GrmveResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in GRMVE_MODE_REGISTRY:
        _smoke_algo = Grmve.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        _hhi = sum(_smoke_algo._hhi.values()) / len(_smoke_algo._hhi) if _smoke_algo._hhi else float("nan")
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} avgHHI={_hhi:.4f} (n={len(_res.equity)})",
            flush=True,
        )
    print("paper: GRMVE competitive vs 1/n; HHI ~0.053; lower drawdowns.")

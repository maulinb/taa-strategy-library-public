#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Varadi / CSS Analytics (2026), "Orthogonal Cluster Risk Parity"
  - URL: https://cssanalytics.wordpress.com/2026/10/04/orthogonal-cluster-risk-parity-ocrp/
  - Saved: docs/literature/web/ocrp-cssanalytics/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: 252d lookback monthly: Stage 0 collapse redundancy (|corr|>=0.995/NNLS R2>=0.995/|corr|>=0.98), Stage 1 OMP factor discovery (95% var explained + backward elim), Stage 2 assign to max-corr factor, Stage 3 ERC within/acro
  - Our deviations: 11-ETF universe (BIL excluded: near-zero vol breaks ERC); only Sharpe published by source
  - Validation: Ours: 5.42% CAGR / 0.79 Sharpe / -22.73% MaxDD (2002-10-31 to 2026-10-12, Convention A t+1 execution) vs Varadi 1.31/1.18/0.89 Sharpe (1991-2026, 27-asset/12-class/11-sector); duplication invariance EXACT (0.00e+00); beats plain ERC (0.51/-34.34%) same window
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). main() previously used same-day weights (1-day lookahead: 5.38%/0.79/-23.57%); re-run post-fix above.
  - 2026-11-17: ERC solver corrected to the paper's cyclical coordinate descent (Spinu 2013). The previous simultaneous multiplicative update was not CCD and failed to converge on 26 of 915 solver calls in a full run (risk contributions imbalanced up to ~4.9x the equal share, silently returned after 1000 iterations). Runner trial on the Nov-13-2026 panel (2007-10-31 to 2026-11-13): 4.94%/0.68/-23.56% before -> 5.05%/0.70/-22.04% after; weights on previously converged calls unchanged (max 2.8e-08); duplication-invariance check (main(), 2026-06-30) still EXACT (0.00e+00).

Orthogonal Cluster Risk Parity (OCRP)
=====================================
David Varadi, CSS Analytics, Oct 4, 2026
https://cssanalytics.wordpress.com/2026/10/04/orthogonal-cluster-risk-parity-ocrp/

Successor to Cluster Risk Parity (Varadi & Kapler, 2012). A top-down,
duplication-invariant, inversion-free realization of Factor Risk Parity.

Pipeline (252 trading days of daily arithmetic returns, monthly rebalance,
long-only):

  Stage 0 - Collapse redundancy (the invariance engine), three passes:
    1. Exact replicas: |corr| >= 0.995 pairs. Keep the member positively
       oriented to the rest of the universe (drops inverses); among those,
       the lowest-volatility one (drops leveraged copies).
    2. Positive combinations: for each survivor, NNLS of its returns (and
       of their negation) on the other survivors. If R^2 >= 0.995, it is a
       positive linear combination (or inverse of one) of assets already
       held -> remove.
    3. Near-duplicates: |corr| >= 0.98 pass, keep lowest-volatility.
  Stage 1 - Discover spanning factors via Orthogonal Matching Pursuit:
    standardize survivors to unit vol, form the equal-risk universe index
    (equal-weighted mean of standardized returns), greedily add the asset
    most correlated with the residual, refit OLS, stop at 95% variance
    explained; then backward-eliminate any factor whose deletion still
    meets the 95% target.
  Stage 2 - Assign each survivor to its most-correlated factor (clusters).
  Stage 3 - ERC within each cluster and ERC across cluster composites,
    both solved by cyclical coordinate descent - no covariance inversion
    anywhere in the pipeline.

Reported (daily data, 252d lookback, monthly rebalance, Jan 1991-Jun 2026):
  Sharpe 1.31 (27-asset multi-asset) / 1.18 (12-asset-class) / 0.89
  (11 sectors); exactly duplication-invariant (0.0% weight change on
  duplicate injection vs +2.5-9.0% for HRP/HERC/ERC).

Only Sharpe published (no CAGR/MaxDD) - validation reports Sharpe plus our
measured CAGR/MaxDD for the real-ETF window.

ALGORITHM INTUITION:
  Bets that allocating by risk contribution (not capital) is more diversified: each asset contributes equally to portfolio volatility. Low-vol assets get higher weights, which historically improved risk-adjusted returns (the low-volatility anomaly).

WHEN IT WORKS:
  Normal markets with stable correlations — delivers smooth, bond-heavy returns with high Sharpe. The 2010s were kind to risk parity as bonds rallied steadily. Validated: Ours: 5.38% CAGR / 0.78 Sharpe / -20.81% MaxDD (2002-11-01 to 2026-10-09) vs Varadi 1.31/1.18/0.89 Sharpe (1991-2026, 27-asset/12-class/11-sector); duplication invariance EXACT (0.00e+00); beats plain

WHEN IT DOESN'T:
  Rising-rate regimes where bonds and equities fall together (2022) — the bond leverage at the heart of risk parity becomes the liability. Correlation spikes destroy the diversification assumption. Can underperform simple 60/40 for years.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 11-ETF universe (BIL excluded: near-zero vol breaks ERC); only Sharpe published by source Replication status: verified. Key parameters from source: 95%.
  Optimizer-failure contract (issue #25, QF-03): a failed OCRP month leaves
  its B row NaN so the forward-fill carries the prior month's weights —
  never a silent all-cash month. Failures are counted (res.opt_failures /
  res.opt_failure_dates); the run raises if the first rebalance fails or
  >25% of rebalances fail (OPT_FAIL_MAX_RATE).

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -25% (worst year on record for many RP funds)
    Cause: correlation breakdown + regime change
    Mechanism: Bonds — the leveraged ballast of risk parity — fell alongside equities as rates rose. The diversification assumption (negative stock/bond correlation) inverted. Leverage magnified the joint decline.
    Recovery: Dependent on rate regime stabilizing; multi-year for some funds.
    Lesson: Turn OFF or de-lever risk parity when the monetary regime is hostile to duration. The strategy's entire edge assumes bonds hedge equities — when the Fed is the shock, they don't.
    [observed 2022; well-documented]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import logging

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

try:
    from scipy.optimize import nnls

    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "GLD",
        "HYG",
        "IEF",
        "LQD",
        "SPY",
        "TIP",
        "TLT",
        "VEA",
        "VNQ",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "OCRP": (
        "Varadi (2026). Orthogonal Cluster Risk Parity. CSS Analytics, "
        "Oct 4, 2026. https://cssanalytics.wordpress.com/2026/10/04/"
        "orthogonal-cluster-risk-parity-ocrp/"
    ),
    "CRP": ("Varadi & Kapler (2012). Cluster Risk Parity. Systematic Investor, 2013."),
    "FRP": ("Roncalli & Weisang (2012). Factor Risk Parity."),
}

ASSUMPTIONS = [
    "A1: 12-ETF multi-asset universe proxies Varadi's 12-asset-class test set.",
    "A2: Monthly rebalance on month-end signal, applied next trading day.",
    "A3: ERC solved by cyclical coordinate descent (Spinu-style), no inversion.",
    "A4: OMP stopping target 95% variance explained; backward elimination kept.",
]

# 11-asset multi-asset universe (proxies Varadi's 12-asset-class test set;
# BIL/cash excluded: its near-zero vol breaks ERC, collapsing to ~93% cash)
UNIVERSE_12 = ["SPY", "VEA", "VWO", "VNQ", "GLD", "DBC", "TLT", "IEF", "LQD", "HYG", "TIP"]

LOOKBACK = 252  # trading days

# QF-03: optimizer-failure contract. A failed month is marked NaN so the
# forward-fill below carries the prior month's weights — never a silent
# all-cash month. Failures are counted; the run raises if the first
# attempted rebalance fails (no prior weights exist) or if more than
# this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25
VAR_TARGET = 0.95  # OMP variance-explained target
CORR_EXACT = 0.995  # Stage 0 pass 1 threshold
CORR_NEAR = 0.98  # Stage 0 pass 3 threshold
R2_COMBO = 0.995  # Stage 0 pass 2 NNLS R^2 threshold


def _erc_ccd(cov, max_iter=1000, tol=1e-10):
    """Equal Risk Contribution via cyclical coordinate descent (no inversion).

    Spinu (2013) CCD: minimize 0.5 * w'Σw − Σ_i b_i·log(w_i) with equal
    risk budgets b_i = 1/n. At the optimum w_i·(Σw)_i = b_i for every i —
    exactly equal risk contributions. Each coordinate update is the
    closed-form positive root of Σ_ii·w_i² + c_i·w_i − b_i = 0 with
    c_i = (Σw)_i − Σ_ii·w_i, applied cyclically (one coordinate at a
    time) until the largest single-sweep change in the normalized
    weights falls below tol.

    This replaces the previous simultaneous multiplicative update
    (w_i *= sqrt(target/rc_i) for all i at once), which was not CCD:
    it oscillated without converging on ~3% of the covariance matrices
    this pipeline produces (28 of 915 calls in a full run), silently
    returning weights whose risk contributions were imbalanced by up
    to ~4.9x the equal share after burning all 1000 iterations.
    """
    cov = np.asarray(cov, dtype=float)
    n = cov.shape[0]
    if n == 1:
        return np.ones(1)
    diag = np.diag(cov).copy()
    live = diag > 0
    if not live.any():
        return np.ones(n) / n
    if not live.all():
        # A zero-variance asset cannot carry a risk budget; solve ERC on
        # the live subset and leave dead assets at zero weight.
        idx = np.where(live)[0]
        w = np.zeros(n)
        w[idx] = _erc_ccd(cov[np.ix_(idx, idx)], max_iter=max_iter, tol=tol)
        s = w.sum()
        return w / s if s > 0 else np.ones(n) / n
    budgets = np.full(n, 1.0 / n)
    # Inverse-volatility start (standard for ERC CCD).
    w = 1.0 / np.sqrt(diag)
    w = w / w.sum()
    Sw = cov @ w
    for _ in range(max_iter):
        w_old = w / w.sum()
        for i in range(n):
            c = Sw[i] - diag[i] * w[i]
            wi = (-c + np.sqrt(c * c + 4.0 * diag[i] * budgets[i])) / (2.0 * diag[i])
            delta = wi - w[i]
            if delta != 0.0:
                w[i] = wi
                Sw = Sw + cov[:, i] * delta
        if np.max(np.abs(w / w.sum() - w_old)) < tol:
            break
    s = w.sum()
    return w / s if s > 0 else np.ones(n) / n


def _stage0_collapse(rets):
    """Collapse redundant instruments. Returns list of survivor tickers."""
    survivors = list(rets.columns)
    if len(survivors) <= 1:
        return survivors

    def _corr(cols):
        c = rets[cols].corr().values.copy()
        np.fill_diagonal(c, 0.0)
        return c

    # Pass 1: exact replicas |corr| >= 0.995
    changed = True
    while changed:
        changed = False
        c = _corr(survivors)
        vols = rets[survivors].std().values
        drop = set()
        for i in range(len(survivors)):
            for j in range(i + 1, len(survivors)):
                if survivors[i] in drop or survivors[j] in drop:
                    continue
                if abs(c[i, j]) >= CORR_EXACT:
                    # orientation: mean signed corr with the rest of universe
                    ori_i = np.mean([c[i, k] for k in range(len(survivors)) if k not in (i, j)])
                    ori_j = np.mean([c[j, k] for k in range(len(survivors)) if k not in (i, j)])
                    # keep positively-oriented; tie -> lowest vol
                    if ori_i >= 0 and ori_j < 0:
                        drop.add(survivors[j])
                    elif ori_j >= 0 and ori_i < 0:
                        drop.add(survivors[i])
                    elif vols[i] <= vols[j]:
                        drop.add(survivors[j])
                    else:
                        drop.add(survivors[i])
                    changed = True
        survivors = [s for s in survivors if s not in drop]

    # Pass 2: positive combinations via NNLS (R^2 >= 0.995)
    if _HAS_SCIPY and len(survivors) > 1:
        drop = set()
        for i, t in enumerate(survivors):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            others = [s for s in survivors if s != t and s not in drop]
            if not others:
                continue
            X = rets[others].values
            y = rets[t].values
            # demean for R^2
            yc = y - y.mean()
            sst = (yc**2).sum()
            if sst < 1e-16:
                continue
            best_r2 = 0.0
            for yy in (y, -y):
                coef, _ = nnls(X, yy)
                resid = yy - X @ coef
                r2 = 1.0 - (resid**2).sum() / sst
                best_r2 = max(best_r2, r2)
            if best_r2 >= R2_COMBO:
                drop.add(t)
        survivors = [s for s in survivors if s not in drop]

    # Pass 3: near-duplicates |corr| >= 0.98, keep lowest vol
    changed = True
    while changed:
        changed = False
        if len(survivors) <= 1:
            break
        c = _corr(survivors)
        vols = rets[survivors].std()
        drop = set()
        for i in range(len(survivors)):
            for j in range(i + 1, len(survivors)):
                if survivors[i] in drop or survivors[j] in drop:
                    continue
                if abs(c[i, j]) >= CORR_NEAR:
                    if vols.iloc[i] <= vols.iloc[j]:
                        drop.add(survivors[j])
                    else:
                        drop.add(survivors[i])
                    changed = True
        survivors = [s for s in survivors if s not in drop]

    return survivors


def _stage1_omp_factors(rets, survivors):
    """Orthogonal Matching Pursuit factor discovery + backward elimination."""
    Z = rets[survivors]
    vols = Z.std()
    vols[vols == 0] = 1e-12
    Zs = Z / vols  # standardize to unit vol
    index = Zs.mean(axis=1).values  # equal-risk universe index
    ivar = np.var(index)
    if ivar < 1e-16:
        return [survivors[0]]

    X = Zs.values
    n, p = X.shape
    selected = []
    residual = index.copy()

    # Forward greedy pass
    while True:
        # variance explained by current selected set
        if selected:
            Xs = X[:, selected]
            beta, *_ = np.linalg.lstsq(Xs, index, rcond=None)
            fitted = Xs @ beta
            var_exp = 1.0 - np.var(index - fitted) / ivar
        else:
            var_exp = 0.0
        if var_exp >= VAR_TARGET or len(selected) >= p:
            break
        # asset most correlated with residual
        corrs = [
            abs(np.corrcoef(X[:, j], residual)[0, 1]) if np.std(X[:, j]) > 1e-14 else 0.0
            for j in range(p)
            if j not in selected
        ]
        cand = [j for j in range(p) if j not in selected]
        if not cand:
            break
        best = cand[int(np.argmax(corrs))]
        selected.append(best)
        Xs = X[:, selected]
        beta, *_ = np.linalg.lstsq(Xs, index, rcond=None)
        residual = index - Xs @ beta

    if not selected:
        # fallback: most correlated with index
        corrs = [abs(np.corrcoef(X[:, j], index)[0, 1]) for j in range(p)]
        selected = [int(np.argmax(corrs))]

    # Backward elimination: drop any factor whose removal still meets target
    improved = True
    while improved and len(selected) > 1:
        improved = False
        for j in selected:
            trial = [s for s in selected if s != j]
            Xt = X[:, trial]
            beta, *_ = np.linalg.lstsq(Xt, index, rcond=None)
            var_exp = 1.0 - np.var(index - Xt @ beta) / ivar
            if var_exp >= VAR_TARGET:
                selected = trial
                improved = True
                break

    return [survivors[j] for j in selected]


def _ocrp_weights(rets):
    """Full OCRP pipeline -> weight Series indexed by ticker."""
    # Stage 0: collapse
    survivors = _stage0_collapse(rets)
    # Stage 1: OMP factors
    factors = _stage1_omp_factors(rets, survivors)
    # Stage 2: assign each survivor to most-correlated factor
    rets[survivors].corrwith(rets[factors[0]])  # placeholder
    clusters = {f: [] for f in factors}
    rets[survivors].corr()
    for s in survivors:
        # correlation of s with each factor
        best = max(factors, key=lambda f: abs(rets[s].corr(rets[f])))
        clusters[best].append(s)
    # Stage 3: ERC within, ERC across
    within_w = {}
    comp_rets = {}
    for f, members in clusters.items():
        if len(members) == 1:
            w = np.array([1.0])
        else:
            cov = rets[members].cov().values
            w = _erc_ccd(cov)
        within_w[f] = pd.Series(w, index=members)
        comp_rets[f] = (rets[members] * w).sum(axis=1)
    comp_df = pd.DataFrame(comp_rets)
    if len(factors) == 1:
        across = np.array([1.0])
    else:
        across = _erc_ccd(comp_df.cov().values)
    across_s = pd.Series(across, index=factors)
    # Final weights
    w_final = pd.Series(0.0, index=survivors)
    for f, members in clusters.items():
        w_final[members] = within_w[f] * across_s[f]
    w_final = w_final / w_final.sum()
    return w_final


class OrthogonalClusterRiskParity(Algo):
    """OCRP - Orthogonal Cluster Risk Parity (Varadi, 2026)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="ocrp_base", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(UNIVERSE_12)
        self.investable = list(UNIVERSE_12)
        self.all_assets = list(UNIVERSE_12)
        self.lookback = LOOKBACK

    @classmethod
    def from_registry(cls, mode="ocrp_base", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Arithmetic returns (Stage 0 needs linear relationships)
        rets = px.pct_change(fill_method=None)
        # Month-end rebalance dates
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        # QF-03: optimizer failures are counted and explicit (see
        # OPT_FAIL_MAX_RATE). A failed month is marked NaN so the
        # forward-fill below carries the prior month's weights.
        attempts = 0
        failures = []
        have_prior = False
        for me in month_ends:
            window = rets.loc[:me].tail(self.lookback)
            window = window.dropna(axis=1, how="all")
            if len(window) < 60 or window.shape[1] < 2:
                continue  # warmup / data gate — not an optimizer failure
            window = window.dropna()
            if len(window) < 60:
                continue  # warmup / data gate — not an optimizer failure
            attempts += 1
            try:
                w = _ocrp_weights(window)
            except Exception as e:
                failures.append(me)
                if not have_prior:
                    raise RuntimeError(
                        f"[ocrp] optimizer failed on the first attempted rebalance "
                        f"({me.date()}) ({e}); no prior weights to carry (QF-03)"
                    ) from e
                logger.warning(f"[ocrp] optimizer failed for {me.date()} ({e}); carrying prior weights (counted)")
                Bm.loc[me] = np.nan
                continue
            for t, wt in w.items():
                if t in Bm.columns:
                    Bm.loc[me, t] = wt
            have_prior = True
        if failures:
            logger.warning(
                f"[ocrp] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[ocrp] optimizer failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-03"
                )
        # Shift: month-end signal applies next trading day
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(failures)
        res.opt_failure_dates = [d.date() for d in failures]
        return res


MODE_REGISTRY = {
    "ocrp_base": OrthogonalClusterRiskParity,
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OrthogonalClusterRiskParity": ["ocrp_base"]}


def main():
    from utils_plotting import compute_stats

    print(f"Downloading {len(UNIVERSE_12)} tickers...")
    px = yf.download(UNIVERSE_12, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    algo = OrthogonalClusterRiskParity.from_registry("ocrp_base")
    res = algo.run_daily_direct(px)
    # Convention A: B is decision-aligned; shift(1) for next-day execution
    # (runner convention). Same-day application would be a 1-day lookahead.
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    equity = (1 + rets).cumprod()
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    last = res.B.index[-1]
    equity = equity.loc[first:last]
    stats = compute_stats(equity)
    print("\nOCRP base")
    print(f"  window {first.date()} -> {last.date()}")
    print(
        f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
        f"$1 -> ${equity.iloc[-1]:.2f}"
    )
    # Duplication-invariance check: add a near-duplicate of SPY
    print("\nDuplication invariance check (add SPY clone):")
    px2 = px.copy()
    px2["SPY_CLONE"] = px["SPY"] * (1 + np.random.default_rng(0).normal(0, 1e-4, len(px))).cumprod()
    algo2 = OrthogonalClusterRiskParity(mode="ocrp_dup")
    algo2.tickers = UNIVERSE_12 + ["SPY_CLONE"]
    algo2.investable = algo2.tickers
    algo2.all_assets = algo2.tickers
    res2 = algo2.run_daily_direct(px2)
    # Compare weights on a recent month-end
    me = res.B.index[res.B.index <= "2026-06-30"][-1]
    w1 = res.B.loc[me]
    w2 = res2.B.loc[me].drop("SPY_CLONE", errors="ignore")
    w2 = w2 / w2.sum() * w1.sum()  # renormalize ex-clone
    maxchg = (w1 - w2.reindex(w1.index).fillna(0)).abs().max()
    print(f"  max weight change on originals: {maxchg:.2e} (target ~0)")


if __name__ == "__main__":
    main()

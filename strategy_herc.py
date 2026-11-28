#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Raffinot (2018), "Hierarchical Clustering-Based Asset Allocation / HERC"
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3237540
  - Status: labeled reconstruction
  - What we implemented: Ward on d=sqrt(2*(1-corr)), k via Gap statistic, 1/N within, inverse-variance across, 252d monthly
  - Our deviations: Gap B=10 approximation; paper's numbers not pulled (see researcher note on mixed replication)
  - Validation: Ours: 3.87% CAGR / 0.54 Sharpe / -20.26% MaxDD (2007-11-01 to 2026-10-09)

HERC: Hierarchical Equal Risk Contribution
===========================================
Thomas Raffinot (2018). "Hierarchical Clustering-Based Asset Allocation"
Journal of Portfolio Management 44(2) + "The Hierarchical Equal Risk
Contribution Portfolio" SSRN 3237540.

Pipeline:
  1. Correlation -> distance d = sqrt(2*(1-corr)); Ward hierarchical
     clustering; number of clusters via Tibshirani Gap index.
  2. Within each cluster: 1/N (equal weight).
  3. Across clusters: risk-budget by inverse risk measure, where the
     cluster's risk is measured on its 1/N composite.

Risk measures (modes):
  herc_var  - variance (canonical Raffinot 2018)
  herc_cvar - CVaR / Expected Shortfall at 95% (downside-risk variant)
  herc_cdar - Conditional Drawdown-at-Risk at 95% (drawdown variant)

The CVaR/CDaR extensions swap the inter-cluster risk measure, as
implemented in e.g. the 'canopy' project. Researcher note: independent
replication (Huang, SSRN 3695598, 2020) found HERC Ward dominant among
linkages but unable to consistently beat EW/IVP, and clusters can be
severely imbalanced - validate carefully.

ALGORITHM INTUITION:
  Bets that allocating by risk contribution (not capital) is more diversified: each asset contributes equally to portfolio volatility. Low-vol assets get higher weights, which historically improved risk-adjusted returns (the low-volatility anomaly).

WHEN IT WORKS:
  Normal markets with stable correlations — delivers smooth, bond-heavy returns with high Sharpe. The 2010s were kind to risk parity as bonds rallied steadily. Validated: Ours: 3.87% CAGR / 0.54 Sharpe / -20.26% MaxDD (2007-11-01 to 2026-10-09)

WHEN IT DOESN'T:
  Rising-rate regimes where bonds and equities fall together (2022) — the bond leverage at the heart of risk parity becomes the liability. Correlation spikes destroy the diversification assumption. Can underperform simple 60/40 for years.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Gap B=10 approximation; paper's numbers not pulled (see researcher note on mixed replication) Replication status: labeled reconstruction.
  Optimizer-failure contract (issue #25, QF-03): a failed HERC month leaves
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
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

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
    "HERC": (
        "Raffinot (2018). Hierarchical Clustering-Based Asset Allocation. "
        "JPM 44(2); The Hierarchical Equal Risk Contribution Portfolio. "
        "SSRN 3237540."
    ),
}

ASSUMPTIONS = [
    "A1: Ward linkage on d=sqrt(2*(1-corr)); k via Gap statistic (B=10 refs).",
    "A2: Within-cluster 1/N; across-cluster inverse risk measure.",
    "A3: CVaR/CDaR at 95% on cluster 1/N composite returns.",
    "A4: 11-ETF multi-asset universe; 252d lookback, monthly rebalance.",
]

UNIVERSE = ["SPY", "VEA", "VWO", "VNQ", "GLD", "DBC", "TLT", "IEF", "LQD", "HYG", "TIP"]

LOOKBACK = 252

# QF-03: optimizer-failure contract. A failed month is marked NaN so the
# forward-fill below carries the prior month's weights — never a silent
# all-cash month. Failures are counted; the run raises if the first
# attempted rebalance fails (no prior weights exist) or if more than
# this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25
ALPHA = 0.95  # for CVaR/CDaR


def _gap_statistic_k(dist_cond, k_max=6, B=10, seed=0):
    """Tibshirani Gap statistic to select number of clusters."""
    rng = np.random.default_rng(seed)
    n = int((1 + np.sqrt(1 + 8 * len(dist_cond))) / 2)
    # Observed dispersions
    Z = linkage(dist_cond, method="ward")
    logW = []
    for k in range(1, k_max + 1):
        labels = fcluster(Z, k, criterion="maxclust")
        Wk = 0.0
        D = squareform(dist_cond)
        for lbl in range(1, k + 1):
            idx = np.where(labels == lbl)[0]
            if len(idx) <= 1:
                continue
            sub = D[np.ix_(idx, idx)]
            Wk += sub.sum() / (2 * len(idx))
        logW.append(np.log(Wk + 1e-12))
    # Reference: uniform over bounding box of first 2 PCs is complex;
    # use uniform over distance range as approximation
    logW_ref = np.zeros((B, k_max))
    dmin, dmax = dist_cond.min(), dist_cond.max()
    for b in range(B):
        # Random distance matrix (symmetric, zero diag)
        R = rng.uniform(dmin, dmax, size=(n, n))
        R = (R + R.T) / 2
        np.fill_diagonal(R, 0)
        rc = squareform(R, checks=False)
        Zb = linkage(rc, method="ward")
        for k in range(1, k_max + 1):
            labels = fcluster(Zb, k, criterion="maxclust")
            Wk = 0.0
            for lbl in range(1, k + 1):
                idx = np.where(labels == lbl)[0]
                if len(idx) <= 1:
                    continue
                sub = R[np.ix_(idx, idx)]
                Wk += sub.sum() / (2 * len(idx))
            logW_ref[b, k - 1] = np.log(Wk + 1e-12)
    gap = logW_ref.mean(axis=0) - np.array(logW)
    se = logW_ref.std(axis=0) * np.sqrt(1 + 1 / B)
    # Smallest k with Gap(k) >= Gap(k+1) - se(k+1)
    for k in range(k_max - 1):
        if gap[k] >= gap[k + 1] - se[k + 1]:
            return k + 1
    return k_max


def _cvar(rets, alpha=ALPHA):
    """CVaR (Expected Shortfall) at alpha: mean of worst (1-alpha) returns."""
    r = np.asarray(rets)
    q = np.quantile(r, 1 - alpha)
    tail = r[r <= q]
    return -tail.mean() if len(tail) > 0 else 0.0


def _cdar(rets, alpha=ALPHA):
    """Conditional Drawdown-at-Risk: mean of worst (1-alpha) drawdowns."""
    r = np.asarray(rets)
    cum = (1 + r).cumprod()
    peak = np.maximum.accumulate(cum)
    dd = (cum - peak) / peak
    q = np.quantile(dd, 1 - alpha)
    tail = dd[dd <= q]
    return -tail.mean() if len(tail) > 0 else 0.0


def _herc_weights(rets, risk_measure="var"):
    """HERC: Ward clusters (Gap k), 1/N within, inverse-risk across."""
    tickers = list(rets.columns)
    corr = rets.corr().values
    D = np.sqrt(2 * np.clip(1 - corr, 0, 2))
    np.fill_diagonal(D, 0.0)
    cond = squareform(D, checks=False)
    Z = linkage(cond, method="ward")
    k = _gap_statistic_k(cond, k_max=min(6, len(tickers) - 1))
    k = max(2, min(k, len(tickers) - 1))
    labels = fcluster(Z, k, criterion="maxclust")

    clusters = {}
    for t, lbl in zip(tickers, labels, strict=False):
        clusters.setdefault(lbl, []).append(t)

    # Within: 1/N. Across: inverse risk measure on 1/N composites.
    risks = {}
    for lbl, members in clusters.items():
        comp = rets[members].mean(axis=1)  # 1/N composite
        if risk_measure == "var":
            risks[lbl] = comp.var()
        elif risk_measure == "cvar":
            risks[lbl] = _cvar(comp)
        elif risk_measure == "cdar":
            risks[lbl] = _cdar(comp)
        else:
            risks[lbl] = comp.var()

    inv = np.array([1.0 / max(risks[lbl], 1e-12) for lbl in clusters])
    across = inv / inv.sum()

    w_final = pd.Series(0.0, index=tickers)
    for i, (lbl, members) in enumerate(clusters.items()):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
        w_final[members] = (1.0 / len(members)) * across[i]
    return w_final / w_final.sum()


class HERC(Algo):
    """HERC - Hierarchical Equal Risk Contribution (Raffinot, 2018)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="herc_var", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        if "cvar" in mode:
            self.risk_measure = "cvar"
        elif "cdar" in mode:
            self.risk_measure = "cdar"
        else:
            self.risk_measure = "var"
        self.tickers = list(UNIVERSE)
        self.investable = list(UNIVERSE)
        self.all_assets = list(UNIVERSE)

    @classmethod
    def from_registry(cls, mode="herc_var", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        rets = px.pct_change(fill_method=None)
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        # QF-03: optimizer failures are counted and explicit (see
        # OPT_FAIL_MAX_RATE). A failed month is marked NaN so the
        # forward-fill below carries the prior month's weights.
        attempts = 0
        failures = []
        have_prior = False
        for me in month_ends:
            window = rets.loc[:me].tail(LOOKBACK).dropna()
            if len(window) < 60 or window.shape[1] < 2:
                continue  # warmup / data gate — not an optimizer failure
            attempts += 1
            try:
                w = _herc_weights(window, risk_measure=self.risk_measure)
            except Exception as e:
                failures.append(me)
                if not have_prior:
                    raise RuntimeError(
                        f"[herc] HERC weights failed on the first attempted rebalance "
                        f"({me.date()}) ({e}); no prior weights to carry (QF-03)"
                    ) from e
                logger.warning(f"[herc] HERC weights failed for {me.date()} ({e}); carrying prior weights (counted)")
                Bm.loc[me] = np.nan
                continue
            Bm.loc[me] = w.reindex(Bm.columns).fillna(0.0)
            have_prior = True
        if failures:
            logger.warning(
                f"[herc] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[herc] optimizer failed on {len(failures)}/{attempts} rebalances "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-03"
                )
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(failures)
        res.opt_failure_dates = [d.date() for d in failures]
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Added 2026-10-12 (CRITICAL): the class defined run_daily_direct()
        but no run(), so the base Algo.run() -> weights() -> init_step path
        raised AttributeError in the standard runner.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


MODE_REGISTRY = {
    "herc_var": HERC,  # Canonical Raffinot 2018 (variance)
    "herc_cvar": HERC,  # CVaR(95%) inter-cluster risk measure
    "herc_cdar": HERC,  # CDaR(95%) inter-cluster risk measure
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HERC": ["herc_var", "herc_cvar", "herc_cdar"]}


def main():
    from utils_plotting import compute_stats

    print(f"Downloading {len(UNIVERSE)} tickers...")
    px = yf.download(UNIVERSE, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in ["herc_var", "herc_cvar", "herc_cdar"]:
        algo = HERC.from_registry(mode)
        res = algo.run_daily_direct(px)
        rets = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        print(f"\n{mode}")
        print(f"  window {first.date()} -> {last.date()}")
        print(
            f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )


if __name__ == "__main__":
    main()

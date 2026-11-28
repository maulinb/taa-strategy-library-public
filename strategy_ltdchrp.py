#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Lohre Rother Schafer (2020), "Hierarchical Risk Parity: Accounting for Tail Dependencies"
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3513399
  - Status: labeled reconstruction
  - What we implemented: Ward clustering on lower-tail-dependence-coefficient distance (empirical copula, u=0.10), ERC within/across clusters, 252d lookback monthly
  - Our deviations: Cluster count via maxclust; paper's 6Y window (2012-2017) vs our 2007-2026 incl. GFC
  - Validation: Ours: 4.38% CAGR / 0.59 Sharpe / -22.18% MaxDD (2007-11-01 to 2026-10-09) vs paper -1.29% MaxDD (2012-2017, calm window, factor universe); beats corr-HRP (0.58/-20.15%) on Sharpe

LTDC-HRP: Hierarchical Risk Parity with Tail-Dependence Clustering
==================================================================
Lohre, Rother & Schafer (2020). "Hierarchical Risk Parity: Accounting for
Tail Dependencies in Multi-Asset Multi-Factor Allocations." SSRN 3513399.

Innovation vs Lopez de Prado (2016) HRP: cluster on the LOWER TAIL
DEPENDENCE COEFFICIENT (LTDC) instead of correlation. Ward hierarchical
clustering on the LTDC dissimilarity matrix, then risk-parity allocation
(IVP or ERC) within and across the clusters.

LTDC estimation: empirical copula. For threshold u, LTDC(i,j) measures the
probability that asset j is in its lower-u tail given asset i is in its
lower-u tail, symmetrized. Dissimilarity d = sqrt(2*(1-LTDC)).

Reported (Jan 2012-Dec 2017, multi-asset multi-factor universe):
  H IVP L and H ERC L had the SMALLEST max drawdowns of all strategies
  tested: -1.20% / -1.29% (vs -1.44% MVP, -1.51% IVP). Turnover is the
  known cost. Original HRP net Sharpe 0.94 vs 1.26 for ERC-on-factors;
  correlation-based HRP net Sharpe 0.50/0.55 after turnover.

Only a 6-year window in the paper - our validation is the out-of-sample test.

ALGORITHM INTUITION:
  Bets that allocating by risk contribution (not capital) is more diversified: each asset contributes equally to portfolio volatility. Low-vol assets get higher weights, which historically improved risk-adjusted returns (the low-volatility anomaly).

WHEN IT WORKS:
  Normal markets with stable correlations — delivers smooth, bond-heavy returns with high Sharpe. The 2010s were kind to risk parity as bonds rallied steadily. Validated: Ours: 4.38% CAGR / 0.59 Sharpe / -22.18% MaxDD (2007-11-01 to 2026-10-09) vs paper -1.29% MaxDD (2012-2017, calm window, factor universe); beats corr-HRP (0.58/-20.15%) on Sharpe

WHEN IT DOESN'T:
  Rising-rate regimes where bonds and equities fall together (2022) — the bond leverage at the heart of risk parity becomes the liability. Correlation spikes destroy the diversification assumption. Can underperform simple 60/40 for years.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Cluster count via maxclust; paper's 6Y window (2012-2017) vs our 2007-2026 incl. GFC Replication status: labeled reconstruction.
  Optimizer-failure contract (issue #25, QF-03): a failed HRP month leaves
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
from strategy_ocrp import _erc_ccd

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
    "LTDC-HRP": (
        "Lohre, Rother & Schafer (2020). Hierarchical Risk Parity: "
        "Accounting for Tail Dependencies in Multi-Asset Multi-Factor "
        "Allocations. SSRN 3513399."
    ),
    "HRP": ("Lopez de Prado (2016). Building Diversified Portfolios that Outperform Out-of-Sample. JPM."),
}

ASSUMPTIONS = [
    "A1: LTDC via empirical copula at u=0.10, symmetrized (paper's exact u not stated).",
    "A2: Ward linkage on d=sqrt(2*(1-LTDC)); cluster count via maxclust=min(4, n//2).",
    "A3: H_IVP_L = IVP within/across; H_ERC_L = ERC within/across (paper's Table 1).",
    "A4: 11-ETF multi-asset universe (same as OCRP for comparability).",
    "A5: Monthly rebalance, 252-day lookback.",
]

UNIVERSE = ["SPY", "VEA", "VWO", "VNQ", "GLD", "DBC", "TLT", "IEF", "LQD", "HYG", "TIP"]

LOOKBACK = 252

# QF-03: optimizer-failure contract. A failed month is marked NaN so the
# forward-fill below carries the prior month's weights — never a silent
# all-cash month. Failures are counted; the run raises if the first
# attempted rebalance fails (no prior weights exist) or if more than
# this share of attempted rebalances fail.
OPT_FAIL_MAX_RATE = 0.25
TAIL_U = 0.10
N_CLUSTERS = 4


def _ltdc_matrix(rets, u=TAIL_U):
    """Lower Tail Dependence Coefficient via empirical copula."""
    n = rets.shape[1]
    # Probability integral transform via ranks
    U = rets.rank(axis=0, pct=True).values
    ltdc = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            ui, uj = U[:, i], U[:, j]
            # P(Uj <= u | Ui <= u) and vice versa, symmetrized
            mask_i = ui <= u
            mask_j = uj <= u
            n_i = mask_i.sum()
            n_j = mask_j.sum()
            if n_i == 0 or n_j == 0:
                val = 0.0
            else:
                p_j_given_i = (mask_i & mask_j).sum() / n_i
                p_i_given_j = (mask_i & mask_j).sum() / n_j
                val = 0.5 * (p_j_given_i + p_i_given_j)
            ltdc[i, j] = ltdc[j, i] = np.clip(val, 0, 1)
    return pd.DataFrame(ltdc, index=rets.columns, columns=rets.columns)


def _ward_clusters(ltdc):
    """Ward hierarchical clustering on LTDC dissimilarity. Returns cluster labels."""
    # Dissimilarity: d = sqrt(2*(1-LTDC))
    D = np.sqrt(2 * np.clip(1 - ltdc.values, 0, 2))
    np.fill_diagonal(D, 0.0)
    # Ward needs Euclidean distances; use condensed form
    cond = squareform(D, checks=False)
    Z = linkage(cond, method="ward")
    n = ltdc.shape[0]
    k = min(N_CLUSTERS, max(2, n // 2))
    labels = fcluster(Z, k, criterion="maxclust")
    return labels


def _ivp_weights(cov):
    """Inverse-volatility (inverse-variance) weights."""
    var = np.diag(cov).copy()
    var[var <= 0] = 1e-12
    iv = 1.0 / var
    return iv / iv.sum()


def _ltdc_hrp_weights(rets, alloc="erc"):
    """LTDC-HRP: Ward clusters on LTDC distance, then IVP/ERC within & across."""
    tickers = list(rets.columns)
    ltdc = _ltdc_matrix(rets)
    labels = _ward_clusters(ltdc)
    clusters = {}
    for t, lbl in zip(tickers, labels, strict=False):
        clusters.setdefault(lbl, []).append(t)

    # Within-cluster weights
    within_w = {}
    comp_rets = {}
    for lbl, members in clusters.items():
        cov = rets[members].cov().values
        if alloc == "ivp":
            w = _ivp_weights(cov)
        else:
            w = _erc_ccd(cov) if len(members) > 1 else np.array([1.0])
        within_w[lbl] = pd.Series(w, index=members)
        comp_rets[lbl] = (rets[members] * w).sum(axis=1)

    # Across-cluster weights
    comp_df = pd.DataFrame(comp_rets)
    cov_c = comp_df.cov().values
    if alloc == "ivp":
        across = _ivp_weights(cov_c)
    else:
        across = _erc_ccd(cov_c) if len(clusters) > 1 else np.array([1.0])
    across_s = pd.Series(across, index=list(clusters.keys()))

    # Final weights
    w_final = pd.Series(0.0, index=tickers)
    for lbl, members in clusters.items():
        w_final[members] = within_w[lbl] * across_s[lbl]
    return w_final / w_final.sum()


class LTDCHRP(Algo):
    """LTDC-HRP - Tail-dependence Hierarchical Risk Parity."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="ltdchrp_erc", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.alloc = "erc" if "erc" in mode else "ivp"
        self.tickers = list(UNIVERSE)
        self.investable = list(UNIVERSE)
        self.all_assets = list(UNIVERSE)

    @classmethod
    def from_registry(cls, mode="ltdchrp_erc", **kwargs):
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
                w = _ltdc_hrp_weights(window, alloc=self.alloc)
            except Exception as e:
                failures.append(me)
                if not have_prior:
                    raise RuntimeError(
                        f"[ltdchrp] HRP optimizer failed on the first attempted rebalance "
                        f"({me.date()}) ({e}); no prior weights to carry (QF-03)"
                    ) from e
                logger.warning(
                    f"[ltdchrp] HRP optimizer failed for {me.date()} ({e}); carrying prior weights (counted)"
                )
                Bm.loc[me] = np.nan
                continue
            Bm.loc[me] = w.reindex(Bm.columns).fillna(0.0)
            have_prior = True
        if failures:
            logger.warning(
                f"[ltdchrp] optimizer failed on {len(failures)}/{attempts} rebalances "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[ltdchrp] optimizer failed on {len(failures)}/{attempts} rebalances "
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
    "ltdchrp_erc": LTDCHRP,  # H ERC L: ERC within/across LTDC clusters
    "ltdchrp_ivp": LTDCHRP,  # H IVP L: IVP within/across LTDC clusters
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LTDCHRP": ["ltdchrp_erc", "ltdchrp_ivp"]}


def main():
    from utils_plotting import compute_stats

    print(f"Downloading {len(UNIVERSE)} tickers...")
    px = yf.download(UNIVERSE, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in ["ltdchrp_erc", "ltdchrp_ivp"]:
        algo = LTDCHRP.from_registry(mode)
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

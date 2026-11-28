#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Framework (2026), "Strategy introspection for meta-learners"
  - URL: n/a
  - Status: verified replication
  - What we implemented: Holdings/factors/regimes/concentration; is_defensive()
  - Our deviations: none
  - Validation: Framework, not a strategy

Strategy Introspection Framework
=================================
Allows meta-learners to "understand" each strategy.

A StrategyProfile captures:
- Holdings: what it holds (ETF weights)
- Factor exposures: market beta, value/momentum tilt
- Regime performance: how it does in high/low vol, bull/bear
- Concentration: HHI, effective bets
- Metadata: style, description, inception

Meta-learners use this to reason:
  "Strategy A has 0.9 beta and holds 80% SPY; Strategy B has 0.3 beta
   and holds TLT. In a crash regime, prefer B."

Usage:
  profiler = StrategyProfiler()
  profile = profiler.profile(algo, prices, date)
  print(profile.summary())

ALGORITHM INTUITION:
  N/A — this is infrastructure/analysis tooling, not an investable strategy.

WHEN IT WORKS:
  N/A

WHEN IT DOESN'T:
  N/A

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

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

import numpy as np
import pandas as pd

from trading_calendar import month_end


class StrategyProfile:
    """Complete profile of a strategy for meta-learner reasoning."""

    def __init__(
        self, label, holdings=None, factor_exposures=None, regime_perf=None, concentration=None, metadata=None
    ):
        self.label = label
        self.holdings = holdings if holdings is not None else pd.Series(dtype=float)
        self.factor_exposures = factor_exposures or {}
        self.regime_perf = regime_perf or {}
        self.concentration = concentration or {}
        self.metadata = metadata or {}

    def summary(self):
        """Human-readable summary for reasoning."""
        lines = [f"Strategy: {self.label}"]
        if not self.holdings.empty:
            top = self.holdings.sort_values(ascending=False).head(3)
            lines.append(f"  Holdings: {', '.join(f'{t} {w:.0%}' for t, w in top.items())}")
        if self.factor_exposures:
            beta = self.factor_exposures.get("market_beta", 0)
            lines.append(f"  Market beta: {beta:.2f}")
        if self.regime_perf:
            hv = self.regime_perf.get("high_vol_sharpe", 0)
            lv = self.regime_perf.get("low_vol_sharpe", 0)
            lines.append(f"  High-vol Sharpe: {hv:.2f}, Low-vol Sharpe: {lv:.2f}")
        if self.concentration:
            hhi = self.concentration.get("hhi", 0)
            lines.append(f"  Concentration (HHI): {hhi:.3f}")
        return "\n".join(lines)

    def is_defensive(self):
        """Is this a defensive strategy?"""
        beta = self.factor_exposures.get("market_beta", 1.0)
        hv_sharpe = self.regime_perf.get("high_vol_sharpe", 0)
        return beta < 0.5 or hv_sharpe > 1.0

    def is_aggressive(self):
        """Is this an aggressive strategy?"""
        beta = self.factor_exposures.get("market_beta", 1.0)
        return beta > 0.8

    def overlaps_with(self, other):
        """Holdings overlap with another profile (0-1)."""
        if self.holdings.empty or other.holdings.empty:
            return 0.0
        common = self.holdings.index.intersection(other.holdings.index)
        if len(common) == 0:
            return 0.0
        v1 = self.holdings.reindex(common).fillna(0).values
        v2 = other.holdings.reindex(common).fillna(0).values
        denom = np.linalg.norm(v1) * np.linalg.norm(v2)
        if denom < 1e-12:
            return 0.0
        return np.dot(v1, v2) / denom


class StrategyProfiler:
    """Build profiles for strategies."""

    def profile(self, algo, prices, date=None, benchmark="SPY"):
        """
        Build a complete StrategyProfile.

        Args:
            algo: strategy instance with run_daily_direct
            prices: price DataFrame
            date: as-of date (default: last)
            benchmark: benchmark ticker for beta
        """
        label = getattr(algo, "mode", str(algo))

        try:
            res = algo.run_daily_direct(prices)
        except Exception as e:
            return StrategyProfile(label, metadata={"error": str(e)})

        if date is None:
            date = res.B.index[-1]
        date = pd.Timestamp(date)

        # Holdings
        holdings = self._get_holdings(res, date)

        # Returns for analysis -- mirror the repo runner's execution
        # convention: B[t] is the decision at close t, held from t+1
        # (B.shift(1)). Using unshifted B would credit the signal day's
        # own return (lookahead) for signal-date strategies.
        port_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        monthly = month_end(1 + port_rets, "prod") - 1

        # Factor exposures
        factor_exp = self._factor_exposures(monthly, prices, benchmark)

        # Regime performance
        regime_perf = self._regime_performance(monthly, prices)

        # Concentration
        concentration = self._concentration(holdings)

        # Metadata
        metadata = {
            "style": self._infer_style(algo, holdings),
            "n_months": len(monthly),
        }

        return StrategyProfile(
            label=label,
            holdings=holdings,
            factor_exposures=factor_exp,
            regime_perf=regime_perf,
            concentration=concentration,
            metadata=metadata,
        )

    def _get_holdings(self, res, date):
        hist = res.B
        prev = hist.index[hist.index <= date]
        if len(prev) == 0:
            return pd.Series(dtype=float)
        h = hist.loc[prev[-1]]
        h = h[h > 1e-6]
        if h.sum() > 0:
            h = h / h.sum()
        return h

    def _factor_exposures(self, monthly, prices, benchmark):
        """Compute market beta and other factor exposures."""
        if benchmark not in prices.columns:
            return {}

        # Benchmark monthly returns
        bm_monthly = month_end(prices[benchmark].pct_change(), "apply", lambda x: (1 + x).prod() - 1)

        # Align
        common = monthly.index.intersection(bm_monthly.index)
        if len(common) < 12:
            return {}

        r = monthly.loc[common]
        bm = bm_monthly.loc[common]

        # Beta
        cov = r.cov(bm)
        var_bm = bm.var()
        beta = cov / (var_bm + 1e-12)

        # Alpha (annualized)
        alpha = (r.mean() - beta * bm.mean()) * 12

        # Correlation
        corr = r.corr(bm)

        return {
            "market_beta": beta,
            "alpha_ann": alpha,
            "correlation": corr,
        }

    def _regime_performance(self, monthly, prices):
        """Performance in high vs low vol regimes."""
        if "SPY" not in prices.columns or len(monthly) < 24:
            return {}

        # Vol regime from SPY
        spy_vol = prices["SPY"].pct_change().rolling(63).std() * np.sqrt(252)
        # Monthly vol
        vol_m = month_end(spy_vol.dropna(), "last")

        # Align
        common = monthly.index.intersection(vol_m.index)
        if len(common) < 12:
            return {}

        r = monthly.loc[common]
        v = vol_m.loc[common]
        median_v = v.median()

        high_mask = v > median_v
        low_mask = ~high_mask

        def sharpe(x):
            if len(x) < 3 or x.std() < 1e-12:
                return 0
            return x.mean() / x.std() * np.sqrt(12)

        return {
            "high_vol_sharpe": sharpe(r[high_mask]),
            "low_vol_sharpe": sharpe(r[low_mask]),
            "high_vol_n": high_mask.sum(),
            "low_vol_n": low_mask.sum(),
        }

    def _concentration(self, holdings):
        if holdings.empty:
            return {}
        hhi = (holdings**2).sum()
        return {
            "hhi": hhi,
            "n_positions": (holdings > 0.01).sum(),
            "effective_bets": 1 / hhi if hhi > 0 else 0,
            "max_weight": holdings.max(),
        }

    def _infer_style(self, algo, holdings):
        """Infer strategy style from holdings and mode name."""
        mode = getattr(algo, "mode", "").lower()
        if "bear" in mode or "defensive" in mode:
            return "defensive"
        if "trend" in mode or "momentum" in mode:
            return "trend"
        if "vol" in mode:
            return "vol-managed"

        # From holdings
        if not holdings.empty:
            if holdings.get("BIL", 0) > 0.5:
                return "defensive"
            if holdings.get("SPY", 0) > 0.7:
                return "equity"

        return "unknown"


def demo():
    import yfinance as yf

    from strategy_adaptive import AdaptiveAlgo

    px = yf.download(["SPY", "BIL", "TLT"], start="2015-01-01", auto_adjust=True)["Close"]
    px.columns = px.columns.get_level_values(-1)
    px = px.ffill()

    profiler = StrategyProfiler()

    for mode in ["adapt_lookback", "adapt_volregime"]:
        algo = AdaptiveAlgo.from_registry(mode)
        profile = profiler.profile(algo, px)
        print(profile.summary())
        print(f"  Defensive: {profile.is_defensive()}, Aggressive: {profile.is_aggressive()}")
        print()


if __name__ == "__main__":
    demo()

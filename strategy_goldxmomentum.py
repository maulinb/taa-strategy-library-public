#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Cyril Dujava (Quantpedia) (—), "Cross-Asset Price-Based Regimes for Gold"
  - URL: https://allocatesmartly.com/gold-cross-asset-momentum/
  - Status: verified replication
  - What we implemented: GLD & IEF 12m returns both > 0 → 100% GLD, else 100% cash; monthly.
  - Our deviations: Cash = BIL assumed (source says 'cash' without naming the vehicle).
  - Validation: Ours 6.85%/0.4768/-33.01% (2008-06-02→2026-10-08); Sep2026 ours -6.75% vs Scoreboard -6.80%; YTD2026 ours -3.90% vs Scoreboard -3.90% — exact

Created on Fri Oct  9 05:30:00 2026

@author: maulin

GOLD CROSS-ASSET MOMENTUM — BestFolio September 2026 scoreboard
----------------------------------------------------------------
A simple gold regime strategy from Cyril Dujava (Quantpedia), "Cross-Asset
Price-Based Regimes for Gold", tested on Allocate Smartly. Built on the
well-studied link between gold and Treasury yields.

Rules (FULLY SPECIFIED — no assumptions on the signal):
  At the close on the last trading day of the month, measure the 12-month
  total return of gold (GLD) and 10-year US Treasuries (IEF).
  If BOTH 12-month returns are positive -> 100% GLD for the next month.
  Otherwise -> 100% cash for the next month.

ASSUMPTION: cash = BIL (1-3 month T-Bill ETF). The source says "cash"
  without naming the vehicle; BIL is this codebase's standard cash proxy.

CITATIONS:
  - Cyril Dujava (Quantpedia): "Cross-Asset Price-Based Regimes for Gold".
  - Allocate Smartly: https://allocatesmartly.com/gold-cross-asset-momentum/
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (Gold Cross-Asset (GLD+IEF): -6.8% Sep, -3.9% YTD, +7.1% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - GLD starts Nov 2004, IEF Jul 2002 -> clean window starts late 2005
    (12-month lookback).

ALGORITHM INTUITION:
  A gold/bond-regime rule: if both GLD and IEF have positive 12-month returns, hold 100% gold; otherwise 100% cash. Bets gold's uptrends persist once confirmed by friendly bond conditions.

WHEN IT WORKS:
  Gold bull markets with supportive bond conditions (2008-2011, 2019-2020) — the dual-positive filter keeps the book in gold through the trend.

WHEN IT DOESN'T:
  Gold bear markets (2013-2015) — mostly cash, earning nothing; inflationary shocks where gold and bonds fall together, leaving no qualifying regime.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Cash = BIL assumed (source says 'cash' without naming the vehicle). Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2022: gold -5% to -10%, long bonds -25%+ during equity stress
    Cause: correlation breakdown (inflationary shock)
    Mechanism: Safe-haven status is conditional on the shock being deflationary/demand-driven. In inflationary shocks, real yields rise, punishing both gold and bonds — the historical negative correlation to equities inverts.
    Recovery: When the shock type changes or real yields peak.
    Lesson: Ask 'what kind of crisis?' before relying on safe havens. They hedge deflationary panics, not inflationary ones. 2022 proved the distinction matters.
    [observed 2022]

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
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GOLD CROSS-ASSET MOMENTUM MODE REGISTRY
# ============================================================
GOLDXMOM_MODE_REGISTRY = {
    "goldx_standard": {
        # Per-algorithm ticker roles — the single place to update tickers.
        # Algo logic reads tickers from self.config["tickers"], never literals.
        "tickers": {"gold": "GLD", "bond": "IEF", "cash": "BIL"},
        "label": "Gold Cross-Asset Momentum (GLD+IEF)",
        "lookback_months": 12,
        "citation": ("Dujava (Quantpedia) via Allocate Smartly; 12m GLD & IEF both positive -> GLD, else cash (BIL)"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GoldCrossAssetMomentum": ["goldx_standard"]}


# ============================================================
# GOLD CROSS-ASSET MOMENTUM
# ============================================================
class GoldCrossAssetMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GoldCrossAssetMomentum":
        key = mode.lower()

        if key not in GOLDXMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown GoldX registry mode: {mode}")

        cfg = GOLDXMOM_MODE_REGISTRY[key].copy()

        return GoldCrossAssetMomentum(
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        lookback_months=12,
        mode="goldx_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.gold = tickers["gold"]
        self.bond = tickers["bond"]
        self.cash = tickers["cash"]
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = sorted({self.gold, self.bond, self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.investable:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        assets = [self.gold, self.bond, self.cash]
        prices_m = prices_daily[assets].groupby(prices_daily.index.to_period("M")).tail(1)

        ret_12m = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = ret_12m.loc[date]
            if row[[self.gold, self.bond]].isna().any():
                continue  # pre-start: stays 0, stripped by valid start date
            if (row[self.gold] > 0) and (row[self.bond] > 0):
                B.loc[date, self.gold] = 1.0
            else:
                B.loc[date, self.cash] = 1.0

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B[t] = weights DECIDED at close t (monthly weights
        # indexed by month-end decision date; no lookahead). The runner's
        # B.shift(1) applies the one trading-day execution lag. (2026-10-15
        # #151 fix: removed the inner .shift(1) that baked the lag into the
        # returned B, which caused the runner to double-lag by one extra day.)
        # A decided month holds 0 in every unlisted column; otherwise the
        # ffill below carries last month's weights into it (sum > 1).
        _decided = monthly_weights.notna().any(axis=1)
        monthly_weights = monthly_weights.copy()
        monthly_weights.loc[_decided] = monthly_weights.loc[_decided].fillna(0.0)

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GoldX weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["goldx_standard"]:
        cfg = GOLDXMOM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = GoldCrossAssetMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()

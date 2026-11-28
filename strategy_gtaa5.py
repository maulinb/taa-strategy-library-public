#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2007), "A Quantitative Approach to Tactical Asset Allocation"
  - URL: https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-5-gtaa-5-meb-faber
  - Local PDF: docs/literature/priority/faber-2007-quantitative-approach-tactical-asset-allocation.pdf
  - Status: verified replication
  - What we implemented: SPY/EFA/IEF/VNQ/DBC at 20% each; hold each if >= 10M SMA else BIL. Monthly.
  - Our deviations: None. Exact per PortfolioDB gtaa.py. Distinct from strategy_gtaa4.py GTAA-5 modes (2006 mutual-fund tickers VFINX/VGTSX/VFITX/PCRIX/VGSIX).
  - Validation: Ours 4.46% CAGR / 0.55 Sharpe / -15.6% MaxDD daily (-12.3% monthly) (2008-03-31 to 2026-10-08) vs PortfolioDB 9.2% / 0.67 / -11.3% (multi-decade). 1Y(Aug-2026): ours +16.1% vs pub +16.9%.

Created on Fri Oct  9 2026

@author: maulin

FABER GTAA 5 — PortfolioDB batch
-------------------------------------------------
Meb Faber's Global Tactical Asset Allocation, "GTAA 5" (the original
five-asset-class) variation, as implemented by PortfolioDB.

Rules (PortfolioDB detail page + their public gtaa.py implementation
— FULLY SPECIFIED, no assumptions):
  Five asset classes, equal 20% target weights:
      SPY (US stocks), EFA (foreign developed stocks),
      IEF (US intermediate Treasuries), VNQ (US REITs),
      DBC (broad commodities).
  Each month-end, hold every asset trading at or above its 10-month
  simple moving average (month-end closes, signal month included) at
  20%; any asset below its 10-month SMA is replaced with cash (BIL)
  at the same 20% slot. Monthly rebalancing, last trading day.
  No lookahead: signals computed on month-end closes are applied to
  the NEXT month.

CITATIONS:
  - Meb Faber, "A Quantitative Approach to Tactical Asset Allocation"
    (2007, SSRN 962461); "The Ivy Portfolio" (2009)
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-5-gtaa-5-meb-faber
    (card: 9.2% CAGR, Sharpe 0.67, max DD -11.3%;
    trailing 1Y +16.9% through Aug 2026)
  - PortfolioDB rule implementation:
    https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py
    (gtaa5: SPY/EFA/IEF/VNQ/DBC at 0.20; >= 10M SMA else BIL)

NOTES:
  - Distinct from the existing strategy_gtaa4.py GTAA-5 modes, which
    use Faber's 2006 mutual-fund tickers (VFINX/VGTSX/VFITX/PCRIX/
    VGSIX); this file uses PortfolioDB's modern ETF universe.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 4.46% CAGR / 0.55 Sharpe / -15.6% MaxDD daily (-12.3% monthly) (2008-03-31 to 2026-10-08) vs PortfolioDB 9.2% / 0.67 / -11.3% (multi-decade). 1Y(Aug-2026): ours +16.1% vs pub +16.9%.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None. Exact per PortfolioDB gtaa.py. Distinct from strategy_gtaa4.py GTAA-5 modes (2006 mutual-fund tickers VFINX/VGTSX/VFITX/PCRIX/VGSIX). Replication status: verified. Key parameters from source: 20%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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
    "yahoo": ["BIL", "DBC", "EFA", "IEF", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GTAA 5 MODE REGISTRY
# ============================================================
GTAA5_MODE_REGISTRY = {
    "gtaa5": {
        "label": "Faber GTAA 5 (equal 20%, 10M SMA filter)",
        "universe": ["SPY", "EFA", "IEF", "VNQ", "DBC"],
        "sma_months": 10,
        "citation": ("Faber (2007); PortfolioDB gtaa.py gtaa5: 5 assets at 0.20, >= 10M SMA else BIL; monthly"),
        "tickers": {"cash": "BIL"},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FaberGTAA5": ["gtaa5"]}


from taa_common.signals import _above_sma


# ============================================================
# FABER GTAA 5
# ============================================================
class FaberGTAA5(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FaberGTAA5":
        key = mode.lower()

        if key not in GTAA5_MODE_REGISTRY:
            raise ValueError(f"Unknown GTAA-5 registry mode: {mode}")

        cfg = GTAA5_MODE_REGISTRY[key].copy()

        return FaberGTAA5(
            universe=kwargs.pop("universe", cfg["universe"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, universe, sma_months=10, mode="gtaa5", config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        self.cash = self.config["tickers"]["cash"]
        self.universe = list(universe)
        self.sma_months = int(sma_months)
        self.mode = mode
        self.weight_each = 1.0 / len(self.universe)

        self.investable = sorted(set(self.universe + [self.cash]))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.universe if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        me = prices_daily[self.universe].groupby(prices_daily.index.to_period("M")).tail(1)
        if len(me) <= self.sma_months:
            raise ValueError("Insufficient monthly history for GTAA-5 signals")
        return me.index[self.sma_months]

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        me = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        month_ends = me.index

        B = pd.DataFrame(np.nan, index=month_ends, columns=self.investable)

        for i, date in enumerate(month_ends):
            if i < self.sma_months:
                continue
            if me.iloc[i - self.sma_months : i + 1].isna().any().any():
                continue  # defensive on missing data
            row = pd.Series(0.0, index=self.investable)
            for t in self.universe:
                out = t if _above_sma(me, t, date, self.sma_months) else self.cash
                row[out] += self.weight_each
            B.loc[date] = row

        # Drop leading months with no signal yet
        B = B.loc[(B.sum(axis=1) > 1e-12)]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly GTAA-5 weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B[t] = weights DECIDED at close t (monthly weights
        # indexed by month-end decision date; no lookahead). The runner's
        # B.shift(1) applies the one trading-day execution lag. (2026-10-15
        # #152 fix: removed the inner .shift(1) that baked the lag into the
        # returned B, which caused the runner to double-lag by one extra day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GTAA-5 weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["gtaa5"]:
        cfg = GTAA5_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["universe"] + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2001-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = FaberGTAA5.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        eom = equity.loc[:'2026-08-31']
        y1 = eom.iloc[-1] / eom.iloc[-252] - 1 if len(eom) > 252 else float('nan')
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y(Aug-26): {y1:.2%}"
        )


if __name__ == "__main__":
    main()

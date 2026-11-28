#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2007), "A Quantitative Approach to Tactical Asset Allocation"
  - URL: https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-13-gtaa-13-meb-faber
  - Local PDF: docs/literature/priority/faber-2007-quantitative-approach-tactical-asset-allocation.pdf
  - Status: verified replication
  - What we implemented: 12 assets at fixed weights (VNQ 20%; MTUM/EFA/EEM/DBC/GLD 10%; IWD/IWN/IEF/BWX/LQD/TLT 5%); hold each if >= 10M SMA else BIL. Monthly.
  - Our deviations: None on rules. Naming note: despite GTAA 13 label, PDB uses 12 risky assets + BIL (card table sums to 100.0%); IWM only in AGG 3/6 universe.
  - Validation: Ours 5.39% CAGR / 0.79 Sharpe / -10.2% MaxDD (2014-05-30 to 2026-10-08) vs PortfolioDB 9.39% / 0.69 / -12.5% (47y). 1Y(Aug-2026): ours +16.7% vs pub +17.2%.

Created on Fri Oct  9 2026

@author: maulin

FABER GTAA 13 — PortfolioDB batch
-------------------------------------------------
Meb Faber's Global Tactical Asset Allocation, "GTAA 13" (standard
Global 13) variation, as implemented by PortfolioDB.

Rules (PortfolioDB detail page + their public gtaa.py implementation
— FULLY SPECIFIED, no assumptions):
  A 12-asset universe with FIXED (unequal) target weights:
      VNQ 20%; MTUM, EFA, EEM, DBC, GLD 10% each;
      IWD, IWN, IEF, BWX, LQD, TLT 5% each.
  Each month-end, hold every asset trading at or above its 10-month
  simple moving average (month-end closes, signal month included) at
  its target weight; any asset below its 10-month SMA is replaced with
  cash (BIL) at the same weight. Monthly rebalancing, last trading day.
  No lookahead: signals computed on month-end closes are applied to
  the NEXT month.

CITATIONS:
  - Meb Faber, "A Quantitative Approach to Tactical Asset Allocation"
    (2007, SSRN 962461); "The Ivy Portfolio" (2009); book
    "Global Asset Allocation" (2015)
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-13-gtaa-13-meb-faber
    (card: 9.39% CAGR, Sharpe 0.69, max DD -12.49% over 47 years;
    trailing 1Y +17.2% through Aug 2026; YTD 9.79%)
  - PortfolioDB rule implementation:
    https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py
    (gtaa13: fixed weights above; >= 10M SMA else BIL)

NOTES:
  - Despite the "13" name, PortfolioDB's implementation (and the
    card's average-allocation table, which sums to 100.0%) uses 12
    risky assets + BIL cash. IWM is NOT in this universe (it appears
    only in the AGG 3/6 13-asset universe).
  - MTUM (incepted Jun 2013) is the binding ticker: the backtest starts
    once 10 months of history exist for every asset (~mid-2014).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 5.39% CAGR / 0.79 Sharpe / -10.2% MaxDD (2014-05-30 to 2026-10-08) vs PortfolioDB 9.39% / 0.69 / -12.5% (47y). 1Y(Aug-2026): ours +16.7% vs pub +17.2%.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None on rules. Naming note: despite GTAA 13 label, PDB uses 12 risky assets + BIL (card table sums to 100.0%); IWM only in AGG 3/6 universe. Replication status: verified. Key parameters from source: 20%, 10%, 5%.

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
    "yahoo": [
        "BIL",
        "BWX",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWD",
        "IWN",
        "LQD",
        "MTUM",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GTAA 13 MODE REGISTRY
# ============================================================
GTAA13_MODE_REGISTRY = {
    "gtaa13": {
        "label": "Faber GTAA 13 (fixed weights, 10M SMA filter)",
        "weights": {
            "VNQ": 0.20,
            "MTUM": 0.10,
            "EFA": 0.10,
            "EEM": 0.10,
            "DBC": 0.10,
            "GLD": 0.10,
            "IWD": 0.05,
            "IWN": 0.05,
            "IEF": 0.05,
            "BWX": 0.05,
            "LQD": 0.05,
            "TLT": 0.05,
        },
        # Per-algorithm ticker roles ("cash"); the fixed "weights" mapping
        # stays as-is — it is a ticker->weight universe, not a role.
        "tickers": {"cash": "BIL"},
        "sma_months": 10,
        "citation": ("Faber (2007); PortfolioDB gtaa.py gtaa13: fixed weights, >= 10M SMA else BIL; monthly"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FaberGTAA13": ["gtaa13"]}


from taa_common.signals import _above_sma


# ============================================================
# FABER GTAA 13
# ============================================================
class FaberGTAA13(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FaberGTAA13":
        key = mode.lower()

        if key not in GTAA13_MODE_REGISTRY:
            raise ValueError(f"Unknown GTAA-13 registry mode: {mode}")

        cfg = GTAA13_MODE_REGISTRY[key].copy()

        return FaberGTAA13(
            weights=kwargs.pop("weights", cfg["weights"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, weights, sma_months=10, mode="gtaa13", config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.weights = dict(weights)
        if abs(sum(self.weights.values()) - 1.0) > 1e-9:
            raise ValueError("GTAA-13 target weights must sum to 1.0")
        self.universe = list(self.weights.keys())
        self.cash = tickers["cash"]
        self.sma_months = int(sma_months)
        self.mode = mode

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
            raise ValueError("Insufficient monthly history for GTAA-13 signals")
        return me.index[self.sma_months]

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        me = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        month_ends = me.index

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        for i, date in enumerate(month_ends):
            if i < self.sma_months:
                continue
            row = pd.Series(0.0, index=self.investable)
            for t, w in self.weights.items():
                if me[t].iloc[i - self.sma_months : i + 1].isna().any():
                    out = self.cash  # defensive on missing data
                else:
                    out = t if _above_sma(me, t, date, self.sma_months) else self.cash
                row[out] += w
            B.loc[date] = row

        # Drop leading months with no signal yet
        B = B.loc[(B.sum(axis=1) > 1e-12)]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly GTAA-13 weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = (
            monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        )  # Convention A: B_d[t] holds decision-date weights; the runner applies the single execution lag (2026-10-15, #164)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily GTAA-13 weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["gtaa13"]:
        cfg = GTAA13_MODE_REGISTRY[mode]
        tickers = sorted(set(list(cfg["weights"].keys()) + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2012-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = FaberGTAA13.from_registry(mode)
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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

US CROSS-ASSET MOMENTUM — AllocateSmartly bottom-up batch
------------------------------------------------------------
Pitkäjärvi, Suominen & Vaittinen's cross-asset momentum, as
implemented by AllocateSmartly (long-only, unlevered US version):
stocks and Treasuries time each other. Treasury momentum positively
predicts stock returns; stock momentum negatively predicts Treasury
returns.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  Near the close on the last trading day of month M, measure the
  12-month total return of SPY and IEF in excess of BIL (3M T-bills):
    If excess(SPY) > 0 AND excess(IEF) > 0  -> 100% SPY for month M+1
    If excess(SPY) < 0 AND excess(IEF) > 0  -> 100% IEF for month M+1
    Otherwise                               -> 100% cash (BIL)
  Conditions are mutually exclusive. All orders at the close; hold
  until the close of the following month.

CITATIONS:
  - AllocateSmartly, "Cross-Asset Signals and Time Series Momentum":
    https://allocatesmartly.com/cross-asset-signals-and-time-series-momentum/
    (rules above; backtest from 1954, net of costs; "beat buy & hold
    while reducing the worst drawdowns; low correlation diversifier")
  - Pitkäjärvi, Suominen & Vaittinen, "Cross-Asset Signals and Time
    Series Momentum" (SSRN 2891434).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 12 months of return history exist.
  - Excess = 12m total return minus BIL 12m total return, per spec.

ASSUMPTIONS (flagged):
  - A1: cash = BIL (spec names BIL as the T-bill proxy).
  - A2: real-ticker start ~2008 (BIL inception 2007 + 12m lookback)
    vs AllocateSmartly's 1954 backtest (index data).
SOURCE:
  - Paper/site: Pitkarvi, Suominen & Vaittinen, "Cross-Asset Signals
      and Time Series Momentum"; implemented by AllocateSmartly
      (long-only, unlevered US version)
    - URL: https://allocatesmartly.com/cross-asset-signals-and-time-series-momentum/
    - Status: verified replication
    - What we implemented: 12m total return of SPY and IEF in excess of
      BIL at month-end M: both positive -> 100% SPY; SPY negative & IEF
      positive -> 100% IEF; else 100% BIL; monthly.
    - Our deviations: none material.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Cross-asset lead-lag: Treasury momentum positively predicts stock
    returns; stock momentum negatively predicts Treasury returns.
    Bets bonds sniff out trouble before stocks.

WHEN IT WORKS:
  Flight-to-safety episodes where bonds rally first.

WHEN IT DOESN'T:
  Joint stock/bond drawdowns (2022): both excess returns negative
    -> cash, which is the right call but earns nothing.

PAPER-UNIQUE ITEMS:
  - Mutually exclusive conditions on 12m EXCESS (over BIL)
      returns, not raw returns.
    - AS backtest from 1954 (net of costs); real tickers here start
      much later.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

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
    "yahoo": ["BIL", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# US CROSS-ASSET MOMENTUM MODE REGISTRY
# ============================================================
USCAM_MODE_REGISTRY = {
    "uscam_standard": {
        "tickers": {"stocks": "SPY", "bonds": "IEF", "cash": "BIL"},
        "label": "US Cross-Asset Momentum (standard)",
        "lookback_months": 12,
        "citation": (
            "Pitkarvi et al via AllocateSmartly: 12m excess (vs BIL) "
            "SPY & IEF both >0 -> SPY; SPY<0 & IEF>0 -> IEF; else BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"USCrossAssetMomentum": ["uscam_standard"]}


# ============================================================
# US CROSS-ASSET MOMENTUM
# ============================================================
class USCrossAssetMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "USCrossAssetMomentum":
        key = mode.lower()

        if key not in USCAM_MODE_REGISTRY:
            raise ValueError(f"Unknown USCrossAssetMomentum registry mode: {mode}")

        cfg = USCAM_MODE_REGISTRY[key].copy()

        return USCrossAssetMomentum(
            config=cfg,
            stocks=kwargs.pop("stocks", cfg["tickers"]["stocks"]),
            bonds=kwargs.pop("bonds", cfg["tickers"]["bonds"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        stocks="SPY",
        bonds="IEF",
        cash="BIL",
        lookback_months=12,
        mode="uscam_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=15, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stocks = tickers["stocks"]
        self.bonds = tickers["bonds"]
        self.cash = tickers["cash"]
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.all_assets = [self.stocks, self.bonds, self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_months + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        lb = self.lookback_months
        ret12 = prices_m.pct_change(lb)
        # Excess 12m return vs BIL
        exc_stocks = ret12[self.stocks] - ret12[self.cash]
        exc_bonds = ret12[self.bonds] - ret12[self.cash]

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            es = exc_stocks.loc[date]
            eb = exc_bonds.loc[date]
            if pd.isna(es) or pd.isna(eb):
                # Insufficient history: no position (warmup).
                B.loc[date] = row
                continue
            if es > 0 and eb > 0:
                row[self.stocks] = 1.0
            elif es < 0 and eb > 0:
                row[self.bonds] = 1.0
            else:
                row[self.cash] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly USCrossAssetMomentum weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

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

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily USCrossAssetMomentum weights do not sum to 1.0. First bad date: {bad_dates[0]}"
                )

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

    for mode in ["uscam_standard"]:
        cfg = USCAM_MODE_REGISTRY[mode]
        tickers = sorted({cfg["tickers"]["stocks"], cfg["tickers"]["bonds"], cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2007-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = USCrossAssetMomentum.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()

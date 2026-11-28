#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

US & GLOBAL RISK PARITY TREND-FOLLOWING — AllocateSmartly bottom-up
--------------------------------------------------------------------
From Clare et al., "The Trend is Our Friend: Risk Parity, Momentum
and Trend Following in Global Asset Allocation." Trend-following
decides WHAT to hold; simple 12-month inverse-volatility risk parity
decides HOW MUCH. One of the least volatile strategies tracked.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  US version — universe SPY, IWM, IEF, DBC, VNQ:
    1. At the close on the last trading day of month M, compute
       simple 12-month risk-parity weights: w_i = (1/sigma_i) /
       sum(1/sigma_j), all long (Asness et al., "Leverage Aversion
       and Risk Parity").
    2. Allocate each asset's weight only if it closes above its
       10-month moving average; otherwise that portion goes to cash.
    3. Hold until the final trading day of M+1; rebalance monthly.
  Global version — universe SPY, EFA, EEM, IEF, BWX, DBC, RWO:
    Same rules; SPY, EFA, IEF and BWX get HALF their normal risk
    parity weight (each split ETF represents half its asset class).

CITATIONS:
  - AllocateSmartly, "TAA Strategy Combining Risk Parity & Trend
    Following":
    https://allocatesmartly.com/taa-strategy-combining-risk-parity-trend-following/
    (US: from 1973; Global: from 1989; vol 5.8%, MaxDD -8.6%, UPI
    2.34 vs benchmark -29.5%/10.0%/0.63)
  - Clare, Thomas, Watson & Seaton, "The Trend is Our Friend:
    Risk Parity, Momentum and Trend Following in Global Asset
    Allocation" (SSRN).
  - Asness, Frazzini & Pedersen, "Leverage Aversion and Risk
    Parity" (2012).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - 10-month SMA computed on month-end closes (12 monthly obs per
    year: 10 observations).
  - No weights are emitted before 12 months of history exist.

ASSUMPTIONS (flagged):
  - A1: sigma = 12-month stdev of monthly total returns, annualized.
  - A2: trend signal uses total-return closes; AllocateSmartly
    used cash (non-dividend-adjusted) prices for the equity/RE
    ETFs per the source paper.
  - A3: global half-weight implemented by halving the 1/sigma
    score of SPY/EFA/IEF/BWX before normalization (achieves the
    stated "half of normal risk parity weight").
SOURCE:
  - Paper/site: n/a — original research (risk-parity + trend-filter
      blend built for the library)
    - Status: original research
    - What we implemented: monthly 1/(12m vol) risk-parity weights
      (optional half-weight list), each sleeve held only above its 10m
      SMA; remainder in cash.
    - Our deviations: n/a — our spec.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Risk parity for sizing, trend filter for timing: diversify by
    inverse volatility, but cut any sleeve trading below its 10-month
    average. Bets diversification plus a slow trend gate beats either
    alone.

WHEN IT WORKS:
  Diversified trends; the gate dodges prolonged single-sleeve
    drawdowns.

WHEN IT DOESN'T:
  Correlated drawdowns (all sleeves below SMA -> cash, missing the
    rebound); risk parity can concentrate in low-vol assets that still
    crash.

PAPER-UNIQUE ITEMS:
  - 12m monthly-return vol for RP weights; configurable
      half-weight list.
    - 10m SMA gate per sleeve; sleeve weight 0 (cash) when below.
    - Weights are capped at 1.0 total (never levered).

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
    "yahoo": ["BWX", "DBC", "EEM", "EFA", "IEF", "IWM", "RWO", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RISK PARITY TREND-FOLLOWING MODE REGISTRY
# ============================================================
RISKPARITYTF_MODE_REGISTRY = {
    "riskparitytf_us": {
        "label": "US Risk Parity Trend-Following (Clare)",
        "universe": ["SPY", "IWM", "IEF", "DBC", "VNQ"],
        "half_weight": [],
        "citation": (
            "Clare et al. via AllocateSmartly: monthly 12m inverse-vol "
            "risk parity; hold only if close > 10m SMA, else cash; "
            "SPY/IWM/IEF/DBC/VNQ"
        ),
    },
    "riskparitytf_global": {
        "label": "Global Risk Parity Trend-Following (Clare)",
        "universe": ["SPY", "EFA", "EEM", "IEF", "BWX", "DBC", "RWO"],
        "half_weight": ["SPY", "EFA", "IEF", "BWX"],
        "citation": (
            "Clare et al. via AllocateSmartly (global): same rules, "
            "SPY/EFA/IEF/BWX at half risk-parity weight; "
            "SPY/EFA/EEM/IEF/BWX/DBC/RWO"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RiskParityTrendFollowing": ["riskparitytf_us", "riskparitytf_global"]}


# ============================================================
# RISK PARITY TREND-FOLLOWING
# ============================================================
class RiskParityTrendFollowing(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskParityTrendFollowing":
        key = mode.lower()

        if key not in RISKPARITYTF_MODE_REGISTRY:
            raise ValueError(f"Unknown RiskParityTF registry mode: {mode}")

        cfg = RISKPARITYTF_MODE_REGISTRY[key].copy()

        return RiskParityTrendFollowing(
            universe=kwargs.pop("universe", cfg["universe"]),
            half_weight=kwargs.pop("half_weight", cfg["half_weight"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, universe, half_weight=None, mode="riskparitytf_us", **kwargs):
        super().__init__(min_history_months=13, **kwargs)

        self.universe = list(universe)
        self.half_weight = list(half_weight or [])
        self.mode = mode

        self.all_assets = self.universe
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        # 12 monthly observations for sigma + 10 for SMA + 1 month buffer.
        need_months = 13
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        rets_m = prices_m.pct_change(fill_method=None)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            hist = rets_m.loc[:date].tail(12)
            closes = prices_m.loc[:date].tail(10)
            if len(hist) < 12 or len(closes) < 10:
                # Insufficient history: no position (warmup).
                continue

            sigma = hist.std()
            score = 1.0 / sigma.replace(0, np.nan)
            for a in self.half_weight:
                if a in score.index:
                    score[a] *= 0.5
            w_rp = score / score.sum()

            close = prices_m.loc[date]
            sma10 = closes.mean()
            for a in self.universe:
                if pd.notna(close[a]) and pd.notna(sma10[a]) and close[a] > sma10[a]:
                    B.loc[date, a] = w_rp[a]
                # else: that portion stays in cash (weight 0 here)

        weight_sums = B.sum(axis=1)
        if (weight_sums > 1.0 + 1e-6).any():
            bad = B.index[weight_sums > 1.0 + 1e-6][0]
            raise RuntimeError(f"Monthly RiskParityTF weights exceed 1.0. First bad date: {bad}")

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

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        # Cash portion: nothing to check on sums (remainder is cash).
        daily_sums = B_d.sum(axis=1)
        if (daily_sums > 1.0 + 1e-6).any():
            bad_dates = daily_sums[daily_sums > 1.0 + 1e-6].index
            raise RuntimeError(f"Daily RiskParityTF weights exceed 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["riskparitytf_us", "riskparitytf_global"]:
        cfg = RISKPARITYTF_MODE_REGISTRY[mode]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(cfg["universe"], start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RiskParityTrendFollowing.from_registry(mode)
        res = algo.run(prices)

        invested = res.B.sum(axis=1)
        first_active = invested[invested > 1e-12].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        avg_cash = 1.0 - invested.loc[first_active:].mean()
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
            f"Avg cash: {avg_cash:.1%}"
        )


if __name__ == "__main__":
    main()

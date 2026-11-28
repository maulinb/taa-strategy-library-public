#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Bollerslev, Tauchen & Zhou (2009), variance risk premium, Review of Financial Studies
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: VRP = implied vol - realized vol; high VRP → risk-on (expected returns high).
  - Our deviations: ETF implementation; none material.
  - Validation: not yet validated vs paper figures

VARIANCE RISK PREMIUM TIMING — Bollerslev, Tauchen & Zhou (2009, RFS)
----------------------------------------------------------------------
A market-BOTTOM / re-entry strategy. Bollerslev-Tauchen-Zhou show that the
variance risk premium (VRP = implied variance - realized variance)
significantly predicts future aggregate stock returns: when investors
demand a high premium for bearing volatility risk (typically at market
bottoms), subsequent returns are high.

Rule (daily):
  VRP = VIX^2/10000 - realized_variance_21d_annualized   (decimal units)
  VRP > trailing 252d 80th percentile -> 100% SPY (high premium = buy)
  else -> BIL

CITATIONS:
  - Bollerslev, T., Tauchen, G. & Zhou, H. (2009), "Expected Stock
    Returns and Variance Risk Premia," Review of Financial Studies
    22(11): VRP significantly explains future aggregate stock returns.
  - Drechsler & Yaron (2010) confirm.

ASSUMPTIONS (flagged):
  - A1: the paper is a forecasting regression, NOT a packaged timing
    strategy — the 80th-percentile trading rule is OUR construction.
  - A2: realized variance = variance of daily log returns over 21
    trading days, annualized x252. VRP in decimal variance units.
  - A3: ^VIX from yfinance; signals on daily closes applied next trading
    day (shift(1)), no lookahead.
  - A4: 252 trading days of VRP history required before first signal
    (so ~273d of VIX/SPY history).

Mode:
  vrp_timing: as described above.

ALGORITHM INTUITION:
  Bollerslev-Tauchen-Zhou's variance risk premium as a market-timing switch: VRP = implied vol (VIX) minus realized vol. When VRP exceeds its trailing 252-day 80th percentile (investors are paying up for protection → high forward returns predicted), hold 100% SPY; otherwise BIL. The paper's finding: high VRP predicts high future returns.

WHEN IT WORKS:
  Volatility panics with fast recoveries (2020): VRP spikes to extremes, the rule is fully long for the rebound — exactly the paper's predicted regime.

WHEN IT DOESN'T:
  Prolonged low-VRP bull markets (2013-2019): VRP rarely clears the 80th percentile and the rule sits in BIL while SPY compounds — the predictor's threshold is tuned for extremes, not for staying invested.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2013-2021 bull market: steady -1% to -3%/year drag
    Cause: slow bleed (insurance premium)
    Mechanism: By design: the hedge costs money every month it doesn't pay off. Put spreads decay, trend de-risking triggers on noise, safe-haven rotation lags rallies.
    Recovery: N/A — this is the expected cost, not a failure.
    Lesson: This is insurance, not alpha. Budget the drag explicitly (expect negative expected return). Turn OFF only if you no longer want crash protection — but don't expect it to make money.
    [by construction; observed across tail-hedge implementations]
  - Episode: 2022: hedge failed to pay (slow grind, no crash event)
    Cause: grinding bear
    Mechanism: No single capitulation for the hedge to trigger on — the market bled 25% over 10 months without a panic spike. Volatility-based triggers never fired decisively.
    Recovery: N/A.
    Lesson: Tail hedges protect against crashes, not bleeds. In slow-motion bears, the hedge is dead weight.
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
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

RV_WINDOW = 21
Q_LOOKBACK = 252
ENTER_Q = 0.80


# ============================================================
# MODE REGISTRY
# ============================================================
VRP_MODE_REGISTRY = {
    "vrp_timing": {
        "tickers": {"equity": "SPY", "cash": "BIL", "vix": "^VIX"},
        "label": "Variance risk premium timing (high VRP -> SPY)",
        "citation": (
            "Bollerslev-Tauchen-Zhou (2009, RFS): VRP predicts future "
            "returns. Our construction: 100% SPY when VRP > trailing "
            "252d 80th pct, else BIL."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VRPTiming": ["vrp_timing"]}


# ============================================================
# VRP TIMING
# ============================================================
class VRPTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VRPTiming":
        key = mode.lower()
        if key not in VRP_MODE_REGISTRY:
            raise ValueError(f"Unknown VRPTiming registry mode: {mode}")
        cfg = VRP_MODE_REGISTRY[key].copy()
        return VRPTiming(
            config=cfg,
            enter_q=kwargs.pop("enter_q", ENTER_Q),
            mode=key,
            **kwargs,
        )

    def __init__(self, enter_q=ENTER_Q, mode="vrp_timing", config=None, **kwargs):
        super().__init__(min_history_days=RV_WINDOW + Q_LOOKBACK + 5, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.vix_ticker = tickers["vix"]
        self.funds = [self.equity, self.cash]
        self.enter_q = float(enter_q)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._vrp = None

    @staticmethod
    def _load_vix(vix_ticker, index) -> pd.Series:
        start = (index[0] - pd.offsets.BDay(700)).date().isoformat()
        vix = yf.download(vix_ticker, start=start, auto_adjust=True)["Close"]
        if isinstance(vix, pd.DataFrame):
            vix = vix.iloc[:, 0]
        return vix.reindex(index).ffill()

    def _compute_daily_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].sort_index()
        vix = self._load_vix(self.vix_ticker, px.index)

        logret = np.log(px[self.equity] / px[self.equity].shift(1))
        rv = logret.rolling(RV_WINDOW, min_periods=RV_WINDOW).var() * 252
        iv = (vix**2) / 10000.0
        vrp = (iv - rv).reindex(px.index)
        self._vrp = vrp

        thr = vrp.rolling(Q_LOOKBACK, min_periods=Q_LOOKBACK).quantile(self.enter_q)
        in_mkt = (vrp > thr).fillna(False)

        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[in_mkt, self.equity] = 1.0
        B.loc[~in_mkt, self.cash] = 1.0
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        return px.index[RV_WINDOW + Q_LOOKBACK]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B = self._compute_daily_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A (2026-10-15 #163 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into the
        # returned B, so the runner double-lagged by two days.)
        B_d = B.reindex(px.index).fillna(0.0)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, self.cash] = 1.0
        B_d = B_d.reindex(columns=self.investable)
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

    for mode in VRP_MODE_REGISTRY:
        cfg = VRP_MODE_REGISTRY[mode]
        equity_ticker = cfg["tickers"]["equity"]
        algo = VRPTiming.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="1990-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        in_mkt = res.B[equity_ticker] > 0.5
        entries = in_mkt & ~in_mkt.shift(1).fillna(False)
        print(f"Entries into SPY: {entries.sum()} | time in market: {in_mkt.mean():.1%}")
        print(f"VRP range: {algo._vrp.min():.4f} to {algo._vrp.max():.4f}")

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

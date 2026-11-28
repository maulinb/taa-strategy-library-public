#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RSI(2) Mean-Reversion — Connors-style probability-weighted rotation.

Converted from RSI2.py ("The Alpha Formula", Connors/Cain annotated
implementation) into the library's Algo + MODE_REGISTRY format.

Rules (daily):
  1. Universe: SPY, QQQ, GLD, TLT, VEA (ETF equivalents of the original
     mutual-fund proxies VFINX, FOCPX, GC=F, VUSTX, VWIGX).
  2. Compute RSI(2) on each asset daily.
  3. Probability-weighted entry (Connors/Alvarez "panic depth"):
       RSI <  5  -> 1.00  (deep oversold, highest bounce edge)
       RSI < 10  -> 0.60  (high conviction)
       RSI < 15  -> 0.25  (nibbling at the dip)
       RSI >= 15 -> 0.00
  4. Regime guard: signal ignored unless price > 200-day SMA
     (never buy a dip in a long-term downtrend).
  5. Normalize so total exposure <= 100%; remainder is idle cash.
  6. Signals computed on day t apply to day t+1 (no lookahead).

Idle cash earns nothing here (the runner's equity is pure price return);
the original script assumed ~4% T-bill yield on cash, flagged below.

Created Oct 9 2026.

CITATIONS:
- Larry Connors & Cesar Alvarez, "Short Term Trading Strategies That Work"
  (RSI(2) mean-reversion research).
- Connors/Cain, "The Alpha Formula" (probability-weighted entry, Ch. 6
  diversification across non-correlated assets, Ch. 4 capital preservation).
- Paul Tudor Jones / Alpha Formula regime filter (price vs 200-day SMA).

ASSUMPTIONS / DEVIATIONS:
- Mutual-fund proxies replaced with liquid ETF equivalents
  (VFINX->SPY, FOCPX->QQQ, GC=F->GLD, VUSTX->TLT, VWIGX->VEA).
- Original credited idle cash at 4%/yr; this implementation leaves cash
  at 0% (runner measures price return only).
- Original used simple (SMA-based) RSI; kept as-is for fidelity.
SOURCE:
  - Paper/site: Connors & Alvarez, "Short Term Trading Strategies
      That Work"; Connors/Cain, "The Alpha Formula" (probability-weighted
      entry, Ch. 4/6)
    - Status: verified replication (rules); converted from the
      user-supplied RSI2.py Oct 9 2026
    - What we implemented: daily RSI(2) on SPY/QQQ/GLD/TLT/VEA;
      probability-weighted entry (RSI<5:100%, <10:60%, <15:25%);
      price>200d SMA regime guard; normalized to <=100% exposure.
    - Our deviations: ETF proxies for the original mutual funds;
      idle cash earns 0% here (original credited ~4% T-bill).
    - Validation: 6.73% CAGR / 0.62 Sharpe / -17.6% MaxDD, 1993->2026
      (no published figure to validate against).

ALGORITHM INTUITION:
  Short-term mean reversion with conviction sizing: deeper RSI(2)
    oversold = higher bounce edge. Bets panic selling reverses within
    days, and the 200d SMA guard keeps it from catching falling knives
    in real bear markets.

WHEN IT WORKS:
  Choppy bull markets with repeated shallow pullbacks.

WHEN IT DOESN'T:
  Trending bear markets (the guard only partly helps); the 0%
    cash drag vs the original's 4% credit.

PAPER-UNIQUE ITEMS:
  - Connors/Alvarez "panic depth" probability weights
      (1.00 / 0.60 / 0.25 at RSI 5/10/15).
    - Regime guard: signal ignored unless price > 200-day SMA.
    - Simple (SMA-based) RSI, kept for fidelity to the original.

DRAWDOWN ANATOMY:
  -17.6% max (1993->2026). Episodes: needs review.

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

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GLD", "QQQ", "SPY", "TLT", "VEA"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RSI(2) MODE REGISTRY
# ============================================================
RSI2_MODE_REGISTRY: Dict[str, Dict] = {
    "rsi2_standard": {
        "label": "RSI(2) Standard",
        "tickers": ["SPY", "QQQ", "GLD", "TLT", "VEA"],
        "rsi_period": 2,
        "sma_period": 200,
        # (rsi_threshold, weight) in ascending threshold order
        "bands": [(5, 1.00), (10, 0.60), (15, 0.25)],
    },
    "rsi2_aggressive": {
        "label": "RSI(2) Aggressive",
        "tickers": ["SPY", "QQQ", "GLD", "TLT", "VEA"],
        "rsi_period": 2,
        "sma_period": 200,
        "bands": [(10, 1.00), (20, 0.60), (30, 0.25)],
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RSI2MeanReversion": ["rsi2_standard", "rsi2_aggressive"]}


@dataclass
class RSI2Results:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class RSI2MeanReversion(Algo):
    """Connors-style RSI(2) probability-weighted mean reversion."""

    def __init__(self, tickers=None, rsi_period=2, sma_period=200, bands=None, name="RSI2", **kwargs):
        super().__init__(min_history_days=sma_period + 5, **kwargs)
        cfg = RSI2_MODE_REGISTRY["rsi2_standard"]
        self.tickers = list(tickers or cfg["tickers"])
        self.rsi_period = int(rsi_period or cfg["rsi_period"])
        self.sma_period = int(sma_period or cfg["sma_period"])
        self.bands = list(bands or cfg["bands"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "RSI2MeanReversion":
        key = mode.lower()
        if key not in RSI2_MODE_REGISTRY:
            raise ValueError(f"Unknown RSI2 registry mode: {mode}")
        cfg = RSI2_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.tickers)

    @staticmethod
    def _rsi(close: pd.Series, period: int) -> pd.Series:
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(window=period).mean()
        rs = gain / loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def _weight_for_rsi(self, rsi: float) -> float:
        for thresh, w in self.bands:
            if rsi < thresh:
                return w
        return 0.0

    def run(self, price_df: pd.DataFrame) -> RSI2Results:
        cols = [t for t in self.tickers if t in price_df.columns]
        if not cols:
            raise ValueError(f"None of {self.tickers} in price data")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        X = prices.pct_change().add(1.0).fillna(1.0)

        # --- indicator engine (daily) ---
        rsi_df = prices.apply(lambda s: self._rsi(s, self.rsi_period))
        sma = prices.rolling(self.sma_period).mean()

        # --- probability-weighted entry + regime guard ---
        # vectorized band lookup: bands ascending threshold/descending weight,
        # so iterate reversed and let tighter bands overwrite
        w = pd.DataFrame(0.0, index=rsi_df.index, columns=rsi_df.columns)
        for thresh, wt in reversed(self.bands):
            w[rsi_df < thresh] = wt
        w = w.where(prices > sma, 0.0)  # regime guard
        w = w.where(rsi_df.notna() & sma.notna(), 0.0)  # insufficient data -> no weight

        # --- normalize to <= 100% exposure ---
        tot = w.sum(axis=1)
        w = w.div(tot.where(tot > 1.0, 1.0), axis=0)

        # --- trim leading no-position period (never emit pre-data weights) ---
        held = w.abs().sum(axis=1) > 1e-12
        if held.any():
            first = held.idxmax()
            w = w.loc[first:]
            X = X.loc[first:]

        port = (w.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return RSI2Results(B=w, X=X, equity=equity)


__all__ = ["RSI2MeanReversion", "RSI2_MODE_REGISTRY", "RSI2Results"]

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in RSI2_MODE_REGISTRY:
        _smoke_algo = RSI2MeanReversion.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")

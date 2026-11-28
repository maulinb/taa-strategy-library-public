#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original combination (Oct 2026) — Carlson Defense First + Zweig Breadth Thrust (Zweig 1986)
  - URL: n/a
  - Status: original research
  - What we implemented: Defense First momentum rotation with Zweig breadth-thrust kicker for faster re-entry.
  - Our deviations: n/a - original research (combination of two published systems)
  - Validation: not yet validated

DEFENSE FIRST + ZWEIG THRUST KICKER — momentum defense with breadth-thrust
early-entry override.
-------------------------------------------------------------------------------
Original combination (Oct 2026). Runs Carlson's Defense First exactly, then
overlays the Zweig Breadth Thrust signal: when a thrust fires (10d EMA of
advance ratio from <0.40 to >0.615 within 10d, via the SPY up-day proxy),
override to 100% SPY for the next 63 trading days (~3 months) regardless
of the momentum ranks — catching the early rally that momentum needs
months to recognize.

CITATIONS:
  - Defense First: Carlson (2025, SSRN).
  - Zweig thrust: Zweig (1986); A/D via SPY up-day proxy (strategy_zweig.py A1).
  - The 3-month override is OUR combination spec (labeled).

ASSUMPTIONS (flagged):
  - A1: 63-trading-day override window is our spec (Zweig's own hold is
    11 months; we use 3 months as a "kicker" so Defense First resumes).
  - A2: thrusts computed on daily closes, applied next trading day.
  - A3: if Defense First is already 100% SPY, the override is a no-op.

Mode:
  df_zweig: as described above.

ALGORITHM INTUITION:
  Bets that market internals (advancers vs decliners, new highs/lows, put/call ratios) reveal the health of a rally before price does. Narrow leadership or deteriorating breadth warns of fragile markets.

WHEN IT WORKS:
  Topping processes where breadth deteriorates for weeks before price breaks — late 2007, early 2020. Breadth thrusts (Zweig) reliably mark washout bottoms and strong re-entry points.

WHEN IT DOESN'T:
  Strong narrow rallies (mega-cap led, 2023-2024) where breadth looks 'bad' for months while price keeps rising — persistent false warnings. Sentiment is better at marking extremes than timing the middle.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2023-2024: persistent false warnings during mega-cap rally
    Cause: false signal (narrow leadership)
    Mechanism: Breadth deteriorated for months (few stocks leading) while price kept rising on mega-cap strength. Defensive signals based on breadth missed a 40%+ rally.
    Recovery: N/A — opportunity cost.
    Lesson: Breadth is a topping indicator with a highly variable lead time — it can warn 18 months early. Don't act on breadth alone; require price confirmation.
    [observed 2023-2024]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_episodes.csv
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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from strategy_defensefirst import DefenseFirstExact
from strategy_zweig import EMA_SPAN, thrust_signal

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "GLD", "SPY", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

OVERRIDE_DAYS = 63  # ~3 months


# ============================================================
# MODE REGISTRY
# ============================================================
DFZWEIG_MODE_REGISTRY = {
    "df_zweig": {
        "tickers": {
            "equity": "SPY",  # thrust signal + 100% override target
        },
        "label": "Defense First + Zweig thrust kicker (100% SPY 3m)",
        "citation": (
            "Original combo (Oct 2026): Defense First base; Zweig thrust overrides to 100% SPY for 63 trading days."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefenseFirstZweig": ["df_zweig"]}


# ============================================================
# DEFENSE FIRST + ZWEIG
# ============================================================
class DefenseFirstZweig(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefenseFirstZweig":
        key = mode.lower()
        if key not in DFZWEIG_MODE_REGISTRY:
            raise ValueError(f"Unknown DF-Zweig registry mode: {mode}")
        cfg = DFZWEIG_MODE_REGISTRY[key].copy()
        return DefenseFirstZweig(mode=key, config=cfg, **cfg, **kwargs)

    def __init__(self, mode="df_zweig", config=None, **kwargs):
        super().__init__(min_history_days=400, **kwargs)
        self.config = config if config is not None else {}
        self.equity = self.config["tickers"]["equity"]
        self.mode = mode
        self._base = DefenseFirstExact.from_registry("defensefirst_standard")

    def run(self, S, n_jobs=1, log_progress=True):
        # base Defense First daily weights
        base_res = self._base.run(S)
        B = base_res.B.copy()
        X = base_res.X.copy()

        # Zweig thrust on the equity leg (proxy)
        up = (S[self.equity].pct_change() > 0).astype(float)
        ratio = up.rolling(EMA_SPAN, min_periods=EMA_SPAN).mean()
        ema = ratio.ewm(span=EMA_SPAN, adjust=False).mean()
        thrust = thrust_signal(ema).reindex(B.index).fillna(False)

        # override window: 100% equity for OVERRIDE_DAYS after each thrust
        override = pd.Series(False, index=B.index)
        thrust_dates = thrust[thrust].index
        for d in thrust_dates:
            try:
                i = B.index.get_loc(d)
                j = min(i + OVERRIDE_DAYS, len(B) - 1)
                override.iloc[i : j + 1] = True
            except KeyError:
                continue

        B_out = B.copy()
        if self.equity not in B_out.columns:
            B_out[self.equity] = 0.0
        B_out.loc[override] = 0.0
        B_out.loc[override, self.equity] = 1.0

        res = AlgoResult(X, B_out, initial_wealth=1.0)
        res.mode = self.mode
        self._n_overrides = int(override.sum())
        self._n_thrusts = len(thrust_dates)
        return res


def main():
    from utils_plotting import compute_stats

    for mode in DFZWEIG_MODE_REGISTRY:
        DFZWEIG_MODE_REGISTRY[mode]
        algo = DefenseFirstZweig.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        base = algo._base
        funds = sorted(set(base.defensive_pool) | set(base.config["tickers"].values()))
        prices = yf.download(funds, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        print(f"Thrusts fired: {algo._n_thrusts} | override days: {algo._n_overrides}")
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

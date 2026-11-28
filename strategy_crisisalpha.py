#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CRISIS-PROOF ALPHA PORTFOLIO — "Dynamic Sector Rotation Strategy with
Adaptive Leverage for Crisis-Resilient Alpha" (Aleksandr Melnyk, 2025).

Rules (from the published paper, summarized in own words):
  Module 1 (Dynamic Sector Rotation):
  1. Universe: 10 sector ETFs — XLY, XLP, XLE, XLK, XLV, XLI, XLB, XLU,
     XBI, XRT — plus BIL (cash) and SPY (benchmark).
  2. Rebalance weekly, every Monday: compute each sector's weekly return
     and SPY's weekly return.
  3. Select sectors with: (a) positive weekly return, AND (b) weekly
     return > SPY's weekly return (relative strength).
  4. Each selected ETF gets a fixed 10% weight. Remainder → BIL.
     (If 0 sectors qualify, 100% BIL. If 10 qualify, 100% sectors.)
  Module 2 (Adaptive Leverage, optional):
  5. If SPY > 64-day SMA → apply 2x leverage. If SPY < 64-day SMA → 1x.

Created Oct 11 2026.

CITATIONS:
- Aleksandr Melnyk, "Crisis-Proof Alpha Portfolio: Dynamic Sector
  Rotation Strategy with Adaptive Leverage for Crisis-Resilient Alpha"
  (2025-05-05):
  https://paperswithbacktest.com/api/paper/crisis-proof-alpha-portfolio-dynamic-sector-rotation-strategy-with-adaptive-leverage-for-crisis-resilient-alpha/pdf

ASSUMPTIONS / DEVIATIONS:
- A1: The paper rebalances weekly (Monday). The `crisisalpha_weekly`
  mode implements this faithfully. The `crisisalpha_monthly` mode is a
  library-convention variant (month-end signals) for comparability.
- A2: Module 2 (2x adaptive leverage) is NOT implemented — this library
  does not use leverage. We implement Module 1 (the core rotation)
  only. The paper's Module-1-only numbers are the validation target.
- A3: XBI (biotech) and XRT (retail) are sub-industry ETFs, not GICS
  sectors — included per the paper's specified 10-ETF universe.
- A4: Weekly returns use Friday-to-Friday (or last trading day of week)
  closes; the Monday rebalance applies the prior week's signal.

SOURCE:
  - Paper/site: Aleksandr Melnyk, "Crisis-Proof Alpha Portfolio"
    (2025-05-05), paperswithbacktest.com.
  - Status: community spec (practitioner paper, not peer-reviewed;
    rules are explicit and implementable).
  - What we implemented: Module 1 — 10 sector ETFs, weekly Monday
    rebalance; select if weekly return > 0 AND > SPY; 10% each;
    remainder in BIL.
  - Deviations: Module 2 leverage omitted (A2); monthly variant added
    for library consistency (A1).
  - Validation: Paper claims Module 1: 12.89% CAGR / 1.62 Sharpe /
    -7.59% MaxDD (2010-01-01 → 2025-04-30).

ALGORITHM INTUITION:
  Sectors showing both absolute strength (positive return) and relative
  strength (beating SPY) are attracting real capital inflows. The dual
  filter excludes both laggards (negative return) and false leaders
  (positive but trailing the market). The 10% fixed weight prevents
  concentration; the BIL residual is an automatic de-risking mechanism —
  when few sectors qualify, the portfolio naturally goes defensive.

WHEN IT WORKS:
  Trending markets with clear sector leadership (2013, 2017, 2020-21):
  most sectors qualify, the portfolio rides the winners. Pre-crisis
  slowdowns: tech/high-beta drops out first, defensive sectors (XLU,
  XLP) and BIL take over automatically.

WHEN IT DOESN'T:
  Sharp V-reversals where weekly signals whipsaw (2020 March crash/
  rebound); narrow leadership where only 1-2 sectors qualify, leaving
  80-90% in BIL during a melt-up.

PAPER-UNIQUE ITEMS:
  Dual absolute+relative filter (both must pass, not just ranking);
  fixed 10% per selected ETF (not equal-weight among selected);
  weekly Monday rebalance (not monthly); XBI/XRT in the universe
  (sub-industry ETFs, not GICS sectors); BIL residual as automatic
  risk dial (10-30% normal, up to 100% in crisis).

DRAWDOWN ANATOMY:
  - No measured drawdown episodes recorded for this implementation yet
    [needs review].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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
        "SPY",
        "XBI",
        "XLB",
        "XLE",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
        "XRT",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# CRISIS-PROOF ALPHA MODE REGISTRY
# ============================================================
CRISISALPHA_MODE_REGISTRY = {
    "crisisalpha_weekly": {
        "label": "Crisis-Proof Alpha (weekly, 10% per qualifying sector)",
        "tickers": {
            "benchmark": "SPY",  # relative-strength benchmark
            "cash": "BIL",  # residual parking
        },
        "sectors": ["XLY", "XLP", "XLE", "XLK", "XLV", "XLI", "XLB", "XLU", "XBI", "XRT"],
        "weight_per_sector": 0.10,
        "rebalance": "weekly",
    },
    "crisisalpha_monthly": {
        "label": "Crisis-Proof Alpha (monthly variant, 10% per qualifying sector)",
        "tickers": {
            "benchmark": "SPY",
            "cash": "BIL",
        },
        "sectors": ["XLY", "XLP", "XLE", "XLK", "XLV", "XLI", "XLB", "XLU", "XBI", "XRT"],
        "weight_per_sector": 0.10,
        "rebalance": "monthly",
    },
}

MODE_REGISTRY = CRISISALPHA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CrisisAlpha": ["crisisalpha_weekly", "crisisalpha_monthly"]}


# ============================================================
# CRISIS-PROOF ALPHA
# ============================================================
class CrisisAlpha(Algo):
    """Melnyk (2025) Crisis-Proof Alpha: weekly sector rotation on
    dual absolute+relative strength filter, 10% per qualifier, rest BIL."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CrisisAlpha":
        key = mode.lower()
        if key not in CRISISALPHA_MODE_REGISTRY:
            raise ValueError(f"Unknown CrisisAlpha registry mode: {mode}")
        cfg = CRISISALPHA_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        return CrisisAlpha(
            sectors=kwargs.pop("sectors", cfg["sectors"]),
            weight_per_sector=kwargs.pop("weight_per_sector", cfg["weight_per_sector"]),
            rebalance=kwargs.pop("rebalance", cfg["rebalance"]),
            mode=key,
            name=label,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sectors,
        weight_per_sector=0.10,
        rebalance="weekly",
        mode="crisisalpha_weekly",
        name="CrisisAlpha",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=3, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sectors = list(sectors)
        self.benchmark = tickers["benchmark"]
        self.cash = tickers["cash"]
        self.weight_per_sector = float(weight_per_sector)
        self.rebalance = rebalance
        self.mode = mode
        self.name = name
        self.investable = sorted(set(self.sectors) | {self.benchmark, self.cash})
        self._start_date = None

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # SIGNAL WEIGHTS
    # --------------------------------------------------------
    def _compute_signal_weights(self, prices_daily: pd.DataFrame):
        """Compute target weights at each rebalance date.

        Weekly: group by week (Friday close), compute weekly returns.
        Monthly: group by month-end, compute monthly returns.
        Select sectors with weekly/monthly return > 0 AND > SPY.
        """
        px = prices_daily[self.investable]

        if self.rebalance == "weekly":
            # Friday (or last trading day) closes
            period_prices = px.groupby(px.index.to_period("W")).tail(1).sort_index()
        else:
            period_prices = px.groupby(px.index.to_period("M")).tail(1).sort_index()

        rets = period_prices.pct_change()
        spy_rets = rets[self.benchmark]

        B = pd.DataFrame(0.0, index=period_prices.index, columns=self.investable)

        for date in period_prices.index:
            row = pd.Series(0.0, index=self.investable)
            rrow = rets.loc[date]
            if rrow.isna().any():
                row[self.cash] = 1.0
            else:
                spy_r = spy_rets.loc[date]
                # Dual filter: positive AND beats SPY
                qualifiers = [s for s in self.sectors if rrow[s] > 0 and rrow[s] > spy_r]
                for s in qualifiers:
                    row[s] = self.weight_per_sector
                # Remainder to cash
                row[self.cash] = max(0.0, 1.0 - len(qualifiers) * self.weight_per_sector)
            B.loc[date] = row

        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"CrisisAlpha weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.investable]
        if self.rebalance == "weekly":
            period_prices = px.groupby(px.index.to_period("W")).tail(1).sort_index()
        else:
            period_prices = px.groupby(px.index.to_period("M")).tail(1).sort_index()
        rets = period_prices.pct_change()
        valid = rets.notna().all(axis=1)
        if not valid.any():
            raise ValueError("Insufficient history for CrisisAlpha signals.")
        # period_prices already has a DatetimeIndex (groupby preserves it)
        return period_prices.index[valid][0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        signal_weights = self._compute_signal_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = signal_weights.index.union(px.index).sort_values()
        B_d = signal_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily CrisisAlpha weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["CrisisAlpha", "CRISISALPHA_MODE_REGISTRY", "MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["crisisalpha_weekly", "crisisalpha_monthly"]:
        cfg = CRISISALPHA_MODE_REGISTRY[mode]
        t = cfg["tickers"]
        tickers = sorted(set(cfg["sectors"]) | {t["benchmark"], t["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        prices = prices[prices.index.dayofweek < 5]

        algo = CrisisAlpha.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()

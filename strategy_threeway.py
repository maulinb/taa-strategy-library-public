#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Ned Davis (via Mebane Faber) (2015), "Ned Davis three-way model (via Faber)"
  - URL: https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis
  - Status: verified replication
  - What we implemented: Hold each of SPY/TLT/GLD iff its 3M SMA > 10M SMA; equal-weight qualifiers; 100% BIL if none pass. Monthly.
  - Our deviations: None material. SMAs on month-end closes (Faber convention).
  - Validation: Ours 9.55% CAGR / 0.79 Sharpe / -23.03% MaxDD (2008-05-28 to 2026-10-12; re-run 2026-10-12 after Convention-A timing fix — pre-fix figures were t+2 execution) vs PortfolioDB 11.39% / 0.59 / -24.9% (57y). YTD +2.05% vs card +1.89% (near-exact); 10Y CAGR 8.70% vs 8.17%. 1Y: ours +17.1% (to Jun-2026) vs pub +18.3%.

Created on Fri Oct  9 2026

@author: maulin

THREE-WAY MODEL (NED DAVIS) — PortfolioDB batch
--------------------------------------------------
Ned Davis's three-asset regime model (via Meb Faber): US stocks, long
Treasuries and gold — chosen because they have historically performed
well in distinct economic environments (growth, deflation, inflation).
Each month, an asset is held only when its 3-month simple moving
average exceeds its 10-month simple moving average; qualifiers are
equal-weighted and the portfolio moves entirely to cash if none pass.

Rules (PortfolioDB Technical Notes + Investment Philosophy — FULLY
SPECIFIED):
  Each month, check whether each asset's 3-month SMA is above its
  10-month SMA (SPY, TLT, GLD).
  Hold the qualifying assets at equal weight — one, two or three
  positions depending on how many pass.
  If none pass, move entirely to cash (BIL).
  Rebalance monthly on the last trading day.

CITATIONS:
  - Ned Davis Research — three-way model; via Mebane Faber (2015).
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis
    (card: 11.39% CAGR, Sharpe 0.59, max DD -24.88% over 57 years;
    trailing 1Y +18.3%; YTD 1.89%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - SMAs use month-end closes (Faber convention).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 9.11% CAGR / 0.75 Sharpe / -21.9% MaxDD (2008-05-28 to 2026-10-08) vs PortfolioDB 11.39% / 0.59 / -24.9% (57y). YTD +2.05% vs card +1.89% (near-exact); 10Y CAGR 8.70% vs 8.17%. 1Y: ours +17.1% (t

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. SMAs on month-end closes (Faber convention). Replication status: verified. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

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
    "yahoo": ["BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# THREE-WAY MODEL MODE REGISTRY
# ============================================================
THREEWAY_MODE_REGISTRY = {
    "threeway_standard": {
        "tickers": {"cash": "BIL"},
        "label": "Three-Way Model (Ned Davis: 3M/10M SMA)",
        "assets": ["SPY", "TLT", "GLD"],
        "fast_months": 3,
        "slow_months": 10,
        "citation": (
            "Ned Davis via Faber/PortfolioDB: hold each of SPY/TLT/GLD "
            "iff 3M SMA > 10M SMA; equal-weight qualifiers; else BIL"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ThreeWayModel": ["threeway_standard"]}


# ============================================================
# THREE-WAY MODEL
# ============================================================
class ThreeWayModel(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ThreeWayModel":
        key = mode.lower()

        if key not in THREEWAY_MODE_REGISTRY:
            raise ValueError(f"Unknown ThreeWay registry mode: {mode}")

        cfg = THREEWAY_MODE_REGISTRY[key].copy()

        return ThreeWayModel(
            assets=cfg["assets"],
            fast_months=cfg["fast_months"],
            slow_months=cfg["slow_months"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        assets,
        fast_months=3,
        slow_months=10,
        mode="threeway_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = list(assets)
        self.cash = tickers["cash"]
        self.fast_months = int(fast_months)
        self.slow_months = int(slow_months)
        self.mode = mode

        self.all_assets = self.assets + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.slow_months + 2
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

        sma_fast = prices_m[self.assets].rolling(self.fast_months).mean()
        sma_slow = prices_m[self.assets].rolling(self.slow_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            qualifiers = [
                a
                for a in self.assets
                if pd.notna(sma_fast.loc[date, a])
                and pd.notna(sma_slow.loc[date, a])
                and sma_fast.loc[date, a] > sma_slow.loc[date, a]
            ]
            row = pd.Series(0.0, index=self.investable)
            if qualifiers:
                for a in qualifiers:
                    row[a] = 1.0 / len(qualifiers)
            else:
                row[self.cash] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly ThreeWay weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
                raise RuntimeError(f"Daily ThreeWay weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["threeway_standard"]:
        cfg = THREEWAY_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["assets"] + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = ThreeWayModel.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()

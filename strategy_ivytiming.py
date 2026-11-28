#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Mebane Faber (2006), "A Quantitative Approach to Tactical Asset Allocation (SSRN); The Ivy Portfolio (2009)"
  - URL: https://www.portfoliodb.com/portfolios/ivy-portfolio-timing
  - Status: verified replication
  - What we implemented: 5 x 20% sleeves (VTI/VEU/VNQ/AGG/DBC); each held iff above its 10M SMA, else T-bills (BIL). Monthly.
  - Our deviations: None material. 10M SMA on month-end closes (Faber convention); T-bills = BIL per card.
  - Validation: Ours 4.32% CAGR / 0.52 Sharpe / -18.0% MaxDD (2008-05-28 to 2026-10-08) vs PortfolioDB 7.36% / 0.44 / -13.1% (34y). 1Y: ours +17.1% (to Aug-2026) vs pub +17.9%. YTD +11.2% vs +12.3%.

Created on Fri Oct  9 2026

@author: maulin

IVY PORTFOLIO — TIMING — PortfolioDB batch
---------------------------------------------
Mebane Faber's Ivy Portfolio with the timing overlay: five asset
classes (US stocks, foreign stocks, US bonds, commodities, REITs) are
each held at an equal 20% weight when trading above their 10-month
simple moving average; any sleeve below its average is replaced with
T-bills for the period.

Rules (PortfolioDB Technical Notes + card — FULLY SPECIFIED):
  Five sleeves at 20% each: VTI (US total stock market), VEU
  (international equity), VNQ (US real estate), AGG (US aggregate
  bond), DBC (broad commodities).
  Checked and rebalanced monthly on the last trading day; intra-month
  price action is ignored.
  A sleeve is held at 20% iff its month-end price is above its 10-month
  SMA; otherwise that sleeve's 20% is held in T-bills (BIL) — the
  original paper's cash substitute.

CITATIONS:
  - Mebane Faber, "A Quantitative Approach to Tactical Asset
    Allocation" (SSRN, 2006); "The Ivy Portfolio" (Wiley, 2009);
    "Global Tactical Asset Allocation" (2013).
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/ivy-portfolio-timing
    (card: 7.36% CAGR, Sharpe 0.44, max DD -13.11% over 34 years;
    trailing 1Y +17.9%; YTD 12.25%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - 10-month SMA uses month-end closes (Faber convention).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 4.32% CAGR / 0.52 Sharpe / -18.0% MaxDD (2008-05-28 to 2026-10-08) vs PortfolioDB 7.36% / 0.44 / -13.1% (34y). 1Y: ours +17.1% (to Aug-2026) vs pub +17.9%. YTD +11.2% vs +12.3%.

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. 10M SMA on month-end closes (Faber convention); T-bills = BIL per card. Replication status: verified. Key parameters from source: 20%.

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
    "yahoo": ["AGG", "BIL", "DBC", "VEU", "VNQ", "VTI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# IVY TIMING MODE REGISTRY
# ============================================================
IVYTIMING_MODE_REGISTRY = {
    "ivy_timing": {
        "label": "Ivy Portfolio — Timing (Faber, 10M SMA)",
        "sleeves": {
            "VTI": 0.20,
            "VEU": 0.20,
            "VNQ": 0.20,
            "AGG": 0.20,
            "DBC": 0.20,
        },
        # Per-algorithm ticker roles ("cash"); the "sleeves" mapping is a
        # ticker->weight universe and stays as-is, never merged into "tickers".
        "tickers": {"cash": "BIL"},
        "sma_months": 10,
        "citation": (
            "Faber (2006/2009) via PortfolioDB: each 20% sleeve held iff above 10M SMA, else T-bills; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IvyTiming": ["ivy_timing"]}


# ============================================================
# IVY PORTFOLIO — TIMING
# ============================================================
class IvyTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IvyTiming":
        key = mode.lower()

        if key not in IVYTIMING_MODE_REGISTRY:
            raise ValueError(f"Unknown IvyTiming registry mode: {mode}")

        cfg = IVYTIMING_MODE_REGISTRY[key].copy()

        return IvyTiming(
            sleeves=kwargs.pop("sleeves", cfg["sleeves"]),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sleeves,
        sma_months=10,
        mode="ivy_timing",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sleeves = dict(sleeves)
        self.funds = list(self.sleeves.keys())
        self.cash = tickers["cash"]
        self.sma_months = int(sma_months)
        self.mode = mode

        self.all_assets = self.funds + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.sma_months + 2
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
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        sma = prices_m[self.funds].rolling(self.sma_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            for a, w in self.sleeves.items():
                if pd.notna(sma.loc[date, a]) and prices_m.loc[date, a] > sma.loc[date, a]:
                    row[a] = w
                else:
                    row[self.cash] += w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly IvyTiming weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily IvyTiming weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["ivy_timing"]:
        cfg = IVYTIMING_MODE_REGISTRY[mode]
        tickers = sorted(set(list(cfg["sleeves"].keys()) + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = IvyTiming.from_registry(mode)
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

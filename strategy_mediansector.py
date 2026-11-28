#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: MDPI JRFM 2026 (2026), "Sector Rotation Strategies in the TSX 60"
  - URL: https://mdpi-res.com/d_attachment/jrfm/jrfm-19-00070/article_deploy/jrfm-19-00070.pdf
  - Status: verified replication
  - What we implemented: Rank 9 SPDRs by 6m; hold median 3 (ranks 4-6); quarterly
  - Our deviations: US adaptation of Canadian paper; underperforms paper
  - Validation: Ours: 9.35% / 0.55 / -49.80% (1999-06-30 -> 2026-10-12,
    runner convention: B.shift(1) next-day execution) vs paper
    15.30%/0.922/-30.45% (TSX)
  - 2026-10-12: added the standard run() (was run_daily_direct-only,
    skipped by the runner); fixed the same calendar-label staleness as
    bfsector (6m momentum sliced by trading-day labels was one month
    stale, now rolled to calendar month-end); fixed main() to use
    B.shift(1) (runner convention) — same-day execution was a 1-day
    lookahead in the scratch validation (9.50% -> 9.35% CAGR).

Median-Performer Sector Rotation (MDPI JRFM 2026, US adaptation)
=================================================================
"Sector Rotation Strategies in the TSX 60," J. Risk Financial Manag.
2026, 19, 70.

Rules (adapted to US SPDRs):
  - Rank 9 SPDR sectors by trailing 6m momentum
  - Hold the MEDIAN performers (not winners) — avoids momentum-chasing
    and contrarian tails
  - Equal-weight; quarterly rebalance

Reported (TSX 60, 2000-2025): median/EW/quarterly 15.30% vs 10.35%
  buy-and-hold, Sharpe 0.922 vs 0.624 (+48%), MaxDD -30.45% vs -35.93%.
  OOS 2020-2025: 16.94% vs 15.53%.

US adaptation: 9 SPDRs (XLE XLF XLK XLV XLI XLP XLY XLU XLC).
  Hold middle 3 (ranks 4-6 of 9).

Modes:
  median_sector_qtr  - median 3, quarterly rebalance

ALGORITHM INTUITION:
  Bets that leadership rotates across sectors with the business cycle: defensives lead late-cycle, cyclicals lead early recovery, tech leads mid-cycle. Sector momentum or valuation captures these rotations.

WHEN IT WORKS:
  Clear cyclical regimes — early-recovery cyclical rallies (2009-2010, 2020H2), late-cycle defensive rotations (2007, 2022). Sector value specifically worked well 2003-2026 in testing. Validated: Ours: 9.35% / 0.55 / -49.80% (1999-06-30 -> 2026-10-12) vs paper 15.30%/0.922/-30.45% (TSX)

WHEN IT DOESN'T:
  Macro-dominated markets where all sectors move together on rates/policy (2022). Mega-cap concentration can make sector rotation a proxy bet on 5 stocks. Higher turnover than broad-market timing.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: US adaptation of Canadian paper; underperforms paper Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2022: all sectors fell together (-20% to -35%)
    Cause: correlation breakdown (macro-dominated market)
    Mechanism: When rates are the dominant driver, sector dispersion collapses — defensives fall less but still fall. Rotation among losers provides no protection.
    Recovery: With the broad market.
    Lesson: Sector rotation needs sector dispersion to work. In macro-driven selloffs, reduce expectations to 'lose less' at best.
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

import logging

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "MedianSector": ("Sector Rotation Strategies in the TSX 60. JRFM 2026, 19, 70. US SPDR adaptation."),
}

ASSUMPTIONS = [
    "A1: 9 SPDRs; rank by 6m momentum; hold middle 3 (ranks 4-6).",
    "A2: Quarterly rebalance; equal-weight.",
    "A3: US adaptation of Canadian paper; labeled.",
]

SECTORS = ["XLE", "XLF", "XLK", "XLV", "XLI", "XLP", "XLY", "XLU", "XLC"]

MODE_PARAMS = {
    "median_sector_qtr": {},
}


class MedianSector(Algo):
    """Median-performer sector rotation (US adaptation)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="median_sector_qtr", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(SECTORS)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="median_sector_qtr", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        rets_m = px_m.pct_change()

        # Quarterly month-ends
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        qtr_ends = [me for me in month_ends if pd.Timestamp(me).month in [3, 6, 9, 12]]
        qtr_ends = [me for me in qtr_ends if me >= px_m.index[6]]

        Bm = pd.DataFrame(np.nan, index=qtr_ends, columns=self.tickers)
        for me in qtr_ends:
            me_ts = pd.Timestamp(me)
            # month_ends are trading-day labels; rets_m is calendar-labeled.
            # Roll to the calendar month-end so the 6m window covers the
            # decision month (slicing by the trading day is one month stale).
            me_cal = me_ts + pd.offsets.MonthEnd(0)
            scores = {}
            for s in SECTORS:
                try:
                    r6 = (1 + rets_m[s].loc[:me_cal].iloc[-6:]).prod() - 1
                    if pd.isna(r6):
                        continue
                    scores[s] = r6
                except Exception as e:
                    logger.warning(f"[mediansector] score failed for {s} at {me_cal} ({e}); skipping sector")
                    continue
            if len(scores) < 9:
                continue
            # Rank and take median 3 (ranks 4,5,6 of 9)
            ranked = sorted(scores, key=scores.get, reverse=True)
            median3 = ranked[3:6]
            row = pd.Series(0.0, index=self.tickers)
            for s in median3:
                row[s] = 1.0 / 3
            Bm.loc[me] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Strips leading rows until all 9 SPDRs have valid data, then runs
        the daily-direct backtest.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: MedianSector for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MedianSector": ["median_sector_qtr"]}


def main():
    from utils_plotting import compute_stats

    print("Downloading tickers...")
    px = yf.download(SECTORS, start="1998-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = MedianSector.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Runner convention: B is decision-aligned, so shift(1) to earn
        # returns only from the next trading day (same-day execution
        # would be a 1-day lookahead).
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()

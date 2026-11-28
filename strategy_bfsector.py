#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Both/BestFolio (2026), "GTAA and sector rotation use the same filter"
  - URL: https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice
  - Status: verified replication
  - What we implemented: 8 sectors; score=avg(1/3/6/12m); top-3; 200d filter per winner -> BIL
  - Our deviations: XLU/XLP inception 1998 constrains start
  - Validation: Ours: 8.39% / 0.58 / -33.69% (1999-12-31 -> 2026-10-09)
    vs paper 10.1%/0.78/-34.5% (1986-2026)
  - 2026-10-12 fix: the 1/3/6/12m momentum sliced calendar-labeled rets_m
    by trading-day month-end labels -> one month stale; labels now rolled
    to calendar month-end. Also added the standard run() (was
    run_daily_direct-only, skipped by the runner). NOTE: the concurrent
    C2/C3 workstream removed the inner .shift(1) from the daily weight
    expansion (single 1-day lag via the runner's shift instead of a
    double lag); validation numbers above reflect the combined code.

BestFolio Multi-Horizon Sector Rotation
========================================
Source: BestFolio blog, "GTAA and sector rotation use the same filter
for different bets."
https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice

Rules:
  - Universe: 8 US equity sectors (SPDRs)
  - Score = average of 1m/3m/6m/12m total returns
  - Hold top 3 at 33.33% each
  - 200-day MA filter per winner: a winner below its 200d trend sends
    its slot to BIL (0-3 sectors held)
  - Monthly rebalance

Reported: 10.1% CAGR / 0.78 Sharpe / -34.5% MaxDD, Feb 1986 - Aug 2026.

Distinct from library's Faber 3m-only versions (multi-horizon average
is a different signal).

Modes:
  bf_sector_multi     - top-3, multi-horizon score, 200d filter -> BIL
  bf_sector_multi_nofltr - top-3, no trend filter (always 3 held)

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours: 8.39% / 0.58 / -33.69% (2000-2026) vs paper 10.1%/0.78/-34.5% (1986-2026)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: XLU/XLP inception 1998 constrains start Replication status: verified.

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
    "yahoo": ["BIL", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "BFSector": (
        "BestFolio. GTAA and sector rotation use the same filter "
        "for different bets. https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice"
    ),
}

ASSUMPTIONS = [
    "A1: 8 SPDR sectors: XLE XLF XLK XLV XLI XLP XLY XLU.",
    "A2: Score = mean(1m, 3m, 6m, 12m total returns).",
    "A3: 200d MA on daily closes; winner below -> BIL for that slot.",
]

SECTORS = ["XLE", "XLF", "XLK", "XLV", "XLI", "XLP", "XLY", "XLU"]

MODE_PARAMS = {
    "bf_sector_multi": {"tickers": {"cash": "BIL"}, "use_filter": True},
    "bf_sector_multi_nofltr": {"tickers": {"cash": "BIL"}, "use_filter": False},
}


class BFSectorRotation(Algo):
    """BestFolio multi-horizon sector rotation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="bf_sector_multi", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.use_filter = MODE_PARAMS[mode]["use_filter"]
        self.cash = self.config["tickers"]["cash"]
        self.tickers = SECTORS + [self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="bf_sector_multi", **kwargs):
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown bfsector mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Monthly closes
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        rets_m = px_m.pct_change()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        month_ends = month_ends[month_ends >= px_m.index[12]]  # need 12m

        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.tickers)

        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # month_ends are trading-day labels; rets_m is calendar-labeled.
            # Roll to the calendar month-end so the 1/3/6/12m windows cover
            # the decision month (slicing by the trading day is one month
            # stale).
            me_cal = me_ts + pd.offsets.MonthEnd(0)
            # Multi-horizon score
            scores = {}
            for s in SECTORS:
                try:
                    r1 = rets_m[s].loc[:me_cal].iloc[-1]
                    r3 = (1 + rets_m[s].loc[:me_cal].iloc[-3:]).prod() - 1
                    r6 = (1 + rets_m[s].loc[:me_cal].iloc[-6:]).prod() - 1
                    r12 = (1 + rets_m[s].loc[:me_cal].iloc[-12:]).prod() - 1
                    if any(pd.isna([r1, r3, r6, r12])):
                        continue
                    scores[s] = np.mean([r1, r3, r6, r12])
                except Exception as e:
                    logger.warning(f"[bfsector] score failed for {s} at {me_cal} ({e}); skipping sector")
                    continue
            if len(scores) < 3:
                continue
            # Top 3
            top3 = sorted(scores, key=scores.get, reverse=True)[:3]

            row = pd.Series(0.0, index=self.tickers)
            n_held = 0
            for s in top3:
                if self.use_filter:
                    # 200d MA filter
                    hist = px[s].loc[:me_ts].tail(200)
                    if len(hist) < 200:
                        continue
                    ma200 = hist.mean()
                    curr = px[s].loc[me_ts] if me_ts in px.index else hist.iloc[-1]
                    if curr < ma200:
                        # Below trend -> BIL for this slot
                        row[self.cash] += 1.0 / 3
                        continue
                row[s] = 1.0 / 3
                n_held += 1
            # If filter knocked out all, row is all BIL (or zeros -> NaN handling)
            if row.sum() == 0:
                row[self.cash] = 1.0
            Bm.loc[me] = row

        # Forward-fill (NaN init like EEY fix)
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

        Strips leading rows until all 8 sectors + BIL have valid data,
        then runs the daily-direct backtest.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: BFSectorRotation for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BFSectorRotation": ["bf_sector_multi", "bf_sector_multi_nofltr"]}


def main():
    from utils_plotting import compute_stats

    tickers = SECTORS + [MODE_PARAMS["bf_sector_multi"]["tickers"]["cash"]]
    print("Downloading tickers...")
    px = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = BFSectorRotation.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:22s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()

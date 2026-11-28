#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dikhit 2026 (2026), "Informational Role of Most Recent Month (SSRN 6009657)"
  - URL: https://ssrn.com/abstract=6009657
  - Status: labeled reconstruction
  - What we implemented: 9 SPDRs; 12-1 momentum (skip recent); top-3 EW
  - Our deviations: SPDR adapt of FF48; paper is informational not horse-race
  - Validation (re-measured 2026-10-12 after two fixes: (1) main() now
    applies the runner's shift(1) — the old main() had 1-day lookahead;
    (2) the formation window now slices rets_m by the signal month's
    calendar month-end label — previously, weekend month-ends silently
    excluded the signal month's return, making 12-0 compute 12-1 and 12-1
    compute 12-2 on ~30% of months. Corrected Convention-A figures,
    yfinance data):
    dikhit_12_1 10.12%/0.55/-44.58% (2000-01-31->2026-10-12);
    dikhit_12_0 10.08%/0.56/-41.35% (1999-12-31->2026-10-12).
    Pre-fix readings on the same window: 12-1 9.77%/0.53/-44.58%,
    12-0 9.71%/0.54/-43.65%.
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above reflect the corrected code.

Dikhit (2026) 12-0 vs 12-1 Industry Momentum
=============================================
"The Informational Role of the Most Recent Month in Industry-Level
Momentum Strategies." SSRN 6009657 (Jan 2026).

Tests Fama-French 48 industry portfolios, 1975-2024:
  - Standard 12-1 momentum (skip most recent month)
  - 12-0 momentum (INCLUDE the most recent month)
  - Long-only, conditioning on prior-month returns and volatility

Key question: does including month t (the most recent) add information
beyond the standard 12-2..12 formation?

Implementation: SPDR sectors (not FF48 — labeled adaptation).
  - Score = 12m total return including (12-0) or excluding (12-1) the
    most recent month
  - Hold top 3 equal-weight, monthly rebalance

Modes:
  dikhit_12_1  - standard (skip recent month)
  dikhit_12_0  - include recent month

Note: Paper is an informational-role study, not a strategy horse race.
We implement both formations as a clean comparison.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated (2026-10-12, Convention A): 12-1 10.12%/0.55/-44.58%, 12-0 10.08%/0.56/-41.35% (2000->2026-10-12) — the recent month adds ~nothing, consistent with the paper's informational framing.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: SPDR adapt of FF48; paper is informational not horse-race Replication status: labeled reconstruction.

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
    "yahoo": ["XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "Dikhit": (
        "Dikhit (2026). The Informational Role of the Most Recent "
        "Month in Industry-Level Momentum Strategies. SSRN 6009657."
    ),
}

ASSUMPTIONS = [
    "A1: 9 SPDR sectors (not FF48 industries; labeled adaptation).",
    "A2: 12-1 = months t-12..t-1; 12-0 = months t-11..t (or t-12..t).",
    "A3: Top-3 equal-weight, monthly rebalance.",
]

SECTORS = ["XLE", "XLF", "XLK", "XLV", "XLI", "XLP", "XLY", "XLU", "XLC"]

MODE_PARAMS = {
    "dikhit_12_1": {"include_recent": False},
    "dikhit_12_0": {"include_recent": True},
}


class DikhitMomentum(Algo):
    """Dikhit (2026) 12-0 vs 12-1 sector momentum."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dikhit_12_1", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.include_recent = MODE_PARAMS[mode]["include_recent"]
        self.tickers = list(SECTORS)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="dikhit_12_1", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        rets_m = px_m.pct_change()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        month_ends = month_ends[month_ends >= px_m.index[12]]

        Bm = pd.DataFrame(np.nan, index=month_ends, columns=self.tickers)
        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # Signal month's calendar month-end label. rets_m is indexed by
            # calendar month-end (resample("ME")); slicing it by the raw
            # last-trading-day timestamp would EXCLUDE the signal month's
            # return whenever month-end falls on a weekend (~30% of months),
            # silently shifting the formation window one month stale
            # (12-0 became 12-1, 12-1 became 12-2). Fixed 2026-10-12.
            me_label = me_ts + pd.offsets.MonthEnd(0)
            scores = {}
            for s in SECTORS:
                try:
                    hist = rets_m[s].loc[:me_label]
                    if self.include_recent:
                        # 12-0: months t-11..t (12 months including most recent)
                        window = hist.iloc[-12:]
                    else:
                        # 12-1: months t-12..t-1 (skip most recent)
                        window = hist.iloc[-13:-1]
                    if len(window) < 12 or window.isna().any():
                        continue
                    scores[s] = (1 + window).prod() - 1
                except Exception as e:
                    logger.warning(f"[dikhit] score failed for {s} ({e}); skipping ticker")
                    continue
            if len(scores) < 3:
                continue
            top3 = sorted(scores, key=scores.get, reverse=True)[:3]
            row = pd.Series(0.0, index=self.tickers)
            for s in top3:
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


MODE_REGISTRY = {k: DikhitMomentum for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DikhitMomentum": ["dikhit_12_1", "dikhit_12_0"]}


def main():
    from utils_plotting import compute_stats

    print("Downloading tickers...")
    px = yf.download(SECTORS, start="1998-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = DikhitMomentum.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # shift(1) applies the one-day execution lag here. (Omitting the
        # shift would let month-end signals earn the signal day's own
        # return = 1-day lookahead; fixed 2026-10-12.)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:14s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()

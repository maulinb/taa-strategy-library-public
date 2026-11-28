#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: AllocateSmartly/Dow (2024), "Beware strategies that fall down on good data"
  - URL: https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/
  - Status: verified replication
  - What we implemented: Weekly: XLU if 4w XLU > 4w SPY else SPY
  - Our deviations: French 13.4% not tradeable; XLU/SPY weaker
  - Validation: Ours: 7.45% / 0.40 / -50.48% vs SPY 8.59%/0.45/-55.19%
    (re-run 2026-10-12 after Convention A timing fix; main() previously
    reported t+0 same-day execution, 13.48%/0.73/-45.20% — inflated)

Utilities 4-Week Relative Strength (Dow-award paper via AllocateSmartly)
=========================================================================
AllocateSmartly replication of Charles H. Dow award paper:
https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/

Rules:
  - Weekly; at Friday close:
  - If 4-week XLU return > 4-week market (SPY) return: long XLU
  - Else: long SPY
  - Defensive risk-on/risk-off switch

Reported: 13.4% annualized vs 9.9% market on French data (1926+).
  XLU/SPY tradeable version also tested (weaker — labeled).

Modes:
  util_rs_weekly  - XLU vs SPY, 4-week RS, weekly

Note: Weekly cadence differs from library's monthly strategies.

ALGORITHM INTUITION:
  Bets that leadership rotates across sectors with the business cycle: defensives lead late-cycle, cyclicals lead early recovery, tech leads mid-cycle. Sector momentum or valuation captures these rotations.

WHEN IT WORKS:
  Clear cyclical regimes — early-recovery cyclical rallies (2009-2010, 2020H2), late-cycle defensive rotations (2007, 2022). Sector value specifically worked well 2003-2026 in testing. Validated: Ours: 7.50% / 0.41 / -50.48% vs SPY 8.63%/0.45/-55.19%

WHEN IT DOESN'T:
  Macro-dominated markets where all sectors move together on rates/policy (2022). Mega-cap concentration can make sector rotation a proxy bet on 5 stocks. Higher turnover than broad-market timing.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: French 13.4% not tradeable; XLU/SPY weaker Replication status: verified.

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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "XLU"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "UtilRS": (
        "AllocateSmartly replication of Dow-award paper. "
        "https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/"
    ),
}

ASSUMPTIONS = [
    "A1: XLU vs SPY; 4-week total return comparison.",
    "A2: Weekly rebalance at Friday close; signal applies next week.",
    "A3: French-data 13.4% not tradeable; XLU/SPY version is honest.",
]

UTIL = "XLU"
MKT = "SPY"

MODE_PARAMS = {
    "util_rs_weekly": {},
}


class UtilRSWeekly(Algo):
    """Utilities 4-week relative strength weekly switch."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="util_rs_weekly", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = [UTIL, MKT]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="util_rs_weekly", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Weekly (Friday) closes
        px_w = px.resample("W-FRI").last()
        # Relabel to the actual last trading day of each week: a "W-FRI"
        # label on a holiday week sits on Thursday's observation, which
        # would delay the signal by a day. Signal dates must be trading days.
        _wk = px.groupby(px.index.to_period("W")).tail(1).index
        _wk_by_p = pd.Series(_wk.values, index=_wk.to_period("W"))
        px_w.index = pd.DatetimeIndex(
            [_wk_by_p.get(p, d) for d, p in zip(px_w.index, px_w.index.to_period("W"), strict=True)]
        )

        # 4-week returns (prior dead line removed Oct 2026: r4_util was
        # computed then immediately overwritten)
        r4_util = px_w[UTIL].pct_change(4)
        r4_mkt = px_w[MKT].pct_change(4)

        # Signal: XLU 4w > SPY 4w -> hold XLU, else SPY
        sig = (r4_util > r4_mkt).fillna(False)

        Bw = pd.DataFrame(0.0, index=px_w.index, columns=self.tickers)
        Bw.loc[sig, UTIL] = 1.0
        Bw.loc[~sig, MKT] = 1.0
        # First 4 weeks have NaN signal; default to SPY
        Bw.iloc[:4] = 0.0
        Bw.iloc[:4, Bw.columns.get_loc(MKT)] = 1.0

        # Forward-fill to daily (B_d[t] = decision at t; the runner's
        # B.shift(1) applies the one-day execution lag).
        combined = Bw.index.union(px.index).sort_values()
        B_d = Bw.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        # Ensure no zeros
        sums = B_d.sum(axis=1)
        B_d = B_d.mask(sums < 1e-12).ffill().fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # The base Algo.run() -> weights() -> step() framework is not used;
        # delegate to the custom weekly engine so the library runner works.
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: UtilRSWeekly for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"UtilRSWeekly": ["util_rs_weekly"]}


def main():
    from utils_plotting import compute_stats

    print("Downloading tickers...")
    px = yf.download([UTIL, MKT], start="1999-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = UtilRSWeekly.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        # SPY baseline
        spy_rets = px[MKT].pct_change().dropna()
        spy_eq = (1 + spy_rets.loc[first:]).cumprod()
        spy_stats = compute_stats(spy_eq)
        print(
            f"{mode:16s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  "
            f"(SPY: {spy_stats['CAGR']:.2%} / {spy_stats['Sharpe']:.2f} / {spy_stats['MaxDD']:.2%})"
        )


if __name__ == "__main__":
    main()

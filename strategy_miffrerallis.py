#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MIFFRE-RALLIS COMMODITY CROSS-SECTIONAL MOMENTUM — long-only ETF adaptation
----------------------------------------------------------------------------
Implements the cross-sectional (relative-strength) momentum leg of Miffre &
Rallis (2007): at each month-end, rank commodities by their trailing R-month
return and hold the winners. The paper tests R in {1,3,6,12} months over 31 US
commodity futures (Jan 1979–Sep 2004) with long-short quintile portfolios and
identifies "13 profitable momentum strategies that generate 9.38% average
return a year." A follow-up (Fuertes, Miffre & Rallis 2010) doublesorts on
momentum and term structure for a 21.02% abnormal return — the term-structure
leg requires futures-curve data and is NOT implemented here.

Our implementable rule (long-only ETF adaptation of the momentum leg):
  At each month-end M (signal applies to month M+1, no lookahead):
    rank the 6 commodity ETFs by trailing-R-month total return;
    hold the top 2 equal-weight (1/2 each) for the next month.

Commodity ETF pool (all with history from 2006-2007):
  DBC (broad basket), GLD (gold), USO (crude oil), DBA (agriculture),
  DBB (base metals), GSG (broad index). Six names is the most we can hold
  with a common start in 2007; the paper's 31-futures quintiles are
  approximated by top-2-of-6.

Modes:
  mr_12m — rank by trailing 12-month return (the paper's headline spec).
  mr_6m  — rank by trailing 6-month return (faster rotation; the paper finds
           6-month ranking profitable across holding periods).

CITATIONS:
  - Joëlle Miffre & Georgios Rallis, "Momentum Strategies in Commodity
    Futures Markets" (Journal of Banking and Finance 31(9), 2007) — "The
    article identifies 13 profitable momentum strategies that generate 9.38%
    average return a year... the momentum strategies buy backwardated contracts
    and sell contangoed contracts."
    https://ssrn.com/abstract=702281
  - Ana-Maria Fuertes, Joëlle Miffre & Georgios Rallis, "Tactical Allocation
    in Commodity Futures Markets: Combining Momentum and Term Structure
    Signals" (Journal of Banking and Finance 34(10), 2010) — "With significant
    annualized alphas of 10.14% and 12.66% respectively, the momentum and term
    structure strategies appear profitable when implemented individually. With
    an abnormal return of 21.02%, our double-sort strategy that exploits both
    momentum and term structure signals clearly outperforms."
  - Erb & Harvey (2006), cited therein: 12-month ranking / 1-month holding
    cross-sectional momentum "longs commodity futures with the highest prior
    12-month returns and shorts the worst-performing," returning "more than
    10% per annum."

NOTES:
  - IMPLEMENTATION: long-only cross-sectional momentum; top 2 of 6 commodity
    ETFs by trailing R-month return, equal-weight, monthly rebalance.
  - DEVIATION: paper is long-short quintiles over 31 futures with overlapping
    holding periods; ours is long-only top-2 over 6 ETFs with monthly
    reformation (no overlapping portfolios — simpler and closer to how an ETF
    investor would run it). Term-structure leg omitted (needs futures curve).
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before R months of history exist for all 6 ETFs.

ASSUMPTIONS (flagged):
  - A1: 6 commodity ETFs proxy the 31-futures cross-section — the pool covers
    energy, metals, agriculture and broad baskets, but misses softs/livestock
    granularity and the paper's exact contract set.
  - A2: top-2-of-6 approximates the paper's top-quintile winner leg — a
    coarser cut forced by the small ETF pool.
  - A3: monthly reformation instead of overlapping H-month holding periods —
    our choice for simplicity; the paper's overlapping design dampens turnover.

SOURCE:
  - Paper: Miffre & Rallis, "Momentum Strategies in Commodity Futures
    Markets" (JBF 2007); Fuertes, Miffre & Rallis (JBF 2010) for the
    doublesort context.
  - URLs: https://ssrn.com/abstract=702281
  - Status: verified rule description (cross-sectional ranking by trailing
    return, winner leg held); long-only ETF adaptation labeled throughout.
  - What we implemented: monthly month-end ranking of 6 commodity ETFs by
    trailing R-month total return; equal-weight top 2; held next month.
  - Our deviations: long-only (no short leg); 6 ETFs not 31 futures (A1);
    top-2 not quintile (A2); monthly reformation not overlapping holds (A3);
    term-structure leg omitted.
  - Validation: paper's 9.38%/yr is long-short over futures — not directly
    comparable; our long-only numbers are reported standalone.
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A).

ALGORITHM INTUITION:
  Commodity leadership rotates with the macro cycle — energy leads inflation
  scares, gold leads fear episodes, agriculture leads supply shocks. Ranking
  by trailing return systematically owns whatever complex is currently being
  repriced, without needing to forecast which macro story comes next. The
  cross-sectional design is self-diversifying across regimes in a way that a
  single-commodity bet is not: in 2008 it would have favored gold over crude
  into the crash; in 2021-22 it favored energy over everything.

WHEN IT WORKS:
  Dispersed commodity markets where one or two complexes trend strongly while
  others lag — 2007-08 (energy/gold vs agriculture), 2020-22 (energy vs gold).
  The ranking adapts without a binary in/out call, so it stays invested
  through rotations that would whipsaw a single-asset timer.

WHEN IT DOESN'T:
  Synchronized commodity selloffs (2008H2, 2014-15, 2020Q1) — everything falls
  together, so "top 2" just means "falling slowest." No cash leg exists here
  (unlike erb_ts12), so the strategy rides drawdowns. Also suffers in violent
  reversals where last month's winners become this month's losers.

PAPER-UNIQUE ITEMS:
  Pure cross-sectional (relative-strength) momentum within commodities — rank
  against each other, hold winners. The 12-month ranking is the paper's
  headline spec; 6-month is a tested alternative from the same paper.
  Distinguishes this from strategy_erbmom.py (time-series sign on one broad
  index), strategy_commsat.py (satellite with reversal + skewness overlays at
  fixed 20% weight), and strategy_carry.py (yield-based).

DRAWDOWN ANATOMY:
  - Headline (observed): mr_12m 3.18% CAGR / 0.18 Sharpe / -61.75% MaxDD
    (2008-02-04 → 2026-10-11); mr_6m 5.10% / 0.28 / -64.00%
    (2007-08-02 → 2026-10-11).
  - Mechanism (inferred): the long-only cross-sectional design has no cash
    leg, so synchronized commodity selloffs (2008H2, 2014-15, 2020Q1) hit
    the "top 2" nearly as hard as the complex — "falling slowest" is still
    falling. The -60%+ MaxDDs reflect riding the 2008 crash in energy-heavy
    winners. The 6m variant's higher CAGR comes from faster rotation into
    post-crash leaders (e.g., gold in 2009).
  - Lesson: long-only commodity momentum without an absolute gate is
    exposed to complex-wide drawdowns; consider pairing with erb_ts12's
    cash filter. [depth/dates observed; episode attribution inferred —
    needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — not yet added (this file is
    uncommitted work; add a row when committing)
  - Full library run: data/final_summary_report.csv — not included
    (uncommitted)
  - Strategy-specific: none — run __main__ below for a smoke test
  - Plots: plots/ — none yet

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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBA", "DBB", "DBC", "GLD", "GSG", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv", "taa_prices.csv"],
}


# ============================================================
# MIFFRE-RALLIS MODE REGISTRY
# ============================================================
MIFFRERALLIS_MODE_REGISTRY = {
    "mr_12m": {
        "label": "Miffre-Rallis commodity cross-sectional momentum (12m rank)",
        "citation": (
            "Miffre & Rallis (2007) JBF: rank commodities by trailing "
            "12m return, hold winners; long-only ETF adaptation — top 2 "
            "of 6 commodity ETFs (DBC, GLD, USO, DBA, DBB, GSG) "
            "equal-weight, monthly"
        ),
        "tickers": {
            "pool": ["DBC", "GLD", "USO", "DBA", "DBB", "GSG"],
        },
        "lookback_months": 12,
        "top_n": 2,
    },
    "mr_6m": {
        "label": "Miffre-Rallis commodity cross-sectional momentum (6m rank)",
        "citation": (
            "Same cross-sectional rule with 6-month ranking window — "
            "tested alternative in Miffre & Rallis (2007); faster "
            "rotation, more turnover"
        ),
        "tickers": {
            "pool": ["DBC", "GLD", "USO", "DBA", "DBB", "GSG"],
        },
        "lookback_months": 6,
        "top_n": 2,
    },
}

MODE_REGISTRY = MIFFRERALLIS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MiffreRallis": ["mr_12m", "mr_6m"]}


# ============================================================
# MIFFRE-RALLIS COMMODITY MOMENTUM
# ============================================================
class MiffreRallis(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MiffreRallis":
        key = mode.lower()
        if key not in MIFFRERALLIS_MODE_REGISTRY:
            raise ValueError(f"Unknown MiffreRallis registry mode: {mode}")
        cfg = MIFFRERALLIS_MODE_REGISTRY[key].copy()
        return MiffreRallis(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="mr_12m", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        if config is None:
            raise ValueError("MiffreRallis requires a registry config.")
        self.config = config
        self.mode = mode

        # Ticker roles come from config — never ticker literals in logic.
        self.pool = list(config["tickers"]["pool"])
        self.investable = list(self.pool)

        self.lookback_months = int(config.get("lookback_months", 12))
        self.top_n = int(config.get("top_n", 2))
        self._start_date = None

    # --------------------------------------------------------
    # RANKING (monthly)
    # --------------------------------------------------------
    def _monthly_winners(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Boolean month-end frame: True = ETF in top-N by trailing return.

        NaN rows = insufficient history for the full pool (warmup)."""
        px = prices_daily[self.pool].sort_index()
        monthends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        closes_m = px.reindex(monthends)

        trail_ret = closes_m.pct_change(self.lookback_months)
        # Rank each month-end row; top_n get True.
        ranks = trail_ret.rank(axis=1, ascending=False)
        winners = ranks.le(self.top_n)
        # Warmup: any NaN in the trailing return -> no signal that month.
        return winners.mask(trail_ret.isna().any(axis=1), np.nan)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        winners = self._monthly_winners(prices_daily)

        B = pd.DataFrame(0.0, index=winners.index, columns=self.investable)
        for date in winners.index:
            row = winners.loc[date]
            if row.isna().any():
                continue  # warmup: no position
            held = [a for a in self.pool if bool(row[a])]
            if not held:
                continue
            out = pd.Series(0.0, index=self.investable)
            out[held] = 1.0 / len(held)
            B.loc[date] = out

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly MiffreRallis weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        winners = self._monthly_winners(prices_daily)
        ok = winners.index[~winners.isna().any(axis=1)]
        if len(ok) == 0:
            raise ValueError("No valid ranking signal in sample.")
        return ok[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        S_clean, _ = self.strip_until_all_tickers_valid(prices_daily[self.investable])
        px = S_clean.loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily MiffreRallis weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)

    results = {}
    for mode in MIFFRERALLIS_MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = MiffreRallis.from_registry(mode)
        res = algo.run(px[algo.investable].ffill())

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()

        stats = compute_stats(equity)
        results[mode] = stats
        print(f"  CAGR: {stats.get('CAGR', float('nan')):.2%}")
        print(f"  Sharpe: {stats.get('Sharpe', float('nan')):.2f}")
        print(f"  MaxDD: {stats.get('MaxDD', float('nan')):.2%}")
        print(f"  Period: {equity.index[0].date()} -> {equity.index[-1].date()}")

    return results


if __name__ == "__main__":
    main()

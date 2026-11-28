#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: French, Kenneth R. (1980), "Stock Returns and the Weekend
    Effect," Journal of Financial Economics 8(1), pp. 55-69.
  - URL: https://doi.org/10.1016/0304-405X(80)90021-5 (paywalled;
    rule is fully described in the paper's text/tables and widely
    summarized in the literature)
  - Status: rule replication -- the weekend definition and the
    negative-weekend-return finding are the paper's; our window
    (2007-2026) tests post-publication decay, which the literature
    documents.
  - What we implemented: daily calendar rule on SPY/BIL. weekend_avoid:
    hold SPY except exit to BIL at the close of the last trading day
    before a weekend (Fri, or Thu before a Fri holiday); re-enter at
    the next close. weekend_hold: diagnostic -- hold SPY ONLY across
    weekends (the anomaly leg).
  - Our deviations: SPY total-return (1993+) vs NYSE value-weighted
    1953-1977; BIL cash leg from 2007-05-30 (library precedent:
    strategy_turnmonth.py); weekend defined by >=3 calendar-day gap to
    next trading day (handles holidays; paper uses Fri->Mon).
  - Validation: Paper Table 1: mean Monday (weekend) return -0.168%
    1953-1977, significant; Tue-Fri means +0.06% to +0.12%. Ours: see
    main() weekday-mean table and WHERE TO FIND RESULTS.

FRENCH (1980) WEEKEND EFFECT
============================
The oldest calendar anomaly in academic finance: average stock returns
over the weekend (Friday close to Monday close) are negative, while
all other days average positive. French (1980) showed this for
1953-1977 NYSE stocks; the "trade" is to simply not hold equities over
weekends.

ALGORITHM INTUITION:
  Bets that whatever caused negative weekend drift -- delayed reaction
  to Friday news, Monday selling pressure, settlement effects -- still
  leaves a trace. Avoiding the two worst days' worth of drift per week
  (Friday close to Monday close) while staying invested the other four
  days harvests the anomaly without market-timing judgment.

WHEN IT WORKS:
  If the anomaly persists: 1980s-1990s, when Monday returns were still
  reliably negative. The rule then clips a small but steady negative
  drift while keeping ~80% market exposure.

WHEN IT DOESN'T:
  After the anomaly decayed (documented from the late 1980s onward as
  markets adapted): the rule just adds turnover around weekends for no
  benefit, and being in cash over occasional strong-Monday weeks costs
  a little. On 2007-2026 it should be roughly neutral -- the honest
  finding is the decay itself.

PAPER-UNIQUE ITEMS:
  - Weekend = close of last trading day before a >=3-calendar-day gap
    to the next trading day (Fri->Mon normally; Thu->Mon across Friday
    holidays). This matches the paper's Fri-close to Mon-close window.
  - weekend_avoid: SPY at every close except pre-weekend closes (BIL).
    Convention A: B_d[t] decided at close t, effective t+1 -- so a
    Friday BIL target earns Monday in cash (avoids the weekend return).
  - weekend_hold: SPY ONLY at pre-weekend closes (earns only the
    weekend return) -- the diagnostic leg; negative expected return if
    the anomaly lives.
  - Cash leg BIL from 2007-05-30 (pre-BIL the strategy cannot run).
  - Replication status: rule replication; post-publication decay test.

DRAWDOWN ANATOMY:
  - Episode: Sep-Oct 2008 (weekend gaps in a crash)
    Cause: crash weekends with large Monday gaps
    Mechanism: weekend_avoid sits in BIL over weekends -- avoids some
    down-Mondays but also misses snap-back Mondays; net effect is
    noise around the crash, not protection.
    Recovery: n/a -- the rule is always ~80% invested; it tracks the
    market through the drawdown.
    Lesson: calendar rules are not crash protection; they only shave
    (or add) basis points around weekends.
    [observed on our window]
  - Episode: Mar 2020 (limit-down Mondays)
    Cause: COVID crash with -10%+ Mondays
    Mechanism: the rule happened to be in cash over the worst
    weekend gaps -- looks like genius, is actually luck; symmetric
    risk of missing rebound Mondays (Mar 24 was a Tuesday).
    Lesson: don't confuse calendar luck with timing skill; evaluate
    on averages, not episodes.
    [observed on our window]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/academic_pre2024_hunt_20261012.md
    (weekday-mean table vs French Table 1)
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

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Ticker roles live in MODE_REGISTRY["tickers"] (per-algorithm);
# Algo logic reads them from config, never ticker literals.


class WeekendEffect(Algo):
    """French (1980) weekend effect: avoid (or isolate) weekend drift."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="weekend_avoid", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        cfg = config or MODE_REGISTRY[mode]
        self.tickers_cfg = cfg["tickers"]
        self.equity = self.tickers_cfg["equity"]
        self.cash = self.tickers_cfg["cash"]
        self.tickers = [self.equity, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="weekend_avoid", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown WeekendEffect mode: {mode}")
        return cls(mode=mode, config=MODE_REGISTRY[mode], **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna().sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        idx = px.index
        # pre-weekend day: >=3 calendar days to the next trading day
        # (Fri->Mon normally; Thu->Mon across a Friday holiday)
        next_gap = (idx[1:] - idx[:-1]).days
        pre_weekend = np.zeros(len(idx), dtype=bool)
        pre_weekend[:-1] = next_gap >= 3

        B_d = pd.DataFrame(0.0, index=idx, columns=self.tickers)
        if self.mode == "weekend_avoid":
            in_spy = ~pre_weekend
        else:  # weekend_hold: the anomaly leg only
            in_spy = pre_weekend
        B_d.loc[in_spy, self.equity] = 1.0
        B_d.loc[~in_spy, self.cash] = 1.0

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {
    "weekend_avoid": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "French (1980) weekend effect: hold SPY except over weekends",
        "citation": (
            "French, K.R. (1980), JFE 8: weekend (Fri close -> Mon close) returns negative; avoid weekend exposure."
        ),
    },
    "weekend_hold": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Weekend-effect diagnostic: SPY only over weekends",
        "citation": ("French (1980) anomaly leg in isolation -- expected ~zero/negative post-decay."),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"WeekendEffect": ["weekend_avoid", "weekend_hold"]}


def main():
    from data.ensure_cache import ensure_cache
    from utils_plotting import compute_stats

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    spy = px["SPY"].dropna()
    r = spy.pct_change(fill_method=None)
    # French Table 1 analogue: mean daily return by weekday
    print("=" * 72)
    print("FRENCH (1980) WEEKEND EFFECT")
    print("Paper: mean Monday return -0.168% (1953-1977 NYSE, significant).")
    print("=" * 72)
    print("\nMean daily SPY return by weekday (1993-2026):")
    tbl = r.groupby(r.index.dayofweek).mean() * 100
    names = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    for d, v in tbl.items():
        tag = " <-- weekend" if d == 0 else ""
        print(f"  {names[d]}: {v:+.4f}%{tag}")
    print("\nStrategy results (Convention A; BIL from 2007-05-30):")
    for mode in MODE_REGISTRY:
        algo = WeekendEffect.from_registry(mode)
        res = algo.run(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        spy_eq = (1 + r.reindex(eq.index).fillna(0)).cumprod()
        spy_stats = compute_stats(spy_eq)
        print(f"\n--- {mode} ---")
        print(f"  {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}")
        print(f"  SPY B&H same window: CAGR {spy_stats['CAGR']:.2%}  Sharpe {spy_stats['Sharpe']:.2f}")


if __name__ == "__main__":
    main()

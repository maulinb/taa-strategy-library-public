#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FOMC EVEN-WEEK CYCLE
(Cieslak, Morse, Vissing-Jorgensen, Journal of Finance 2019;
CFA Institute summary by Clifford S. Ang, 14 May 2020).

Hold equities in even weeks of the scheduled-FOMC cycle and T-bills in
odd weeks. Week 0 is trading-day offsets -1 through 3 relative to the
announcement session, week 2 is offsets 9 through 13, and so on in
blocks of five trading days. The cycle resets at the next meeting's
day -1. A week is not seven calendar days.

SOURCE:
  - Summary used: Clifford S. Ang, CFA, "Stock Returns over the FOMC
    Cycle", CFA Institute Journal Review, 14 May 2020,
    https://rpc.cfainstitute.org/research/cfa-digest/2020/05/dig-v50-n5-2
    (read 2026-11-08). Paper: Anna Cieslak, Adair Morse, Annette
    Vissing-Jorgensen, Journal of Finance 74(5), October 2019.
    The JF PDF is not in this repo. Week bounds below are the ones
    the summary states.
  - Duplicate check (§4.1 step 6): strategy_prefomc.py is Lucca and
    Moench (2015), long SPY only on the announcement day (and, in one
    mode, the day before). strategy_2ytrend.py is a 12-month
    rate-of-change on a 2-year note proxy; that post has no FOMC
    calendar. This file is the even-week cycle of Cieslak, Morse, and
    Vissing-Jorgensen (2019): week index (offset+1)//5, long SPY on
    even weeks and T-bills on odd weeks. Different paper, different
    holding window. Not a parameter variant. Not folded.
  - PDF: the Journal of Finance article is not openly downloadable.
    The CFA summary URL above is the source that was read. No PDF
    was committed.
  - Data helper: research/sandbox/litscan_common.py is the Yahoo-then-FMP
    path, not another strategy's engine.
  - Replication status: LABELED RECONSTRUCTION on SPY and lagged DTB3.
    The paper uses Ken French market excess returns and the T-bill
    from that file, 1994-2016. SPY is a proxy, disclosed.
  - What was implemented: scheduled dates in data/fomc_dates.csv.
    Two dates in that file are unscheduled emergency cuts stored with
    scheduled=1 (the file has no scheduled=0 rows): 2020-03-03 and
    2020-03-15. They are excluded. Day 0 is the announcement date if
    it is a SPY session, otherwise the next SPY session. Offset is the
    number of SPY sessions from day 0. Week = (offset + 1) // 5 for
    offset >= -1, and the day is even when that week index is even.
    Days before the first meeting's day -1 are NaN, not invested.
    Even sessions earn SPY; odd sessions earn lagged DTB3/252.
  - Deviations: (D1) SPY total return vs French excess market. (D2)
    DTB3/252 lagged one session vs French RF. (D3) The summary names
    weeks 0, 2, 4, and 6 explicitly (offsets -1..3, 9..13, 19..23,
    29..33). Days past offset 33, which happen when meetings are more
    than about seven weeks apart, stay on the same 5-session grid
    instead of being dropped. (D4) No costs. (D5) Post-2016 data is
    included in the full window. The summary itself is 1994-2016.
    Later work (the scan cites "Changing Patterns over the FOMC Cycle")
    reports the pattern fading in 2017-2022; that split is printed.
  - Published, 1994-2016 (summary): even-week strategy Sharpe 0.92 vs
    buy-and-hold Sharpe 0.45. $1 in the even-week strategy grew to
    $15.22; $1 in buy-and-hold grew to $7.68; odd weeks turned $1 into
    $0.51. Even-week average excess returns 0.33% to 0.60% per week;
    odd weeks -0.09% to -0.18%.

ALGORITHM INTUITION:
  The claim is that the equity premium clusters in every other week of
  the Fed's meeting cycle, not just on announcement day. Even weeks,
  counting in trading days from the scheduled meeting, are the weeks
  the authors say carry the premium. Odd weeks are left in T-bills.

WHEN IT WORKS:
  The authors' 1994-2016 window, where even-week excess returns are
  positive and odd-week excess returns are negative, and the even-week
  book roughly doubles buy-and-hold terminal wealth in their data
  ($15.22 vs $7.68).

WHEN IT DOESN'T:
  2017-2022 reverses the even-week edge. On the validation cache, even
  weeks in that slice are CAGR 3.91% and Sharpe 0.331, while odd weeks
  are CAGR 8.43% and Sharpe 0.688. The strategy is then a half-time
  equity sleeve: it keeps the equity drawdowns that fall in even weeks
  and misses the rallies that fall in odd weeks. Emergency meetings
  that are not in the scheduled list do not reset the clock; the two
  2020 emergency dates are excluded on purpose. Treat the post-2016
  print as a decay check, not as a reason to trade it.

PAPER-UNIQUE ITEMS:
  - Even weeks only: offsets -1..3, 9..13, 19..23, 29..33, and the
    same grid beyond 33.
  - Trading-day index, reset at the next scheduled meeting's day -1.
  - Scheduled meetings only. 2020-03-03 and 2020-03-15 removed.
  - Equity proxy: SPY. Cash: lagged DTB3.
  - Not the pre-FOMC 24-hour drift (that is strategy_prefomc.py).

DRAWDOWN ANATOMY:
  (observed, even weeks, 1994-2016):
  1. 2008-05-30 to 2009-03-03, -25.23%, recovered 2009-06-01.
  2. 2001-12-05 to 2002-07-16, -22.29%, recovered 2003-04-02.
  3. 1998-07-17 to 1998-10-01, -15.74%, recovered 1998-12-15.
  Paper window: even-week CAGR 14.31%, Sharpe 1.007, MaxDD -25.23%,
  $1 grows to $21.37. SPY on 1994-2016 grows to $7.34 (published
  always-long $7.68). Odd weeks grow to $0.58 (published $0.51).
  Published even-week Sharpe is 0.92 and $1 grows to $15.22.
  Verdict: PARTIAL. The ordering matches (even beats buy-and-hold,
  odd loses) and the odd-week wealth is close. The even-week wealth
  is higher than the French-market figure because this is SPY total
  return, not Ken French excess return.
  2017-2022 reverses it: even CAGR 3.91% Sharpe 0.331, odd CAGR
  8.43% Sharpe 0.688. That is the decay the scan flagged.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv, file strategy_fomccycle.py
    (key on the name, not the row number).
  - Validation script: python3 strategy_fomccycle.py
  - Spec: docs/specs/strategy_fomccycle.md (2017-2022 reversal is in
    section 7).
  - Source capture: docs/literature/cieslak_2019_fomccycle/source.md
  - Frozen-panel check: tests/test_fomccycle.py against
    tests/fixtures/promote_nov9/.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
_SANDBOX = os.path.join(_ROOT, "research", "sandbox")
if _SANDBOX not in sys.path:
    sys.path.insert(0, _SANDBOX)

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    cash_simple_from_panel,
    decision_before_earn,
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_etf,
    names_from_tickers,
    perf,
    runner_simple_returns,
    tbill_daily,
)

from algo import Algo  # noqa: E402

# Unscheduled cuts that data/fomc_dates.csv marks scheduled=1. The file
# has no scheduled=0 rows, so the flag cannot be used to drop them.
EMERGENCY_EXCLUDED = ("2020-03-03", "2020-03-15")

FOMCCYCLE_MODE_REGISTRY = {
    "even_spy": {
        "tickers": {"equity": "SPY"},
        "params": {"side": "even"},
        "description": "SPY in even FOMC-cycle weeks, lagged DTB3 in odd weeks. Headline.",
    },
    "odd_spy": {
        "tickers": {"equity": "SPY"},
        "params": {"side": "odd"},
        "description": "Control: SPY in odd weeks, T-bills in even weeks. The summary says this loses money.",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FomcCycle": ["even_spy", "odd_spy"]}

DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv", "data/fomc_dates.csv"],
}


def scheduled_meetings() -> pd.DatetimeIndex:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fomc_dates.csv")
    df = pd.read_csv(path, parse_dates=["announcement_date"])
    df = df[df["scheduled"] == 1]
    ban = set(pd.to_datetime(list(EMERGENCY_EXCLUDED)))
    dates = pd.to_datetime(df["announcement_date"])
    dates = dates[~dates.isin(ban)]
    return pd.DatetimeIndex(sorted(dates.unique()))


def week_index(index: pd.DatetimeIndex, meetings: pd.DatetimeIndex) -> pd.Series:
    """Trading-day FOMC-cycle week index. NaN outside any cycle."""
    idx = pd.DatetimeIndex(index)
    ann = []
    for m in meetings:
        j = int(idx.searchsorted(pd.Timestamp(m)))
        if j < len(idx):
            ann.append(j)
    ann = sorted(set(ann))
    week = pd.Series(np.nan, index=idx)
    for i, a in enumerate(ann):
        start = a - 1
        end = (ann[i + 1] - 2) if i + 1 < len(ann) else len(idx) - 1
        for p in range(max(start, 0), end + 1):
            offset = p - a
            if offset < -1:
                continue
            week.iloc[p] = (offset + 1) // 5
    return week


def earned_weights(prices: pd.DataFrame, side: str = "even") -> pd.DataFrame:
    """SPY on the requested FOMC-cycle weeks, T-bills otherwise.

    The week index of the next session is a calendar fact at today's close.
    """
    px = prices["SPY"].dropna().sort_index()
    week = week_index(px.index, scheduled_meetings())
    even = (week % 2 == 0) & week.notna()
    want = even if side == "even" else (~even & week.notna())
    spy = want.astype(float).where(week.notna())
    cash = (1.0 - spy).where(spy.notna())
    return pd.DataFrame({"SPY": spy, "CASH": cash})


def decision_weights(prices: pd.DataFrame, side: str = "even") -> pd.DataFrame:
    return decision_before_earn(earned_weights(prices, side))


def compute_returns(prices: pd.DataFrame, side: str = "even", cash_simple: pd.Series | None = None) -> pd.Series:
    weights = decision_weights(prices, side)
    if cash_simple is None:
        cash_simple = tbill_daily(weights.index)
    result = algo_result_from_weights(prices, weights, cash_simple=cash_simple)
    out = runner_simple_returns(result)
    out.name = side
    return out


class FomcCycle(Algo):
    """Even-week FOMC-cycle equity timing."""

    SELF_LOADING = True

    def __init__(self, mode: str = "even_spy"):
        super().__init__()
        if mode not in FOMCCYCLE_MODE_REGISTRY:
            raise ValueError(f"Unknown fomccycle mode: {mode}")
        self.mode = mode
        cfg = FOMCCYCLE_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = FOMCCYCLE_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = FomcCycle(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            ensure_cache("litscan_20261108_fred.csv")
            prices_daily = load_etf(names_from_tickers(self.tickers))
            rate = tbill_daily(prices_daily.index)
        elif "DTB3" in prices_daily.columns:
            rate = cash_simple_from_panel(prices_daily, prices_daily.index)
        else:
            rate = tbill_daily(prices_daily.index)
        weights = decision_weights(prices_daily, **self.params)
        result = algo_result_from_weights(prices_daily, weights, initial_wealth, cash_simple=rate)
        result.mode = self.mode
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-10) run() used to wrap the result in a bare FomcResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("FOMC EVEN-WEEK CYCLE — Cieslak, Morse, Vissing-Jorgensen 2019")
    print("Published 1994-2016: even-week Sharpe 0.92 vs buy-hold 0.45;")
    print("$1 -> $15.22 (even) vs $7.68 (always long) vs $0.51 (odd).")
    print("Ours is SPY + lagged DTB3, not French excess returns.")
    print("=" * 78)
    px = load_etf(names_from_tickers(FOMCCYCLE_MODE_REGISTRY["even_spy"]["tickers"]))
    spy = px["SPY"].dropna().pct_change().dropna()
    for label, sl in [
        ("1994-2016", slice("1994-01-01", "2016-12-31")),
        ("2017-2022", slice("2017-01-01", "2022-12-31")),
    ]:
        s = spy.loc[sl]
        eq = float((1 + s).prod())
        print(f"SPY {label}: {fmt_perf(perf(s))}  growth ${eq:.2f}")
    for mode in FOMCCYCLE_MODE_REGISTRY:
        res = FomcCycle.from_registry(mode).run(px)
        r = runner_simple_returns(res).dropna()
        print(f"\n{mode} FULL: {fmt_perf(perf(r))}")
        for label, sl in [
            ("1994-2016", slice("1994-01-01", "2016-12-31")),
            ("2017-2022", slice("2017-01-01", "2022-12-31")),
            ("2017-2026", slice("2017-01-01", "2026-12-31")),
        ]:
            sub = r.loc[sl]
            if len(sub) < 5:
                continue
            eq = float((1 + sub).prod())
            print(f"  {label}: {fmt_perf(perf(sub))}  growth ${eq:.2f}")
        if mode == "even_spy":
            for ep in drawdown_episodes(r.loc["1994-01-01":"2016-12-31"], 3):
                print(
                    f"  paper-window dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}"
                )
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()

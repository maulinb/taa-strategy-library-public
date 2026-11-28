#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OPTION-EXPIRATION WEEK — index/ETF timing version
(Stivers and Sun, Journal of Banking & Finance 2013; Quantpedia summary).

Hold the S&P 100 (OEF) on the sessions of the week that contains monthly
option expiration, and T-bills otherwise. This is the public index timing
rule. It is not the paper's high option-activity stock sort.

SOURCE:
  - Quantpedia, "Option-Expiration Week Effect",
    https://quantpedia.com/strategies/option-expiration-week-effect
    (read 2026-11-08). Primary paper: Chris T. Stivers and Licheng Sun,
    Journal of Banking & Finance, 2013 (earlier working paper). The
    journal PDF is SSRN 1571786 (verified 2026-11-09; not yet
    downloaded — SSRN blocks direct download); the public summary is
    the rule source for the index timing version.
  - Replication status: LABELED RECONSTRUCTION of the public ETF rule.
    The published 9.3% / 8.7% / -15.14% / 0.61 figures are Quantpedia's
    indicative stock-level estimate for 1988-2010 (weekly return 0.528%
    times 12, plus a cash assumption), not an OEF backtest.
  - What was implemented: expiration is the third Friday of the month,
    moved to the previous NYSE session when that Friday is in
    data/nyse_scheduled_holidays.csv or is not a trading day. The hold
    is every OEF session in that Friday's ISO week up to and including
    the expiration session. Other sessions earn lagged DTB3/252.
    OEF is the S&P 100 ETF. SPY is a separate mode and is labeled an
    adaptation because it changes the universe.
  - Deviations: (D1) The public summary is not explicit about the
    holiday-adjusted entry and exit. The third-Friday / previous-session
    rule above is the standard equity-option convention and is disclosed,
    not a silent guess. (D2) Cash is lagged DTB3, because the Quantpedia
    indicative number includes a cash yield (~4% times 3/4 of the year).
    A zero-cash mode is separate. (D3) No costs. (D4) OEF begins
    2000-10-27, so 1988-2000 cannot be replicated and is not filled in.
  - Published (Quantpedia indicative, stocks, 1988-2010): return 9.3%
    per annum, vol 8.7%, max DD -15.14%, Sharpe 0.61. Those numbers are
    not expected to match an OEF timing test. Verdict is recorded by
    main() as mismatch-by-construction unless the OEF sample happens
    to land on them.

ALGORITHM INTUITION:
  In expiration week, option market-makers who were short stock against
  long calls buy that hedge back as the calls expire. The public timing
  rule just owns the index during that week and stands aside the rest
  of the month, on the idea that the buying is big enough to show up in
  the index and not only in the most option-active names.

WHEN IT WORKS:
  Months in which the large-cap complex actually rises over expiration
  week and the other three weeks do not pay more than T-bills. The
  paper's sample is 1996-2008 for the stock sort and the Quantpedia
  indicative window is 1988-2010.

WHEN IT DOESN'T:
  A bull market in the non-expiration weeks, which this rule sits out.
  Also any decay after publication: the summary gives no post-2010
  figure, and a one-week-a-month equity sleeve will lag a bull market
  that does not concentrate in that week. Holiday weeks where the
  expiration session is Thursday shorten the hold; that is intended.

PAPER-UNIQUE ITEMS:
  - Universe: S&P 100 via OEF. SPY mode is an adaptation.
  - Window: the ISO week of the (holiday-adjusted) third Friday,
    sessions on or before expiration only.
  - Cash: lagged DTB3 in the headline, 0 in the zero-cash mode.
  - Not implemented: the high open-interest stock cross-section. That
    needs historical option open interest, which this repo does not have.
  - Execution: the session return is earned on the expiration-week
    sessions. The decision is the calendar, known before the open.

DRAWDOWN ANATOMY:
  (observed, OEF + lagged DTB3):
  1. 2020-02-19 to 2022-09-16, -30.11%, not recovered by 2026-11-06.
     Expiration weeks did not pay for the bull market that sat
     outside them. About 23.5% of sessions are invested.
  2. 2008-10-13 to 2009-06-16, -27.43%, recovered 2015-07-17.
  3. 2000-11-15 to 2002-08-13, -20.97%, recovered 2005-12-14.
  Full sample CAGR 1.96%, vol 9.32%, Sharpe 0.255, MaxDD -30.11%.
  Quantpedia's 9.3% / 8.7% / -15.14% / 0.61 is a 1988-2010 stock-level
  estimate, not an OEF test. Verdict: MISMATCH, different instrument
  and a much smaller live effect. Through 2010 the OEF book is
  CAGR 1.93%, Sharpe 0.227, MaxDD -27.43%.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_opexweek.py
  - Spec: docs/specs/strategy_opexweek.md
  - Source capture: docs/literature/stivers_2013_opexweek/source.md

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

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(__file__))

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    cash_simple_from_panel,
    decision_before_earn,
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_etf,
    names_from_tickers,
    nyse_holidays,
    perf,
    runner_simple_returns,
    tbill_daily,
)

from algo import Algo  # noqa: E402

OPEXWEEK_MODE_REGISTRY = {
    "oef_tbill": {
        "tickers": {"equity": "OEF"},
        "params": {"asset": "OEF", "cash": "tbill"},
        "description": "OEF during expiration week, lagged DTB3 otherwise. Headline.",
    },
    "oef_zero": {
        "tickers": {"equity": "OEF"},
        "params": {"asset": "OEF", "cash": "zero"},
        "description": "OEF during expiration week, 0 otherwise.",
    },
    "spy_tbill": {
        "tickers": {"equity": "SPY"},
        "params": {"asset": "SPY", "cash": "tbill"},
        "description": "ADAPTATION: same calendar on SPY, which is not the S&P 100.",
    },
}

DATA_SOURCES = {
    "yahoo": ["OEF", "SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv", "data/litscan_20261108_fred.csv", "data/nyse_scheduled_holidays.csv"],
}


def expiration_sessions(index: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """Holiday-adjusted monthly expiration session on ``index``."""
    holidays = nyse_holidays()
    idx = pd.DatetimeIndex(index).normalize()
    have = set(idx)
    out = []
    for year in range(int(idx[0].year), int(idx[-1].year) + 1):
        for month in range(1, 13):
            start = pd.Timestamp(year=year, month=month, day=1)
            end = start + pd.offsets.MonthEnd(0)
            fridays = pd.date_range(start, end, freq="W-FRI")
            if len(fridays) < 3:
                continue
            exp = pd.Timestamp(fridays[2]).normalize()
            if exp not in have or exp in holidays:
                # Previous session that is on the trading index.
                prior = idx[idx < exp]
                if len(prior) == 0:
                    continue
                exp = pd.Timestamp(prior[-1]).normalize()
            if exp in have:
                out.append(exp)
    return out


def hold_mask(index: pd.DatetimeIndex, expirations: list[pd.Timestamp]) -> pd.Series:
    idx = pd.DatetimeIndex(index)
    hold = pd.Series(False, index=idx)
    iso = idx.isocalendar()
    week_id = list(zip(iso["year"].astype(int), iso["week"].astype(int), strict=True))
    by_week: dict[tuple[int, int], list[pd.Timestamp]] = {}
    for dt, key in zip(idx, week_id, strict=True):
        by_week.setdefault(key, []).append(pd.Timestamp(dt))
    for exp in expirations:
        exp = pd.Timestamp(exp)
        if exp not in idx:
            continue
        key = (int(exp.isocalendar().year), int(exp.isocalendar().week))
        for dt in by_week.get(key, []):
            if dt <= exp:
                hold.loc[dt] = True
    return hold


def earned_weights(prices: pd.DataFrame, asset: str = "OEF", cash: str = "tbill") -> pd.DataFrame:
    """Book that earns each session. The calendar is known the prior close."""
    px = prices[asset].dropna().sort_index()
    mask = hold_mask(px.index, expiration_sessions(px.index))
    first = mask[mask].index
    asset_w = mask.astype(float)
    if len(first) == 0:
        return pd.DataFrame({asset: np.nan, "CASH": np.nan}, index=px.index)
    asset_w = asset_w.where(px.index >= first[0])
    if cash == "tbill":
        cash_w = (1.0 - asset_w).where(asset_w.notna())
    elif cash == "zero":
        cash_w = pd.Series(0.0, index=px.index).where(asset_w.notna())
    else:
        raise ValueError(cash)
    return pd.DataFrame({asset: asset_w, "CASH": cash_w})


def decision_weights(prices: pd.DataFrame, asset: str = "OEF", cash: str = "tbill") -> pd.DataFrame:
    """Decision at close t is the book that earns session t+1. No price shift."""
    return decision_before_earn(earned_weights(prices, asset, cash))


def compute_returns(
    prices: pd.DataFrame,
    asset: str = "OEF",
    cash: str = "tbill",
    cash_simple: pd.Series | None = None,
) -> pd.Series:
    weights = decision_weights(prices, asset, cash)
    if cash_simple is None and cash == "tbill":
        cash_simple = tbill_daily(weights.index)
    elif cash_simple is None:
        cash_simple = pd.Series(0.0, index=weights.index)
    result = algo_result_from_weights(prices, weights, cash_simple=cash_simple)
    out = runner_simple_returns(result)
    out.name = f"{asset}_{cash}"
    return out


class OpexWeek(Algo):
    """Expiration-week index timing."""

    SELF_LOADING = True

    def __init__(self, mode: str = "oef_tbill"):
        super().__init__()
        if mode not in OPEXWEEK_MODE_REGISTRY:
            raise ValueError(f"Unknown opexweek mode: {mode}")
        self.mode = mode
        cfg = OPEXWEEK_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = OPEXWEEK_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = OpexWeek(mode=mode)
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
            # Price panel was supplied. The T-bill is not a price column.
            rate = tbill_daily(prices_daily.index)
        weights = decision_weights(prices_daily, **self.params)
        if self.params.get("cash") == "zero":
            rate = pd.Series(0.0, index=weights.index)
        result = algo_result_from_weights(prices_daily, weights, initial_wealth, cash_simple=rate)
        result.mode = self.mode
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to wrap the result in a bare OpexResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("OPTION-EXPIRATION WEEK — OEF timing (public rule, not the stock sort)")
    print("Quantpedia indicative 1988-2010 STOCKS: 9.3% / vol 8.7% / MaxDD -15.14% / Sharpe 0.61")
    print("That figure is not an OEF backtest. OEF starts 2000-10-27.")
    print("=" * 78)
    px = load_etf(
        names_from_tickers(OPEXWEEK_MODE_REGISTRY["oef_tbill"]["tickers"])
        + names_from_tickers(OPEXWEEK_MODE_REGISTRY["spy_tbill"]["tickers"])
    )
    for mode in OPEXWEEK_MODE_REGISTRY:
        res = OpexWeek.from_registry(mode).run(px)
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: {fmt_perf(perf(r))}")
        if mode == "oef_tbill":
            window = r.loc[:"2010-12-31"]
            print(f"  OEF through 2010 only: {fmt_perf(perf(window))}")
            oef = px["OEF"].dropna()
            mask = hold_mask(oef.index, expiration_sessions(oef.index))
            active = mask.loc[r.index.intersection(mask.index)]
            print(f"  fraction of sessions in OEF: {float(active.mean()):.3f}")
            for ep in drawdown_episodes(r, 3):
                print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRENDED MOMENTUM — trend-clarity double sort
(Cai, Li, and Keasey, 2024; Alpha Architect summary by Larry Swedroe).

S&P 500 POINT-IN-TIME ADAPTATION. The paper sorts a broad US common-stock
panel. This file sorts only the repo's point-in-time S&P 500 members.
It is not the CRSP result.

SOURCE:
  - Summary used: Larry Swedroe, "Momentum and the Clarity of the Trend",
    Alpha Architect, 3 May 2024,
    https://alphaarchitect.com/momentum-and-the-clarity-of-the-trend/
    (read 2026-11-08). Paper: Charlie X. Cai, Peng Li, Kevin Keasey,
    "Trended Momentum", February 2024. The paper PDF is SSRN 4740445
    (verified 2026-11-09; not yet downloaded — SSRN blocks direct
    download); the summary states the sort, the R-squared definition,
    the 200-day minimum, and the six-month hold.
  - Replication status: LABELED S&P 500 PIT ADAPTATION. Equal-weighted.
    Value weights are not used: a point-in-time market-cap panel is
    not established in this repo.
  - What was implemented: at the last trading day of month m, skip
    month m. Momentum is the total return from the last session of
    month m-13 to the last session of month m-1 (twelve months of
    return, ending one month before the signal). Trend clarity is the
    R-squared of daily PRICE (not log price) on a linear time index
    over the sessions strictly after month m-13 through month m-1,
    and a name with fewer than 200 finite prices is dropped. Names
    are the S&P 500 members on the signal date
    (data.investable_universe.members_on: added on or before the date,
    removed strictly after it). Momentum quintiles, then R-squared
    quintiles inside each momentum quintile. The headline book is
    long the top trend-clarity quintile of the winner quintile and
    short the top trend-clarity quintile of the loser quintile,
    equal-weighted inside each leg, return = long minus short.
    Six overlapping cohorts. A cohort signaled at month-end m earns
    the daily spread on the sessions after m through month-end m+6.
    A name that later leaves the index is kept for that cohort.
    A missing price that day is dropped from the leg and the leg is
    renormalized. It is not filled with zero.
  - Deviations: (D1) S&P 500 PIT, not the broad CRSP panel. The
    summary says the clarity effect is stronger in smaller stocks,
    which this universe excludes. (D2) Equal weight, not value weight.
    (D3) The summary's phrase "t-12 to t-1, skipping month t" is
    implemented as P(m-1)/P(m-13)-1. A reading that stops at P(m-1)/P(m-12)-1
    would be one month shorter; that shorter window is not used.
    (D4) No short-borrow cost and no financing. The long-only mode
    is the winner leg alone. (D5) Prices are Yahoo adjusted closes,
    with FMP only for tickers Yahoo could not supply (named by the
    pull script). Names neither source returned are absent. That is
    a coverage bias on top of the universe restriction. (D6) No
    delisting return. A name that stops printing is dropped from the
    leg that day.
  - Published (summary, equal-weight, broad US, 1927-2020): the
    highest-clarity WML six-month return is 5.67% (11.34% annualized)
    versus 2.53% (5.06% annualized) for unconditional momentum,
    t-stat 8.11. This adaptation is not that test.

ALGORITHM INTUITION:
  Two stocks can rise the same amount over a year. One stair-steps.
  The other whipsaws and lands at the same price. The stair-step has
  a high R-squared of price on time. The claim is that ordinary
  momentum works only when that path was clean, so the strategy keeps
  the clean winners and shorts the clean losers, and ignores the
  jagged paths.

WHEN IT WORKS:
  In the paper, in smaller stocks, in high-sentiment periods, and
  inside the 1927-2020 broad panel, where the clean-trend winner
  minus loser spread is about twice unconditional momentum. Momentum
  crashes are described as less severe as clarity rises. None of
  that is a claim about the S&P 500 after 1996.

WHEN IT DOESN'T:
  Large-cap momentum has been weak for long stretches, and this
  universe is large-cap. A dollar-neutral book still loses when
  clean losers rebound harder than clean winners (a momentum crash
  that happens to be "clear"). Missing delisting returns bias the
  short leg. Coverage holes from Yahoo and FMP are not the CRSP panel.

PAPER-UNIQUE ITEMS:
  - Double sort: momentum quintile, then price-on-time R-squared
    quintile inside it. Not a product of slope and R-squared (Clenow).
  - R-squared is on the price level, not the log price.
  - Formation skips the signal month. Minimum 200 daily prices.
  - Hold: six months, overlapping, equal weight.
  - Headline: high-clarity WML. Long-only winners are a second mode.
  - Universe: S&P 500 PIT adaptation. Not the paper's universe.

DRAWDOWN ANATOMY:
  Observed on the long-short book, 1997-03-03 to 2026-11-06, 357 cohorts,
  762 names with prices (415 PIT names absent; FMP returned HTTP 429 and
  filled none):
  1. 2000-03-27 to 2023-02-02, -94.90%, not recovered. The dollar-neutral
     high-clarity spread lost for two decades. Large-cap momentum has
     been weak, and the summary says the clarity effect is stronger in
     small stocks, which this universe does not hold.
  2. 1998-12-29 to 1999-06-14, -29.52%, recovered 1999-12-03.
  3. 1998-08-19 to 1998-10-07, -12.66%, recovered 1998-12-21.
  Long-short: CAGR -6.67%, vol 25.67%, Sharpe -0.139, MaxDD -94.90%.
  Long-only high-clarity winners: CAGR 11.22%, vol 22.00%, Sharpe 0.594,
  MaxDD -52.93%.
  Published broad-US equal-weight high-clarity WML is 5.67% per six
  months (11.34% annualized). Verdict: MISMATCH. This is an S&P 500
  adaptation, equal-weighted, with a coverage hole, and the long-short
  spread does not show the published premium.

WHERE TO FIND RESULTS:
  - Paper map: not added (sandbox).
  - Validation script: python3 research/sandbox/sandbox_strategy_trendedmom.py
  - Spec: docs/specs/strategy_trendedmom.md
  - Source capture: docs/literature/cai_2024_trendedmom/source.md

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
    drawdown_episodes,
    fmp_report,
    fmt_perf,
    load_sp500_ohlcv,
    month_ends,
    perf,
    runner_simple_returns,
    wide_field,
)

from algo import Algo  # noqa: E402
from data.investable_universe import members_on  # noqa: E402

TRENDEDMOM_MODE_REGISTRY = {
    "ls_ew": {
        "tickers": {"universe": "SP500_PIT"},
        "params": {"book": "ls"},
        "description": "S&P 500 PIT adaptation: high-clarity winner minus high-clarity loser, EW, 6-month overlap.",
    },
    "longonly_ew": {
        "tickers": {"universe": "SP500_PIT"},
        "params": {"book": "long"},
        "description": "Same sort, long the high-clarity winners only. No short leg.",
    },
}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["litscan_sp500_ohlcv.parquet"],
    "csv": ["data/membership/sp500.csv"],
}


def _rsq(y: np.ndarray) -> float:
    mask = np.isfinite(y)
    yy = y[mask]
    n = yy.size
    if n < 200:
        return np.nan
    x = np.arange(n, dtype=float)
    x -= x.mean()
    yc = yy - yy.mean()
    vx = float(np.dot(x, x))
    vy = float(np.dot(yc, yc))
    if vx <= 0 or vy <= 0:
        return np.nan
    return float(np.dot(x, yc) ** 2 / (vx * vy))


def _quintile(s: pd.Series) -> pd.Series:
    if s.notna().sum() < 5:
        return pd.Series(np.nan, index=s.index)
    # rank first so identical values still fill five bins
    return pd.qcut(s.rank(method="first"), 5, labels=False).astype(float)


def _cohorts(close: pd.DataFrame) -> list[tuple]:
    me = list(month_ends(close.index))
    cohorts = []
    for i in range(13, len(me) - 1):
        sig = me[i]
        t_end = me[i - 1]
        t_start = me[i - 13]
        members = set(members_on("sp500", sig.date().isoformat()))
        cols = [c for c in close.columns if c in members]
        if len(cols) < 50:
            continue
        px = close[cols]
        p0 = px.loc[:t_start].iloc[-1] if (px.index <= t_start).any() else None
        p1 = px.loc[:t_end].iloc[-1] if (px.index <= t_end).any() else None
        if p0 is None or p1 is None:
            continue
        # Use the month-end rows themselves when present.
        if t_start in px.index:
            p0 = px.loc[t_start]
        if t_end in px.index:
            p1 = px.loc[t_end]
        mom = p1 / p0 - 1.0
        window = px.loc[(px.index > t_start) & (px.index <= t_end)]
        rsq = pd.Series({c: _rsq(window[c].to_numpy(dtype=float)) for c in cols})
        ok = mom.replace([np.inf, -np.inf], np.nan).notna() & rsq.notna()
        mom = mom[ok]
        rsq = rsq[ok]
        if len(mom) < 50:
            continue
        mq = _quintile(mom)
        tc = pd.Series(np.nan, index=mom.index)
        for q in range(5):
            names = mq[mq == q].index
            if len(names) < 5:
                tc[:] = np.nan
                break
            tc.loc[names] = _quintile(rsq.loc[names])
        if tc.isna().any():
            continue
        longs = list(tc[(mq == 4) & (tc == 4)].index)
        shorts = list(tc[(mq == 0) & (tc == 4)].index)
        if len(longs) < 1 or len(shorts) < 1:
            continue
        end = me[i + 6] if i + 6 < len(me) else close.index[-1]
        cohorts.append((sig, end, longs, shorts))
    return cohorts


def compute_returns(close: pd.DataFrame, book: str = "ls") -> pd.Series:
    close = close.sort_index()
    # fill_method=None: a missing print stays missing. The default pad would
    # invent a zero return on a halted or uncovered name.
    rets = close.pct_change(fill_method=None)
    cohorts = _cohorts(close)
    idx = close.index
    out = np.full(len(idx), np.nan)
    if not cohorts:
        r = pd.Series(out, index=idx, name=book)
        r.attrs["n_cohorts"] = 0
        return r
    loc = {dt: i for i, dt in enumerate(idx)}
    # Signal at the close of `sig` earns sessions sig+1 through `end` inclusive.
    bounds = []
    for sig, end, longs, shorts in cohorts:
        i0 = loc[sig] + 1
        i1 = int(idx.searchsorted(end, side="right") - 1)
        if i0 <= i1:
            bounds.append((i0, i1, longs, shorts))
    active: list[tuple] = []
    nxt = 0
    bounds.sort()
    for i in range(len(idx)):
        while nxt < len(bounds) and bounds[nxt][0] == i:
            active.append(bounds[nxt])
            nxt += 1
        active = [c for c in active if i <= c[1]]
        if not active:
            continue
        row = rets.iloc[i]
        spreads = []
        for _, _, longs, shorts in active:
            lv = row.reindex(longs).dropna()
            if book == "long":
                if len(lv):
                    spreads.append(float(lv.mean()))
                continue
            sv = row.reindex(shorts).dropna()
            if len(lv) and len(sv):
                spreads.append(float(lv.mean() - sv.mean()))
        if spreads:
            out[i] = float(np.mean(spreads))
    r = pd.Series(out, index=idx, name=book)
    r.attrs["n_cohorts"] = len(cohorts)
    return r


def decision_weights(close: pd.DataFrame, book: str = "ls") -> pd.DataFrame:
    """Cohort weights known at the signal close. The runner starts them next session.

    Each active cohort is equal-weight within the leg. Long-short legs are
    +1/2 and -1/2. Overlapping cohorts are averaged. Names are not dropped
    because today's print is missing: a missing close contributes nothing
    in the runner sum.
    """
    cohorts = _cohorts(close)
    idx = close.index
    if not cohorts:
        return pd.DataFrame(index=idx)
    names = sorted({ticker for _, _, longs, shorts in cohorts for ticker in list(longs) + list(shorts)})
    loc = {dt: i for i, dt in enumerate(idx)}
    bounds = []
    for sig, end, longs, shorts in cohorts:
        i0 = loc[sig] + 1
        i1 = int(idx.searchsorted(end, side="right") - 1)
        if i0 <= i1:
            bounds.append((i0, i1, longs, shorts))
    bounds.sort()
    earned = np.full((len(idx), len(names)), np.nan)
    name_at = {ticker: j for j, ticker in enumerate(names)}
    active: list[tuple] = []
    nxt = 0
    for i in range(len(idx)):
        while nxt < len(bounds) and bounds[nxt][0] == i:
            active.append(bounds[nxt])
            nxt += 1
        active = [c for c in active if i <= c[1]]
        if not active:
            continue
        acc = np.zeros(len(names))
        n_books = 0
        for _, _, longs, shorts in active:
            if book == "long":
                if not longs:
                    continue
                for ticker in longs:
                    acc[name_at[ticker]] += 1.0 / len(longs)
                n_books += 1
                continue
            if not longs or not shorts:
                continue
            for ticker in longs:
                acc[name_at[ticker]] += 0.5 / len(longs)
            for ticker in shorts:
                acc[name_at[ticker]] += -0.5 / len(shorts)
            n_books += 1
        if n_books:
            earned[i] = acc / n_books
    earned_df = pd.DataFrame(earned, index=idx, columns=names)
    # The book that earns day t was chosen at the prior close.
    out = pd.DataFrame(np.nan, index=idx, columns=names)
    if len(idx) >= 2:
        out.iloc[:-1] = earned_df.iloc[1:].to_numpy()
    out.attrs["n_cohorts"] = len(cohorts)
    return out


class TrendedMom(Algo):
    """S&P 500 PIT adaptation of the trend-clarity momentum double sort."""

    SELF_LOADING = True

    def __init__(self, mode: str = "ls_ew"):
        super().__init__()
        if mode not in TRENDEDMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown trendedmom mode: {mode}")
        self.mode = mode
        cfg = TRENDEDMOM_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        cfg = TRENDEDMOM_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        obj = TrendedMom(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_sp500_ohlcv.parquet")
            prices_daily = wide_field(load_sp500_ohlcv(), "close")
        weights = decision_weights(prices_daily, **self.params)
        if weights.empty or weights.shape[1] == 0:
            raise RuntimeError("trendedmom produced no cohort on this panel")
        result = algo_result_from_weights(prices_daily, weights, initial_wealth)
        result.mode = self.mode
        result.n_cohorts = int(weights.attrs.get("n_cohorts", 0))
        return result

    def run(self, close: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-09) run() used to wrap the result in a bare TrendedResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead. .n_cohorts lives on
        the AlgoResult itself (set by run_daily_direct).
        """
        return self.run_daily_direct(close)


def main():
    print("=" * 78)
    print("TRENDED MOMENTUM — S&P 500 PIT adaptation of Cai, Li, Keasey 2024")
    print("Published broad-US EW high-clarity WML: 5.67% per six months (11.34% ann.).")
    print("This is not that universe. Equal weight. No borrow cost on the short leg.")
    print("=" * 78)
    close = wide_field(load_sp500_ohlcv(), "close")
    print(f"Close panel: {close.shape[0]} days x {close.shape[1]} tickers")
    for mode in TRENDEDMOM_MODE_REGISTRY:
        res = TrendedMom.from_registry(mode).run(close)
        r = runner_simple_returns(res).dropna()
        print(f"{mode}: cohorts={res.n_cohorts}  {fmt_perf(perf(r))}")
        if mode == "ls_ew" and len(r):
            for ep in drawdown_episodes(r, 3):
                print(f"  dd {ep['peak']} -> {ep['trough']} {ep['depth'] * 100:.2f}% recovered {ep['recovered']}")
    print("FMP filled:", fmp_report() or "none")
    print("S&P builder: python3 data/pull_litscan_sp500.py")


if __name__ == "__main__":
    main()

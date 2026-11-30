#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carter "The 12% Solution" — 2026 update (BestFolio, Nov 1, 2026).

A monthly two-sleeve ETF rotation, as revised by Carter in November
2026 per BestFolio's strategies index. 60% of capital in the best
3-month momentum equity ETF (picked from SPY/QQQ/MDY), or SHY if cash
wins; 40% in the two best 3-month momentum hedge ETFs (picked from
BIL/JNK/TLT/USDU), 20% each. IWM is removed from the equity sleeve
versus the 2017 book rule, and the hedge sleeve goes from top-1-of-2
to top-2-of-4. Signals on the last tradable day of each month,
positions held until the next month's signal, executed the next
trading day.

SOURCE:
  - BestFolio strategies index, "New variant of The 12% Solution
    (Carter) — The 12% Solution (2026 update), Published Nov 1,
    2026 · Pro" (bestfolio.app/strategies, free index snippet):
    "Carter's revised rules from November 2026. Equity: best 3-month
    return of SPY/QQQ/MDY, or SHY if cash wins (IWM removed).
    Hedge: the two best 3-month returns of BIL/JNK/TLT/USDU, 20%
    each."
  - Replication status: LABELED VARIANT (rule from BestFolio's free
    index snippet; the full Pro strategy page, including its
    backtest numbers, is paywalled and was not available to this
    build, so there is NO published number to validate against).
  - What was implemented:
    - Universe: SPY, QQQ, MDY (equity sleeve); BIL, JNK, TLT, USDU
      (hedge sleeve); SHY (cash parking). All prices are Yahoo
      adjusted closes (total return), loaded from
      data/taa_prices.csv.
    - Signals on the last tradable day of each month M: 3-month
      momentum = P[M]/P[M-3]-1 on month-end closes (calendar
      months, PIT only).
    - Equity leg (60%): top-1 of SPY/QQQ/MDY by 3m momentum.
      Cash trigger: if none of the three outperforms SHY's 3m
      momentum ("cash wins"), the 60% goes to SHY instead.
    - Hedge leg (40%): top-2 of BIL/JNK/TLT/USDU by 3m momentum,
      20% each. No cash trigger on the hedge leg (BIL is itself a
      cash-like holding).
    - Execution: weights decided at month-end close apply from the
      next trading day (single B_d.shift(1)); no double-shifting.
    - No weights before the first month-end with full 3m momentum
      for all seven ranked ETFs AND SHY (the cash benchmark); incomplete
      signal months remain explicitly uninvested rather than carrying
      stale prior-month holdings.
  - Our deviations / assumptions:
    - 60/40 split: the snippet states the hedge leg as 20% each
      (two picks = 40%); the equity leg is therefore the remaining
      60%, matching the book's 60/40 structure. The snippet does
      not restate the equity weight explicitly.
    - "Cash wins" definition: interpreted as none of SPY/QQQ/MDY
      outperforming SHY's 3m momentum. This matches the book
      summary's phrasing ("If none of the ETFs outperform SHY")
      and is the natural reading of the snippet. An absolute
      phrasing (all three equity 3m momentums negative) is a
      possible alternative; __main__ prints a diagnostic counting
      months where the two phrasings disagree.
    - 3-month momentum on calendar-month month-end closes
      (mc/mc.shift(3)). A 63-trading-day lookback is materially
      identical; we use the monthly cadence to match the monthly
      rebalance.
    - USDU price history starts Dec 2013 (Yahoo adjusted), so the
      first tradeable signal is Mar 31, 2014 (positions effective
      Apr 1, 2014). No dollar proxy was substituted for pre-2014
      months; the variant is simply not measured before then.
      BestFolio's own backtest window for this variant is unknown
      (Pro page), so no window comparison is possible.
    - 2 bps costs on turnover (our assumption, carried over from
      the old-rule file; BestFolio's cost treatment is unknown).
    - "Next-day" execution is modeled with exactly one shift,
      applied in the returns (Convention A): res.B holds the
      weights decided at each month-end close (unshifted);
      portfolio returns use B_d.shift(1), so positions earn
      returns from the next trading day. This matches
      run_all_strategies.py's own formula, so full-library numbers
      would carry the same single-day lag — no double-shift
      anywhere.
    - All-NaN panel rows (US market holidays when the market was
      fully closed, plus stub weekend/future rows) are dropped
      before return math, as in strategy_carter12.py. Without
      this, pct_change zeroes the multi-day return spanning each
      holiday, which flattered the old rule's backtest by ~1pp
      CAGR in testing. The variant uses the same convention so
      variant-vs-old-rule comparisons are apples-to-apples.
  - Validation: NONE AVAILABLE — BestFolio's Pro page numbers
    were not accessible, so this file reports its own measured
    numbers only (see __main__ output) and makes NO replication
    claim. The old-rule root file (strategy_carter12.py) measured
    12.06%/1.03/-20.48% on 2008-03-31 -> 2026-10-09; the variant's
    window starts 2014, so the two are NOT directly comparable
    without a same-window cut (see __main__ comparison note).

ALGORITHM INTUITION:
  The same two-sleeve momentum bet as the 2017 book rule, with two
  revisions. Dropping IWM removes the weakest, choppiest equity
  sleeve (small-caps whipsawed the old ranker in 2015-2016 and
  2022). Widening the hedge sleeve to top-2-of-4 diversifies the
  ballast: instead of a single all-or-nothing duration-or-credit
  bet, the 40% splits between the two currently-strongest
  defensive assets, and BIL/USDU give the hedge leg genuine
  cash-like and dollar options the old TLT/JNK pair lacked. The
  cash trigger is the drawdown guard: when no equity sleeve beats
  cash, parking the equity leg in SHY converts a grinding bear
  into a flat line while the hedge leg still earns the crisis bid.

WHEN IT WORKS:
  Persistent leadership regimes: one equity style leads for
  several months (e.g. QQQ through 2020 and 2023-2024) — the 3m
  ranker latches on and compounds. Falling-rate bears: the cash
  trigger sidesteps the equity leg while TLT's crisis bid pays
  the hedge leg. Hedge diversification: when duration and credit
  diverge, holding the top two instead of one smooths the 40%.
WHEN IT DOESN'T:
  Whipsaw leadership: the 3m ranker buys last month's winner just
  as it reverses — rotation drag vs buy-and-hold. Rising-rate
  bears (2022): the cash trigger parks equities in SHY, but the
  hedge leg's bond picks can still fall together (TLT -31% in
  2022; JNK fell into the credit selloff), and BIL at 20% only
  cushions half the hedge leg. V-shaped crashes (2020): the
  monthly cadence is mid-crash before the trigger fires, then
  slow to re-enter. Concentration: holding ONE equity ETF at 60%
  (often QQQ) can underperform a diversified 60% in regime
  transitions.

PAPER-UNIQUE ITEMS:
  - Asymmetric two-sleeve momentum: 60% equity / 40% hedge, each
    sleeve independently ranks its own universe by 3m momentum —
    not a single cross-asset rank.
  - Equity sleeve: winner-take-all (full 60% to ONE equity ETF or
    SHY); hedge sleeve: top-2, 20% each (not winner-take-all).
  - IWM removed from the equity universe (2017 book rule had four
    equity candidates); hedge universe widened from TLT/JNK to
    BIL/JNK/TLT/USDU.
  - Cash trigger ONLY on the equity leg, on a RELATIVE condition
    (none of the three equity ETFs outperform SHY's 3m momentum),
    per the snippet's "or SHY if cash wins" plus the book
    summary's phrasing. The old root file used an absolute
    phrasing (all four negative); the diagnostic in __main__
    counts months where the two phrasings disagree for this
    three-asset universe.
  - Monthly rebalance, 2-4 trades a month by construction.
  - First signal Mar 31, 2014, forced by USDU's Dec 2013 inception.

DRAWDOWN ANATOMY (all [observed], signals 2014-03-31 -> 2026-10-30,
holiday rows dropped, single shift in returns):
  - Nov 2021 - Mar 2023: -14.03% (peak 2021-11-19, trough
    2023-03-17; the worst episode). Cause: 2022 inflation/rate-shock
    bear. Mechanism: entered 2022 in 60% QQQ / 20% TLT / 20% USDU
    (Nov 2021 signal); the cash trigger fired at the Jan 31, 2022
    signal -> 60% SHY + 20% BIL / 20% USDU from February, and the
    portfolio sat in cash-like holdings through mid-2022, but
    re-risk whipsaws later in 2022 and early 2023 extended the
    episode to Mar 2023. Calendar 2022: -11.38%. Lesson: the
    diversified hedge leg cushioned the episode versus the old
    rule's -20.48% MaxDD on the same window, but the monthly
    cadence still whipsaws on re-entry.
  - Jul 2015 - Jan 2016: -11.53% (peak 2015-07-20, trough
    2016-01-27). Cause: Aug 2015 China scare + Jan 2016 oil/China
    selloff, with chop between. Mechanism: held 60% QQQ / 20% BIL /
    20% USDU through both legs (Jul and Dec 2015 signals); the
    cash trigger did not fire and the hedge leg sat in cash-like
    assets rather than TLT, so there was no duration bid to offset
    the equity drawdown. Calendar 2015 overall: -0.56%. Lesson:
    when the hedge ranker prefers BIL/USDU, the 40% provides
    stability but no crisis alpha — the equity leg's drawdown
    passes through almost unhedged.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row added on promotion,
    Nov 3, 2026)
  - Full library run: pending next full run after promotion
  - Strategy-specific: __main__ output of this file (full-window
    stats, SPY same-window stats, cash-trigger diagnostic,
    current holdings)
  - Plots: none (sandbox-only)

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

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

DATA_SOURCES = {
    "yahoo": ["BIL", "JNK", "MDY", "QQQ", "SHY", "SPY", "TLT", "USDU"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

MOM_MONTHS = 3  # 3-month momentum lookback (calendar months, month-end)
EQ_W = 0.60  # equity-sleeve weight
HEDGE_EACH = 0.20  # per-pick hedge weight (top-2 => 40%)
COST_BPS = 0.0002  # 2 bps on traded value (our assumption)

_TICKERS = {
    "equity1": "SPY",  # large-cap equity candidate
    "equity2": "QQQ",  # Nasdaq-100 equity candidate
    "equity3": "MDY",  # mid-cap equity candidate
    "hedge1": "BIL",  # T-bill hedge candidate
    "hedge2": "JNK",  # high-yield bond candidate
    "hedge3": "TLT",  # long-Treasury bond candidate
    "hedge4": "USDU",  # dollar-bull hedge candidate
    "cash": "SHY",  # cash parking for the equity leg's trigger
}
EQUITY_ROLES = ["equity1", "equity2", "equity3"]
HEDGE_ROLES = ["hedge1", "hedge2", "hedge3", "hedge4"]
CASH_ROLE = "cash"

CARTER12_2026_MODE_REGISTRY = {
    "carter12_2026": {
        "tickers": _TICKERS,
        "label": (
            'Carter "The 12% Solution" 2026 update (BestFolio Nov 2026): '
            "60% top-1-of-3 equity by 3m momentum or SHY if cash wins, "
            "40% top-2-of-4 hedge by 3m momentum, 20% each; IWM removed"
        ),
        "citation": (
            "Labeled variant from BestFolio's free strategies-index "
            "snippet (Nov 1, 2026, Pro page); no published numbers "
            "available for validation."
        ),
    },
}

MODE_REGISTRY = CARTER12_2026_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Carter122026": ["carter12_2026"]}


class Carter122026(Algo):
    """Carter "The 12% Solution" 2026 update, labeled variant."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="carter12_2026", **kwargs):
        key = mode.lower()
        if key not in CARTER12_2026_MODE_REGISTRY:
            raise ValueError(f"Unknown Carter12_2026 mode: {mode}")
        cfg = CARTER12_2026_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return Carter122026(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="carter12_2026", **kwargs):
        super().__init__(min_history_months=6, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity_tickers = [self.tickers[r] for r in EQUITY_ROLES]
        self.hedge_tickers = [self.tickers[r] for r in HEDGE_ROLES]
        self.cash_ticker = self.tickers[CASH_ROLE]
        self.universe = self.equity_tickers + self.hedge_tickers + [self.cash_ticker]

    def required_tickers(self):
        return list(self.universe)

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        px = px.sort_index().astype(float)
        px = px[px.index.dayofweek < 5]  # trading days only
        missing = [t for t in self.universe if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing columns: {missing}")
        px = px[self.universe]
        px = px.dropna(how="all")
        if px[self.universe].isna().all().any():
            empty = [t for t in self.universe if px[t].isna().all()]
            raise ValueError(f"taa_prices.csv has no data for: {empty}")
        return px

    def _compute_monthly_weights(self, px):
        months = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        mc = px.loc[months]
        mom = mc / mc.shift(MOM_MONTHS) - 1.0  # 3m momentum, PIT

        cols = list(self.universe)
        B = pd.DataFrame(0.0, index=months, columns=cols)
        diag = []  # (date, rel_trigger, abs_trigger)

        for rdate in months:
            mrow = mom.loc[rdate]
            eq = mrow[self.equity_tickers]
            hd = mrow[self.hedge_tickers]
            if eq.isna().any() or hd.isna().any() or not np.isfinite(mrow[self.cash_ticker]):
                continue  # every ranked series, including SHY momentum, must be valid

            # Cash trigger (spec phrasing): none of the three equity
            # ETFs outperform SHY's 3m momentum.
            rel_trigger = bool((eq < mrow[self.cash_ticker]).all())
            # Alternate absolute phrasing: all three equity 3m
            # momentums negative. Diagnostic only.
            abs_trigger = bool((eq < 0).all())
            diag.append((rdate, rel_trigger, abs_trigger))

            if rel_trigger:
                eq_pick = self.cash_ticker
            else:
                eq_pick = eq.idxmax()
            hedge_picks = hd.nlargest(2).index.tolist()

            B.loc[rdate, eq_pick] = EQ_W
            for pick in hedge_picks:
                B.loc[rdate, pick] = HEDGE_EACH

        diag = pd.DataFrame(diag, columns=["date", "rel_trigger", "abs_trigger"])
        if not diag.empty:
            diag = diag.set_index("date")

        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B, diag
        first_r = B.index[active][0]
        # Keep explicit zero rows for months with incomplete signal data.
        # Forward-filling here would silently carry stale holdings through a
        # month that the documented rule says to leave uninvested.
        B = B.loc[first_r:].reindex(months).fillna(0.0)

        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Carter12_2026 weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B, diag

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m, diag = self._compute_monthly_weights(px)
        self._diag = diag
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        cols = list(self.universe)
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] holds the weights DECIDED at close t
        # (unshifted). The single execution lag is applied once, in the
        # returns: positions decided at month-end close earn returns from
        # the next trading day. NOT double-shifted.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        B_s = B_d.shift(1).fillna(0.0)
        turnover = B_s.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_s * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = ["Carter122026", "CARTER12_2026_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity):
    """CAGR / Sharpe / MaxDD on a daily equity curve (repo convention)."""
    equity = equity.dropna()
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    return float(s["CAGR"]), float(s["Sharpe"]), float(s["MaxDD"])


def _top_drawdowns(equity, n=3):
    dd = equity / equity.cummax() - 1.0
    episodes = []
    work = dd.copy()
    for _ in range(n):
        trough = work.idxmin()
        if work.loc[trough] >= -0.01:
            break
        peak = equity.loc[:trough].idxmax()
        episodes.append((float(work.loc[trough]), peak.date(), trough.date()))
        work.loc[peak:] = 0.0
    return episodes


def main():
    import warnings

    warnings.filterwarnings("ignore")
    for mode in CARTER12_2026_MODE_REGISTRY:
        print(f"\n--- {mode}: {CARTER12_2026_MODE_REGISTRY[mode]['label']} ---", flush=True)
        algo = Carter122026.from_registry(mode)
        res = algo.run(None)
        port = res.port_rets_.dropna()
        eq = (1.0 + port).cumprod()
        eq.index = pd.to_datetime(eq.index)

        cagr, sharpe, maxdd = _stats(eq)
        spy = algo._load_prices()["SPY"]
        spy_eq = (1.0 + spy.pct_change(fill_method=None).fillna(0.0)).cumprod().loc[eq.index]
        spy_eq = spy_eq / spy_eq.iloc[0]
        s_cagr, s_sharpe, s_maxdd = _stats(spy_eq)

        td = getattr(algo, "_diag", pd.DataFrame())
        n_sig = len(td)
        n_rel = int(td["rel_trigger"].sum()) if n_sig else 0
        n_dis = int((td["rel_trigger"] != td["abs_trigger"]).sum()) if n_sig else 0

        last_sig = res.B[res.B.sum(axis=1) > 1e-12].index.max()
        hold = res.B.loc[last_sig]
        hold = hold[hold > 1e-9].to_dict()

        print(f"  window        {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  full window   CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  MaxDD {maxdd:7.2%}")
        print(f"  SPY same win. CAGR {s_cagr:7.2%}  Sharpe {s_sharpe:5.2f}  MaxDD {s_maxdd:7.2%}")
        print(
            f"  signals       {n_sig} months; cash-wins (relative) {n_rel}; relative-vs-absolute disagreements {n_dis}"
        )
        print(f"  top drawdowns (depth, peak, trough): {_top_drawdowns(eq)}")
        print(f"  last holdings (signal {last_sig.date()}): {hold}")


if __name__ == "__main__":
    main()

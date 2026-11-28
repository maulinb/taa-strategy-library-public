#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Tom DeMark, "The New Science of Technical Analysis"
    (Wiley, 1994), ch. on TD Sequential. Rules cross-checked against public
    references:
      https://oxfordstrat.com/indicators/td-sequential-2/
      https://blog.ueex.com/demark-indicators/
      https://www.mql5.com/en/blogs/post/750147
  - Status: labeled reconstruction (book rules are published and widely
    documented; we implement the core Setup/Countdown without DeMark's
    proprietary qualifiers such as TDST perfection/recycling refinements).
  - What we implemented: TD Setup (9 consecutive closes vs close 4 bars
    earlier) and TD Countdown (13 closes vs low/high 2 bars earlier, not
    necessarily consecutive; opposite setup cancels), traded long-only on
    SPY with T-bill cash.
  - Our deviations: DeMark's full system includes setup perfection,
    intersection, TDST, and countdown qualifiers — we implement the core
    9/13 counts only. Signals execute at the next open. No published
    backtested CAGR exists to replicate (DeMark published anecdotal
    turning-point calls, not a return series).
  - Validation: run main() for our numbers.

DEMARK TD SEQUENTIAL (daily timing on SPY)
==========================================
DeMark's exhaustion indicator in two phases:
  Phase 1 — TD Setup: 9 CONSECUTIVE closes each lower (buy) / higher (sell)
  than the close 4 trading days earlier. A completed 9 flags a stretched,
  potentially exhausting move.
  Phase 2 — TD Countdown: after a completed setup, count closes lower/equal
  (buy) / higher/equal (sell) than the low/high 2 trading days earlier.
  These need NOT be consecutive; count to 13. An opposite-direction setup
  cancels an active countdown.
A completed 9/13 is read as maximum exhaustion -> fade the prevailing move
(counter-trend by construction).

Our portfolio implementation (long-only):
  tdseq_9  - buy setup completes -> 100% SPY; sell setup completes ->
             100% BIL. Hold until the opposite setup completes.
  tdseq_13 - same, but entries require the full 9+13 countdown; a sell
             setup completing cancels/flattens even mid-countdown.

Modes:
  tdseq_9   - trade the completed 9 setups
  tdseq_13  - require the full 13 countdown

ALGORITHM INTUITION:
  Bets that persistent one-directional pressure (nine straight
  lower-vs-4-days-ago closes) exhausts itself and that the deeper 13-count
  marks the point of maximum seller/buyer depletion — a counter-trend,
  mean-reversion bet on trend exhaustion rather than trend continuation.

WHEN IT WORKS:
  Climactic selloffs and blowoff tops where exhaustion is real — the
  indicator was designed for exactly those "everyone has sold/bought"
  moments. Choppy, range-bound tapes where completed setups oscillate and
  each fade is quickly rewarded.

WHEN IT DOESN'T:
  Strong persistent trends: a completed buy 9/13 in a grinding bear market
  (or sell 9/13 in a melt-up) fades into continuing pressure — exhaustion
  signals arrive early and repeatedly against a dominant trend. Counter-trend
  systems bleed in trending regimes by construction.

PAPER-UNIQUE ITEMS:
  The 4-bar-ago comparison for Setup and the 2-bar-ago low/high comparison
  for Countdown (with non-consecutive counting and opposite-setup
  cancellation) are DeMark's signature mechanics. We omit his perfection /
  TDST / qualifier overlays — flagged in SOURCE as a labeled
  reconstruction, not a full replication.

DRAWDOWN ANATOMY:
  - Episode: grinding bear markets (e.g., 2000-2002, 2008)
    Cause: persistent trend vs counter-trend signal
    Mechanism: buy setups complete into an ongoing decline; each "exhaustion"
    fade catches another leg down. The 13-countdown mode waits longer but
    still buys falling knives in a waterfall decline.
    Recovery: when the trend finally breaks, the long position participates
    in the rebound.
    Lesson: exhaustion is not reversal — in waterfall declines, fade signals
    need a trend-break confirmation, not just a count.
    [inferred from strategy type; check validation output]
  - Episode: melt-up bull markets (e.g., 2019-2021)
    Cause: sell setups complete into rising prices
    Mechanism: long-only implementation flattens on sell 9/13 and sits in
    T-bills while the melt-up continues.
    Recovery: next buy setup re-enters.
    Lesson: the long-only adaptation turns sell signals into whipsaw risk
    in strong bulls.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_tdseq.py")
  - Strategy-specific: data/tdseq_validation.csv (written by main())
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

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.loaders import read_ohlc_parquet, tb3ms_daily

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["TB3MS"],
    "parquet": ["spy_ohlc_daily.parquet"],
    "csv": ["fred_cache.csv", "tdseq_validation.csv"],
}

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CITATIONS = {
    "DeMark-TDSequential": (
        "Tom DeMark (1994). The New Science of Technical "
        "Analysis. Wiley. TD Sequential: Setup 9 "
        "(consecutive closes vs close 4 bars earlier), "
        "Countdown 13 (closes vs low/high 2 bars "
        "earlier, non-consecutive)."
    ),
}

ASSUMPTIONS = [
    "A1: Core 9/13 counts only; perfection/TDST/qualifier overlays omitted.",
    "A2: Signals complete at close t; positions change at open t+1.",
    "A3: Long-only: buy setup -> 100% SPY; sell setup -> 100% BIL.",
    "A4: Opposite setup cancels an active countdown (per DeMark).",
    "A5: Flat earns the T-bill rate (TB3MS, forward-filled daily).",
]

CASH = "BIL"
SETUP_N = 9
COUNTDOWN_N = 13


def _load_spy_ohlc():
    return read_ohlc_parquet(os.path.join(DATA, "spy_ohlc_daily.parquet"), "data/spy_ohlc_daily.parquet missing.")


def _load_cash_rate(dates):
    return tb3ms_daily(os.path.join(DATA, "fred_cache.csv"), dates)


def _td_signals(spy):
    """Compute TD Setup/Countdown completion series (no lookahead).

    Returns DataFrame with boolean columns:
      buy_setup_done / sell_setup_done   - completed 9 at day t
      buy_cd_done / sell_cd_done         - completed 13 countdown at day t
    """
    c = spy["close"].values
    h = spy["high"].values
    lo = spy["low"].values
    n = len(spy)

    buy_setup = np.zeros(n, dtype=bool)
    sell_setup = np.zeros(n, dtype=bool)
    buy_cd = np.zeros(n, dtype=bool)
    sell_cd = np.zeros(n, dtype=bool)

    # --- Setup: 9 consecutive closes vs close 4 bars earlier ---
    buy_run = np.zeros(n, dtype=int)
    sell_run = np.zeros(n, dtype=int)
    for i in range(4, n):
        if c[i] < c[i - 4]:
            buy_run[i] = (buy_run[i - 1] + 1) if i > 4 else 1
        if c[i] > c[i - 4]:
            sell_run[i] = (sell_run[i - 1] + 1) if i > 4 else 1
    buy_setup = buy_run >= SETUP_N
    sell_setup = sell_run >= SETUP_N
    # Completion day = first day the run reaches 9
    buy_setup_done = buy_setup & ~(np.roll(buy_setup, 1))
    sell_setup_done = sell_setup & ~(np.roll(sell_setup, 1))
    buy_setup_done[0] = False
    sell_setup_done[0] = False

    # --- Countdown: 13 closes vs low/high 2 bars earlier (non-consecutive),
    #     cancelled by an opposite setup. ---
    buy_count = 0
    sell_count = 0
    buy_cd_active = False
    sell_cd_active = False
    for i in range(4, n):
        # setup completions toggle countdown state
        if buy_setup_done[i]:
            buy_cd_active = True
            buy_count = 0
            sell_cd_active = False  # opposite setup cancels
            sell_count = 0
        if sell_setup_done[i]:
            sell_cd_active = True
            sell_count = 0
            buy_cd_active = False
            buy_count = 0
        if buy_cd_active and i >= 2 and c[i] <= lo[i - 2]:
            buy_count += 1
            if buy_count == COUNTDOWN_N:
                buy_cd[i] = True
                buy_cd_active = False
                buy_count = 0
        if sell_cd_active and i >= 2 and c[i] >= h[i - 2]:
            sell_count += 1
            if sell_count == COUNTDOWN_N:
                sell_cd[i] = True
                sell_cd_active = False
                sell_count = 0

    return pd.DataFrame(
        {
            "buy_setup_done": buy_setup_done,
            "sell_setup_done": sell_setup_done,
            "buy_cd_done": buy_cd,
            "sell_cd_done": sell_cd,
        },
        index=spy.index,
    )


def _position_from_signals(sig, mode):
    """Long-only state machine; signal at close t -> position from t+1."""
    n = len(sig)
    pos = np.zeros(n)
    state = 0.0  # start flat
    bs = sig["buy_setup_done"].values
    ss = sig["sell_setup_done"].values
    bc = sig["buy_cd_done"].values
    sc = sig["sell_cd_done"].values
    for i in range(n):
        if mode == "tdseq_9":
            if bs[i]:
                state = 1.0
            elif ss[i]:
                state = 0.0
        else:  # tdseq_13
            if bc[i]:
                state = 1.0
            elif sc[i] or ss[i]:
                # completed sell countdown OR fresh sell setup flattens
                state = 0.0
        pos[i] = state
    s = pd.Series(pos, index=sig.index)
    # Convention A: return decision-date weights (decision at close t);
    # the caller/runner applies the single shift for next-day execution.
    # (Fixed Oct 13 2026: was pre-shifted here, which the runner then
    # shifted a second day.)
    return s.fillna(0.0)


class TDSequential(Algo):
    """DeMark TD Sequential timing on SPY (daily, long-only)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="tdseq_9", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = ["SPY", CASH]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="tdseq_9", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown TDSequential mode: {mode}")
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, spy_ohlc, initial_wealth=1.0):
        spy = spy_ohlc.sort_index()
        dates = spy.index
        sig = _td_signals(spy)
        # Decision-date weights (Convention A); the runner's B.shift(1)
        # applies next-day execution.
        w_spy = _position_from_signals(sig, self.mode).values
        cash_r = _load_cash_rate(dates)
        cr = cash_r.values if hasattr(cash_r, "values") else np.asarray(cash_r)
        spy_r = spy["close"].pct_change(fill_method=None).fillna(0.0).values

        # File's own equity: signal at t-1 earns day t (close-to-close
        # approximation of next-open execution).
        w_exec = pd.Series(w_spy, index=dates).shift(1).fillna(0.0).values
        port_r = w_exec * spy_r + (1.0 - w_exec) * cr
        equity = pd.Series(initial_wealth * np.cumprod(1.0 + port_r), index=dates)

        B_d = pd.DataFrame(0.0, index=dates, columns=self.tickers)
        B_d["SPY"] = w_spy
        B_d[CASH] = 1.0 - w_spy
        X_d = pd.DataFrame(index=dates, columns=self.tickers, dtype=float)
        X_d["SPY"] = 1.0 + spy_r
        X_d[CASH] = 1.0 + cr
        X_d = X_d.fillna(1.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.equity_ = equity
        res.signals_ = sig
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(_load_spy_ohlc())


MODE_REGISTRY = {
    "tdseq_9": TDSequential,
    "tdseq_13": TDSequential,
}


from taa_common.metrics import stats_2e707b8 as _stats


def main():
    print("Loading SPY daily OHLC...")
    spy = _load_spy_ohlc()
    rows = []
    for mode in MODE_REGISTRY:
        algo = TDSequential.from_registry(mode)
        res = algo.run_daily_direct(spy)
        eq = res.equity_
        # Trim pre-first-signal warmup
        first = (res.B["SPY"].abs() > 1e-12).idxmax()
        eq = eq.loc[first:]
        s = _stats(eq)
        sig = res.signals_
        n9 = int(sig["buy_setup_done"].sum() + sig["sell_setup_done"].sum())
        n13 = int(sig["buy_cd_done"].sum() + sig["sell_cd_done"].sum())
        print(
            f"{mode:10s} {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}  "
            f"setups9={n9} countdowns13={n13}"
        )
        rows.append(
            {
                "mode": mode,
                "n_setups9": n9,
                "n_countdowns13": n13,
                "start": eq.index[0].date(),
                "end": eq.index[-1].date(),
                **s,
            }
        )
    out = os.path.join(DATA, "tdseq_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()

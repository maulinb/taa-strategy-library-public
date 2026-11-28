#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Toby Crabel, "Day Trading with Short Term Price Patterns"
    (1990) — the NR7 (narrowest range of the last 7 days) pattern, plus his
    Stocks & Commodities articles on the Opening Range Breakout (V. 6:9,
    1988). Rules cross-checked against public summaries, e.g.
      https://therobusttrader.com/title-nr7-trading-strategy-the-narrow-range-7-by-toby-crabel/
      https://github.com/timcodes/strategyvisualizer/blob/HEAD/strategy-library/038-nr7-breakout.md
  - Status: labeled reconstruction / daily-bar adaptation.
  - What we implemented: NR7 detection on daily SPY OHLC; OCO-style bracket
    (buy stop at NR7 high, sell stop at NR7 low) simulated on the NEXT
    trading day's OHLC; long-only; two exit variants.
  - Our deviations: Crabel's original is an INTRADAY day-trade on futures
    (enter on the break, exit at the session close, often with a stop at the
    opposite extreme). We adapt to daily bars on SPY: the bracket fills at
    the NR7 extreme (or the open on gap-throughs); exits are same-day close
    (daytrade mode) or a 5-day time stop with the opposite extreme as the
    stop (swing mode). Short breaks are skipped (long-only).
  - Validation: run main() for our numbers. Crabel published pattern
    statistics (expansion tendency after NR7), not a single backtested
    CAGR to replicate — there is no published number to match.
  - NOTE 2026-10-13: B now shifted back one day (B[t]=w[t+1]) so the runner's B.shift(1) credits each held day's close-to-close return (was missing entry days and adding a spurious post-exit day).
  - NOTE 2026-10-15: entry-day returns are now fill-aware. The replay
    records each entry day's exact fill->close relative (c[i]/fill, fill =
    NR7 high or the open on gap-throughs) and run_daily_direct overrides
    X_d["SPY"] on entry days with it, so the runner credits fill->close
    instead of the full close-to-close. The pre-entry overnight gap no
    longer inflates daytrade returns (same issue class as dualthrust's
    Oct-12 open-to-open fix). Holding/exit days keep close-to-close,
    matching the replay's mark-to-market; runner-convention equity now
    equals res.equity_ exactly.

CRABEL NR7 BREAKOUT (daily-bar adaptation)
==========================================
Crabel's core observation: volatility contracts and expands in cycles. A
day whose high-low range is the narrowest of the last 7 sessions (NR7)
flags maximum short-term agreement; the next day's range tends to EXPAND,
and price tends to trend away from the break of the NR7 bar's extremes.

Rules (per the published pattern):
  1. At the close, flag NR7: range(t) == min(range(t-6..t)).
  2. Next session: buy stop at NR7 high, sell stop at NR7 low (OCO — first
     fill cancels the other). Stop-loss at the opposite extreme.
  3. Crabel's exit: close of the same session (day trade).

Our daily implementation:
  - Signal computed at close t; bracket is live for day t+1 only.
  - Fill logic on day t+1 OHLC: if open >= NR7 high -> filled at open;
    elif high >= NR7 high -> filled at NR7 high (stop price). Short side
    mirrored but skipped (long-only); if neither extreme is touched, no
    trade that day.
  - nr7_daytrade: exit at t+1's close.
  - nr7_swing: hold up to 5 trading days; stop out at the close if
    close < NR7 low (the opposite extreme); time exit at t+5 close.
  - Flat days earn the T-bill rate.

Modes:
  nr7_daytrade - enter on NR7-high break, exit same-day close
  nr7_swing    - enter on NR7-high break, 5-day hold, stop at NR7 low

ALGORITHM INTUITION:
  Bets on the volatility cycle rather than direction: compression (NR7)
  precedes expansion, and expansion from a compressed base tends to be
  directional. The bracket lets the market declare the direction; the
  trader only supplies the trigger levels and the stop.

WHEN IT WORKS:
  Volatility regimes that alternate cleanly between compression and
  expansion — range breakouts that follow through the same day. Works best
  when NR7 clusters near support/resistance or after multi-day coils.

WHEN IT DOESN'T:
  Low-volatility grinds where the "expansion" is a 0.3% drift (stop fills
  then fades), and gap-and-reverse days where the break triggers and
  immediately fails. Breakout strategies bleed in choppy, directionless
  tape.

PAPER-UNIQUE ITEMS:
  The NR7 definition itself (narrowest range of exactly 7 days, not a
  volatility percentile) and the OCO bracket with the stop at the opposite
  extreme are Crabel's signature. Our daily-bar fill simulation, long-only
  restriction, and swing time-stop are adaptations — flagged in SOURCE.

DRAWDOWN ANATOMY:
  - Episode: choppy range-bound tapes (e.g., 2015-2016)
    Cause: false breakouts / whipsaw
    Mechanism: NR7 fires, price breaks the extreme by a tick, then reverses
    back through the bracket — the classic breakout failure. Repeated
    small losses accumulate.
    Recovery: quick per-trade; the bleed is cumulative, not episodic.
    Lesson: breakout entries need a follow-through filter or a wider
    confirmation; in chop, compression resolves into noise, not trend.
    [inferred from strategy type; check validation output]
  - Episode: gap-down opens through the short side (skipped in long-only)
    Cause: overnight news
    Mechanism: long-only mode simply sits out bearish expansions — the
    strategy is structurally blind to downside breakouts.
    Recovery: n/a.
    Lesson: long-only NR7 captures roughly half the pattern's edge; the
    short side is where crash-expansions live.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_nr7.py")
  - Strategy-specific: data/nr7_validation.csv (written by main())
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
    "csv": ["fred_cache.csv", "nr7_validation.csv"],
}

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CITATIONS = {
    "Crabel-NR7": (
        "Toby Crabel (1990). Day Trading with Short Term Price Patterns; S&C V.6:9 Opening Range Breakout series."
    ),
}

ASSUMPTIONS = [
    "A1: NR7 = narrowest high-low range of the last 7 trading days.",
    "A2: Bracket live for the next trading day only; unfilled = no trade.",
    "A3: Fill at the stop price (NR7 extreme), or at the open on gap-through.",
    "A4: Long-only (short breaks skipped). Crabel traded both sides.",
    "A5: Flat days earn the T-bill rate (TB3MS, forward-filled daily).",
    "A6: No transaction costs modeled.",
]

CASH = "BIL"
NR_WINDOW = 7
SWING_HOLD = 5

# Per-mode ticker roles (the config; Algo logic reads these, never literals).
MODE_PARAMS = {
    "nr7_daytrade": {"tickers": {"equity": "SPY", "cash": "BIL"}},
    "nr7_swing": {"tickers": {"equity": "SPY", "cash": "BIL"}},
}


def _load_spy_ohlc():
    return read_ohlc_parquet(os.path.join(DATA, "spy_ohlc_daily.parquet"), "data/spy_ohlc_daily.parquet missing.")


def _load_cash_rate(dates):
    return tb3ms_daily(os.path.join(DATA, "fred_cache.csv"), dates)


def _replay(spy, cash_r, mode):
    """Clean event replay: bracket fills, swing holding, cash otherwise."""
    o = spy["open"].values
    h = spy["high"].values
    lo = spy["low"].values
    c = spy["close"].values
    dates = spy.index
    n = len(spy)
    rng = h - lo
    roll_min = pd.Series(rng).rolling(NR_WINDOW, min_periods=NR_WINDOW).min().values
    is_nr7 = rng <= roll_min + 1e-12
    cr = cash_r.values if hasattr(cash_r, "values") else np.asarray(cash_r)

    eq = np.ones(n)
    trades = []
    entry_rel = pd.Series(np.nan, index=dates)  # entry-day fill->close relative
    pos_entry = None  # (entry_index, entry_px, stop_px, days_held)

    # Warmup days are flat: accrue the T-bill rate (A5), so the replay
    # matches the runner convention (B_d[CASH]=1, X_d[CASH]=1+cr) exactly.
    for i in range(1, NR_WINDOW):
        eq[i] = eq[i - 1] * (1.0 + cr[i])

    for i in range(NR_WINDOW, n):
        if pos_entry is not None:
            ei, epx, spx, held = pos_entry
            held += 1
            stopped = c[i] < spx
            if stopped or held >= SWING_HOLD:
                ret = c[i] / epx - 1.0
                trades.append((dates[ei], dates[i], ret, "stop" if stopped else "time"))
                pos_entry = None
            else:
                pos_entry = (ei, epx, spx, held)
            # mark-to-market at close (exit executes at the close too)
            eq[i] = eq[i - 1] * (c[i] / c[i - 1])
            continue
        # flat: maybe enter
        if is_nr7[i - 1]:
            nr7_hi, nr7_lo = h[i - 1], lo[i - 1]
            if o[i] >= nr7_hi:
                fill, trig = o[i], True
            elif h[i] >= nr7_hi:
                fill, trig = nr7_hi, True
            else:
                trig = False
            if trig:
                entry_rel.iloc[i] = c[i] / fill  # exact entry-day relative
                if mode == "nr7_daytrade":
                    ret = c[i] / fill - 1.0
                    trades.append((dates[i], dates[i], ret, "daytrade"))
                    eq[i] = eq[i - 1] * (1.0 + ret)
                else:
                    pos_entry = (i, fill, nr7_lo, 0)
                    eq[i] = eq[i - 1] * (c[i] / fill)  # entry-day partial
                continue
        eq[i] = eq[i - 1] * (1.0 + cr[i])

    # close any open swing position at the last close
    if pos_entry is not None:
        ei, epx, spx, held = pos_entry
        ret = c[-1] / epx - 1.0
        trades.append((dates[ei], dates[-1], ret, "open-end"))

    equity = pd.Series(eq, index=dates)
    # daily weights: 1 when in a position (entered), else 0
    w = pd.Series(0.0, index=dates)
    for d_in, d_out, _r, how in trades:
        if how == "daytrade":
            w.loc[d_in] = 1.0
        else:
            w.loc[d_in:d_out] = 1.0
    return equity, w, trades, entry_rel


class NR7Breakout(Algo):
    """Toby Crabel's NR7 breakout, daily-bar adaptation on SPY."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="nr7_daytrade", tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        if tickers is not None:
            t = dict(tickers)
            self.equity = t["equity"]
            self.cash = t["cash"]
            self.tickers = [self.equity, self.cash]
        else:
            self.equity = "SPY"
            self.cash = CASH
            self.tickers = [self.equity, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="nr7_daytrade", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown NR7 mode: {mode}")
        cfg = MODE_PARAMS[mode]
        return cls(mode=mode, tickers=kwargs.pop("tickers", cfg["tickers"]), **kwargs)

    def run_daily_direct(self, spy_ohlc, initial_wealth=1.0):
        spy = spy_ohlc.sort_index()
        dates = spy.index
        cash_r = _load_cash_rate(dates)
        equity, w_spy, trades, entry_rel = _replay(spy, cash_r, self.mode)
        self._trades = trades
        equity = equity * initial_wealth

        # Runner convention (Convention A): w marks the days the position
        # is HELD (entered intraday at the open/breakout). Shift back one
        # day so the runner's B.shift(1) credits each held day's return to
        # that day's position. (Unshifted, the runner would miss every
        # entry day and credit a spurious extra day after each exit.)
        # Entry-day X is fill-aware (see below), so every runner-credited
        # day matches the replay's res.equity_ exactly.
        w_aligned = w_spy.shift(-1).fillna(0.0)
        B_d = pd.DataFrame(0.0, index=dates, columns=self.tickers)
        B_d[self.equity] = w_aligned.values
        B_d[self.cash] = 1.0 - w_aligned.values
        spy_r = spy["close"].pct_change(fill_method=None).fillna(0.0).values
        cr = cash_r.values if hasattr(cash_r, "values") else np.asarray(cash_r)
        X_d = pd.DataFrame(index=dates, columns=self.tickers, dtype=float)
        X_d[self.equity] = 1.0 + spy_r
        X_d[self.cash] = 1.0 + cr
        X_d = X_d.fillna(1.0)
        # Entry-price-aware returns: on entry days the position is entered
        # intraday at the fill (NR7 high, or the open on gap-throughs), so
        # the runner must credit fill->close, NOT the full close-to-close
        # (which includes the pre-entry overnight gap and systematically
        # overstates daytrade returns -- fixed 2026-10-15; same issue class
        # as dualthrust's Oct-12 open-to-open fix). Holding/exit days keep
        # close-to-close, matching the replay's mark-to-market.
        entry_mask = entry_rel.notna()
        X_d.loc[entry_mask, self.equity] = entry_rel[entry_mask].values

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.equity_ = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(_load_spy_ohlc())


MODE_REGISTRY = {
    "nr7_daytrade": NR7Breakout,
    "nr7_swing": NR7Breakout,
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NR7Breakout": ["nr7_daytrade", "nr7_swing"]}


from taa_common.metrics import stats_2e707b8 as _stats


def main():
    print("Loading SPY daily OHLC...")
    spy = _load_spy_ohlc()
    rows = []
    for mode in MODE_REGISTRY:
        algo = NR7Breakout.from_registry(mode)
        res = algo.run_daily_direct(spy)
        eq = res.equity_
        s = _stats(eq)
        n_tr = len(algo._trades)
        wr = np.mean([1.0 if r > 0 else 0.0 for _, _, r, _ in algo._trades]) if n_tr else np.nan
        print(
            f"{mode:14s} {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}  "
            f"trades={n_tr} winrate={wr:.1%}"
        )
        rows.append({"mode": mode, "n_trades": n_tr, "win_rate": wr, **s})
    out = os.path.join(DATA, "nr7_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()

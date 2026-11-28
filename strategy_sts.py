#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Sy Harding, "Seasonal Timing Strategy" (STS), Street Smart
    Report newsletter (rules introduced in _Riding the Bear_, 1999; newsletter
    ran until his death in 2015). Rules documented in archived newsletter
    issues and secondary write-ups:
      http://kirklindstrom.com/Charts/SyHardingMACD.html
      http://justsignals.blogspot.com/2016/10/sy-hardings-sts.html
      https://www.traders-talk.com/mb2/index.php?/topic/71490-being-street-smart-6157/
  - Status: labeled reconstruction (newsletter itself is offline; rules taken
    from Harding's own quoted descriptions in the archived issues above).
  - What we implemented: Oct-16 / Apr-20 seasonal windows refined by daily
    MACD(12,26,9) on SPY; T-bill cash leg.
  - Our deviations: Harding traded a DJIA index fund; we use SPY. His MACD
    was described only as "short-term MACD" — exact EMA lengths were never
    published, so we use the standard 12/26/9. Entry/exit execute at the next
    trading day's open.
  - Validation: run main() for our numbers (1999->2026 window). Published
    claim (per CXO Advisory's summary of Street Smart Report Online): STS on
    a DJIA index fund returned a cumulative 213% during 1999-2012 vs 93% for
    the DJIA itself.
  - Execution accounting (fixed 2026-11-14, #177 pattern): the honest
    next-open engine below used to credit the FULL daily T-bill rate in
    BOTH the overnight and the intraday leg, so a full day in cash earned
    (1+cash_r)^2 — roughly double the T-bill yield — while the runner's
    close-to-close X credited it once. The cash leg now earns the daily
    rate once per day, split geometrically across the two legs
    (sqrt(1+cash_r)-1 per leg). Honest CAGR fell from 6.79% to 5.66%
    on the fix (1999-01-04 -> 2026-11-13, Sharpe 0.41, MaxDD -34.10%);
    the runner now reproduces the honest equity exactly via fill-aware
    X (see PAPER-UNIQUE ITEMS). The 2026-11-17 cash-leg publication
    lag (PAPER-UNIQUE) moved the runner figures a further small step
    on the batch-D2 before/after trial (identical data both sides):
    CAGR 5.657% -> 5.652%, Sharpe 0.4077 -> 0.4073, MaxDD unchanged
    at -34.10%.

SY HARDING'S SEASONAL TIMING STRATEGY (STS)
===========================================
Harding's refinement of the Halloween/"Sell in May" seasonal: the market's
best *average* calendar entry/exit days are October 16 and April 20 (from
Ned Davis / Yale Hirsch research), but the actual season length varies year
to year. A daily MACD decides whether to act on the calendar date or wait.

Rules (from Harding's newsletter, quoted in the archived issues):
  - Fall: the earliest re-entry date is October 16. Enter only if MACD is on
    a buy signal at that time; if MACD is on a sell signal, WAIT — re-enter
    on MACD's next buy signal (the decline must end first).
  - Spring: the earliest exit date is April 20. Exit only if MACD is on a
    sell signal at that time; if MACD is on a buy signal, WAIT — exit on
    MACD's next sell signal (let the rally run).
  - "All other MACD signals through the year are ignored. No other input or
    effort required."

Modes:
  sts - SPY/BIL, daily MACD(12,26,9); signals at close, execution next open.

ALGORITHM INTUITION:
  Bets that the market's seasonal rhythm (strong Nov-Apr, weak May-Oct) is
  real but ragged at the edges, and that a short-term trend filter (MACD)
  keeps you from buying into an ongoing autumn decline or selling into an
  ongoing spring rally. The calendar sets the earliest date; momentum grants
  or delays permission.

WHEN IT WORKS:
  Years when the seasonal turn roughly matches the calendar — the MACD
  confirmation adds a few weeks of favorable-season exposure or dodges a few
  weeks of unfavorable-season pain (e.g., delayed fall 2008 re-entry, or
  extended spring 2009 exit). Classic seasonal crashes (1987, 2008 autumn)
  are the payoff episodes.

WHEN IT DOESN'T:
  Years when MACD whipsaws around the window dates — late entry into the
  fall rally or a delayed spring exit that gives back gains. In strong
  secular bull markets the unfavorable-season exits are pure drag (the
  strategy sits in T-bills while equities compound).

PAPER-UNIQUE ITEMS:
  Calendar anchors (Oct 16 entry-eligible, Apr 20 exit-eligible) with MACD
  gating, and the "ignore all other MACD signals" discipline, are the
  signature items vs plain Sell-in-May (strategy_sellinmay.py) or plain
  MACD timing. Exact MACD lengths unpublished — our 12/26/9 is an
  assumption, flagged in SOURCE.
  - Execution accounting (#177 pattern, 2026-11-14): the honest engine is
    next-open (overnight leg on the position held into the open, intraday
    leg on the position established at the open); the runner only sees
    close-to-close X, so the EXACT honest daily return is encoded
    uniformly into X (fill-aware X) and res.equity_net carries the honest
    equity. The cash leg earns the daily T-bill rate ONCE per day, split
    geometrically across the two legs (sqrt(1+cash_r)-1 per leg) — it was
    previously credited in full in each leg, doubling cash yield.
  - Cash-leg timing: TB3MS is a monthly rate forward-filled to a daily
    rate (tb3ms_daily: /100/252), and the geometric split above keeps
    a full-cash day at exactly (1+cash_r). The 2026-11-14 verification
    concerned the double-credit fix; the rate TIMING itself still
    accrued the concurrent month's average — but TB3MS for month M is
    the average of month M, published only after M ends, so accruing
    it during M was a small lookahead (flagged by the Nov 15 audit).
    Fixed 2026-11-17: the accrual uses the most recently PUBLISHED
    monthly average (tb3ms_daily lag_months=1 — during month M the
    applied rate is month M-1's average).

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC autumn (inferred from rules; verify in validation run)
    Cause: crash unfolding right at the entry window
    Mechanism: Oct 16, 2008 arrived with MACD on a sell signal, so STS
    waited for the next MACD buy instead of buying into the decline —
    the design working as intended.
    Recovery: re-entry on the MACD buy signal; missed the exact bottom by
    construction.
    Lesson: the delay rule is the whole edge in crash years; in V-bottoms
    it costs the first leg of the rebound.
    [inferred from strategy logic; check validation output]
  - Episode: strong-bull unfavorable seasons (e.g., summers of 2013-2019)
    Cause: secular bull market
    Mechanism: MACD-delayed exits keep the strategy in T-bills during
    grinding summer rallies.
    Recovery: fall re-entry.
    Lesson: seasonal timing pays rent every bull-market summer; the
    strategy only earns it back in crash years.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_sts.py")
  - Strategy-specific: data/sts_validation.csv (written by main())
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
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["TB3MS"],
    "parquet": ["spy_ohlc_daily.parquet"],
    "csv": ["fred_cache.csv", "sts_validation.csv"],
}

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CITATIONS = {
    "Harding-STS": (
        "Sy Harding, Seasonal Timing Strategy, Street Smart "
        "Report newsletter (rules from 1999 book 'Riding the "
        "Bear'); archived issues via kirklindstrom.com / "
        "justsignals.blogspot.com / traders-talk.com."
    ),
}

ASSUMPTIONS = [
    "A1: Harding traded a DJIA fund; we use SPY (same large-cap US equity).",
    "A2: 'Short-term MACD' lengths unpublished; we use standard 12/26/9.",
    "A3: Signals computed at daily close; positions change at next open.",
    "A4: Cash leg earns the T-bill rate (TB3MS, forward-filled daily) — "
    "once per day, split geometrically across the overnight/intraday legs "
    "(sqrt(1+cash_r)-1 per leg); fixed 2026-11-14, was credited in full "
    "in each leg (double cash yield). The monthly rate is lagged one "
    "month to its publication date (2026-11-17): a day in month M "
    "accrues month M-1's published average, not M's own average.",
    "A5: All MACD signals outside the two seasonal windows are ignored.",
]

EQUITY = "SPY"
CASH = "BIL"


def _load_spy_ohlc():
    return read_ohlc_parquet(os.path.join(DATA, "spy_ohlc_daily.parquet"), "data/spy_ohlc_daily.parquet missing.")


def _load_cash_rate(dates):
    """Daily T-bill rate from FRED TB3MS (monthly, forward-filled).

    lag_months=1 (2026-11-17): TB3MS for month M is that month's
    average, published after M ends; the unlagged fill accrued the
    concurrent month's average before publication (a small lookahead,
    flagged by the Nov 15 audit). The accrual now uses the most
    recently published monthly average.
    """
    return tb3ms_daily(os.path.join(DATA, "fred_cache.csv"), dates, lag_months=1)


def _macd(close, fast=12, slow=26, signal=9):
    ema_f = close.ewm(span=fast, adjust=False).mean()
    ema_s = close.ewm(span=slow, adjust=False).mean()
    line = ema_f - ema_s
    sig = line.ewm(span=signal, adjust=False).mean()
    return line, sig


def _compute_position(dates, macd_line, macd_sig):
    """Vectorized STS state machine.

    in_mkt toggles only inside the seasonal windows:
      - on/after Oct 16 each year: if MACD buy -> enter; else arm for the
        next MACD buy crossover.
      - on/after Apr 20 each year: if MACD sell -> exit; else arm for the
        next MACD sell crossover.
    Position decided at close t applies from open t+1 (caller shifts).
    """
    buy = (macd_line > macd_sig).values  # MACD on buy signal
    prev_buy = np.roll(buy, 1)
    prev_buy[0] = buy[0]
    buy_cross = buy & ~prev_buy  # fresh buy crossover
    sell_cross = ~buy & prev_buy  # fresh sell crossover

    yrs = dates.year.values
    mon = dates.month.values
    day = dates.day.values
    n = len(dates)

    # First trading day on/after Oct 16 per year, and on/after Apr 20.
    oct16 = (mon == 10) & (day >= 16)
    apr20 = (mon == 4) & (day >= 20)

    in_mkt = np.zeros(n, dtype=bool)
    state = False  # start flat
    armed_entry = False  # waiting for MACD buy after Oct 16
    armed_exit = False  # waiting for MACD sell after Apr 20
    cur_year_entry = -1
    cur_year_exit = -1

    for i in range(n):
        y = yrs[i]
        # --- entry window logic ---
        if oct16[i] and y != cur_year_entry:
            cur_year_entry = y
            armed_entry = False
            armed_exit = False  # spring exit window has expired
            if not state:
                if buy[i]:
                    state = True  # MACD buy at Oct 16 -> enter
                else:
                    armed_entry = True  # wait for next MACD buy
        elif armed_entry and buy_cross[i]:
            state = True
            armed_entry = False
        # --- exit window logic ---
        if apr20[i] and y != cur_year_exit:
            cur_year_exit = y
            armed_exit = False
            armed_entry = False  # fall entry window has expired
            if state:
                if not buy[i]:
                    state = False  # MACD sell at Apr 20 -> exit
                else:
                    armed_exit = True  # wait for next MACD sell
        elif armed_exit and sell_cross[i]:
            state = False
            armed_exit = False
        in_mkt[i] = state
    return pd.Series(in_mkt.astype(float), index=dates)


class SeasonalTimingStrategy(Algo):
    """Sy Harding's Seasonal Timing Strategy (daily)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="sts", fast=12, slow=26, signal=9, tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.fast, self.slow, self.signal = fast, slow, signal
        # Ticker roles from the registry entry; direct construction
        # falls back to the registry default for the mode.
        t = dict(tickers) if tickers is not None else dict(MODE_REGISTRY[mode]["tickers"])
        self.equity = t["equity"]
        self.cash = t["cash"]
        self.tickers = [self.equity, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="sts", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown STS mode: {mode}")
        cfg = MODE_REGISTRY[mode]
        return cls(
            mode=mode,
            fast=cfg["fast"],
            slow=cfg["slow"],
            signal=cfg["signal"],
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            **kwargs,
        )

    def run_daily_direct(self, spy_ohlc, initial_wealth=1.0):
        spy = spy_ohlc.sort_index()
        dates = spy.index
        close = spy["close"].astype(float)
        open_ = spy["open"].astype(float)

        macd_line, macd_sig = _macd(close, self.fast, self.slow, self.signal)
        # Warmup: MACD needs ~slow+signal bars; hold flat until valid.
        # (ewm(adjust=False) never yields NaN, so count bars explicitly
        # instead of relying on notna().)
        warm = pd.Series(False, index=dates)
        warm.iloc[self.slow + self.signal :] = True
        pos = _compute_position(dates, macd_line.fillna(0.0), macd_sig.fillna(0.0))
        pos = pos.where(warm, 0.0)

        # Next-open execution (assumption A3): the position decided at
        # close t-1 is established at open t. Decompose day t into the
        # overnight leg (close[t-1] -> open[t], earned by the previously
        # executed position) and the intraday leg (open[t] -> close[t],
        # earned by the newly executed position).
        w_exec = pos.shift(1).fillna(0.0)  # established at open t
        w_into = w_exec.shift(1).fillna(0.0)  # position held into open t
        overnight = (open_ / close.shift(1) - 1.0).fillna(0.0)
        intraday = (close / open_ - 1.0).fillna(0.0)
        cash_r = _load_cash_rate(dates)
        # Cash-leg timing (fixed 2026-11-14): cash_r is the FULL daily
        # T-bill rate. The day is decomposed into two legs (overnight and
        # intraday), so crediting the full rate in each leg made a
        # full-cash day earn (1+cash_r)^2 — roughly double the T-bill
        # yield. Split the day's accrual geometrically across the legs
        # (sqrt(1+cash_r)-1 per leg) so a full-cash day earns exactly
        # (1+cash_r) and a transition day earns half a day of cash
        # accrual for the cash-held portion of the day.
        cash_half = np.sqrt(1.0 + cash_r) - 1.0
        gross = (w_into * (1.0 + overnight) + (1.0 - w_into) * (1.0 + cash_half)) * (
            w_exec * (1.0 + intraday) + (1.0 - w_exec) * (1.0 + cash_half)
        )
        equity = pd.Series(initial_wealth * gross.cumprod(), index=dates)

        # Convention A (library standard): B[t] is the target decided at
        # close t; the runner holds it from t+1 via B.shift(1)
        # (close-to-close approximation of the next-open execution used
        # for equity_ above).
        B_d = pd.DataFrame(0.0, index=dates, columns=self.tickers)
        B_d[self.equity] = pos.values
        B_d[self.cash] = 1.0 - pos.values
        X_d = pd.DataFrame(index=dates, columns=self.tickers, dtype=float)
        X_d[self.equity] = 1.0 + close.pct_change(fill_method=None).fillna(0.0)
        X_d[self.cash] = 1.0 + cash_r
        X_d = X_d.fillna(1.0)

        # Fill-aware X (#177 pattern, fixed 2026-11-14): the honest engine
        # compounds overnight (close->open) and intraday (open->close)
        # separately and trades at the OPEN of the day after the close-t
        # decision, while the runner always computes
        # (B.shift(1)*(X-1)) with X as close-to-close — which credits the
        # new position with the overnight gap it never earned and misses
        # the overnight/intraday split. Encode the EXACT honest daily
        # return R[d] uniformly into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        # (B sums to 1.0 every day here, so w_sum is 1.0 except day 0,
        # where R is 0 by construction — no cash-mismatch days expected.)
        equity_net = equity / equity.iloc[0] * initial_wealth
        honest_rets = equity_net.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in X_d.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 so the runner records 0, but the honest return is
                # non-zero. Cannot be encoded with zero weights; the
                # runner will miss it. (Rare.)
                n_cash_mismatch += 1

        res = AlgoResult(X_d.loc[equity.index], B_d.loc[equity.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = equity_net
        res.equity_ = equity
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # S is ignored; STS loads its own daily SPY OHLC (standalone daily
        # strategy, same convention as strategy_bearfade.py).
        return self.run_daily_direct(_load_spy_ohlc())


MODE_REGISTRY = {
    "sts": {
        "cls": "SeasonalTimingStrategy",
        "fast": 12,
        "slow": 26,
        "signal": 9,
        "tickers": {"equity": EQUITY, "cash": CASH},
        "label": "Sy Harding STS: Oct16/Apr20 windows + daily MACD(12,26,9)",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SeasonalTimingStrategy": ["sts"]}


def _stats(equity):
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    return {
        "CAGR": s["CAGR"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
        "start": s["Start"],
        "end": s["End"],
    }


def main():
    print("Loading SPY daily OHLC...")
    spy = _load_spy_ohlc()
    rows = []
    for mode in MODE_REGISTRY:
        algo = SeasonalTimingStrategy.from_registry(mode)
        res = algo.run_daily_direct(spy)
        eq = res.equity_
        # Trim MACD warmup (flat by construction, but trim for clean stats)
        first = (res.B[algo.equity].abs() > 1e-12).idxmax()
        eq = eq.loc[first:]
        s = _stats(eq)
        # Buy & hold SPY over the same window for reference
        spy_r = spy["close"].pct_change(fill_method=None).loc[first:].fillna(0.0)
        bh = (1.0 + spy_r).cumprod()
        bhs = _stats(bh)
        print(
            f"{mode}: {s['start']} -> {s['end']}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}  "
            f"(SPY B&H: {bhs['CAGR']:.2%} / {bhs['Sharpe']:.2f} / {bhs['MaxDD']:.2%})"
        )
        rows.append({"mode": mode, **s, "bh_CAGR": bhs["CAGR"], "bh_Sharpe": bhs["Sharpe"], "bh_MaxDD": bhs["MaxDD"]})
    out = os.path.join(DATA, "sts_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()

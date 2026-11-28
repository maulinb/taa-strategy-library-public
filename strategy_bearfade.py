#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BearFade — "Trade the Fakes": systematic bear-market-rally harvesting.

Maulin's idea (2026-10-11): instead of trying to distinguish real bottoms
from failed bear-market rallies, trade EVERY oversold bounce with tight
stops. Accept a low win rate (~20-30%) but high payoff on the winners that
turn into real recoveries. Long-gamma / long-volatility payoff profile.

The strategy only operates when SPY is in a >10% drawdown from its 252-day
high (bear-market filter), then buys oversold extremes and exits on
stops, targets, or time.

ENTRY VARIANTS (signal on day-t close, enter at day-t+1 open):
  rsi2     : RSI(2) < 10  (Connors classic)
  downdays : 5+ consecutive down days (close < prior close)
  ma10     : close > 8% below 10-day SMA (close < 0.92 * SMA10)
  rsi2vix  : RSI(2) < 10 AND VIX > 35 (confirmed panic)
  boll     : Bollinger %b < 0 (close below 20-day lower band, 2-sigma)

EXIT VARIANTS:
  rsi70      : exit when RSI(2) > 70 (momentum exhaustion)
  target12   : exit at +12% profit target (no stop; 20-day max hold)
  firstdown  : exit at close of first down day after entry (20-day max)
  stoptarget : -5% stop-loss / +15% profit target / 20-trading-day max

POSITION SIZES: 10%, 25%, 50% of portfolio per trade (fixed fractional).
One position at a time; new signals ignored while in a trade.

EXECUTION: signal on day-t close -> enter at day-t+1 open (no lookahead).
Stops/targets simulated against daily high/low: if low <= stop, exit at
stop (or at open if gapped below); if high >= target, exit at target
(or at open if gapped above). If both hit same day, stop takes precedence
(conservative). 2bp half-turnover transaction cost per trade leg.

SOURCE:
  - Concept: Maulin's original idea (2026-10-11), "what if you want to
    trade the fakes" — no paper; this is original research built at his
    direct request.
  - RSI(2) < 10 entry: Larry Connors & Cesar Alvarez, "Short Term Trading
    Strategies That Work" (standard Wilder's RSI, 2-period).
  - RSI(2) > 70 exit: Connors' overbought exit convention.
  - Bollinger %b: John Bollinger, "Bollinger on Bollinger Bands" (2001);
    %b < 0 means price below the lower 20-day 2-sigma band.
  - 5 consecutive down days: classic short-term capitulation proxy (no
    single canonical source; used widely in mean-reversion literature).
  - Status: original research (not a replication); no published figures
    to validate against.
  - What we implemented: 5 entries x 4 exits x 3 sizes = 60 modes;
    SPY daily OHLC (FMP, 1999->2026); VIX from repo vix_cache.csv;
    T-bill cash yield from FRED TB3MS (forward-filled to daily).
  - Validation: full-matrix backtest run 2026-10-11 (SPY OHLC 1999-2026,
    next-day open execution, 2bp/leg costs, T-bill cash yield).
    BEST expectancy per trade @25% size:
      ma10_target12_25  E=+4.34%/trade, 75% win, n=8   (small sample!)
      ma10_rsi70_25     E=+3.83%/trade, 82% win, n=11
      rsi2vix_target12_25 E=+2.87%/trade, 72% win, n=18
    Most robust (largest n): rsi2_target12_25 (n=67, 60% win, E=+1.01%,
      +2.66% CAGR) and rsi2vix_stoptarget_25 (n=30, 47% win, E=+2.73%,
      +2.77% CAGR — best full-history CAGR @25%).
    Cash (T-bill) benchmark: +2.05% CAGR. SPY buy-hold: +6.87% / -56.5%.
    At 25% size the 20 modes run +1.97% to +2.96% CAGR (runner, panel
    through 2026-11-20); the best modes beat cash by up to ~0.9pp, the
    weakest sit just under it — the trading edge is real but modest.
    Win rates (39-82%) far exceed the 20-30% hypothesized — the payoff
    is less "long gamma" than expected, more "disciplined bounce
    harvesting."
    Full 60-mode table: data/bearfade_validation.csv (regenerated
    2026-11-20; per-trade expectancy/win-rate figures are unchanged by
    the cash-leg fix — trade lists verified identical pre/post fix.
    ma10_rsi70_25 reads E=+3.83%/82% here vs E=+3.68%/73% in the
    Oct-11 table: one trade flipped on refreshed SPY OHLC data, not
    on the fix.)
    Nov 20, 2026 cash-leg fix: idle cash now earns the T-bill rate on
    ALL days, including during trades (previously 0% during trades).
    Runner FILE_FILTER trial (panel through 2026-11-20): all 60 modes'
    CAGRs rose +0.00 to +0.36pp (mean +0.08pp); all 60 MaxDDs improved
    slightly. Largest: rsi2_target12_10 +0.36pp, rsi2_target12_25
    +0.30pp. No mode fell — as expected from adding a positive yield
    to idle cash.

ALGORITHM INTUITION:
  Bear markets are punctuated by violent short-covering rallies ("fakes").
  Most fail — but the few that don't deliver outsized gains. Rather than
  predict which bounce is real, take every oversold setup with a tight
  stop: small frequent losses, occasional large wins. This is structurally
  long gamma — it profits from realized volatility regardless of direction,
  as long as the up-moves are bigger than the down-moves when they happen.
  The bear-market filter keeps it out of bull-market pullbacks where the
  edge is different (and already covered by strategy_rsi2.py).

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: V-shaped washouts with sharp reversals (COVID Mar-2020 style);
  panic capitulations where selling exhausts in days not months.
  Doesn't work: grinding bears with no snap-back (2022 — signals fire
  into a slow bleed, stops get chewed); low-volatility chop where RSI(2)
  rarely reaches extremes (few signals, whipsaw on the ones that fire).
  The 2022 episode is the key risk: oversold does not mean "about to
  bounce" when the decline is orderly.

PAPER-UNIQUE ITEMS:
  N/A — original research, no paper. Design choices and their rationale:
  - RSI(2) < 10 (not < 5 or < 15): Connors' "high conviction" threshold;
    < 5 is too rare in SPY, < 15 too noisy.
  - 10% drawdown filter (not 5% or 20%): 10% is the conventional
    "correction" threshold; keeps the strategy bear-market-specific.
  - -5% / +15% (3:1 reward:risk): asymmetric payoff is the entire point;
    a 25% win rate breaks even at 3:1 before costs.
  - 20-day max hold: prevents a "fake" that goes sideways from becoming
    a buy-and-hold position by accident.

DRAWDOWN ANATOMY:
  (Observed from the 2026-10-11 backtest, ma10_rsi70_25 mode.)
  1. Oct 2008 (GFC): entry 2008-10-07, exit 2008-10-13 at -5.2% (rsi70).
     The bounce failed immediately; RSI spiked then collapsed. Lesson:
     even "confirmed" oversold can get more oversold in a crash.
  2. Nov 2008: entry 2008-11-13, exit 2008-11-24 at -1.3%. Small loss;
     the market chopped sideways. Lesson: not every signal produces a
     tradeable bounce; the 20-day timeout would have caught this.
  3. Strategy-level MaxDD -5.87% @25% size (-11.6% @50%): driven by
     clustered losses in 2008 (4 trades, 50% win rate). The fixed
     fractional sizing contains the damage — no single trade risks ruin.
  Inferred (not directly observed): a 2022-style grinding bear with
  repeated oversold signals and no snap-back would produce steady small
  losses; the bear-market filter does not distinguish V-crashes from
  slow bleeds.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (bearfade rows).
  - Validation CSV: data/bearfade_validation.csv (all 60 modes;
    regenerated 2026-11-20 after the cash-leg fix).
  - Trade log: data/bearfade_trades_best.csv (per-trade detail, best mode).
  - Cash-leg fix trial (Nov 20, 2026, runner FILE_FILTER, panel through
    2026-11-20): all 60 modes' CAGRs +0.00 to +0.36pp (mean +0.08pp),
    all 60 MaxDDs slightly better; key modes rsi2_target12_25 +2.36% ->
    +2.66%, rsi2vix_stoptarget_25 +2.74% -> +2.77%.
  - Plots: plots/ (if generated).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying entry/exit thresholds, the drawdown filter, position sizes,
  stop/target levels, or the max-hold rule MUST update the SOURCE section
  (validation table), ALGORITHM INTUITION (if the bet changes),
  PAPER-UNIQUE ITEMS (threshold rationale), and DRAWDOWN ANATOMY.
  Stale docs are worse than no docs. If a change invalidates the reported
  numbers, mark the section "needs review" rather than leaving wrong
  figures. The trade-simulation engine (_simulate) is shared across all
  modes — test all 60 modes after any engine change.
  2026-10-15 (#132, Maulin decision): BearFade is now an Algo subclass
  returning AlgoResult (standard library pattern) so the production runner
  can execute it. The trade engine is UNCHANGED; run_daily_direct() maps
  simulated trades onto Convention-A B/X (X["SPY"] on active days is the
  strategy-realized sleeve return, X["TBILL"] is 1 + T-bill rate on all
  days — see _build_BX). The runner's equity reproduces the simulated
  equity to machine precision; the SOURCE validation table still describes
  the engine's numbers.
  2026-11-20 (cash-leg fix): idle cash now earns the T-bill rate on ALL
  days, including during trades (previously 0% during trades — a
  zero-yield cash leg, fixed per the Nov 19 cash-leg principle). Per-trade
  expectancy/win-rate figures are unchanged (trade returns exclude cash);
  portfolio CAGRs rise by the T-bill yield on the idle share of
  in-trade days (see WHERE TO FIND RESULTS / spec §11).
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import read_ohlc_parquet, tb3ms_daily
from taa_common.metrics import perf_stats

# Explicit data sources: only yahoo/fmp names reach the price loader.
# SPY is the trade instrument (OHLC self-loaded from the parquet cache,
# so the runner keeps its current SPY panel but the strategy never touches
# it); TBILL is a computed series, not a ticker. "GFC" was a junk discovery
# token and stays out.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": ["TB3MS"],
    "parquet": ["spy_ohlc_daily.parquet"],
    "csv": ["bearfade_trades_best.csv", "bearfade_validation.csv", "fred_cache.csv", "vix_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ------------------------------------------------------------------
# Parameters
# ------------------------------------------------------------------
RSI_PERIOD = 2
RSI_OVERSOLD = 10.0
RSI_OVERBOUGHT = 70.0
DRAWDOWN_FILTER = 0.10  # only trade when SPY >10% below 252d high
DRAWDOWN_LOOKBACK = 252
CONSEC_DOWN_DAYS = 5
MA10_DEVIATION = 0.08  # 8% below 10-day MA
VIX_PANIC = 35.0
BOLL_PERIOD = 20
BOLL_SIGMA = 2.0
STOP_PCT = 0.05  # -5% stop
TARGET_PCT = 0.15  # +15% target (stoptarget exit)
TARGET12_PCT = 0.12  # +12% target (target12 exit)
MAX_HOLD_DAYS = 20
TCOST_BPS = 2.0  # half-turnover transaction cost (per leg)

# Crisis windows for reporting (SPY peak-to-trough, monthly granularity)
GFC_WINDOW = ("2007-10-09", "2009-03-09")
TECHBUST_WINDOW = ("2000-09-01", "2002-10-09")

ENTRY_VARIANTS = ["rsi2", "downdays", "ma10", "rsi2vix", "boll"]
EXIT_VARIANTS = ["rsi70", "target12", "firstdown", "stoptarget"]
SIZE_VARIANTS = [0.10, 0.25, 0.50]

_TICKERS = {"equity": "SPY", "cash": "TBILL"}


# ============================================================
# BEARFADE MODE REGISTRY (60 modes: 5 entries x 4 exits x 3 sizes)
# ============================================================
def _build_registry():
    reg = {}
    entry_labels = {
        "rsi2": "RSI(2)<10",
        "downdays": "5+ consec down days",
        "ma10": ">8% below 10d MA",
        "rsi2vix": "RSI(2)<10 & VIX>35",
        "boll": "Bollinger %b<0",
    }
    exit_labels = {
        "rsi70": "RSI(2)>70",
        "target12": "+12% target",
        "firstdown": "first down day",
        "stoptarget": "-5%/+15%/20d",
    }
    for e in ENTRY_VARIANTS:
        for x in EXIT_VARIANTS:
            for s in SIZE_VARIANTS:
                key = f"{e}_{x}_{int(s * 100)}"
                reg[key] = {
                    "tickers": _TICKERS,
                    "entry": e,
                    "exit": x,
                    "size": s,
                    "label": (f"{entry_labels[e]} -> {exit_labels[x]} @ {int(s * 100)}% size"),
                }
    return reg


BEARFADE_MODE_REGISTRY = _build_registry()

# Standard library pattern: MODE_REGISTRY alias so the production runner
# discovers all 60 modes (registry_for_class name-match/probe).
MODE_REGISTRY = BEARFADE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BearFade": [
        "rsi2_rsi70_10",
        "rsi2_rsi70_25",
        "rsi2_rsi70_50",
        "rsi2_target12_10",
        "rsi2_target12_25",
        "rsi2_target12_50",
        "rsi2_firstdown_10",
        "rsi2_firstdown_25",
        "rsi2_firstdown_50",
        "rsi2_stoptarget_10",
        "rsi2_stoptarget_25",
        "rsi2_stoptarget_50",
        "downdays_rsi70_10",
        "downdays_rsi70_25",
        "downdays_rsi70_50",
        "downdays_target12_10",
        "downdays_target12_25",
        "downdays_target12_50",
        "downdays_firstdown_10",
        "downdays_firstdown_25",
        "downdays_firstdown_50",
        "downdays_stoptarget_10",
        "downdays_stoptarget_25",
        "downdays_stoptarget_50",
        "ma10_rsi70_10",
        "ma10_rsi70_25",
        "ma10_rsi70_50",
        "ma10_target12_10",
        "ma10_target12_25",
        "ma10_target12_50",
        "ma10_firstdown_10",
        "ma10_firstdown_25",
        "ma10_firstdown_50",
        "ma10_stoptarget_10",
        "ma10_stoptarget_25",
        "ma10_stoptarget_50",
        "rsi2vix_rsi70_10",
        "rsi2vix_rsi70_25",
        "rsi2vix_rsi70_50",
        "rsi2vix_target12_10",
        "rsi2vix_target12_25",
        "rsi2vix_target12_50",
        "rsi2vix_firstdown_10",
        "rsi2vix_firstdown_25",
        "rsi2vix_firstdown_50",
        "rsi2vix_stoptarget_10",
        "rsi2vix_stoptarget_25",
        "rsi2vix_stoptarget_50",
        "boll_rsi70_10",
        "boll_rsi70_25",
        "boll_rsi70_50",
        "boll_target12_10",
        "boll_target12_25",
        "boll_target12_50",
        "boll_firstdown_10",
        "boll_firstdown_25",
        "boll_firstdown_50",
        "boll_stoptarget_10",
        "boll_stoptarget_25",
        "boll_stoptarget_50",
    ],
}


# ------------------------------------------------------------------
# Data loading
# ------------------------------------------------------------------
def _load_spy_ohlc():
    return read_ohlc_parquet(
        os.path.join(DATA, "spy_ohlc_daily.parquet"),
        "data/spy_ohlc_daily.parquet missing. Build it with the FMP pull (see strategy_bearfade.py header).",
    )


def _load_vix():
    path = ensure_cache("vix_cache.csv")
    df = pd.read_csv(path, index_col=0, parse_dates=True).sort_index()
    col = df.columns[0]
    s = df[col].astype(float)
    s.index = pd.to_datetime(s.index)
    return s.rename("vix")


def _load_cash_rate(dates):
    """Daily T-bill rate from FRED TB3MS (monthly, forward-filled)."""
    return tb3ms_daily(ensure_cache("fred_cache.csv"), dates)


# ------------------------------------------------------------------
# Indicators (all trailing — no lookahead)
# ------------------------------------------------------------------
def _rsi_wilder(close, period=2):
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    # edge cases: no losses -> RSI 100; no gains -> RSI 0
    rsi = rsi.where(avg_loss > 0, 100.0)
    rsi = rsi.where(avg_gain > 0, 0.0)
    return rsi


def _compute_signals(spy, vix):
    close = spy["close"]
    out = pd.DataFrame(index=spy.index)
    out["rsi2"] = _rsi_wilder(close, RSI_PERIOD)
    # consecutive down days
    down = (close < close.shift(1)).astype(float)
    # count run length via groupby on change points
    grp = (down != down.shift(1)).cumsum()
    runlen = down.groupby(grp).cumsum() * down
    out["consec_down"] = runlen
    # distance below 10d MA
    sma10 = close.rolling(10, min_periods=10).mean()
    out["below_ma10"] = (sma10 - close) / sma10
    # VIX aligned (forward-fill to trading days)
    vix_aligned = vix.reindex(spy.index, method="ffill")
    out["vix"] = vix_aligned
    # Bollinger %b
    sma20 = close.rolling(BOLL_PERIOD, min_periods=BOLL_PERIOD).mean()
    std20 = close.rolling(BOLL_PERIOD, min_periods=BOLL_PERIOD).std()
    lower = sma20 - BOLL_SIGMA * std20
    upper = sma20 + BOLL_SIGMA * std20
    out["pct_b"] = (close - lower) / (upper - lower).replace(0.0, np.nan)
    # bear-market filter: >10% below trailing 252d high
    roll_max = close.rolling(DRAWDOWN_LOOKBACK, min_periods=DRAWDOWN_LOOKBACK).max()
    out["drawdown"] = close / roll_max - 1.0
    out["in_bear"] = out["drawdown"] < -DRAWDOWN_FILTER
    return out


def _entry_signal(sig, variant):
    bear = sig["in_bear"].fillna(False)
    if variant == "rsi2":
        raw = sig["rsi2"] < RSI_OVERSOLD
    elif variant == "downdays":
        raw = sig["consec_down"] >= CONSEC_DOWN_DAYS
    elif variant == "ma10":
        raw = sig["below_ma10"] > MA10_DEVIATION
    elif variant == "rsi2vix":
        raw = (sig["rsi2"] < RSI_OVERSOLD) & (sig["vix"] > VIX_PANIC)
    elif variant == "boll":
        raw = sig["pct_b"] < 0.0
    else:
        raise ValueError(f"unknown entry {variant}")
    return raw.fillna(False) & bear


# ------------------------------------------------------------------
# Trade simulation engine (shared across all modes)
# ------------------------------------------------------------------
def _simulate(spy, entry_sig, exit_variant, position_size, cash_rate):
    """Simulate trades. Returns (trades_df, equity_series).

    Signal on day-t close -> enter at day-t+1 open. Stops/targets checked
    against daily high/low with conservative same-day precedence
    (stop wins ties). 2bp cost per leg.
    """
    opens = spy["open"].values
    highs = spy["high"].values
    lows = spy["low"].values
    closes = spy["close"].values
    dates = spy.index
    n = len(spy)
    entry_arr = entry_sig.reindex(spy.index).fillna(False).values.astype(bool)

    tc = TCOST_BPS / 10000.0
    trades = []
    # daily equity bookkeeping
    equity = np.ones(n)
    cash_gross = 1.0 + cash_rate.reindex(spy.index).fillna(0.0).values

    in_pos = False
    entry_idx = -1
    entry_px = np.nan
    stop_px = np.nan
    tgt_px = np.nan
    tgt12_px = np.nan

    # per-day position flag for equity calc
    pos_flag = np.zeros(n, dtype=bool)
    # track entry/exit indices for precise daily returns
    events = []  # (idx, kind, price)

    i = 0
    while i < n:
        if not in_pos:
            if entry_arr[i] and i + 1 < n:
                # enter at next open
                ei = i + 1
                entry_px = opens[ei] * (1.0 + tc)  # pay cost on entry
                stop_px = opens[ei] * (1.0 - STOP_PCT)
                tgt_px = opens[ei] * (1.0 + TARGET_PCT)
                tgt12_px = opens[ei] * (1.0 + TARGET12_PCT)
                in_pos = True
                entry_idx = ei
                entry_date = dates[ei]
                i = ei  # jump to entry day; exit checks start today
                continue
            i += 1
            continue

        # --- in position: check exits on day i ---
        days_held = i - entry_idx  # 0 on entry day
        exited = False
        exit_px = np.nan
        reason = ""

        if exit_variant == "stoptarget":
            hit_stop = lows[i] <= stop_px
            hit_tgt = highs[i] >= tgt_px
            if hit_stop:
                exit_px = opens[i] if opens[i] < stop_px else stop_px
                reason = "stop"
                exited = True
            elif hit_tgt:
                exit_px = opens[i] if opens[i] > tgt_px else tgt_px
                reason = "target"
                exited = True
        elif exit_variant == "target12":
            if highs[i] >= tgt12_px:
                exit_px = opens[i] if opens[i] > tgt12_px else tgt12_px
                reason = "target12"
                exited = True
        elif exit_variant == "rsi70":
            # need rsi2 value; computed outside — use closes-based check
            # handled via precomputed exit signal array (see run())
            pass
        elif exit_variant == "firstdown":
            # First down day needs today's close -> exit at NEXT open
            if i > entry_idx and closes[i] < closes[i - 1]:
                exit_px = opens[i + 1] if i + 1 < len(opens) else closes[i]
                reason = "firstdown"
                exited = True

        # max-hold timeout applies to all exits
        if not exited and days_held >= MAX_HOLD_DAYS:
            exit_px = closes[i]
            reason = "timeout"
            exited = True

        if exited:
            exit_px = exit_px * (1.0 - tc)  # pay cost on exit
            ret = exit_px / entry_px - 1.0
            trades.append(
                {
                    "entry_date": entry_date,
                    "exit_date": dates[i],
                    "entry_px": entry_px / (1.0 + tc),
                    "exit_px": exit_px / (1.0 - tc),
                    "days_held": days_held,
                    "return": ret,
                    "reason": reason,
                }
            )
            events.append((entry_idx, i, entry_px, exit_px))
            in_pos = False
            entry_px = np.nan
        else:
            pos_flag[i] = True
        i += 1

    # mark entry day flag too (we set pos_flag only for non-exit days above;
    # rebuild precisely from events)
    pos_flag[:] = False
    for ei, xi, _epx, _xpx in events:
        pos_flag[ei : xi + 1] = True

    # --- build daily equity ---
    eq = 1.0
    equity = np.empty(n)
    # map exit events by index for intraday handling
    exit_map = {xi: (epx, xpx) for (ei, xi, epx, xpx) in events}
    entry_map = {ei: epx for (ei, xi, epx, xpx) in events}
    # Cash leg (Nov 20, 2026 fix): the idle (1-size) cash earns the
    # T-bill rate on ACTIVE days too (it used to earn 0% during trades
    # and T-bill only when flat). Portfolio return on an active day is
    # size*sleeve_ret + (1-size)*cash_rate — the _build_BX mapping backs
    # the cash component back out of X["SPY"] so the runner reproduces
    # this equity exactly (see _build_BX).
    for t in range(n):
        if t in entry_map and t in exit_map:
            # entered and exited same day (immediate stop)
            epx, xpx = exit_map[t]
            day_ret = xpx / epx - 1.0
            eq *= 1.0 + position_size * day_ret + (1.0 - position_size) * (cash_gross[t] - 1.0)
        elif t in entry_map:
            epx = entry_map[t]
            # entered at open (cost already in epx); mark to close
            day_ret = closes[t] / (epx / (1.0 + tc)) - 1.0
            # careful: epx includes entry cost; true entry price excludes it
            true_entry = epx / (1.0 + tc)
            day_ret = closes[t] / true_entry - 1.0
            eq *= 1.0 + position_size * day_ret + (1.0 - position_size) * (cash_gross[t] - 1.0)
        elif t in exit_map:
            epx, xpx = exit_map[t]
            true_exit = xpx / (1.0 - tc)
            prev_close = closes[t - 1]
            day_ret = true_exit / prev_close - 1.0
            eq *= 1.0 + position_size * day_ret + (1.0 - position_size) * (cash_gross[t] - 1.0)
        elif pos_flag[t]:
            day_ret = closes[t] / closes[t - 1] - 1.0
            eq *= 1.0 + position_size * day_ret + (1.0 - position_size) * (cash_gross[t] - 1.0)
        else:
            eq *= cash_gross[t]
        equity[t] = eq

    trades_df = pd.DataFrame(trades)
    eq_s = pd.Series(equity, index=dates, name="equity")
    return trades_df, eq_s


def _simulate_with_rsi_exit(spy, entry_sig, sig, position_size, cash_rate):
    """Variant of _simulate for the rsi70 exit (needs the RSI series)."""
    opens = spy["open"].values
    closes = spy["close"].values
    dates = spy.index
    n = len(spy)
    entry_arr = entry_sig.reindex(spy.index).fillna(False).values.astype(bool)
    rsi_arr = sig["rsi2"].reindex(spy.index).values
    tc = TCOST_BPS / 10000.0
    trades = []
    events = []
    i = 0
    in_pos = False
    while i < n:
        if not in_pos:
            if entry_arr[i] and i + 1 < n:
                ei = i + 1
                entry_px = opens[ei] * (1.0 + tc)
                in_pos = True
                entry_idx = ei
                entry_date = dates[ei]
                i = ei
                continue
            i += 1
            continue
        days_held = i - entry_idx
        exited = False
        # RSI(2) > 70 computed on today's close -> exit at NEXT open
        # (same-day close exit would be lookahead: signal needs today's close)
        if i > entry_idx and not np.isnan(rsi_arr[i]) and rsi_arr[i] > RSI_OVERBOUGHT:
            exit_px = opens[i + 1] * (1.0 - tc) if i + 1 < len(opens) else closes[i] * (1.0 - tc)
            reason = "rsi70"
            exited = True
        if not exited and days_held >= MAX_HOLD_DAYS:
            exit_px = closes[i] * (1.0 - tc)
            reason = "timeout"
            exited = True
        if exited:
            ret = exit_px / entry_px - 1.0
            trades.append(
                {
                    "entry_date": entry_date,
                    "exit_date": dates[i],
                    "entry_px": entry_px / (1.0 + tc),
                    "exit_px": exit_px / (1.0 - tc),
                    "days_held": days_held,
                    "return": ret,
                    "reason": reason,
                }
            )
            events.append((entry_idx, i, entry_px, exit_px))
            in_pos = False
        i += 1

    # equity (same bookkeeping as _simulate, incl. the Nov 20, 2026
    # cash-leg fix: idle (1-size) cash earns the T-bill rate on active
    # days too, not 0%)
    cash_gross = 1.0 + cash_rate.reindex(spy.index).fillna(0.0).values
    exit_map = {xi: (epx, xpx) for (ei, xi, epx, xpx) in events}
    entry_map = {ei: epx for (ei, xi, epx, xpx) in events}
    eq = 1.0
    equity = np.empty(n)
    for t in range(n):
        if t in entry_map and t in exit_map:
            epx, xpx = exit_map[t]
            eq *= 1.0 + position_size * (xpx / epx - 1.0) + (1.0 - position_size) * (cash_gross[t] - 1.0)
        elif t in entry_map:
            true_entry = entry_map[t] / (1.0 + tc)
            eq *= 1.0 + position_size * (closes[t] / true_entry - 1.0) + (1.0 - position_size) * (cash_gross[t] - 1.0)
        elif t in exit_map:
            epx, xpx = exit_map[t]
            true_exit = xpx / (1.0 - tc)
            eq *= (
                1.0 + position_size * (true_exit / closes[t - 1] - 1.0) + (1.0 - position_size) * (cash_gross[t] - 1.0)
            )
        elif any(ei <= t <= xi for (ei, xi, _, _) in events):
            eq *= (
                1.0 + position_size * (closes[t] / closes[t - 1] - 1.0) + (1.0 - position_size) * (cash_gross[t] - 1.0)
            )
        else:
            eq *= cash_gross[t]
        equity[t] = eq
    return pd.DataFrame(trades), pd.Series(equity, index=dates, name="equity")


# ------------------------------------------------------------------
# Stats
# ------------------------------------------------------------------
def _stats(equity):
    eq = equity.dropna()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return {"CAGR": s["CAGR"], "Sharpe": s["Sharpe"], "MaxDD": s["MaxDD"], "Start": s["Start"], "End": s["End"]}


def _trade_stats(trades):
    if trades is None or len(trades) == 0:
        return {
            "n": 0,
            "win_rate": np.nan,
            "avg_win": np.nan,
            "avg_loss": np.nan,
            "expectancy": np.nan,
            "best": np.nan,
            "worst": np.nan,
        }
    r = trades["return"].values
    wins = r[r > 0]
    losses = r[r <= 0]
    return {
        "n": len(r),
        "win_rate": len(wins) / len(r),
        "avg_win": wins.mean() if len(wins) else 0.0,
        "avg_loss": losses.mean() if len(losses) else 0.0,
        "expectancy": r.mean(),
        "best": r.max(),
        "worst": r.min(),
    }


def _kelly(p, avg_win, avg_loss):
    """Kelly fraction. avg_win>0, avg_loss<0 (use abs). Returns None if invalid."""
    if p <= 0 or p >= 1 or avg_win <= 0 or avg_loss >= 0:
        return None
    b = avg_win / abs(avg_loss)
    q = 1.0 - p
    f = (p * b - q) / b
    return f


# ------------------------------------------------------------------
# BearFade class
# ------------------------------------------------------------------
class BearFade(Algo):
    """Trade-the-fakes engine.

    Follows the standard library pattern (Algo subclass + MODE_REGISTRY +
    from_registry); run() returns AlgoResult so the production runner can
    execute it like any other strategy (#132, Maulin decision 2026-10-15).

    The trade simulation itself is unchanged (intraday stops/targets at
    next-day open entries). run_daily_direct() maps the simulated trades
    onto Convention-A B/X: B[t] holds the weights decided at close t and
    the runner's B.shift(1) executes them from t+1.
    """

    def __init__(self, entry="rsi2", exit="stoptarget", size=0.25, config=None, **kwargs):
        super().__init__(**kwargs)
        self.entry = entry
        self.exit = exit
        self.size = size
        self.config = config or {}
        self.tickers = self.config.get("tickers", _TICKERS)
        self._trades = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BearFade":
        key = mode.lower()
        if key not in BEARFADE_MODE_REGISTRY:
            raise ValueError(f"Unknown BearFade mode: {mode}")
        cfg = BEARFADE_MODE_REGISTRY[key].copy()  # copy: never alias the module registry (#193)
        return BearFade(entry=cfg["entry"], exit=cfg["exit"], size=cfg["size"], config=cfg, **kwargs)

    def _build_BX(self, spy, trades, equity, cash_rate):
        """Map simulated trades onto Convention-A B/X.

        B[t] = portfolio weights decided at close t (the runner applies the
        single B.shift(1) execution lag). For each trade, the entry decision
        is made at close(ei-1) and the position earns through the exit day
        xi, so decision-date rows [ei-1, xi-1] carry the position.

        X["SPY"] on active days is the strategy-realized daily sleeve
        return backed out of the simulated equity (intraday stops/targets
        cannot be represented in close-to-close relatives — same approach
        as the #165 nr7 fill-aware X fix). X["TBILL"] is 1 + the T-bill
        daily rate on ALL days (Nov 20, 2026 cash-leg fix: idle cash
        earns T-bill during trades too — previously X["TBILL"] was forced
        to 1.0 on active days, i.e. idle cash earned 0% during trades).
        The simulated equity now credits the idle (1-size) cash with the
        T-bill rate on active days, so the cash component is backed out
        of the sleeve return below (pure = (strat_ret - (1-size)*cash) /
        size); with this mapping the runner's (B.shift(1) * (X-1)).sum()
        equity reproduces the simulated equity to machine precision.
        """
        dates = spy.index
        size = self.size
        B = pd.DataFrame(0.0, index=dates, columns=["SPY", "TBILL"])
        B["TBILL"] = 1.0
        spy_cc = spy["close"].pct_change().add(1.0).fillna(1.0)
        cash_daily = cash_rate.reindex(dates).fillna(0.0)
        X = pd.DataFrame(index=dates, columns=["SPY", "TBILL"], dtype=float)
        X["SPY"] = spy_cc.values
        X["TBILL"] = 1.0 + cash_daily.values

        strat_ret = equity.pct_change().fillna(0.0)
        loc = dates.get_indexer
        for _, tr in trades.iterrows():
            ei = loc([tr["entry_date"]])[0]
            xi = loc([tr["exit_date"]])[0]
            if ei < 0 or xi < 0:
                continue
            # decision-date rows [ei-1, xi-1] carry the position
            B.iloc[ei - 1 : xi, B.columns.get_loc("SPY")] = size
            B.iloc[ei - 1 : xi, B.columns.get_loc("TBILL")] = 1.0 - size
            # Realized PURE sleeve returns on active days [ei, xi]:
            # strat_ret[d] = size*pure[d] + (1-size)*cash[d] (the sim
            # credits idle cash with T-bill on active days too), so back
            # the cash component out before writing X["SPY"]. X["TBILL"]
            # stays 1 + cash on all days — the runner's
            # size*pure + (1-size)*cash then reproduces strat_ret exactly.
            for d in range(ei, xi + 1):
                pure = (strat_ret.iloc[d] - (1.0 - size) * cash_daily.iloc[d]) / size
                X.iloc[d, X.columns.get_loc("SPY")] = 1.0 + pure
        return X, B

    def run_daily_direct(self, spy=None, sig=None, cash_rate=None, initial_wealth=1.0) -> AlgoResult:
        """Run the trade simulation and return AlgoResult (B/X).

        Loads the strategy's own SPY OHLC / VIX / T-bill data (fail-loudly
        if missing) when not supplied. The trade engine (_simulate) is
        unchanged; only the interface is adapted to the runner.
        """
        if spy is None:
            spy = _load_spy_ohlc()
        if sig is None:
            vix = _load_vix()
            sig = _compute_signals(spy, vix)
        if cash_rate is None:
            cash_rate = _load_cash_rate(spy.index)
        entry_sig = _entry_signal(sig, self.entry)
        if self.exit == "rsi70":
            trades, equity = _simulate_with_rsi_exit(spy, entry_sig, sig, self.size, cash_rate)
        else:
            trades, equity = _simulate(spy, entry_sig, self.exit, self.size, cash_rate)
        self._trades = trades
        X_d, B_d = self._build_BX(spy, trades, equity, cash_rate)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = f"{self.entry}_{self.exit}_{int(self.size * 100)}"
        # Attach simulation artifacts for diagnostics / validation runs.
        res.trades_df = trades
        res.sim_equity = equity
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # The runner passes its close-price panel as S; this strategy needs
        # its own SPY OHLC for the intraday stop/target simulation, so S
        # is accepted for interface compatibility and the canonical OHLC
        # (fail-loudly if missing) is loaded instead — same approach as
        # strategy_turtlesoup.py.
        return self.run_daily_direct()


# ------------------------------------------------------------------
# Main: full matrix + analysis
# ------------------------------------------------------------------
def main():
    import warnings

    warnings.filterwarnings("ignore")

    print("Loading data...")
    spy = _load_spy_ohlc()
    vix = _load_vix()
    sig = _compute_signals(spy, vix)
    cash_rate = _load_cash_rate(spy.index)
    print(f"SPY OHLC: {spy.index[0].date()} -> {spy.index[-1].date()} ({len(spy)} days)")

    n_bear = int(sig["in_bear"].sum())
    print(f"Bear-market days (>10% drawdown): {n_bear} ({n_bear / len(sig):.1%})")

    rows = []
    best_trades = None
    best_key = None
    best_exp = -np.inf

    for key in BEARFADE_MODE_REGISTRY:
        cfg = BEARFADE_MODE_REGISTRY[key]
        try:
            bf = BearFade.from_registry(key)
            res = bf.run_daily_direct(spy, sig, cash_rate)
            trades = res.trades_df
            equity = res.sim_equity
            s = _stats(equity)
            ts = _trade_stats(trades)
            kelly = _kelly(ts["win_rate"], ts["avg_win"], ts["avg_loss"])
            # crisis breakdown
            gfc_tr = (
                trades[(trades["entry_date"] >= GFC_WINDOW[0]) & (trades["entry_date"] <= GFC_WINDOW[1])]
                if len(trades)
                else trades
            )
            tb_tr = (
                trades[(trades["entry_date"] >= TECHBUST_WINDOW[0]) & (trades["entry_date"] <= TECHBUST_WINDOW[1])]
                if len(trades)
                else trades
            )
            rows.append(
                {
                    "mode": key,
                    "entry": cfg["entry"],
                    "exit": cfg["exit"],
                    "size": cfg["size"],
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "n_trades": ts["n"],
                    "win_rate": ts["win_rate"],
                    "avg_win": ts["avg_win"],
                    "avg_loss": ts["avg_loss"],
                    "expectancy": ts["expectancy"],
                    "best_trade": ts["best"],
                    "worst_trade": ts["worst"],
                    "kelly": kelly,
                    "gfc_trades": len(gfc_tr),
                    "gfc_winrate": (gfc_tr["return"] > 0).mean() if len(gfc_tr) else np.nan,
                    "techbust_trades": len(tb_tr),
                    "techbust_winrate": (tb_tr["return"] > 0).mean() if len(tb_tr) else np.nan,
                }
            )
            # track best by expectancy at 25% size (comparable)
            if cfg["size"] == 0.25 and ts["expectancy"] > best_exp and ts["n"] >= 10:
                best_exp = ts["expectancy"]
                best_key = key
                best_trades = trades
        except Exception as e:
            print(f"  {key}: FAIL {type(e).__name__}: {e}")
            rows.append({"mode": key, "error": str(e)})

    res = pd.DataFrame(rows)
    out = os.path.join(DATA, "bearfade_validation.csv")
    res.to_csv(out, index=False)
    print(f"\nWrote {out} ({len(res)} modes)")

    # --- Expectancy matrix at 25% size ---
    print("\n" + "=" * 78)
    print("EXPECTANCY PER TRADE @ 25% size (win_rate | n | expectancy)")
    print("=" * 78)
    piv = res[res["size"] == 0.25].copy()
    for e in ENTRY_VARIANTS:
        line = f"{e:10s}"
        for x in EXIT_VARIANTS:
            r = piv[(piv["entry"] == e) & (piv["exit"] == x)]
            if len(r):
                r0 = r.iloc[0]
                line += f" | {x:10s}: {r0['win_rate']:.0%} n={r0['n_trades']:.0f} E={r0['expectancy']:+.2%}"
        print(line)

    # --- CAGR matrix at 25% ---
    print("\n" + "=" * 78)
    print("CAGR @ 25% size (full history)")
    print("=" * 78)
    for e in ENTRY_VARIANTS:
        line = f"{e:10s}"
        for x in EXIT_VARIANTS:
            r = piv[(piv["entry"] == e) & (piv["exit"] == x)]
            if len(r):
                line += f" | {x:10s}: {r.iloc[0]['CAGR']:+.2%}"
        print(line)

    # --- Best mode detail ---
    if best_key:
        print("\n" + "=" * 78)
        print(f"BEST by expectancy @25%: {best_key}")
        print("=" * 78)
        br = piv[piv["mode"] == best_key].iloc[0]
        for k in [
            "CAGR",
            "Sharpe",
            "MaxDD",
            "n_trades",
            "win_rate",
            "avg_win",
            "avg_loss",
            "expectancy",
            "kelly",
            "gfc_trades",
            "gfc_winrate",
            "techbust_trades",
            "techbust_winrate",
        ]:
            v = br[k]
            print(f"  {k:18s}: {v:+.2%}" if isinstance(v, float) and abs(v) < 10 else f"  {k:18s}: {v}")
        # reason breakdown
        print("\n  Exit-reason breakdown (best mode):")
        print(best_trades["reason"].value_counts().to_string())
        # crisis trade lists
        for name, win in [("GFC", GFC_WINDOW), ("TechBust", TECHBUST_WINDOW)]:
            ctr = best_trades[(best_trades["entry_date"] >= win[0]) & (best_trades["entry_date"] <= win[1])]
            print(f"\n  {name} trades ({len(ctr)}):")
            if len(ctr):
                with pd.option_context("display.width", 200, "display.max_rows", 40):
                    print(ctr[["entry_date", "exit_date", "return", "reason"]].to_string(index=False))
        tp = os.path.join(DATA, "bearfade_trades_best.csv")
        best_trades.to_csv(tp, index=False)
        print(f"\nWrote {tp}")

        # --- position sizing on best entry/exit ---
        be, bx = br["entry"], br["exit"]
        print(f"\n  Position-size comparison for {be}/{bx}:")
        for _, r0 in res[(res["entry"] == be) & (res["exit"] == bx)].iterrows():
            print(
                f"    size {r0['size']:.0%}: CAGR {r0['CAGR']:+.2%}  "
                f"Sharpe {r0['Sharpe']:.2f}  MaxDD {r0['MaxDD']:.2%}  "
                f"E/trade {r0['expectancy']:+.2%}"
            )

    # --- Kelly summary (top 5 by expectancy @25%) ---
    print("\nTop 5 by expectancy @25% (Kelly-optimal fraction):")
    top5 = piv.dropna(subset=["expectancy"]).nlargest(5, "expectancy")
    for _, r0 in top5.iterrows():
        k = r0["kelly"]
        ks = f"{k:.1%}" if k is not None and not np.isnan(k) else "n/a"
        print(f"  {r0['mode']:28s} E={r0['expectancy']:+.2%}  win={r0['win_rate']:.0%}  Kelly={ks}  (half-Kelly={ks})")

    print("\nDone.")


if __name__ == "__main__":
    main()

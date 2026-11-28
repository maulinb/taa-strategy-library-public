#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Connors & Raschke (1995) "Turtle Soup" -- daily false-breakout fade.

SOURCE:
  - Book: Connors, L. & Raschke, L. (1995). "Street Smarts: High
    Probability Short Term Trading Strategies." M. Gordon Publishing.
    Chapter: "Turtle Soup" (the Turtle Soup Plus One variant adds a
    prior-extreme age filter, included as a mode).
  - Status: RULE REPLICATION of the book's pattern with OUR exit
    choices. The book documents the pattern with worked examples, not
    a systematic backtest -- there is no published CAGR/Sharpe to
    validate against. We report our own trade statistics honestly.
  - What we implemented (SPY daily OHLC, 1993+):
      soup_long      - New 20-day low (Low_t = min Low of prior 20
                       days... precisely: Low_t <= min(Low_{t-20..t-1}))
                       AND Close_t back above that prior 20-day low
                       (false breakdown) -> buy SPY.
      soup_short     - New 20-day high AND Close_t back below the
                       prior 20-day high (false breakout) -> short SPY
                       (no borrow costs modeled; gross).
      soup_both      - Both directions (net flat on same-day overlap).
      soup_plus1     - "Turtle Soup Plus One": long setup additionally
                       requires the prior 20-day low to be at least 4
                       sessions old (book's filter against fresh,
                       still-trending extremes).
  - Exits (our choices, book suggests time/profit discipline):
    5-trading-day time stop; stop-loss beyond the extreme
    (long: Close_t < new low; short: Close_t > new high); opposite
    setup flips the position.
  - Our deviations: (1) SPY ETF instead of the book's futures/stocks.
    (2) Exit rules are ours (book is discretionary here). (3) t+1
    execution: setup confirmed at close t, position held from t+1.
  - Validation: trade count, win rate, mean trade return, and
    strategy-level CAGR/Sharpe/MaxDD vs SPY buy-and-hold. No paper
    figure exists -- the check is "does the pattern show positive
    expectancy on SPY 1993-2026?".

ALGORITHM INTUITION:
  Breakout traders cluster stops just beyond N-day extremes; when the
  extreme breaks and immediately fails, their stops fuel a snap-back.
  Turtle Soup fades exactly that failure: the market made a new 20-day
  extreme (trapping breakout traders) but couldn't HOLD beyond the old
  extreme into the close. The edge is behavioral -- stop-hunting
  reversals -- and very short-horizon (days).

WHEN IT WORKS:
  Ranging / topping markets where breakouts routinely fail: 2015-2016,
  2018, 2022 bears' bear-market rallies. High win rate, small quick
  gains -- the pattern harvests other traders' stop cascades.

WHEN IT DOESN'T:
  Strongly trending markets where breakouts DON'T fail: the fade gets
  run over (e.g. shorting new highs through 2019-2021, buying new lows
  into Mar 2020). The stop beyond the extreme caps each loss, but a
  runaway trend produces a string of small stopped losses. Also: the
  pattern is infrequent (a few dozen trades/year), so statistics are
  noisy.

PAPER-UNIQUE ITEMS:
  - Setup uses the prior 20-day extreme EXCLUDING day t (no lookahead):
    new low = Low_t <= min(Low_{t-20..t-1}); confirmation =
    Close_t > that min. Mirror for shorts.
  - Plus-One age filter (>= 4 sessions since the prior extreme was set)
    is the book's, implemented as a separate mode.
  - What distinguishes this file: the ONLY library file implementing
    Connors/Raschke Turtle Soup (strategy_donchian.py trades breakouts
    WITH the trend; this file fades their failure -- the mirror image).

DRAWDOWN ANATOMY (observed, SPY 1993-2026):
  - Episode 1 (soup_both): peak 2007-10-09 area, trough 2009-03,
    -75.05%. Cause: GFC -- the both-direction mode kept fading
    breakdowns into the crash AND shorting breakdown-failures that
    kept failing; the short leg (-3.41% CAGR alone, -70.31% MaxDD)
    compounded the damage. Mechanism: in a waterfall decline,
    breakdowns don't reverse -- the fade's premise inverts.
    [observed]
  - Episode 2 (soup_long): peak 2007-10-29, trough 2011-08-10,
    -37.06%, recovered only after years. Cause: repeated stopped
    long fades through the GFC and 2011 debt-ceiling selloff; worst
    single trades -10.6% (2008-11-13), -9.6% (2020-03-11).
    Mechanism: gap-down opens blow through the extreme-based stop --
    the stop is evaluated on closes, so overnight gaps are taken in
    full. [observed]
  - Episode 3 (soup_short): secular bleed, -70.31% MaxDD. Cause:
    fading new highs in the 1993-2026 secular bull market: 562
    trades, 30.2% win rate, -0.19% mean trade. Mechanism: breakouts
    in a bull market follow through; the fade is structurally short
    momentum. [observed]
  Lesson: DOCUMENTED NEGATIVE -- on SPY 1993-2026 the Turtle Soup
  pattern has zero/negative expectancy in every direction (long
  +0.01%/trade, short -0.19%/trade). The book's pattern may work on
  the futures/day-trading horizons it was designed for, but as a
  daily-close systematic rule on SPY it fails. Kept as a labeled
  negative per library convention.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_turtlesoup.py -- our result vs the book's examples)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_turtlesoup.py` (prints
    trade statistics per mode)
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
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.

CASH_ANN = "RF"
N = 20  # Turtle Soup lookback (book)
MAX_HOLD = 5  # time stop in trading days (our choice)


# ============================================================
# MODE REGISTRY
# ============================================================
TURTLESOUP_MODE_REGISTRY = {
    "soup_long": {
        "label": "Turtle Soup long: fade false 20-day breakdowns on SPY",
        "direction": "long",
        "plus_one": False,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "soup_short": {
        "label": "Turtle Soup short: fade false 20-day breakouts on SPY",
        "direction": "short",
        "plus_one": False,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "soup_both": {
        "label": "Turtle Soup both: fade false breakdowns and breakouts",
        "direction": "both",
        "plus_one": False,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "soup_plus1": {
        "label": "Turtle Soup Plus One: long fade with the book's >=4-session extreme-age filter",
        "direction": "long",
        "plus_one": True,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TurtleSoup": ["soup_long", "soup_short", "soup_both", "soup_plus1"]}


# ============================================================
# DATA
# ============================================================
_cache = {}


def _load_ohlc():
    if "ohlc" in _cache:
        return _cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
    _cache["ohlc"] = ohlc
    return ohlc


def _load_prices():
    if "px" in _cache:
        return _cache["px"]
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", "SPY"]
    ).sort_index()
    rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
    rf.name = CASH_ANN
    px = px.join(rf, how="left")
    _cache["px"] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class TurtleSoup(Algo):
    """Connors/Raschke (1995) Turtle Soup false-extreme fade on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TurtleSoup":
        key = mode.lower()
        if key not in TURTLESOUP_MODE_REGISTRY:
            raise ValueError(f"Unknown TurtleSoup mode: {mode}")
        cfg = TURTLESOUP_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return TurtleSoup(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="soup_both", tickers=None, direction="both", plus_one=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.direction = direction
        self.plus_one = bool(plus_one)

    def _setups(self, high, low, close):
        """Boolean setup series (signal date t) for longs and shorts."""
        prior_lo = low.shift(1).rolling(N).min()
        prior_hi = high.shift(1).rolling(N).max()
        new_lo = low <= prior_lo
        new_hi = high >= prior_hi
        long_setup = new_lo & (close > prior_lo)
        short_setup = new_hi & (close < prior_hi)
        if self.plus_one:
            # age of the prior extreme >= 4 sessions (book's filter)
            lo_age = low.shift(1).rolling(N).apply(lambda w: N - 1 - np.argmin(w.values), raw=False)
            long_setup &= lo_age >= 4
        valid = prior_lo.notna() & prior_hi.notna()
        return (long_setup & valid).fillna(False), (short_setup & valid).fillna(False)

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0) -> AlgoResult:
        o = _load_ohlc() if ohlc is None else ohlc
        high = o[(self.risky, "High")].dropna()
        low = o[(self.risky, "Low")].dropna()
        close = o[(self.risky, "Close")].dropna()
        idx = high.index.intersection(low.index).intersection(close.index)
        high, low, close = high.loc[idx], low.loc[idx], close.loc[idx]
        long_setup, short_setup = self._setups(high, low, close)

        n = len(idx)
        pos = np.zeros(n)  # signal-date position: +1 / -1 / 0
        in_trade = 0
        entry_i = -1  # index of entry bar; always set on entry before any exit
        entry_extreme = np.nan
        hold_days = 0
        trades = []  # (entry_date, exit_date, direction) -- dates, so the
        # return math below aligns with the trimmed frame
        for i in range(n):
            if in_trade != 0:
                hold_days += 1
                stopped = (in_trade == 1 and close.iloc[i] < entry_extreme) or (
                    in_trade == -1 and close.iloc[i] > entry_extreme
                )
                timed_out = hold_days >= MAX_HOLD
                opp = (in_trade == 1 and short_setup.iloc[i]) or (in_trade == -1 and long_setup.iloc[i])
                if stopped or timed_out or opp:
                    trades.append((idx[entry_i], idx[i], in_trade))
                    in_trade, hold_days = 0, 0
                    # fall through: an opposite setup may re-enter today
                else:
                    pos[i] = in_trade
                    continue
            # flat: check entries (same-day long+short overlap -> flat)
            ls = long_setup.iloc[i] and self.direction in ("long", "both")
            ss = short_setup.iloc[i] and self.direction in ("short", "both")
            if ls and ss:
                pos[i] = 0
            elif ls:
                in_trade, entry_i, hold_days = 1, i, 0
                entry_extreme = low.iloc[i]
                pos[i] = 1
            elif ss:
                in_trade, entry_i, hold_days = -1, i, 0
                entry_extreme = high.iloc[i]
                pos[i] = -1
            else:
                pos[i] = 0
        # close any open trade at the end
        if in_trade != 0:
            trades.append((idx[entry_i], idx[n - 1], in_trade))

        pos_s = pd.Series(pos, index=idx)
        first = max(high.rolling(N).max().dropna().index[0], idx[0])
        pos_s = pos_s.loc[first:]
        # Convention A: w[t] = position decided at close t (no lookahead);
        # the runner's B.shift(1) applies the t+1 execution lag.
        w = pos_s.fillna(0.0)
        px = _load_prices()
        spy = px["SPY"].reindex(pos_s.index)
        X_d = pd.DataFrame(index=pos_s.index)
        X_d[self.risky] = spy.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B = pd.DataFrame(0.0, index=pos_s.index, columns=[self.risky])
        B[self.risky] = w.values
        # cash leg only matters for long/flat accounting; LS overlay here
        # is expressed on the single risk column (gross, no borrow costs).
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        # trade stats
        rets = spy.pct_change(fill_method=None)
        tr = []
        for e_dt, x_dt, d in trades:
            # holding days are (entry_date, exit_date]: t+1 execution
            leg = rets.loc[e_dt:x_dt].iloc[1:].fillna(0.0)
            r = float((1 + leg).prod() - 1)
            tr.append(d * r)
        res.n_trades = len(tr)
        res.win_rate = float(np.mean([t > 0 for t in tr])) if tr else np.nan
        res.mean_trade = float(np.mean(tr)) if tr else np.nan
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # The runner passes a close-price panel; this strategy needs the
        # (ticker, field) OHLC cache, so only forward S when it is OHLC.
        ohlc = S if isinstance(getattr(S, "columns", None), pd.MultiIndex) else None
        return self.run_daily_direct(ohlc)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("TURTLE SOUP (Connors & Raschke 1995) -- pattern replication")
    print("Book gives worked examples, not systematic stats: our numbers")
    print("are the validation (positive expectancy? win rate?).")
    print("=" * 72)
    for mode in TURTLESOUP_MODE_REGISTRY:
        algo = TurtleSoup.from_registry(mode)
        res = algo.run_daily_direct(None)
        # Runner convention (Convention A): B[t] = setup at close t,
        # executed from t+1.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        s = compute_stats((1 + rets).cumprod())
        print(
            f"  {mode:12s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  trades {res.n_trades:4d}  "
            f"win {res.win_rate:5.1%}  mean-trade {res.mean_trade:7.2%}  "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}",
            flush=True,
        )


if __name__ == "__main__":
    main()

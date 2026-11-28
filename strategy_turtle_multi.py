#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Diversified multi-ETF Turtle (Faith/Covel) -- daily Donchian across assets.

SOURCE:
  - Books: Faith, C. (2007). "Way of the Turtle." McGraw-Hill; Covel,
    M. W. (2007). "The Complete TurtleTrader." HarperCollins. (The
    Turtle rules were disclosed by former Turtles; no academic paper
    publishes them.)
  - URL: n/a (books)
  - Status: LABELED ADAPTATION. The Turtle system was specified for
    futures with margin; we adapt it to a 6-ETF cross-asset basket
    (SPY/EFA/TLT/GLD/USO/VNQ) with NO leverage (gross exposure capped
    at 100%, remainder in cash). Rule parameters (20/55/10/20, 2N
    stops, 0.5N adds, 4-unit cap, 1%-per-unit risk) are the books'.
  - What we implemented:
      turtle_multi_s2     - System 2 (55-day entry / 20-day exit),
                            long-only, per-ETF ATR sizing.
      turtle_multi_s2_ls  - System 2, long/short.
      turtle_multi_s1     - System 1 (20-day entry / 10-day exit),
                            long-only, per-ETF ATR sizing.
      turtle_multi_s1_ls  - System 1, long/short.
  - Our deviations: (1) ETFs instead of futures; no leverage (books
    assume margin; we cap gross at 100% and park the rest in RF).
    (2) Breakouts evaluated on daily closes vs the Donchian band
    (books: intraday touch). (3) The System-1 "skip a signal if the
    last S1 trade was a winner" filter is OMITTED (documented; it
    mainly affects S1 chop). (4) Unit risk 0.25% (books: 1%) -- with
    6 ETFs x 4 units, 1% would imply 24% portfolio heat; 0.25% keeps
    per-ETF risk comparable to the single-market Turtle. (5) Stops
    evaluated on closes (books: intraday).
  - Validation: no published backtest figures exist for the books'
    rules (they report anecdotes, e.g. ~80%+ compounded for some
    Turtles 1984-1988). We validate mechanics (positions bounded,
    gross <= 100%, turnover sane) and report our own CAGR/Sharpe/
    MaxDD 2007-2026. Compare against strategy_donchian.py's SPY-only
    Turtle: the diversification across 6 assets is this file's point.

ALGORITHM INTUITION:
  The Turtle bet: breakouts of N-day ranges start trends worth riding,
  and volatility-sized positions with hard stops let winners run while
  capping losers. Diversifying across 6 weakly-correlated assets
  (equity US/intl, long bonds, gold, oil, REITs) means something is
  usually trending -- the portfolio harvests whichever asset is
  breaking out, sized by its own volatility so a calm bond breakout
  gets similar risk to a wild oil breakout.

WHEN IT WORKS:
  Persistent multi-asset trends: 2008 (bonds/gold breakouts while
  equities collapsed), 2020-2021 (equity/gold/oil runs), 2022 (oil up,
  bonds down -- the LS mode rides both). Volatility sizing keeps the
  book balanced across regimes.

WHEN IT DOESN'T:
  Choppy range-bound markets everywhere at once: Donchian systems
  bleed on false breakouts (whipsaw), and the 2N stops lock in each
  small loss. 2015-2016 and 2018-style chop is the natural enemy.
  The gross cap also means deep single-asset trends can't be ridden
  at full Turtle size -- diversification dilutes the best trade.

PAPER-UNIQUE ITEMS:
  - Book parameters, unchanged: entry N = 20 (S1) / 55 (S2); exit N =
    10 (S1) / 20 (S2); ATR = 20-day EMA of true range; stop = 2N from
    entry; add 1 unit per +0.5N favorable move; max 4 units per ETF.
  - Entry/exit bands use data EXCLUDING day t (no lookahead); signals
    at close t are held from t+1.
  - What distinguishes this file: the ONLY multi-asset daily Turtle in
    the library (strategy_donchian.py is SPY-only Turtle; this file
    adds the cross-asset basket + ATR sizing + stops/pyramiding per
    ETF).
  - Basket availability: ETFs enter as their data starts (EFA 2001,
    TLT 2002, GLD/VNQ 2004, USO 2006); before 2001 the book is
    effectively SPY-only. No lookahead -- an ETF simply takes no
    position while its OHLC is NaN.

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (turtle_multi_s2): peak 2013-05-21, trough 2016-12-01,
    -17.10%, recovered 2019-08-27. Cause: 2014-2016 cross-asset chop
    (oil collapse, EM stress, Aug-2015 and early-2016 equity
    whipsaws): repeated false breakouts across the basket, each cut
    by the 2N stop. Mechanism: the textbook Turtle drawdown -- death
    by a thousand stopped breakouts when nothing trends.
    [observed]
  - Episode 2 (turtle_multi_s1_ls): peak 2009-06-11, trough
    2018-06-13, -42.74%, NOT recovered by 2026-10. Cause: the fast
    System 1 long/short whipsawed through the entire 2009-2018 bull
    market -- short signals faded breakouts that kept following
    through. Mechanism: S1's 20-day entries are too fast for a
    secular bull; the short leg bleeds structurally. [observed]
  Lesson: the slow System 2 long-only is the keeper of the family
  (5.43%/0.58/-17.10%); S1-LS is a documented laggard. Diversifying
  across 6 assets roughly halves the drawdown of a single-market
  Turtle but also caps the upside -- the book's futures-margin
  leverage is what made the original returns spectacular, and it is
  deliberately absent here.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_turtle_multi.py)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_turtle_multi.py`
  - OHLC: data/turtle_etf_ohlc.parquet (builder data/pull_turtle_etf_ohlc.py)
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
    "yahoo": ["EFA", "GLD", "SPY", "TLT", "USO", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.

CASH_ANN = "RF"
BASKET = ["SPY", "EFA", "TLT", "GLD", "USO", "VNQ"]

UNIT_RISK = 0.0025  # 2. book's 1% scaled to 6 ETFs (A4)
MAX_UNITS = 4  # book
STOP_N = 2.0  # book: stop at 2N adverse
ADD_N = 0.5  # book: add unit per +0.5N
ATR_N = 20  # book


# ============================================================
# MODE REGISTRY
# ============================================================
TURTLE_MULTI_MODE_REGISTRY = {
    "turtle_multi_s2": {
        "label": "Multi-ETF Turtle System 2 (55/20), long-only, ATR-sized",
        "system": 2,
        "long_short": False,
        "citation": "Faith (2007) / Covel (2007): System 2 adapted to 6 ETFs, no leverage.",
        "tickers": {"basket": BASKET, "cash": CASH_ANN},
    },
    "turtle_multi_s2_ls": {
        "label": "Multi-ETF Turtle System 2 (55/20), long/short, ATR-sized",
        "system": 2,
        "long_short": True,
        "citation": "Faith (2007) / Covel (2007): System 2, both directions.",
        "tickers": {"basket": BASKET, "cash": CASH_ANN},
    },
    "turtle_multi_s1": {
        "label": "Multi-ETF Turtle System 1 (20/10), long-only, ATR-sized (S1 skip-filter omitted)",
        "system": 1,
        "long_short": False,
        "citation": "Faith (2007) / Covel (2007): System 1 adapted to 6 ETFs.",
        "tickers": {"basket": BASKET, "cash": CASH_ANN},
    },
    "turtle_multi_s1_ls": {
        "label": "Multi-ETF Turtle System 1 (20/10), long/short, ATR-sized",
        "system": 1,
        "long_short": True,
        "citation": "Faith (2007) / Covel (2007): System 1, both directions.",
        "tickers": {"basket": BASKET, "cash": CASH_ANN},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TurtleMulti": ["turtle_multi_s2", "turtle_multi_s2_ls", "turtle_multi_s1", "turtle_multi_s1_ls"]}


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


def _load_rf():
    if "rf" in _cache:
        return _cache["rf"]
    rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
    rf.name = CASH_ANN
    _cache["rf"] = rf
    return rf


def _atr(high, low, close, n=ATR_N):
    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    return tr.ewm(span=n, adjust=False).mean()


# ============================================================
# STRATEGY
# ============================================================
class TurtleMulti(Algo):
    """Diversified multi-ETF Turtle system."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TurtleMulti":
        key = mode.lower()
        if key not in TURTLE_MULTI_MODE_REGISTRY:
            raise ValueError(f"Unknown TurtleMulti mode: {mode}")
        cfg = TURTLE_MULTI_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return TurtleMulti(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="turtle_multi_s2", tickers=None, system=2, long_short=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.basket = list(self.tickers.get("basket", BASKET))
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.system = int(system)
        self.long_short = bool(long_short)
        self.entry_n = 20 if self.system == 1 else 55
        self.exit_n = 10 if self.system == 1 else 20

    def _run_book(self, ohlc):
        """Per-ETF Turtle state machine. Returns raw weight DataFrame."""
        idx = ohlc.index
        W = pd.DataFrame(0.0, index=idx, columns=self.basket)
        for t in self.basket:
            hi = ohlc[(t, "High")]
            lo = ohlc[(t, "Low")]
            cl = ohlc[(t, "Close")]
            atr = _atr(hi, lo, cl)
            entry_hi = hi.shift(1).rolling(self.entry_n).max()
            entry_lo = lo.shift(1).rolling(self.entry_n).min()
            exit_hi = hi.shift(1).rolling(self.exit_n).max()
            exit_lo = lo.shift(1).rolling(self.exit_n).min()
            c = cl.values
            a = atr.values
            ehi = entry_hi.values
            elo = entry_lo.values
            xhi = exit_hi.values
            xlo = exit_lo.values
            n = len(idx)
            w = np.zeros(n)
            state = 0  # 0 flat, +1 long, -1 short
            units = 0
            last_entry = np.nan
            N = np.nan
            for i in range(n):
                if np.isnan(a[i]) or np.isnan(ehi[i]):
                    w[i] = 0.0
                    continue
                if state == 0:
                    if c[i] > ehi[i]:
                        state, units = 1, 1
                        last_entry, N = c[i], a[i]
                    elif self.long_short and c[i] < elo[i]:
                        state, units = -1, 1
                        last_entry, N = c[i], a[i]
                elif state == 1:
                    stop = last_entry - STOP_N * N
                    if c[i] < xlo[i] or c[i] <= stop:
                        state, units = 0, 0
                    elif c[i] >= last_entry + ADD_N * N and units < MAX_UNITS:
                        units += 1
                        last_entry = c[i]
                else:  # state == -1
                    stop = last_entry + STOP_N * N
                    if c[i] > xhi[i] or c[i] >= stop:
                        state, units = 0, 0
                    elif c[i] <= last_entry - ADD_N * N and units < MAX_UNITS:
                        units += 1
                        last_entry = c[i]
                if state != 0 and not np.isnan(N) and N > 0:
                    unit_w = UNIT_RISK / (a[i] / c[i]) if c[i] > 0 else 0.0
                    w[i] = np.sign(state) * units * unit_w
            W[t] = w
        return W

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0) -> AlgoResult:
        o = _load_ohlc() if ohlc is None else ohlc
        o = o.sort_index()
        W = self._run_book(o)
        # No-leverage adaptation: cap gross exposure at 100% (books use
        # futures margin). Scale down proportionally; rest sits in RF.
        gross = W.abs().sum(axis=1)
        scale = np.minimum(1.0, 1.0 / gross.replace(0, np.nan)).fillna(1.0)
        W = W.mul(scale, axis=0)
        # Trim warmup: no weights before data available (A-rule).
        first = W.abs().sum(axis=1).gt(1e-12).idxmax()
        W = W.loc[first:]
        # Convention A: B_raw[t] = signal decided at close t (no lookahead);
        # the runner's B.shift(1) applies the t+1 execution lag.
        B_raw = W.fillna(0.0)
        cols = self.basket + [self.cash]
        X_d = pd.DataFrame(index=W.index)
        for t in self.basket:
            cl = o[(t, "Close")].reindex(W.index)
            X_d[t] = cl.pct_change(fill_method=None).add(1.0).fillna(1.0)
        rf = _load_rf().reindex(W.index).fillna(0.0)
        X_d[self.cash] = 1.0 + rf
        B = pd.DataFrame(0.0, index=W.index, columns=cols)
        B[self.basket] = B_raw.values
        # Cash funds the signed net exposure (1 - signed sum); the gross
        # cap above already limited leverage via the abs sum.
        B[self.cash] = 1.0 - B_raw.sum(axis=1)
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.avg_gross = float(B_raw.abs().sum(axis=1).mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # The runner passes a close-price panel; this strategy needs the
        # (ticker, field) OHLC cache, so only forward S when it is OHLC.
        ohlc = S if isinstance(getattr(S, "columns", None), pd.MultiIndex) else None
        return self.run_daily_direct(ohlc)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MULTI-ETF TURTLE (Faith/Covel) -- labeled adaptation")
    print("Books publish rules, not backtests: our numbers are the check.")
    print("Compare vs strategy_donchian.py (SPY-only Turtle).")
    print("=" * 72)
    for mode in TURTLE_MULTI_MODE_REGISTRY:
        algo = TurtleMulti.from_registry(mode)
        res = algo.run_daily_direct(None)
        # Runner convention (Convention A): B[t] = signal at close t,
        # executed from t+1.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        s = compute_stats((1 + rets).cumprod())
        print(
            f"  {mode:18s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"avg gross {res.avg_gross:.0%}",
            flush=True,
        )


if __name__ == "__main__":
    main()

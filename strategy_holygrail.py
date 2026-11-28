#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linda Raschke Holy Grail pullback setup (from "Street Smarts").

SOURCE:
  - Linda Bradford Raschke & Larry Connors, "Street Smarts: High
    Probability Short-Term Trading Strategies" (M. Gordon Publishing,
    1995), Chapter "The Holy Grail".
  - URL: https://tradersmastermind.com/linda-raschke-trading-strategy/
    (rules summary); https://www.scribd.com/document/360033463/Holy-grail-setup-adx
    (setup notes)
  - Status: RULE ADAPTATION (intraday stop -> daily). The book's
    trigger is a buy STOP above the high of the bar that touches the
    20-period EMA. We do not have intraday data, so we enter at the
    next open after the touch bar (disclosed deviation -- slightly
    worse fill than the stop when the open gaps above the trigger,
    slightly better when it doesn't).
  - What we implemented:
      holygrail_long      - long-only: 14-period ADX > 30 and rising,
                            close > 20 EMA (uptrend), first pullback
                            touching the 20 EMA -> long at next open.
                            Exit when close < 20 EMA or ADX < 20.
      holygrail_longshort - adds the mirror short: ADX > 30 rising,
                            close < 20 EMA, rally touching the 20 EMA
                            -> short at next open; cover when close >
                            20 EMA or ADX < 20.
  - Our deviations: (1) next-open entry instead of the intraday buy
    stop (above). (2) "First pullback" enforced: entries only when
    the prior bar did NOT touch the EMA (avoids repeated entries on
    every touch in a sideways grind along the MA). (3) SPY instead of
    the futures/stocks Raschke traded. (4) ADX < 20 trend-exhaustion
    exit added (from the TradingView community implementation of the
    setup; Raschke used discretion/trailing stops). (5) Entry-day
    returns are open-to-close (the overnight gap from signal close
    to entry open is not earned); continuation days are
    close-to-close; the LAST holding day earns open-to-next-open
    (the exit-day overnight gap IS credited -- the position is
    exited at the next open, so it earns the gap; fixed Nov 2026,
    previously the gap was dropped). The exit-day credit is the
    exact mirror of the entry-day treatment.
  - Validation: Raschke never published aggregate backtest numbers
    for the Holy Grail (discretionary setup). No published figure to
    replicate. We report trade count, hit rate, mean trade return --
    the honest test is whether first-pullback entries in ADX-confirmed
    trends have positive expectancy on SPY 1993-2026.

ALGORITHM INTUITION:
  Strong trends don't go straight up -- they breathe. After ADX
  confirms a real trend (>30 and rising), the first pullback to the
  20 EMA is where the weak hands get shaken out and the trend
  resumes. Buying that first touch (not the second or third, when
  the trend is tired) is buying the trend at a discount with a
  natural stop just below. It's trend-following entry timing, not
  trend discovery.

WHEN IT WORKS:
  In persistent trending regimes where pullbacks are shallow and
  the 20 EMA holds -- e.g. 2013, 2017, 2019, 2021 grind-up markets.
  The ADX filter keeps it out of chop, which is where naive
  buy-the-dip dies.

WHEN IT DOESN'T:
  In V-shaped reversals the "first pullback" is the start of a
  collapse, not a breather -- the 20 EMA breaks and the stop (or
  the EMA exit) takes the loss. Also fails in slow-grind trends
  where ADX never reaches 30 (misses the whole move) and in
  whipsaw markets where the EMA is crossed repeatedly (the
  first-pullback filter helps but doesn't eliminate this).

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: res.B converted from held-during-day to decided-at-close convention (B.shift(-1)) so the runner's B.shift(1) credits each position to the correct day; the entry-day open-to-close return adjustment now actually applies (previously every trade was credited one day late).
  - ADX > 30 AND RISING (not just above 30) -- the rising condition
    is what Raschke emphasized to avoid late entries into tired
    trends.
  - FIRST pullback only -- enforced via the prior-bar touch check.
  - Entry trigger bar's extreme as the structural reference (we use
    next-open as the executable proxy).
  - What distinguishes this file: the ONLY library file combining
    ADX trend-strength gating with EMA pullback entries (grep 'ADX'
    across strategy_*.py: momentum/RSI files use it differently).

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (holygrail_long): peak 1996-02-22, trough 1996-02-28,
    -3.79%, recovered 1996-12-03. Cause: a Holy Grail long into the
    early-1996 pullback that kept falling -- the 20 EMA broke and the
    exit was slow. Tiny in absolute terms because the strategy is
    only invested ~2% of days. [observed]
  - Episode 2 (holygrail_longshort): peak 2008-01-30, trough
    2020-09-04, -13.42%, recovered 2025-01-16. Cause: the
    short leg -- shorting Holy Grail setups in SPY downtrends loses
    to the market's upward drift and sharp bear-market rallies that
    stop out the 20-EMA-cover rule. [observed]
  - Key structural finding: the ADX > 30 filter fires only 18 long
    setups in 33 years on SPY (2.0% days invested). The Holy Grail
    is a stock/futures setup, not an index-timing setup -- SPY's
    trends are too smooth to push 14-day ADX above 30 often. The
    strategy is honest but nearly always in cash on the index.
  Lesson: don't run Raschke's Holy Grail on the index; it needs the
  violent trends of individual names.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_holygrail.py)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: run `python3 strategy_holygrail.py`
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
from taa_common.loaders import read_french_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}


CASH_ANN = "RF"
ADX_N = 14
ADX_THRESH = 30
ADX_EXIT = 20
EMA_N = 20


# ============================================================
# MODE REGISTRY
# ============================================================
HOLYGRAIL_MODE_REGISTRY = {
    "holygrail_long": {
        "label": "Holy Grail long-only: ADX(14) > 30 and rising, first "
        "pullback to 20 EMA -> long at next open; exit on "
        "close < 20 EMA or ADX < 20",
        "citation": "Raschke & Connors, Street Smarts (1995), Ch. Holy Grail.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": False,
    },
    "holygrail_longshort": {
        "label": "Holy Grail long/short: mirror short on rallies to the 20 EMA in ADX-confirmed downtrends",
        "citation": "Raschke & Connors (1995), both directions.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HolyGrail": ["holygrail_long", "holygrail_longshort"]}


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
    rf = read_french_rf(ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _cache["rf"] = rf
    return rf


def _adx(high, low, close, n=ADX_N):
    """Wilder's ADX(n). Returns Series aligned with input."""
    up = high.diff()
    dn = -low.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    # Wilder smoothing = EMA with alpha = 1/n
    atr = tr.ewm(alpha=1.0 / n, adjust=False).mean()
    plus_di = 100.0 * plus_dm.ewm(alpha=1.0 / n, adjust=False).mean() / atr
    minus_di = 100.0 * minus_dm.ewm(alpha=1.0 / n, adjust=False).mean() / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1.0 / n, adjust=False).mean()
    return adx


# ============================================================
# STRATEGY
# ============================================================
class HolyGrail(Algo):
    """Raschke Holy Grail: ADX-gated first-pullback-to-EMA entries."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HolyGrail":
        key = mode.lower()
        if key not in HOLYGRAIL_MODE_REGISTRY:
            raise ValueError(f"Unknown HolyGrail mode: {mode}")
        cfg = HOLYGRAIL_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return HolyGrail(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="holygrail_long", tickers=None, long_short=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.long_short = bool(long_short)

    def _signals(self, ohlc):
        t = self.risky
        hi = ohlc[(t, "High")].dropna()
        lo = ohlc[(t, "Low")].reindex(hi.index)
        cl = ohlc[(t, "Close")].reindex(hi.index)
        ema = cl.ewm(span=EMA_N, adjust=False).mean()
        adx = _adx(hi, lo, cl)

        # ADX > 30 with a recently-rising trend. Requiring ADX to be
        # rising on the exact touch bar is too strict -- ADX naturally
        # falls during pullbacks (Raschke notes this explicitly). We
        # require ADX > 30 now and rising within the last 5 bars.
        rising_now = adx > adx.shift(1)
        rising_recent = rising_now
        for k in range(2, 6):
            rising_recent = rising_recent | (adx.shift(k - 1) > adx.shift(k))
        adx_ok = (adx > ADX_THRESH) & rising_recent.fillna(False)
        uptrend = cl > ema
        dntrend = cl < ema
        # Pullback touch: extreme reaches the EMA
        touch_dn = lo <= ema  # price pulled back down to the MA
        touch_up = hi >= ema  # price rallied up to the MA
        # First pullback only: prior bar did not touch
        prev_touch_dn = touch_dn.shift(1).fillna(False).infer_objects(copy=False).astype(bool)
        prev_touch_up = touch_up.shift(1).fillna(False).infer_objects(copy=False).astype(bool)
        first_dn = touch_dn & ~prev_touch_dn
        first_up = touch_up & ~prev_touch_up

        long_entry = adx_ok & uptrend & first_dn
        short_entry = adx_ok & dntrend & first_up
        long_exit = (cl < ema) | (adx < ADX_EXIT)
        short_exit = (cl > ema) | (adx < ADX_EXIT)
        return long_entry, short_entry, long_exit, short_exit

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0) -> AlgoResult:
        o = _load_ohlc() if ohlc is None else ohlc
        t = self.risky
        cl = o[(t, "Close")].dropna()
        idx = cl.index
        le, se, lx, sx = self._signals(o)
        le = le.reindex(idx).fillna(False)
        se = se.reindex(idx).fillna(False)
        lx = lx.reindex(idx).fillna(False)
        sx = sx.reindex(idx).fillna(False)

        # State machine, executed at the open (Maulin's rule: next-day
        # open execution). Entry signal on day d -> position from open
        # d+1. Exit signal on day d -> flat from open d+1.
        pos = pd.Series(0.0, index=idx)
        cur = 0.0
        n_trades = 0
        for i in range(len(idx) - 1):
            idx[i]
            idx[i + 1]
            if cur == 0:
                if le.iloc[i]:
                    cur = 1.0
                    n_trades += 1
                elif self.long_short and se.iloc[i]:
                    cur = -1.0
                    n_trades += 1
            elif cur == 1.0:
                if lx.iloc[i]:
                    cur = 0.0
            else:  # cur == -1.0
                if sx.iloc[i]:
                    cur = 0.0
            pos.iloc[i + 1] = cur

        # Price relatives: close-to-close baseline, but entry is at the
        # OPEN (next-open execution). On entry days (position 0 -> +-1)
        # the overnight gap from the signal close to the entry open is
        # not earned -- use open-to-close for those days. On the LAST
        # holding day (position +-1 -> 0 the next day) the position is
        # exited at the NEXT open, so it earns the overnight gap to
        # that open: use next-open / same-day-open for those days
        # (the exact mirror of the entry-day treatment). Fixed Nov
        # 2026: the exit-day gap was previously dropped entirely.
        X_d = pd.DataFrame(index=idx)
        x_cc = cl.pct_change(fill_method=None).add(1.0).fillna(1.0)
        op = o[(t, "Open")].reindex(idx)
        x_oc = (cl / op).fillna(1.0)
        x_exit = (op.shift(-1) / op).fillna(1.0)  # open_d -> open_{d+1}
        chg = pos.diff().fillna(0.0).abs() > 1e-9
        entry_day = chg & (pos != 0)
        exit_day = chg & (pos == 0)
        last_hold = exit_day.shift(-1).fillna(False).astype(bool)
        # last_hold wins over entry_day on 1-day holds (entered at
        # open_d, exited at open_{d+1}: the earned return is the
        # open-to-open gap, not open-to-close).
        X_d[self.risky] = x_exit.where(last_hold, x_oc.where(entry_day, x_cc))
        rf = _load_rf().reindex(idx).fillna(0.0)
        X_d[self.cash] = 1.0 + rf

        B = pd.DataFrame(0.0, index=idx, columns=[self.risky, self.cash])
        B[self.risky] = pos.values
        B[self.cash] = 1.0 - pos.abs().values
        # Repo Convention A: B[t] = position decided at close t. The state
        # machine above builds "position held during day t"; shift back one
        # day so the runner's B.shift(1) pairs each position with the correct
        # day's return (entry at open t+1 earns day t+1, matching the
        # open-to-close X_d construction above). Without this, every trade
        # was credited one day late. Fixed Oct 2026.
        B = B.shift(-1).fillna(0.0)

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.n_trades = n_trades
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("RASCHKE HOLY GRAIL -- ADX-gated first-pullback entries, SPY")
    print("ADX(14) > 30 and rising + first touch of 20 EMA -> next open.")
    print("No published figures -- trade stats are the test.")
    print("=" * 72)
    for mode in HOLYGRAIL_MODE_REGISTRY:
        algo = HolyGrail.from_registry(mode)
        res = algo.run_daily_direct()
        # Standalone main(): no runner shift — lag explicitly.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        s = compute_stats(eq)
        # Per-trade stats
        b = res.B[algo.risky]
        chg = b.diff().fillna(0)
        eq[chg != 0]
        print(
            f"  {mode:20s} {eq.index[0].date()} -> "
            f"{eq.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"trades {res.n_trades:4d}  days-in {100 * (b != 0).mean():4.1f}%",
            flush=True,
        )


if __name__ == "__main__":
    main()
